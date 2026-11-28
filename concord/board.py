"""One SQLite board per run. Trusted supervisor API, not an agent sandbox."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3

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
REPORT_TYPES = frozenset({"plan", "progress", "decision_proposal", "blocker", "handoff"})


class BoardError(Exception):
    """Stable error code and human-readable recovery hint."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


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

    def __init__(self, path):
        self.path = Path(path).resolve()
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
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
        return db.execute(
            "INSERT INTO events(worker, kind, payload) VALUES (?, ?, ?)",
            (worker, kind, json.dumps(payload, ensure_ascii=True)),
        ).lastrowid

    def register(self, worker, scopes):
        """Supervisor-only: immutable allowed scopes for a new worker."""
        if not isinstance(worker, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", worker):
            raise BoardError("INVALID_WORKER", "Use a short alphanumeric worker identifier.")
        paths = scopes_for(scopes)
        with self._transaction(write=True) as db:
            if db.execute("SELECT 1 FROM workers WHERE id=?", (worker,)).fetchone():
                raise BoardError("WORKER_EXISTS", "Worker already registered; existing permissions are unchanged.")
            db.execute("INSERT INTO workers VALUES (?)", (worker,))
            db.executemany("INSERT INTO allowed VALUES (?, ?)", [(worker, p) for p in paths])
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
                token = db.execute(
                    "INSERT INTO reservations(worker, scope) VALUES (?, ?)", (worker, path)
                ).lastrowid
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
            db.executemany("UPDATE reservations SET active=0 WHERE token=?", [(t,) for t in tokens])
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
            revision = db.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]
            if after > revision:
                raise BoardError("INVALID_CURSOR", "Cursor exceeds board revision. Refresh from zero.")
            rows = list(db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after, limit)))
            events = [{**dict(r), "payload": json.loads(r["payload"])} for r in rows]
            cursor = events[-1]["seq"] if events else after
            return {"events": events, "cursor": cursor, "revision": revision, "has_more": cursor < revision}

    def status(self):
        """Observed reservations only; not an estimate of worker progress."""
        with self._transaction() as db:
            return {
                "revision": db.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0],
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
