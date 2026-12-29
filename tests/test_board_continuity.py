"""Regression cases for preserved event pages, receipts and named handoffs."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from concord import Board, BoardError
from concord.checkpoint import Checkpoint
from concord.demo import prepare_demo
from concord.inspection import activity, inspect_run
from concord.integration import integrate, publish
from concord.metrics import run_metrics
from concord.supervisor import supervise
from test_workspaces import git


class BoardContinuityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "board.sqlite3"
        self.board = Board(self.path)
        self.board.register("producer", ["src"])
        self.board.claim("producer", ["src"])

    def test_pages_and_snapshots_refuse_interior_gap_or_truncated_tail(self):
        self.board.publish("producer", "progress", "first")
        self.board.publish("producer", "progress", "second")
        self.assertEqual(activity(self.root, limit=1)["revision"], 4)
        for seq in (4, 2):
            with self.subTest(seq=seq), sqlite3.connect(self.path) as db:
                saved = db.execute("SELECT * FROM events WHERE seq=?", (seq,)).fetchone()
                db.execute("DELETE FROM events WHERE seq=?", (seq,))
                db.commit()
                for operation in (self.board.read_updates, self.board.status,
                                  lambda: self.board.checkpoint_snapshot("producer"),
                                  lambda: activity(self.root, after=2, limit=1)):
                    with self.assertRaises(BoardError) as err:
                        operation()
                    self.assertEqual(err.exception.code, "INVALID_EVIDENCE")
                db.execute("INSERT INTO events VALUES (?,?,?,?,?)", saved)
            self.assertEqual(self.board.status()["revision"], 4)

    def test_lost_or_redirected_board_is_not_recreated_or_written_through(self):
        previous = self.path.with_suffix(".saved")
        self.path.rename(previous)
        saved = previous.read_bytes()
        for redirected in (False, True):
            if redirected:
                self.path.symlink_to(previous)
            with self.assertRaises(BoardError) as error:
                self.board.publish("producer", "progress", "lost")
            self.assertEqual(error.exception.code, "BOARD_MISSING")
            self.assertEqual(previous.read_bytes(), saved)
            if not redirected:
                self.assertFalse(self.path.exists())

    def test_metadata_view_stays_private_and_ambiguous_payloads_are_refused(self):
        with sqlite3.connect(self.path) as db:
            db.execute('UPDATE events SET payload=? WHERE seq=2', ('{"k":1,"k":"PRIVATE"}',))
        self.assertNotIn("payload", activity(self.root)["events"][1])
        for operation in (self.board.read_updates, lambda: self.board.checkpoint_snapshot("producer"),
                          lambda: activity(self.root, details=True)):
            with self.assertRaises(BoardError) as err:
                operation()
            self.assertEqual(err.exception.code, "INVALID_EVIDENCE")
            self.assertNotIn("PRIVATE", str(err.exception))

    def test_ignored_insert_rolls_back_claim_and_cannot_return_an_event_id(self):
        self.board.register("writer", ["docs"])
        original = self.board.status()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER dropped BEFORE INSERT ON events BEGIN SELECT RAISE(IGNORE); END")
        for call in (lambda: self.board.claim("writer", ["docs"]),
                     lambda: self.board.publish("producer", "handoff", "v1")):
            with self.assertRaises(BoardError):
                call()
            self.assertEqual(self.board.status(), original)

    def test_ignored_observation_cannot_commit_a_report_or_receipt(self):
        frozen = self.board.checkpoint_snapshot("producer")
        report = {"kind": "handoff", "request_id": "format", "message": "v1"}
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER dropped BEFORE INSERT ON events "
                       "WHEN NEW.kind='checkpoint_observed' BEGIN SELECT RAISE(IGNORE); END")
        with self.assertRaises(BoardError):
            self.board.commit_checkpoint("producer", 0, frozen, [report], 1)
        self.assertEqual(self.board.checkpoint_snapshot("producer"), frozen)
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER dropped")
        self.board.commit_checkpoint("producer", 0, frozen, [report], 1)
        self.assertEqual([e["kind"] for e in self.board.read_updates(after=2)["events"]],
                         ["handoff", "checkpoint_observed"])

    def test_report_write_failure_stops_dispatch_before_the_consumer_starts(self):
        demo = prepare_demo(self.root / "broken", handoff=True)
        run = Path(demo["run_dir"])
        original = Board.commit_checkpoint

        def interrupted(board, worker, *args, **kwargs):
            if worker == "backend":
                with sqlite3.connect(board.path) as db:
                    db.execute("CREATE TRIGGER dropped BEFORE INSERT ON events "
                               "WHEN NEW.kind='handoff' BEGIN SELECT RAISE(IGNORE); END")
            return original(board, worker, *args, **kwargs)

        with patch.object(Board, "commit_checkpoint", interrupted), self.assertRaises(BoardError) as raised:
            supervise(json.loads(Path(demo["manifest"]).read_text()), run)
        self.assertEqual(raised.exception.code, "BOARD_WRITE_FAILED")
        self.assertFalse((run / "checkpoints/frontend").exists())
        self.assertEqual(run_metrics(run)["outcome"], "recovery_required")
        self.assertNotIn("handoff", [e["kind"] for e in activity(run)["events"]])
        self.assertEqual((run / "worktrees/backend/backend/format.txt").read_text(), "v1\n")

    def test_ignored_outbox_write_or_seal_is_never_acknowledged(self):
        cp = Checkpoint.create(self.root / "private.sqlite3", self.board.checkpoint_snapshot("producer"))
        with sqlite3.connect(cp.path) as db:
            db.execute("CREATE TRIGGER skip_insert BEFORE INSERT ON reports BEGIN SELECT RAISE(IGNORE); END")
            db.execute("CREATE TRIGGER skip_update BEFORE UPDATE ON meta BEGIN SELECT RAISE(IGNORE); END")
        for operation in (lambda: cp.report("handoff", "v1", "format"), cp.read, cp.seal):
            with self.assertRaises(BoardError):
                operation()
        with sqlite3.connect(cp.path) as db:
            db.execute("DROP TRIGGER skip_insert")
            db.execute("DROP TRIGGER skip_update")
        self.assertFalse(cp.report("handoff", "v1", "format")["duplicate"])
        self.assertTrue(cp.report("handoff", "v1", "format")["duplicate"])
        _, reports, reads = cp.seal()
        self.assertEqual((len(reports), reads), (1, 0))


class HandoffReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        demo = prepare_demo(Path(tmp.name) / "demo", handoff=True)
        self.repo = Path(demo["source"])
        self.root = Path(demo["run_dir"])
        self.path = self.root / "board.sqlite3"
        self.base = demo["base"]
        supervise(json.loads(Path(demo["manifest"]).read_text()), self.root)
        self.commit = integrate(self.root)["commit"]

    def assert_unverified(self):
        state = inspect_run(self.root)
        self.assertEqual(state["integration"]["state"], "evidence_unavailable")
        self.assertNotIn("PRIVATE", json.dumps(state))
        summary = run_metrics(self.root)
        self.assertEqual(summary["outcome"], "unverified")
        self.assertIsNone(summary["candidate_commit"])
        with self.assertRaises(BoardError):
            publish(self.root, self.commit)
        self.assertEqual(git(self.repo, "branch", "--list", "concord-review/demo"), "")
        self.assertEqual(git(self.repo, "rev-parse", "main"), self.base)
        self.assertEqual(git(self.root / "integration", "rev-parse", "HEAD"), self.commit)
        self.assertTrue((self.root / "integration-result.json").is_file())

    def test_missing_report_or_receipt_blocks_advice_and_publication(self):
        with sqlite3.connect(self.path) as db:
            saved = db.execute("SELECT * FROM events WHERE kind='handoff'").fetchone()
            db.execute("DELETE FROM events WHERE kind='handoff'")
            db.commit()
            self.assert_unverified()
            db.execute("INSERT INTO events VALUES (?,?,?,?,?)", saved)
            db.execute("DELETE FROM committed_checkpoints WHERE worker='backend'")
        self.assert_unverified()

    def test_named_report_identity_value_and_snapshot_order_must_match(self):
        with sqlite3.connect(self.path) as db:
            for kind, worker, changes in (
                ("handoff", "backend", {"request_id": "PRIVATE"}),
                ("handoff", "backend", {"message": "PRIVATE"}),
                ("handoff", "backend", {"trust": "approved"}),
                ("checkpoint_observed", "backend", {"reports": 0}),
                ("checkpoint_observed", "frontend", {"checkpoint": False}),
                ("checkpoint_observed", "backend", {"snapshot_after": 1}),
                ("checkpoint_observed", "backend", {"read_calls": 0, "snapshot_cursor": 1}),
                ("checkpoint_observed", "frontend", {"snapshot_revision": 1, "snapshot_cursor": 1}),
            ):
                with self.subTest(kind=kind, worker=worker, key=list(changes)):
                    seq, raw = db.execute("SELECT seq,payload FROM events WHERE worker=? AND kind=?",
                                          (worker, kind)).fetchone()
                    db.execute("UPDATE events SET payload=? WHERE seq=?", (json.dumps({**json.loads(raw), **changes}), seq))
                    db.commit()
                    self.assert_unverified()
                    db.execute("UPDATE events SET payload=? WHERE seq=?", (raw, seq))
                    db.commit()
        self.assertTrue(publish(self.root, self.commit)["published"])

    def test_redirected_consumer_directory_cannot_substitute_a_receipt(self):
        path = self.root / "checkpoints/frontend"
        kept = path.with_suffix(".saved")
        path.rename(kept)
        path.symlink_to(kept)
        self.assert_unverified()
        path.unlink()
        path.symlink_to(path)
        self.assert_unverified()
        self.assertTrue((kept / "0.sqlite3").is_file())

    def test_unsealed_or_missing_consumer_receipt_is_preserved_and_refused(self):
        cp = self.root / "checkpoints/frontend/0.sqlite3"
        with sqlite3.connect(cp) as db:
            db.execute("UPDATE meta SET sealed=0")
        self.assert_unverified()
        with sqlite3.connect(cp) as db:
            db.execute("UPDATE meta SET sealed=1")
        kept = cp.with_suffix(".saved")
        cp.rename(kept)
        self.assert_unverified()
        self.assertFalse(cp.exists())
        self.assertTrue(kept.exists())
