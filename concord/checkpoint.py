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

PAGE_SIZE = 100


class Checkpoint:
    def __init__(self, path):
        self.path = Path(path).resolve()

    @classmethod
    def create(cls, path, snapshot):
        if snapshot.get("has_more") or len(snapshot.get("events", [])) > MAX_CHECKPOINT_EVENTS:
            raise BoardError("CHECKPOINT_BACKLOG_LIMIT", "A complete bounded frozen inbox is required.")
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            path.touch(mode=0o600, exist_ok=False)
        except FileExistsError as exc:
            raise BoardError("CHECKPOINT_EXISTS", "Checkpoint already exists; preserve it and inspect the run.") from exc
        cp = cls(path)
        with cp.transaction(write=True) as db:
            db.execute("CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), "
                       "snapshot TEXT NOT NULL, sealed INTEGER NOT NULL, reads INTEGER NOT NULL, read_cursor INTEGER NOT NULL)")
            db.execute("CREATE TABLE reports (seq INTEGER PRIMARY KEY, request_id TEXT UNIQUE NOT NULL, "
                       "kind TEXT NOT NULL, message TEXT NOT NULL)")
            db.execute("INSERT INTO meta VALUES (1,?,0,0,?)", (json.dumps(snapshot, ensure_ascii=True), snapshot["after"]))
        return cp

    @contextmanager
    def transaction(self, write=False):
        if not self.path.is_file():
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

    def read(self, after=None):
        """Page within the fixed snapshot; never skip unread events or fetch live data."""
        with self.transaction(write=True) as db:
            row = self._meta(db)
            frozen = json.loads(row["snapshot"])
            start = frozen["after"]
            after = start if after is None else after
            if type(after) is not int or not start <= after <= row["read_cursor"]:
                raise BoardError("INVALID_CURSOR", "Read the preceding frozen page first; use its returned cursor.")
            events = [e for e in frozen["events"] if e["seq"] > after][:PAGE_SIZE]
            cursor = events[-1]["seq"] if events else after
            db.execute("UPDATE meta SET reads=reads+1,read_cursor=? WHERE id=1", (max(cursor,row["read_cursor"]),))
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

    def seal(self):
        """Supervisor only: read an immutable outbox and prevent further writes."""
        with self.transaction(write=True) as db:
            row = self._meta(db)
            reports = [dict(r) for r in db.execute("SELECT kind,message,request_id FROM reports ORDER BY seq")]
            db.execute("UPDATE meta SET sealed=1 WHERE id=1")
            snapshot = json.loads(row["snapshot"])
            cursor = row["read_cursor"]
            observed = {**snapshot, "cursor": cursor, "has_more": cursor < snapshot["revision"],
                        "events": [e for e in snapshot["events"] if e["seq"] <= cursor]}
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
