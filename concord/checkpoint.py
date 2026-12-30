"""Per-command checkpoint inbox/outbox; trusted local cooperative worker only."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

from .arguments import Parser
from .board import BoardError, MAX_CHECKPOINT_EVENTS, PAGE_SIZE, REPORT_TYPES, valid_receipt
from .evidence import strict_json


def _invalid():
    return BoardError("INVALID_CHECKPOINT", "Frozen checkpoint data is inconsistent. Preserve it and inspect the run.")


def _write(db, statement, params=()):
    if db.execute(statement, params).rowcount != 1:
        raise _invalid()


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
    def __init__(self, path, *, via_mcp=False):
        self.path = Path(path).absolute()
        self.via_mcp = via_mcp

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
                       "read_cursor INTEGER NOT NULL, format_version INTEGER NOT NULL, mcp_reads INTEGER NOT NULL)")
            db.execute("CREATE TABLE inbox (seq INTEGER PRIMARY KEY, event TEXT NOT NULL)")
            db.execute("CREATE TABLE reports (seq INTEGER PRIMARY KEY, request_id TEXT UNIQUE NOT NULL, "
                       "kind TEXT NOT NULL, message TEXT NOT NULL, mcp_read_cursor INTEGER)")
            _write(db, "INSERT INTO meta VALUES (1,?,0,0,?,2,0)", (json.dumps(header), header["after"]))
            inserted = db.executemany("INSERT INTO inbox VALUES (?,?)",
                                      ((e["seq"], json.dumps(e, ensure_ascii=False)) for e in events))
            if inserted.rowcount != len(events):
                raise _invalid()
        return cp

    @contextmanager
    def transaction(self, write=False, *, read_only=False):
        if self.path.is_symlink() or not self.path.is_file():
            raise BoardError("CHECKPOINT_MISSING", "No checkpoint is available. Ask the supervisor to start a new step.")
        mode = "ro" if read_only else "rw"
        db = sqlite3.connect(self.path.as_uri() + "?mode=" + mode, uri=True, timeout=5, isolation_level=None)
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
        if not valid_receipt(start, cursor, end, reads):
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

    @contextmanager
    def _receipt(self, worker, observation):
        if self.path.parent.is_symlink() or self.path.parent.parent.is_symlink():
            raise _invalid()
        with self.transaction(read_only=True) as db:
            row = db.execute("SELECT * FROM meta WHERE id=1").fetchone()
            if row is None or row["sealed"] != 1:
                raise _invalid()
            frozen = self._snapshot(row)
            if (frozen["worker"] != worker or frozen["after"] != observation["snapshot_after"]
                    or frozen["revision"] != observation["snapshot_revision"]
                    or row["read_cursor"] != observation["snapshot_cursor"]
                    or row["reads"] != observation["read_calls"]):
                raise _invalid()
            yield db, row, frozen

    def verify_delivery(self, worker, observation, handoffs):
        """Match the sealed consumer's frozen input to the reports on the board."""
        with self._receipt(worker, observation) as (_, _, frozen):
            if json.dumps(frozen.get("required_handoffs"), sort_keys=True) != json.dumps(handoffs, sort_keys=True):
                raise _invalid()

    def verify_mcp_report(self, worker, observation, report, board_events):
        """For the opt-in trial, require one tool report after reading the full page set."""
        with self._receipt(worker, observation) as (db, row, frozen):
            if ("mcp_reads" not in row.keys() or type(row["mcp_reads"]) is not int
                    or not row["mcp_reads"] == row["reads"] > 0 or row["read_cursor"] != frozen["revision"]):
                raise _invalid()
            # Compare the trial's complete frozen input with the original board
            # slice. An outbox receipt alone cannot attest what was delivered.
            start, end = frozen["after"], frozen["revision"]
            if end > len(board_events) or db.execute("SELECT count(*) FROM inbox").fetchone()[0] != end - start:
                raise _invalid()
            events = self._events(db, frozen, start, end)
            if json.dumps(events, sort_keys=True) != json.dumps(board_events[start:end], sort_keys=True):
                raise _invalid()
            records = db.execute("SELECT kind,message,request_id,mcp_read_cursor FROM reports LIMIT 2").fetchall()
            if len(records) != 1 or dict(records[0]) != {**report, "mcp_read_cursor": frozen["revision"]}:
                raise _invalid()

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
            advanced = max(cursor, row["read_cursor"])
            if self.via_mcp and "mcp_reads" in row.keys():
                _write(db, "UPDATE meta SET reads=reads+1,mcp_reads=mcp_reads+1,read_cursor=? WHERE id=1", (advanced,))
            else:
                _write(db, "UPDATE meta SET reads=reads+1,read_cursor=? WHERE id=1", (advanced,))
            return {**frozen, "after": after, "cursor": cursor, "events": events,
                    "has_more": cursor < frozen["revision"]}

    def report(self, kind, message, request_id):
        """Buffer unverified information; no authority or board mutation."""
        if (not isinstance(kind, str) or kind not in REPORT_TYPES
                or not isinstance(message, str) or not message.strip() or len(message) > 2000
                or not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id)):
            raise BoardError("INVALID_EVENT", "Choose a report type, 1–2000 characters, and a stable request ID.")
        with self.transaction(write=True) as db:
            row = self._meta(db)
            previous = db.execute("SELECT kind,message FROM reports WHERE request_id=?", (request_id,)).fetchone()
            if previous:
                if previous["kind"] != kind or previous["message"] != message:
                    raise BoardError("REQUEST_MISMATCH", "This request ID already represents a different report.")
                return {"buffered": True, "duplicate": True, "trust": "unverified_agent_report"}
            if db.execute("SELECT COUNT(*) FROM reports").fetchone()[0] >= 16:
                raise BoardError("REPORT_LIMIT", "At most 16 reports per checkpoint; summarize at the next checkpoint.")
            # Record the first insertion only. A retry cannot upgrade an earlier CLI report.
            if self.via_mcp and "mcp_reads" in row.keys() and row["mcp_reads"] == row["reads"] > 0:
                _write(db, "INSERT INTO reports(request_id,kind,message,mcp_read_cursor) VALUES (?,?,?,?)",
                       (request_id, kind, message, row["read_cursor"]))
            else:
                _write(db, "INSERT INTO reports(request_id,kind,message) VALUES (?,?,?)", (request_id, kind, message))
            return {"buffered": True, "duplicate": False, "trust": "unverified_agent_report"}

    def discard(self):
        """Close a failed checkpoint without publishing or deleting its evidence."""
        with self.transaction(write=True) as db:
            _write(db, "UPDATE meta SET sealed=1 WHERE id=1")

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
            _write(db, "UPDATE meta SET sealed=1 WHERE id=1")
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
