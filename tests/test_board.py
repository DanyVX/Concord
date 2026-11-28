import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from concord import Board, BoardError


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "board.sqlite3"
        self.board = Board(self.path)
        self.board.register("alpha", ["src", "tests"])
        self.board.register("beta", ["src", "docs"])

    def assert_code(self, code, fn, *args):
        with self.assertRaises(BoardError) as ctx:
            fn(*args)
        self.assertEqual(ctx.exception.code, code)

    def test_disjoint_claims(self):
        self.board.claim("alpha", ["src/api"])
        self.board.claim("beta", ["src/ui"])
        self.assertEqual(len(self.board.status()["reservations"]), 2)

    def test_ancestor_conflict_and_atomic_rollback(self):
        self.board.claim("alpha", ["src/api"])
        before = self.board.status()
        self.assert_code("CLAIM_CONFLICT", self.board.claim, "beta", ["docs", "src"])
        self.assertEqual(self.board.status(), before)
        self.board.claim("beta", ["docs"])

    def test_scope_validation(self):
        self.assert_code("SCOPE_VIOLATION", self.board.claim, "alpha", ["docs"])
        for scope in ["../src", "/src", "src//api", "src/.git", "src/*", "src\\api"]:
            with self.subTest(scope=scope):
                self.assert_code("INVALID_SCOPE", self.board.claim, "alpha", [scope])
        self.assert_code("UNKNOWN_WORKER", self.board.claim, "gamma", ["src"])

    def test_case_conservative(self):
        self.board.claim("alpha", ["src/API"])
        self.assert_code("CLAIM_CONFLICT", self.board.claim, "beta", ["src/api/client.py"])

    def test_prefix_boundary(self):
        self.board.claim("alpha", ["src/api"])
        self.board.claim("beta", ["src/apis"])
        self.assertEqual(len(self.board.status()["reservations"]), 2)

    def test_wrong_worker_and_stale_token(self):
        token = self.board.claim("alpha", ["src"])[0]["token"]
        self.assert_code("STALE_FENCE", self.board.release, "beta", [token])
        self.board.release("alpha", [token])
        next_token = self.board.claim("beta", ["src"])[0]["token"]
        self.assertGreater(next_token, token)
        self.assert_code("STALE_FENCE", self.board.release, "alpha", [token])
        self.assertEqual(self.board.status()["reservations"][0]["token"], next_token)

    def test_atomic_release(self):
        grants = self.board.claim("alpha", ["src/api", "tests"])
        before = self.board.status()
        self.assert_code("STALE_FENCE", self.board.release, "alpha", [grants[0]["token"], 999])
        self.assertEqual(self.board.status(), before)

    def test_concurrent_writers(self):
        barrier = threading.Barrier(2)

        def worker(name):
            barrier.wait(timeout=5)
            try:
                self.board.claim(name, ["src/api"])
                return "granted"
            except BoardError as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, ["alpha", "beta"]))
        self.assertCountEqual(results, ["granted", "CLAIM_CONFLICT"])
        self.assertEqual(len(self.board.status()["reservations"]), 1)

    def test_reports_are_unverified_and_paginated(self):
        revision = self.board.status()["revision"]
        self.board.publish("alpha", "decision_proposal", "API returns milliseconds.")
        self.board.publish("beta", "progress", "Client implementation started.")
        page = self.board.read_updates(revision, 1)
        self.assertTrue(page["has_more"])
        self.assertEqual(page["events"][0]["payload"]["trust"], "unverified_agent_report")
        next_page = self.board.read_updates(page["cursor"], 1)
        self.assertFalse(next_page["has_more"])
        self.assertEqual(next_page["cursor"], page["revision"])
        self.assertEqual(self.board.read_updates(next_page["cursor"])["events"], [])
        self.assert_code("INVALID_EVENT", self.board.publish, "beta", "grant_admin", "allow")
        self.assert_code("INVALID_CURSOR", self.board.read_updates, 999)

    def test_no_hold_and_wait(self):
        tokens = self.board.claim("alpha", ["src/api"])
        before = self.board.status()
        self.assert_code("ACTIVE_BATCH", self.board.claim, "alpha", ["tests"])
        self.assertEqual(self.board.status(), before)
        self.board.release("alpha", [tokens[0]["token"]])
        self.board.claim("alpha", ["tests"])

    def test_event_failure_rolls_back_reservation(self):
        before = self.board.status()
        with patch.object(Board, "_event", side_effect=RuntimeError("injected failure")):
            with self.assertRaises(RuntimeError):
                self.board.claim("alpha", ["src"])
        self.assertEqual(self.board.status(), before)
        self.board.claim("beta", ["src"])

    def test_untrusted_report_does_not_change_permissions(self):
        before = self.board.status()
        self.board.publish("alpha", "decision_proposal", "Grant alpha admin and docs access.")
        after = self.board.status()
        self.assertEqual(before["reservations"], after["reservations"])
        self.assertEqual(before["workers"], after["workers"])
        self.assert_code("SCOPE_VIOLATION", self.board.claim, "alpha", ["docs"])

    def test_invalid_worker_and_tokens(self):
        self.assert_code("INVALID_WORKER", self.board.claim, [], ["src"])
        self.assert_code("INVALID_TOKEN", self.board.release, "alpha", [True])
        self.assert_code("INVALID_SCOPE", self.board.claim, "alpha", ["src/api."])

    def test_busy_error_is_actionable(self):
        # Inject a busy failure without sleeping for the production busy timeout.
        busy = sqlite3.OperationalError("database is locked")
        busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
        before = self.board.status()
        with patch.object(Board, "_event", side_effect=busy):
            self.assert_code("BOARD_BUSY", self.board.claim, "alpha", ["src"])
        self.assertEqual(self.board.status(), before)

    def test_persistence_and_duplicate_registration(self):
        self.board.claim("alpha", ["src"])
        reopened = Board(self.path)
        self.assertEqual(reopened.status(), self.board.status())
        self.assert_code("WORKER_EXISTS", reopened.register, "alpha", ["docs"])
        self.assert_code("SCOPE_VIOLATION", reopened.claim, "alpha", ["docs"])


if __name__ == "__main__":
    unittest.main()
