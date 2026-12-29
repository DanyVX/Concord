"""Per-command checkpoint inbox/outbox; trusted local cooperative worker only."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

from .arguments import Parser
from .board import BoardError, REPORT_TYPES, MAX_CHECKPOINT_EVENTS
from .evidence import strict_json

PAGE_SIZE = 100


def _invalid():
    return BoardError("INVALID_CHECKPOINT", "Frozen checkpoint data is inconsistent. Preserve it and inspect the run.")


def _decode(text):
    try:
        return strict_json(text)
    except (TypeError, ValueError) as exc:
        raise _invalid() from exc


def _check_header(snapshot):
    if (not isinstance(snapshot, dict) or not isinstance(snapshot.get("worker"), str)
            or any(type(snapshot.get(key)) is not int for key in ("after", "cursor", "revision"))
            or not 0 <= snapshot["after"] <= snapshot["cursor"] == snapshot["revision"] < 2**63
            or snapshot.get("has_more") is not False):
        raise _invalid()
    if snapshot["revision"] - snapshot["after"] > MAX_CHECKPOINT_EVENTS:
        raise BoardError("CHECKPOINT_BACKLOG_LIMIT", "A complete bounded frozen inbox is required.")


def _check_events(events, after, end):
    if not isinstance(events, list) or len(events) != end - after:
        raise _invalid()
    for seq, event in enumerate(events, after + 1):
        if not isinstance(event, dict) or type(event.get("seq")) is not int or event["seq"] != seq:
            raise _invalid()


class Checkpoint:
    def __init__(self, path):
        self.path = Path(path).absolute()

    @classmethod
    def create(cls, path, snapshot):
        if not isinstance(snapshot, dict) or not isinstance(snapshot.get("events"), list):
            raise _invalid()
        if snapshot.get("has_more") or len(snapshot["events"]) > MAX_CHECKPOINT_EVENTS:
            raise BoardError("CHECKPOINT_BACKLOG_LIMIT", "A complete bounded frozen inbox is required.")
        header = snapshot.copy()
        events = header.pop("events")
        _check_header(header)
        _check_events(events, header["after"], header["revision"])
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            path.touch(mode=0o600, exist_ok=False)
        except FileExistsError as exc:
            raise BoardError("CHECKPOINT_EXISTS", "Checkpoint already exists; preserve it and inspect the run.") from exc
        cp = cls(path)
        with cp.transaction(write=True) as db:
            db.execute("CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), "
                       "snapshot TEXT NOT NULL, sealed INTEGER NOT NULL, reads INTEGER NOT NULL, "
                       "read_cursor INTEGER NOT NULL, format_version INTEGER NOT NULL)")
            db.execute("CREATE TABLE inbox (seq INTEGER PRIMARY KEY, event TEXT NOT NULL)")
            db.execute("CREATE TABLE reports (seq INTEGER PRIMARY KEY, request_id TEXT UNIQUE NOT NULL, "
                       "kind TEXT NOT NULL, message TEXT NOT NULL)")
            db.execute("INSERT INTO meta VALUES (1,?,0,0,?,2)", (json.dumps(header), header["after"]))
            db.executemany("INSERT INTO inbox VALUES (?,?)",
                           ((event["seq"], json.dumps(event, ensure_ascii=False)) for event in events))
        return cp

    @contextmanager
    def transaction(self, write=False):
        if self.path.is_symlink() or not self.path.is_file():
            raise BoardError("CHECKPOINT_MISSING", "No checkpoint is available. Ask the supervisor to start a new step.")
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _meta(db):
        row = db.execute("SELECT * FROM meta WHERE id=1").fetchone()
        if row is None or row["sealed"]:
            raise BoardError("CHECKPOINT_CLOSED", "This checkpoint is no longer open. Do not modify it.")
        if "read_cursor" not in row.keys():
            raise BoardError("CHECKPOINT_SCHEMA", "This is an earlier incomplete run. Preserve it for inspection; start a new reviewed run.")
        return row

    @staticmethod
    def _snapshot(row):
        frozen = _decode(row["snapshot"])
        _check_header(frozen)
        start, end = frozen["after"], frozen["revision"]
        reads, cursor = row["reads"], row["read_cursor"]
        if (type(reads) is not int or not 0 <= reads < 2**63 - 1 or type(cursor) is not int
                or not start <= cursor <= min(end, start + reads * PAGE_SIZE)
                or (reads and cursor < min(end, start + PAGE_SIZE))):
            raise _invalid()
        # Earlier checkpoints stored all events in the header. Keep their
        # cursor and retry behavior without migrating a live command.
        if "format_version" not in row.keys():
            _check_events(frozen.get("events"), start, end)
        elif row["format_version"] != 2 or "events" in frozen:
            raise _invalid()
        return frozen

    @staticmethod
    def _events(db, frozen, after, end):
        if "events" in frozen:
            return frozen["events"][after - frozen["after"]:end - frozen["after"]]
        rows = db.execute("SELECT event FROM inbox WHERE seq>? AND seq<=? ORDER BY seq", (after, end))
        events = [_decode(row["event"]) for row in rows]
        _check_events(events, after, end)
        return events

    def read(self, after=None):
        """Page within the fixed snapshot; never skip unread events or fetch live data."""
        with self.transaction(write=True) as db:
            row = self._meta(db)
            frozen = self._snapshot(row)
            start = frozen["after"]
            after = start if after is None else after
            if type(after) is not int or not start <= after <= row["read_cursor"]:
                raise BoardError("INVALID_CURSOR", "Read the preceding frozen page first; use its returned cursor.")
            cursor = min(after + PAGE_SIZE, frozen["revision"])
            events = self._events(db, frozen, after, cursor)
            db.execute("UPDATE meta SET reads=reads+1,read_cursor=? WHERE id=1", (max(cursor, row["read_cursor"]),))
            return {**frozen, "after": after, "cursor": cursor, "events": events,
                    "has_more": cursor < frozen["revision"]}

    def report(self, kind, message, request_id):
        """Buffer unverified information; no authority or board mutation."""
        if (not isinstance(kind, str) or kind not in REPORT_TYPES
                or not isinstance(message, str) or not message.strip() or len(message) > 2000
                or not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id)):
            raise BoardError("INVALID_EVENT", "Choose a report type, 1–2000 characters, and a stable request ID.")
        with self.transaction(write=True) as db:
            self._meta(db)
            previous = db.execute("SELECT kind,message FROM reports WHERE request_id=?", (request_id,)).fetchone()
            if previous:
                if previous["kind"] != kind or previous["message"] != message:
                    raise BoardError("REQUEST_MISMATCH", "This request ID already represents a different report.")
                return {"buffered": True, "duplicate": True, "trust": "unverified_agent_report"}
            if db.execute("SELECT COUNT(*) FROM reports").fetchone()[0] >= 16:
                raise BoardError("REPORT_LIMIT", "At most 16 reports per checkpoint; summarize at the next checkpoint.")
            db.execute("INSERT INTO reports(request_id,kind,message) VALUES (?,?,?)", (request_id, kind, message))
            return {"buffered": True, "duplicate": False, "trust": "unverified_agent_report"}

    def discard(self):
        """Close a failed checkpoint without publishing or deleting its evidence."""
        with self.transaction(write=True) as db:
            db.execute("UPDATE meta SET sealed=1 WHERE id=1")

    def seal(self, *, include_events=True):
        """Freeze the outbox. The supervisor needs delivery metadata only."""
        with self.transaction(write=True) as db:
            row = self._meta(db)
            frozen = self._snapshot(row)
            start, end, cursor = frozen["after"], frozen["revision"], row["read_cursor"]
            if "events" not in frozen:
                # INTEGER PRIMARY KEY plus exact bounds and count rule out gaps.
                size, first, last = db.execute(
                    "SELECT (SELECT count(*) FROM inbox), (SELECT min(seq) FROM inbox), (SELECT max(seq) FROM inbox)"
                ).fetchone()
                if size != end - start or (size and (first != start + 1 or last != end)):
                    raise _invalid()
            observed = {**frozen, "cursor": cursor, "has_more": cursor < end}
            if include_events:
                observed["events"] = self._events(db, frozen, start, cursor)
            else:
                observed.pop("events", None)
            reports = [dict(r) for r in db.execute("SELECT kind,message,request_id FROM reports ORDER BY seq")]
            db.execute("UPDATE meta SET sealed=1 WHERE id=1")
            return observed, reports, row["reads"]


def main(argv=None):
    parser = Parser(description="Concord checkpoint CLI fallback. Reports are unverified.")
    parser.add_argument("--checkpoint", default=os.environ.get("CONCORD_CHECKPOINT"))
    sub = parser.add_subparsers(dest="action", required=True)
    read = sub.add_parser("read", help="Read a frozen checkpoint page")
    read.add_argument("--after", type=int, help="Cursor from the preceding page")
    report = sub.add_parser("report", help="Buffer an informational report")
    report.add_argument("kind", choices=sorted(REPORT_TYPES))
    report.add_argument("message")
    report.add_argument("--request-id", required=True)
    try:
        args = parser.parse_args(argv)
        if not args.checkpoint:
            raise BoardError("CHECKPOINT_MISSING", "Run this command inside a supervised worker step.")
        cp = Checkpoint(args.checkpoint)
        value = cp.read(args.after) if args.action == "read" else cp.report(args.kind, args.message, args.request_id)
        print(json.dumps(value, ensure_ascii=True))
        return 0
    except (BoardError, OSError, ValueError, sqlite3.Error) as exc:
        print(json.dumps({"error": getattr(exc, "code", "CHECKPOINT_ERROR"),
                          "message": str(exc) if isinstance(exc, BoardError) else "Inspect the checkpoint with the supervisor."},
                         ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
