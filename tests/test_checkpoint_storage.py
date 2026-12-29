"""Frozen inbox consistency, paging cost, and compatibility with existing runs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from concord import BoardError
from concord.checkpoint import Checkpoint, PAGE_SIZE
from concord.board import MAX_CHECKPOINT_EVENTS


def frozen(count, start=7):
    return {
        "worker": "alpha", "after": start, "cursor": start + count, "revision": start + count,
        "has_more": False, "trust": "mixed_observed_state_and_untrusted_reports", "reservations": [],
        "required_handoffs": [{"worker": "beta", "step": 1, "report_id": "accept-format",
                               "message": "v1", "trust": "unverified_agent_report"}],
        "events": [
            {"seq": start + i, "worker": "beta", "kind": "progress", "recorded_at": "2026-01-01 00:00:00",
             "payload": {"message": "local 👋" + str(i), "trust": "unverified_agent_report"}}
            for i in range(1, count + 1)
        ],
    }


class CheckpointStorageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "inbox.sqlite3"

    def assert_invalid(self, fn, *args):
        with self.assertRaises(BoardError) as error:
            fn(*args)
        self.assertEqual(error.exception.code, "INVALID_CHECKPOINT")

    def test_full_backlog_reads_only_requested_page_and_keeps_exact_event_order(self):
        snapshot = frozen(MAX_CHECKPOINT_EVENTS)
        cp = Checkpoint.create(self.path, snapshot)
        with patch("json.loads", wraps=json.loads) as decode:
            first = cp.read()
        decoded = sum(len(c.args[0]) for c in decode.call_args_list)
        self.assertLess(decoded, len(json.dumps(snapshot)) // 10)
        self.assertEqual(first["events"], snapshot["events"][:PAGE_SIZE])
        self.assertEqual(first, cp.read())
        received = first["events"].copy()
        page = first
        while page["has_more"]:
            page = cp.read(page["cursor"])
            self.assertEqual(page["required_handoffs"], snapshot["required_handoffs"])
            received.extend(page["events"])
        self.assertEqual(received, snapshot["events"])
        self.assertEqual(page["cursor"], snapshot["revision"])
        self.assertEqual(cp.read(page["cursor"])["events"], [])
        observed, reports, count = cp.seal()
        self.assertEqual(observed, snapshot)
        self.assertEqual(reports, [])
        self.assertEqual(count, 84)

    def test_concurrent_retries_and_earlier_cursor_do_not_rewind_observations(self):
        snapshot = frozen(302)
        cp = Checkpoint.create(self.path, snapshot)
        with ThreadPoolExecutor(max_workers=3) as pool:
            pages = list(pool.map(lambda _: Checkpoint(self.path).read(), range(3)))
        self.assertTrue(all(p == pages[0] for p in pages))
        self.assertEqual(cp.read(60)["events"], snapshot["events"][53:153])
        cp.read()
        observed, _, count = cp.seal()
        self.assertEqual(count, 5)
        self.assertEqual(observed["cursor"], 160)
        self.assertTrue(observed["has_more"])
        self.assertEqual(observed["events"], snapshot["events"][:153])

    def test_supervisor_can_seal_without_replaying_delivered_messages(self):
        snapshot = frozen(301)
        cp = Checkpoint.create(self.path, snapshot)
        first = cp.read()
        cp.report("handoff", "v1", "format")
        with patch("json.loads", wraps=json.loads) as decode:
            observed, reports, count = cp.seal(include_events=False)
        self.assertEqual(observed["cursor"], first["cursor"])
        self.assertNotIn("events", observed)
        self.assertTrue(observed["has_more"])
        self.assertEqual(reports[0]["request_id"], "format")
        self.assertEqual(count, 1)
        self.assertLess(sum(len(c.args[0]) for c in decode.call_args_list), 2048)
        with self.assertRaises(BoardError) as error:
            cp.read()
        self.assertEqual(error.exception.code, "CHECKPOINT_CLOSED")

    def test_legacy_single_json_snapshot_can_finish_without_migration(self):
        snapshot = frozen(103)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE meta(id INTEGER PRIMARY KEY,snapshot TEXT,sealed INTEGER,reads INTEGER,read_cursor INTEGER)")
            db.execute("CREATE TABLE reports(seq INTEGER PRIMARY KEY, request_id TEXT UNIQUE,kind TEXT,message TEXT)")
            db.execute("INSERT INTO meta VALUES(1,?,0,1,107)", (json.dumps(snapshot),))
        cp = Checkpoint(self.path)
        self.assertEqual(cp.read(107)["events"], snapshot["events"][100:])
        cp.report("progress", "local", "p1")
        observed, reports, count = cp.seal()
        self.assertEqual(observed, snapshot)
        self.assertEqual(reports[0]["request_id"], "p1")
        self.assertEqual(count, 2)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='inbox'").fetchone()[0], 0)

    def test_invalid_snapshot_rejected_before_checkpoint_creation(self):
        for index, update in enumerate((
                {"events": []}, {"events": [{"seq": 8}, {"seq": 8}]},
                {"events": [{"seq": 9}, {"seq": 8}]}, {"cursor": 8}, {"revision": True},
                {"after": -1}, {"events": [{"seq": 8}, {"seq": 9.0}]})):
            with self.subTest(update=update):
                path = self.root / str(index)
                self.assert_invalid(Checkpoint.create, path, {**frozen(2), **update})
                self.assertFalse(path.exists())
        with self.assertRaises(BoardError) as error:
            Checkpoint.create(self.path, frozen(MAX_CHECKPOINT_EVENTS + 1))
        self.assertEqual(error.exception.code, "CHECKPOINT_BACKLOG_LIMIT")
        self.assertFalse(self.path.exists())

    def test_corrupt_page_does_not_advance_reader_or_expose_raw_data(self):
        for index, sql in enumerate((
                "DELETE FROM inbox WHERE seq=108",
                "UPDATE inbox SET event='bad-private-value' WHERE seq=108",
                "UPDATE inbox SET event='{\"seq\":109}' WHERE seq=108",
                "UPDATE inbox SET event='{\"seq\":109,\"seq\":108}' WHERE seq=108")):
            with self.subTest(sql=sql):
                cp = Checkpoint.create(self.root / str(index), frozen(150))
                first = cp.read()
                with cp.transaction(write=True) as db:
                    db.execute(sql)
                self.assert_invalid(cp.read, first["cursor"])
                with cp.transaction() as db:
                    saved = db.execute("SELECT reads,read_cursor FROM meta").fetchone()
                    self.assertEqual(tuple(saved), (1, 107))

    def test_missing_event_prevents_sealing_and_preserves_outbox(self):
        cp = Checkpoint.create(self.path, frozen(104))
        cp.read()
        cp.report("handoff", "do not lose", "h1")
        with cp.transaction(write=True) as db:
            db.execute("DELETE FROM inbox WHERE seq=100")
        self.assert_invalid(cp.seal)
        with cp.transaction() as db:
            self.assertEqual(db.execute("SELECT sealed FROM meta").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reports").fetchone()[0], 1)

    def test_inconsistent_cursor_or_header_never_becomes_a_read_receipt(self):
        for index, sql in enumerate((
                "UPDATE meta SET read_cursor=108, reads=1", "UPDATE meta SET read_cursor=10",
                "UPDATE meta SET reads=-1", "UPDATE meta SET snapshot='{}'",
                "UPDATE meta SET read_cursor=8, reads=1", "UPDATE meta SET format_version=3",
                "UPDATE meta SET snapshot='private text'", "UPDATE meta SET read_cursor=6")):
            with self.subTest(sql=sql):
                cp = Checkpoint.create(self.root / str(index), frozen(150))
                with cp.transaction(write=True) as db:
                    db.execute(sql)
                self.assert_invalid(cp.read)
                self.assert_invalid(cp.seal)

    def test_empty_snapshot_supports_read_and_no_read_steps(self):
        for reads in (0, 1):
            cp = Checkpoint.create(self.root / str(reads), frozen(0))
            if reads:
                self.assertEqual(cp.read(), frozen(0))
            self.assertEqual(cp.seal(), (frozen(0), [], reads))

    def test_spurious_rows_cannot_become_a_shorter_delivery_receipt(self):
        cp = Checkpoint.create(self.path, frozen(3))
        cp.read()
        with cp.transaction(write=True) as db:
            db.execute("INSERT INTO inbox VALUES (?,?)", (11, json.dumps({"seq": 11})))
        with self.assertRaises(BoardError) as error:
            cp.seal(include_events=False)
        self.assertEqual(error.exception.code, "INVALID_CHECKPOINT")

    def test_missing_or_redirected_checkpoint_cannot_modify_original(self):
        cp = Checkpoint.create(self.path, frozen(1))
        redirect = self.root / "redirect"
        redirect.symlink_to(self.path)
        for path in (redirect, self.root / "missing"):
            with self.subTest(path=path), self.assertRaises(BoardError):
                Checkpoint(path).read()
        self.assertFalse((self.root / "missing").exists())
        self.assertEqual(cp.seal()[2], 0)
