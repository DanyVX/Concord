"""One SQLite board per run. Trusted supervisor API, not an agent sandbox."""
from contextlib import contextmanager
import json
import math
from pathlib import Path
import re
import sqlite3

from .evidence import strict_json

SCHEMA = """
CREATE TABLE IF NOT EXISTS workers (
    id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS allowed (
    worker TEXT NOT NULL REFERENCES workers(id),
    scope TEXT NOT NULL,
    PRIMARY KEY(worker, scope)
);
CREATE TABLE IF NOT EXISTS reservations (
    token INTEGER PRIMARY KEY AUTOINCREMENT,
    worker TEXT NOT NULL REFERENCES workers(id),
    scope TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1))
);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    worker TEXT NOT NULL REFERENCES workers(id),
    kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""
PAGE_SIZE = 100
MAX_WORKERS = 8
MAX_CHECKPOINT_EVENTS = 8192
REPORT_TYPES = frozenset({"plan", "progress", "decision_proposal", "blocker", "handoff"})


class BoardError(Exception):
    """Stable error code and human-readable recovery hint."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def _required_write(cursor, count=1):
    if cursor.rowcount != count:
        raise BoardError("BOARD_WRITE_FAILED", "The board did not record the complete operation. Inspect preserved work.")
    return cursor.lastrowid


def board_revision(db):
    """The append-only events table starts at one. A rollback reuses its uncommitted IDs."""
    count, first, last, issued = db.execute(
        "SELECT (SELECT count(*) FROM events), (SELECT min(seq) FROM events), "
        "(SELECT max(seq) FROM events), (SELECT seq FROM sqlite_sequence WHERE name='events')"
    ).fetchone()
    if count == 0 and issued is None:
        return 0
    if type(issued) is not int or first != 1 or count != last or issued != last:
        raise BoardError("INVALID_EVIDENCE", "Board history is incomplete. Preserve the run and inspect its records.")
    return last


def valid_receipt(start, cursor, revision, reads):
    """Overlapping retries are allowed. A cursor cannot advance without a page read."""
    return (all(type(value) is int for value in (start, cursor, revision, reads))
            and 0 <= reads < 2**63 - 1 and 0 <= start <= revision < 2**63
            and revision - start <= MAX_CHECKPOINT_EVENTS
            and start <= cursor <= min(revision, start + reads * PAGE_SIZE)
            and (not reads or cursor >= min(revision, start + PAGE_SIZE)))


def event_payload(raw):
    try:
        value = strict_json(raw)
        if not isinstance(value, dict):
            raise ValueError("Expected an object")
        return value
    except (TypeError, ValueError) as exc:
        raise BoardError("INVALID_EVIDENCE", "Cannot read this board event. Preserve the run for inspection.") from exc


def normalize(scope):
    """Conservative lexical POSIX scope key, case-insensitive by design."""
    if not isinstance(scope, str) or not 1 <= len(scope) <= 512:
        raise BoardError("INVALID_SCOPE", "Use a nonempty repository-relative path.")
    parts = scope.split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9_.-]+", p) or
           p.lower() in {".", "..", ".git"} or p.endswith(".") for p in parts):
        raise BoardError("INVALID_SCOPE", "Use a relative POSIX path without traversal, Git metadata or wildcards.")
    return scope.lower()


def contains(parent, child):
    return parent == child or child.startswith(parent + "/")


def overlaps(a, b):
    return contains(a, b) or contains(b, a)


def scopes_for(scopes):
    if not isinstance(scopes, (list, tuple)) or not 1 <= len(scopes) <= 64:
        raise BoardError("INVALID_SCOPE", "Provide between 1 and 64 paths.")
    normalized = sorted({normalize(s) for s in scopes})
    # Collapse nested requests into their explicitly requested ancestor.
    return [s for s in normalized if not any(p != s and contains(p, s) for p in normalized)]


class Board:
    """Each operation uses its own short transaction and connection.

    Caller identity must be supplied by a trusted supervisor. No direct
    untrusted agent access is supported by this prototype.
    """

    def __init__(self, path, *, read_only=False):
        self.read_only = read_only
        self.path = Path(path)
        if self.path.is_symlink() or (read_only and not self.path.is_file()):
            raise BoardError("BOARD_MISSING", "Cannot verify the existing board. Preserve the run for inspection.")
        self.path = self.path.resolve()
        if read_only:
            return
        with self._connection(create=True) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _connection(self, *, create=False):
        if self.path.is_symlink() or (not create and not self.path.is_file()):
            raise BoardError("BOARD_MISSING", "Cannot verify the existing board. Preserve the run for inspection.")
        mode = "ro" if self.read_only else ("rwc" if create else "rw")
        db = sqlite3.connect(self.path.as_uri() + "?mode=" + mode, uri=True, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA busy_timeout=5000")
            yield db
        finally:
            db.close()

    @contextmanager
    def _transaction(self, write=False):
        with self._connection() as db:
            try:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
                db.commit()
            except sqlite3.OperationalError as exc:
                db.rollback()
                code = getattr(exc, "sqlite_errorcode", 0) or 0
                if (code & 255) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    raise BoardError("BOARD_BUSY", "Coordination board is busy. Retry the entire operation after refreshing status.") from exc
                raise
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def _worker(db, worker):
        if not isinstance(worker, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", worker):
            raise BoardError("INVALID_WORKER", "Use a short alphanumeric worker identifier.")
        if not db.execute("SELECT 1 FROM workers WHERE id=?", (worker,)).fetchone():
            raise BoardError("UNKNOWN_WORKER", "Ask the supervisor to register this worker.")

    @staticmethod
    def _event(db, worker, kind, payload):
        return _required_write(db.execute(
            "INSERT INTO events(worker, kind, payload) VALUES (?, ?, ?)",
            (worker, kind, json.dumps(payload, ensure_ascii=True)),
        ))

    def register(self, worker, scopes):
        """Supervisor-only: immutable allowed scopes for a new worker."""
        if not isinstance(worker, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", worker):
            raise BoardError("INVALID_WORKER", "Use a short alphanumeric worker identifier.")
        paths = scopes_for(scopes)
        with self._transaction(write=True) as db:
            if db.execute("SELECT 1 FROM workers WHERE id=?", (worker,)).fetchone():
                raise BoardError("WORKER_EXISTS", "Worker already registered; existing permissions are unchanged.")
            _required_write(db.execute("INSERT INTO workers VALUES (?)", (worker,)))
            _required_write(db.executemany("INSERT INTO allowed VALUES (?, ?)", [(worker, p) for p in paths]), len(paths))
            self._event(db, worker, "registered", {"scopes": paths})

    def claim(self, worker, scopes):
        """One all-or-nothing batch per worker; never wait while holding a batch."""
        paths = scopes_for(scopes)
        with self._transaction(write=True) as db:
            self._worker(db, worker)
            allowed = [r[0] for r in db.execute("SELECT scope FROM allowed WHERE worker=?", (worker,))]
            active = list(db.execute("SELECT token, worker, scope FROM reservations WHERE active=1"))
            for path in paths:
                if not any(contains(p, path) for p in allowed):
                    raise BoardError("SCOPE_VIOLATION", f"{path} is outside assigned scope. Ask the supervisor to revise the plan.")
            if any(row["worker"] == worker for row in active):
                raise BoardError("ACTIVE_BATCH", "Finish the current scope or release all reservations at a safe checkpoint before requesting a new batch.")
            for path in paths:
                for row in active:
                    if overlaps(path, row["scope"]):
                        raise BoardError("CLAIM_CONFLICT", f"{path} overlaps {row['scope']} held by {row['worker']}. Wait or choose another scope.")
            grants = []
            for path in paths:
                token = _required_write(db.execute(
                    "INSERT INTO reservations(worker, scope) VALUES (?, ?)", (worker, path)
                ))
                grants.append({"scope": path, "token": token})
            self._event(db, worker, "claimed", {"grants": grants})
            return grants

    def release(self, worker, tokens):
        """Validate every token before releasing any. Old tokens cannot release new claims."""
        if not isinstance(tokens, (list, tuple)) or not 1 <= len(tokens) <= 64 or any(
            type(t) is not int or not 1 <= t <= 2**63 - 1 for t in tokens
        ):
            raise BoardError("INVALID_TOKEN", "Provide valid reservation tokens.")
        tokens = sorted(set(tokens))
        with self._transaction(write=True) as db:
            self._worker(db, worker)
            for token in tokens:
                row = db.execute(
                    "SELECT worker, active FROM reservations WHERE token=?", (token,)
                ).fetchone()
                if not row or not row["active"] or row["worker"] != worker:
                    raise BoardError("STALE_FENCE", "Reservation is no longer held by this worker. Refresh status; no changes made.")
            _required_write(db.executemany("UPDATE reservations SET active=0 WHERE token=?", [(t,) for t in tokens]), len(tokens))
            self._event(db, worker, "released", {"tokens": tokens})

    def publish(self, worker, kind, message):
        """Peer text is informational and cannot mutate permissions or verified status."""
        if not isinstance(kind, str) or kind not in REPORT_TYPES:
            raise BoardError("INVALID_EVENT", "Choose a supported report type.")
        if not isinstance(message, str) or not message.strip() or len(message) > 2000:
            raise BoardError("INVALID_EVENT", "Provide a report of 1 to 2000 characters.")
        with self._transaction(write=True) as db:
            self._worker(db, worker)
            return self._event(db, worker, kind, {"message": message, "trust": "unverified_agent_report"})

    def read_updates(self, after=0, limit=50):
        """Pull a consistent, bounded page. Advance only to the returned cursor."""
        if type(after) is not int or not 0 <= after <= 2**63 - 1 or type(limit) is not int or not 1 <= limit <= 100:
            raise BoardError("INVALID_CURSOR", "Use a nonnegative cursor and a limit of 1 to 100.")
        with self._transaction() as db:
            revision = board_revision(db)
            if after > revision:
                raise BoardError("INVALID_CURSOR", "Cursor exceeds board revision. Refresh from zero.")
            rows = list(db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after, limit)))
            events = [{**dict(r), "payload": event_payload(r["payload"])} for r in rows]
            cursor = events[-1]["seq"] if events else after
            return {"events": events, "cursor": cursor, "revision": revision, "has_more": cursor < revision}

    def status(self):
        """Observed reservations only; not an estimate of worker progress."""
        with self._transaction() as db:
            return {
                "revision": board_revision(db),
                "workers": [r[0] for r in db.execute("SELECT id FROM workers ORDER BY id")],
                "reservations": [dict(r) for r in db.execute(
                    "SELECT token, worker, scope FROM reservations WHERE active=1 ORDER BY token"
                )],
            }

    def record_submission(self, worker, tokens, base_sha, commit_sha, changed_paths):
        """Trusted supervisor only: atomically validate ownership and record an audit.

        This is evidence of a scope check, not integration or test acceptance.
        Git inspection must occur in a quiescent workspace before this call.
        """
        if not isinstance(tokens, (list, tuple)) or not 1 <= len(tokens) <= 64 or any(
            type(t) is not int or not 1 <= t <= 2**63 - 1 for t in tokens
        ) or len(set(tokens)) != len(tokens):
            raise BoardError("INVALID_TOKEN", "Provide each active reservation token exactly once.")
        if not all(isinstance(s, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", s)
                   for s in (base_sha, commit_sha)) or base_sha == commit_sha:
            raise BoardError("INVALID_COMMIT", "Provide distinct immutable base and candidate commit IDs.")
        if not isinstance(changed_paths, (list, tuple)) or not 1 <= len(changed_paths) <= 4096:
            raise BoardError("INVALID_DIFF", "Submission must contain 1 to 4096 distinct changed paths.")
        paths = sorted(set(changed_paths)) if all(isinstance(p, str) for p in changed_paths) else []
        if not paths:
            raise BoardError("INVALID_DIFF", "Submission paths must be strings.")
        normalized = [(p, normalize(p)) for p in paths]
        with self._transaction(write=True) as db:
            self._worker(db, worker)
            active = list(db.execute(
                "SELECT token, scope FROM reservations WHERE worker=? AND active=1", (worker,)
            ))
            if set(tokens) != {r["token"] for r in active}:
                raise BoardError("STALE_FENCE", "Reservations have changed. Refresh ownership before submitting; work is preserved.")
            for original, path in normalized:
                if not any(contains(r["scope"], path) for r in active):
                    raise BoardError("SCOPE_VIOLATION", f"{original!r} is outside current reservations. Review the diff or request a new approved batch.")
            return self._event(db, worker, "submission_scope_checked", {
                "base_sha": base_sha, "commit_sha": commit_sha,
                "tokens": sorted(tokens), "changed_paths": paths,
                "trust": "observed_scope_check", "accepted": False,
            })

    def checkpoint_snapshot(self, worker, after=0):
        """Capture the entire bounded backlog in one read transaction.

        Worker-facing pages are served later from this fixed snapshot.
        """
        if type(after) is not int or not 0 <= after <= 2**63 - 1:
            raise BoardError("INVALID_CURSOR", "Use a nonnegative checkpoint cursor.")
        with self._transaction() as db:
            self._worker(db, worker)
            revision = board_revision(db)
            if after > revision:
                raise BoardError("INVALID_CURSOR", "Cursor exceeds the board revision.")
            rows = db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after, MAX_CHECKPOINT_EVENTS))
            events = [{**dict(r), "payload": event_payload(r["payload"])} for r in rows]
            cursor = events[-1]["seq"] if events else after
            if cursor < revision:
                raise BoardError("CHECKPOINT_BACKLOG_LIMIT", "Frozen inbox exceeds the supported backlog. Inspect the board; no events were skipped.")
            return {"worker": worker, "after": after, "cursor": cursor, "revision": revision,
                    "has_more": cursor < revision, "events": events,
                    "reservations": [dict(r) for r in db.execute(
                        "SELECT token, worker, scope FROM reservations WHERE active=1 ORDER BY token")],
                    "trust": "mixed_observed_state_and_untrusted_reports"}

    def commit_checkpoint(self, worker, number, snapshot, reports, read_count, *, timing=None, provider=None):
        """Trusted supervisor: flush a sealed checkpoint exactly once after successful exit."""
        if type(number) is not int or not 0 <= number < 32 or type(read_count) is not int or read_count < 0:
            raise BoardError("INVALID_CHECKPOINT", "Invalid checkpoint metadata.")
        if not isinstance(snapshot, dict) or snapshot.get("worker") != worker or not all(
            type(snapshot.get(k)) is int for k in ("after", "cursor", "revision")
        ) or not 0 <= snapshot["after"] <= snapshot["cursor"] <= snapshot["revision"]:
            raise BoardError("INVALID_CHECKPOINT", "Invalid snapshot cursor.")
        if not isinstance(reports, list) or len(reports) > 16:
            raise BoardError("INVALID_CHECKPOINT", "Checkpoint contains too many reports.")
        for report in reports:
            if (not isinstance(report, dict) or set(report) != {"kind", "message", "request_id"}
                    or not isinstance(report["kind"], str) or report["kind"] not in REPORT_TYPES or not isinstance(report["message"], str)
                    or not report["message"].strip() or len(report["message"]) > 2000
                    or not isinstance(report["request_id"], str)
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", report["request_id"])):
                raise BoardError("INVALID_EVENT", "Invalid buffered report.")
        if len({r["request_id"] for r in reports}) != len(reports):
            raise BoardError("INVALID_EVENT", "Duplicate buffered report IDs.")
        if timing is not None and (not isinstance(timing, dict)
                or set(timing) not in ({"started", "ended"}, {"started", "last_alive", "ended"})
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in timing.values())
                or not 0 <= timing["started"] <= timing.get("last_alive", timing["started"]) <= timing["ended"]):
            raise BoardError("INVALID_CHECKPOINT", "Invalid observed timing.")
        if provider not in (None, "codex", "claude"):
            raise BoardError("INVALID_PROVIDER", "Unknown provider.")
        with self._transaction(write=True) as db:
            self._worker(db, worker)
            # Checkpoint IDs are unique per worker within this board/run.
            db.execute("CREATE TABLE IF NOT EXISTS committed_checkpoints ("
                       "worker TEXT NOT NULL REFERENCES workers(id), number INTEGER NOT NULL, "
                       "PRIMARY KEY(worker,number))")
            if db.execute("SELECT 1 FROM committed_checkpoints WHERE worker=? AND number=?",
                          (worker, number)).fetchone():
                raise BoardError("CHECKPOINT_EXISTS", "Checkpoint already committed; no duplicate reports were added.")
            revision = board_revision(db)
            if snapshot["revision"] > revision:
                raise BoardError("INVALID_CHECKPOINT", "Snapshot revision exceeds current board.")
            _required_write(db.execute("INSERT INTO committed_checkpoints VALUES (?,?)", (worker, number)))
            for report in reports:
                self._event(db, worker, report["kind"], {
                    "message": report["message"], "request_id": report["request_id"],
                    "checkpoint": number, "trust": "unverified_agent_report",
                })
            return self._event(db, worker, "checkpoint_observed", {
                "checkpoint": number, "snapshot_after": snapshot["after"],
                "snapshot_cursor": snapshot["cursor"], "snapshot_revision": snapshot["revision"],
                "read_calls": read_count, "reports": len(reports),
                "timing": timing, "provider": provider,
                "trust": "observed_checkpoint", "accepted": False,
            })

    def delivery_evidence(self, workers, dependencies):
        """Reconcile a finished run's bounded checkpoint history in one read transaction."""
        expected = {(w["id"], i) for w in workers for i in range(w["total"])}
        invalid = BoardError("INVALID_EVIDENCE", "Incomplete checkpoint evidence. Preserve the run for inspection.")
        with self._transaction() as db:
            board_revision(db)
            receipts = db.execute("SELECT worker,number FROM committed_checkpoints LIMIT ?", (len(expected) + 1,))
            if {(name, number) for name, number in receipts} != expected:
                raise invalid
            observations, messages = {}, {}
            rows = db.execute("SELECT seq,worker,payload FROM events WHERE kind='checkpoint_observed' ORDER BY seq")
            for seq, name, raw in rows:
                item = event_payload(raw)
                number, count = item.get("checkpoint"), item.get("reports")
                revision = item.get("snapshot_revision")
                if (type(number) is not int or (name, number) not in expected or (name, number) in observations
                        or item.get("trust") != "observed_checkpoint" or item.get("accepted") is not False
                        or type(count) is not int or not 0 <= count <= 16
                        or not valid_receipt(item.get("snapshot_after"), item.get("snapshot_cursor"),
                                             revision, item.get("read_calls"))
                        or revision >= seq - count):
                    raise invalid
                prior = observations.get((name, number - 1))
                if number and (prior is None or prior[0] > revision):
                    raise invalid
                if item["snapshot_after"] != (prior[1]["snapshot_cursor"] if prior else 0):
                    raise invalid
                observations[name, number] = (seq, item)
                if count:
                    self._review_reports(db, seq, count, name, number, messages, invalid)
            if observations.keys() != expected:
                raise invalid
            deliveries = []
            for (worker, step), needs in dependencies.items():
                _, target = observations[worker, step - 1]
                required = []
                for name, source_step, request in needs:
                    if observations[name, source_step - 1][0] > target["snapshot_revision"]:
                        raise invalid
                    if request is not None:
                        message = messages.get((name, source_step - 1, request))
                        if message is None:
                            raise invalid
                        required.append({"worker": name, "step": source_step, "report_id": request,
                                         "message": message, "trust": "unverified_agent_report"})
                if required:
                    deliveries.append((worker, step - 1, target, required))
            return deliveries

    @staticmethod
    def _review_reports(db, seq, count, name, number, messages, invalid):
        # The board writes a worker's reports immediately before its observation.
        requests = set()
        rows = db.execute("SELECT worker,kind,payload FROM events WHERE seq>=? AND seq<?", (seq - count, seq))
        for author, kind, raw in rows:
            payload = event_payload(raw)
            request = payload.get("request_id")
            message = payload.get("message")
            if (author != name or kind not in REPORT_TYPES or payload.get("trust") != "unverified_agent_report"
                    or type(payload.get("checkpoint")) is not int or payload["checkpoint"] != number
                    or not isinstance(request, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request)
                    or request in requests or not isinstance(message, str) or not message.strip() or len(message) > 2000):
                raise invalid
            requests.add(request)
            if kind == "handoff":
                messages[name, number, request] = message

    def submission_evidence(self, worker, base_sha, commit_sha):
        """Revalidate current reservation tokens against the latest matching audit."""
        with self._transaction() as db:
            self._worker(db, worker)
            active = list(db.execute("SELECT token,scope FROM reservations WHERE worker=? AND active=1", (worker,)))
            for row in db.execute("SELECT seq,payload FROM events WHERE worker=? AND kind='submission_scope_checked' ORDER BY seq DESC", (worker,)):
                try:
                    payload = strict_json(row["payload"])
                    if (not isinstance(payload, dict)
                            or payload.get("trust") != "observed_scope_check"
                            or payload.get("accepted") is not False
                            or not isinstance(payload.get("base_sha"), str)
                            or not isinstance(payload.get("commit_sha"), str)
                            or not isinstance(payload.get("tokens"), list)
                            or any(type(t) is not int for t in payload["tokens"])
                            or len(set(payload["tokens"])) != len(payload["tokens"])
                            or not isinstance(payload.get("changed_paths"), list)
                            or not 1 <= len(payload["changed_paths"]) <= 4096
                            or not all(isinstance(p, str) for p in payload["changed_paths"])
                            or "event_id" in payload):
                        raise ValueError("Invalid submission")
                except (TypeError, ValueError) as exc:
                    raise BoardError("INVALID_EVIDENCE", "A scope audit is damaged. Preserve the run for inspection.") from exc
                if payload["base_sha"] != base_sha or payload["commit_sha"] != commit_sha:
                    continue
                if any(not isinstance(r["scope"], str) for r in active):
                    raise BoardError("INVALID_EVIDENCE", "A reservation is damaged. Preserve the run for inspection.")
                if not active or set(payload["tokens"]) != {r["token"] for r in active}:
                    raise BoardError("STALE_FENCE", "Submission ownership changed. Inspect and reapprove a new run.")
                if not all(any(contains(r["scope"], normalize(p)) for r in active) for p in payload["changed_paths"]):
                    raise BoardError("SCOPE_VIOLATION", "Submission no longer matches current ownership.")
                return {"event_id": row["seq"], **payload}
            raise BoardError("SUBMISSION_MISSING", "No matching scope-check evidence. Do not integrate unverified work.")
