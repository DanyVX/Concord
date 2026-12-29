"""Ordinary run measurements, privacy and control history on local fixtures."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from concord import Board, BoardError
from concord.demo import prepare_demo
from concord.integration import integrate, publish
from concord.planning import review_plan
from concord.supervisor import RunState, supervise


class MetricsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.prepare()

    def prepare(self, incompatible=False):
        demo = prepare_demo(self.directory / ("incompatible" if incompatible else "good"),
                            incompatible=incompatible)
        self.root = Path(demo["run_dir"])
        self.state = RunState(self.root)
        self.manifest = Path(demo["manifest"])
        self.plan = json.loads(self.manifest.read_text())
        self.base = demo["base"]

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "concord", "metrics", str(self.root), *args],
                              text=True, capture_output=True, timeout=30)

    def metrics(self):
        result = self.cli("--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        for private in (str(self.directory), "PRIVATE", "format.txt", "acceptance.py",
                        "backend", "frontend", "workspace", "prompt", "argv", "pid"):
            self.assertNotIn(private, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["provenance"], "local_run_observations")
        self.assertFalse(data["accepted"])
        self.assertEqual(data["base_commit"], self.base)
        self.assertEqual(data["usage"], {"api_calls": None, "tokens": None, "cost": None,
                                         "human_seconds": None, "repair_seconds": None})
        return data

    def test_success_review_and_privacy_are_distinct(self):
        self.plan["run_id"] = "PRIVATE_run"
        self.plan["workers"][0]["id"] = "PRIVATE_worker"
        self.plan["workers"][0]["steps"].insert(0, {"timeout": 10, "argv": [
            sys.executable, "-I", "-c",
            "import os; from concord.checkpoint import Checkpoint; "
            "Checkpoint(os.environ['CONCORD_CHECKPOINT']).report('handoff','PRIVATE_message','PRIVATE_id')"]})
        supervise(self.plan, self.root)
        before = self.state.path.read_bytes()
        summary = self.metrics()
        self.assertEqual(before, self.state.path.read_bytes())
        self.assertEqual(summary["outcome"], "scope_checked")
        self.assertIsNone(summary["candidate_commit"])
        self.assertEqual(summary["controls"], {"state": "recorded", "pause": 0, "resume": 0, "stop": 0, "total": 0})
        self.assertEqual(summary["processes"], {"worker": 3, "provider": 0})
        self.assertGreater(summary["timing"]["supervision_seconds"], 0)
        self.assertGreater(summary["timing"]["observed_worker_seconds"], 0)
        self.assertEqual([w["completed_steps"] for w in summary["workers"]], [2, 1])
        checked = integrate(self.root)
        review = self.metrics()
        self.assertEqual(review["outcome"], "ready_for_review")
        self.assertEqual(review["candidate_commit"], checked["commit"])
        self.assertEqual(review["integration"]["passed_checks"], 1)
        self.assertFalse(review["integration"]["review_published"])
        publish(self.root, checked["commit"])
        published = self.metrics()
        self.assertEqual(published["outcome"], "published_for_review")
        self.assertTrue(published["integration"]["review_published"])
        self.assertEqual(published["timing"], review["timing"])
        report = self.cli()
        self.assertEqual(report.returncode, 0)
        self.assertIn("published_for_review", report.stdout)
        self.assertIn("unknown", report.stdout)
        self.assertNotIn("PRIVATE", report.stdout)
        self.assertNotIn(str(self.root), report.stdout)

    def test_failure_and_unverifiable_records_never_become_success(self):
        self.prepare(incompatible=True)
        supervise(self.plan, self.root)
        with self.assertRaises(BoardError):
            integrate(self.root)
        summary = self.metrics()
        self.assertEqual(summary["outcome"], "integration_failed")
        self.assertEqual(summary["integration"]["code"], "CHECK_FAILED")
        self.assertIsNone(summary["candidate_commit"])
        self.assertIsNone(summary["integration"]["passed_checks"])
        (self.root / "integration-failure.json").write_text("{}")
        invalid = self.metrics()
        self.assertEqual(invalid["outcome"], "unverified")
        self.assertIsNone(invalid["candidate_commit"])
        self.assertIsNone(invalid["integration"]["review_published"])

    def test_failed_launch_and_exit_have_different_process_counts(self):
        self.plan["workers"][0]["steps"] = [{"argv": ["/missing/PRIVATE"], "timeout": 20}]
        self.plan["workers"][1]["steps"] = [{"argv": [sys.executable, "-c", "raise SystemExit(7)"], "timeout": 20}]
        supervise(self.plan, self.root)
        summary = self.metrics()
        self.assertEqual(summary["outcome"], "worker_failed")
        self.assertEqual(summary["processes"], {"worker": 1, "provider": 0})
        self.assertEqual([w["code"] for w in summary["workers"]], ["LAUNCH_FAILED", "PROCESS_EXIT_7"])
        self.assertEqual([w["completed_steps"] for w in summary["workers"]], [0, 0])
        with sqlite3.connect(self.state.path) as db:
            db.execute("UPDATE worker SET code='PRIVATE_UNRECOGNIZED' WHERE id='backend'")
        self.assertEqual(self.metrics()["workers"][0]["code"], "UNKNOWN")

    def test_provider_processes_never_imply_observed_charges_or_api_calls(self):
        # Replace all provider-specific code. The only child is a local fixture.
        local = self.plan["workers"][0]["steps"][0]["argv"]
        self.plan["workers"][0]["steps"] = [{"provider": "codex", "prompt": "PRIVATE_prompt", "timeout": 30}]
        fingerprint = review_plan(self.plan)["fingerprint"]
        with patch("concord.supervisor.preflight"), \
                patch("concord.supervisor.provider_argv", return_value=local), \
                patch("concord.supervisor.provider_environment", side_effect=lambda provider, env, root: env):
            supervise(self.plan, self.root, allow_provider=True, expect_plan=fingerprint)
        self.assertEqual(self.metrics()["processes"], {"worker": 2, "provider": 1})

    def start(self):
        self.gate = self.directory / "finish"
        for worker in self.plan["workers"]:
            worker["steps"].insert(0, {"argv": [sys.executable, "-c",
                f"from pathlib import Path\nimport time\nwhile not Path({str(self.gate)!r}).exists(): time.sleep(.02)"],
                "timeout": 45})
        self.manifest.write_text(json.dumps(self.plan))
        proc = subprocess.Popen([sys.executable, "-m", "concord", "run", str(self.manifest),
                                 "--run-dir", str(self.root), "--approve", "--json"],
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def finish():
            if proc.poll() is None:
                self.gate.touch()
                try:
                    self.state.control("stop")
                except (BoardError, sqlite3.Error):
                    pass
            proc.communicate(timeout=20)
        self.addCleanup(finish)
        self.wait_for("running")
        return proc

    def wait_for(self, expected):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.state.path.exists():
                try:
                    view = self.state.snapshot()
                except BoardError as exc:
                    if exc.code != "RUN_INITIALIZING":
                        raise
                else:
                    if all(w["state"] == expected for w in view["workers"]):
                        return
            time.sleep(.025)
        self.fail("Did not reach " + expected)

    def test_accepted_requests_are_counted_even_when_intent_repeats(self):
        proc = self.start()
        self.state.control("pause")
        self.state.control("pause")
        active = self.metrics()
        self.assertEqual(active["outcome"], "in_progress")
        self.assertIsNone(active["timing"]["supervision_seconds"])
        self.assertEqual(active["controls"]["total"], 2)
        self.gate.touch()
        self.wait_for("paused")
        self.state.control("run")
        _, err = proc.communicate(timeout=25)
        self.assertEqual(proc.returncode, 0, err)
        with self.assertRaises(BoardError):
            self.state.control("stop")
        result = self.metrics()
        self.assertEqual(result["controls"], {"state": "recorded", "pause": 2, "resume": 1, "stop": 0, "total": 3})
        with sqlite3.connect(self.state.path) as db:
            rows = db.execute("SELECT seq, action, requested FROM control_request ORDER BY seq").fetchall()
        self.assertEqual([r[:2] for r in rows], [(1, "pause"), (2, "pause"), (3, "resume")])
        self.assertTrue(all(r[2] > 0 for r in rows))

    def test_command_overlap_uses_confirmed_process_lifetime(self):
        proc = self.start()
        # Wait across polling cycles with both processes held by a gate.
        time.sleep(.25)
        self.gate.touch()
        _, err = proc.communicate(timeout=25)
        self.assertEqual(proc.returncode, 0, err)
        events = Board(self.root / "board.sqlite3", read_only=True).read_updates()["events"]
        times = [e["payload"]["timing"] for e in events
                 if e["kind"] == "checkpoint_observed" and e["payload"]["checkpoint"] == 0]
        self.assertEqual(len(times), 2)
        for value in times:
            self.assertLessEqual(value["started"], value["last_alive"])
            self.assertLessEqual(value["last_alive"], value["ended"])
        self.assertGreater(min(t["last_alive"] for t in times), max(t["started"] for t in times))

    def test_stop_is_counted_and_missing_history_is_not_zero(self):
        proc = self.start()
        self.state.control("stop")
        proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 1)
        stopped = self.metrics()
        self.assertEqual(stopped["outcome"], "stopped")
        self.assertEqual(stopped["controls"]["stop"], 1)
        self.assertEqual(stopped["processes"]["worker"], 2)
        with sqlite3.connect(self.state.path) as db:
            db.execute("DELETE FROM control_request")
        damaged = self.metrics()
        self.assertEqual(damaged["controls"]["state"], "unavailable")
        self.assertIsNone(damaged["controls"]["total"])

    def test_request_log_failure_is_atomic_but_never_vetoes_emergency_stop(self):
        proc = self.start()
        with sqlite3.connect(self.state.path) as db:
            db.execute("CREATE TRIGGER fail BEFORE INSERT ON control_request "
                       "BEGIN SELECT RAISE(ABORT, 'recording error'); END")
        with self.assertRaises((BoardError, sqlite3.IntegrityError)):
            self.state.control("pause")
        self.assertEqual(self.state.intent(), "run")
        self.assertEqual(self.metrics()["controls"]["total"], 0)
        self.state.control("stop")
        proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(self.state.intent(), "stop")
        self.assertEqual(self.metrics()["controls"]["state"], "unavailable")

    def test_dropped_or_rolled_back_log_cannot_silently_accept_a_pause_or_block_stop(self):
        for action in ("IGNORE", "ROLLBACK, 'failed'"):
            with self.subTest(action=action), patch.object(RunState, "active", return_value=True):
                directory = self.directory / action.split(",")[0]
                directory.mkdir()
                state = RunState(directory)
                state.initialize(self.plan["workers"], self.base)
                with state.connect() as db:
                    db.execute(f"CREATE TRIGGER fail BEFORE INSERT ON control_request BEGIN SELECT RAISE({action}); END")
                with self.assertRaises(BoardError) as error:
                    state.control("pause")
                self.assertEqual(error.exception.code, "CONTROL_FAILED")
                self.assertEqual(state.intent(), "run")
                state.control("stop")
                self.assertEqual(state.intent(), "stop")
                measured = state.snapshot(include_metrics=True)["measurements"]
                self.assertEqual(measured["controls"]["state"], "unavailable")

    def test_ignored_intent_is_never_acknowledged_or_counted(self):
        self.root.mkdir()
        self.state.initialize(self.plan["workers"], self.base)
        with patch.object(RunState, "active", return_value=True):
            for intent in ("pause", "run", "stop"):
                with self.subTest(intent=intent):
                    if intent == "run":
                        self.state.control("pause")
                    before = self.state.snapshot(include_metrics=True)
                    with self.state.connect() as db:
                        db.execute("CREATE TRIGGER dropped BEFORE UPDATE OF intent ON control "
                                   "BEGIN SELECT RAISE(IGNORE); END")
                    try:
                        with self.assertRaises(BoardError) as error:
                            self.state.control(intent)
                        self.assertEqual(error.exception.code, "CONTROL_FAILED")
                        self.assertEqual(self.state.snapshot(include_metrics=True), before)
                    finally:
                        with self.state.connect() as db:
                            db.execute("DROP TRIGGER dropped")
            self.state.control("stop")
            self.assertEqual(self.state.intent(), "stop")

    def test_counter_write_failure_blocks_pause_but_not_stop(self):
        self.root.mkdir()
        self.state.initialize(self.plan["workers"], self.base)
        with patch.object(RunState, "active", return_value=True):
            with self.state.connect() as db:
                db.execute("CREATE TRIGGER dropped BEFORE UPDATE OF request_count ON control "
                           "BEGIN SELECT RAISE(IGNORE); END")
            with self.assertRaises(BoardError):
                self.state.control("pause")
            self.assertEqual(self.state.intent(), "run")
            self.state.control("stop")
            self.assertEqual(self.state.intent(), "stop")
            summary = self.state.snapshot(include_metrics=True)["measurements"]
            self.assertEqual(summary["controls"]["state"], "unavailable")

    def test_missing_launch_write_aborts_dispatch_and_keeps_counts_unknown(self):
        launched = RunState.launched

        def interrupted(db, provider):
            db.execute("CREATE TRIGGER IF NOT EXISTS dropped BEFORE UPDATE OF launches ON control "
                       "BEGIN SELECT RAISE(IGNORE); END")
            launched(db, provider)

        with patch.object(RunState, "launched", staticmethod(interrupted)), self.assertRaises(BoardError) as error:
            supervise(self.plan, self.root)
        self.assertEqual(error.exception.code, "RUNTIME_WRITE_FAILED")
        summary = self.metrics()
        self.assertEqual(summary["outcome"], "recovery_required")
        self.assertIsNone(summary["processes"]["worker"])
        self.assertEqual(len(list((self.root / "checkpoints").glob("*/*.sqlite3"))), 1)

    def test_missing_transition_differs_from_repeating_the_same_state(self):
        self.root.mkdir()
        self.state.initialize(self.plan["workers"], self.base)
        name = self.plan["workers"][0]["id"]
        self.state.worker(name, "paused", 0)
        before = self.state.path.read_bytes()
        self.state.worker(name, "paused", 0)
        self.assertEqual(self.state.path.read_bytes(), before)
        with self.state.connect() as db:
            for table in ("control", "worker"):
                db.execute(f"CREATE TRIGGER dropped_{table} BEFORE UPDATE ON {table} "
                           "BEGIN SELECT RAISE(IGNORE); END")
        for operation in (lambda: self.state.run_state("running"),
                          lambda: self.state.worker(name, "waiting_for_peer", 0)):
            with self.assertRaises(BoardError) as error:
                operation()
            self.assertEqual(error.exception.code, "RUNTIME_WRITE_FAILED")

    def test_recovery_and_timeouts_do_not_fabricate_a_duration(self):
        with patch("concord.supervisor.Board", side_effect=OSError("fixture startup interrupted")):
            with self.assertRaises(OSError):
                supervise(self.plan, self.root)
        summary = self.metrics()
        self.assertEqual(summary["outcome"], "recovery_required")
        self.assertIsNone(summary["timing"]["supervision_seconds"])
        self.assertIsNone(summary["processes"]["worker"])
        self.prepare(incompatible=True)
        self.plan["workers"][0]["steps"] = [
            {"argv": [sys.executable, "-c", "import time; time.sleep(30)"], "timeout": 1}]
        supervise(self.plan, self.root)
        failed = self.metrics()
        self.assertEqual(failed["outcome"], "worker_failed")
        self.assertEqual(failed["workers"][0]["code"], "STEP_TIMEOUT")
        self.assertGreaterEqual(failed["timing"]["supervision_seconds"], 1)

    def test_old_runtime_remains_readable_without_backfill(self):
        supervise(self.plan, self.root)
        with sqlite3.connect(self.state.path) as db:
            db.execute("DROP TABLE IF EXISTS control_request")
            for column in ("started", "duration", "request_count", "launches", "provider_launches"):
                if column in {r[1] for r in db.execute("PRAGMA table_info(control)")}:
                    db.execute("ALTER TABLE control DROP COLUMN " + column)
        before = self.state.path.read_bytes()
        summary = self.metrics()
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(summary["outcome"], "scope_checked")
        self.assertEqual(summary["controls"]["state"], "legacy")
        self.assertIsNone(summary["controls"]["total"])
        self.assertIsNone(summary["timing"]["supervision_seconds"])
        self.assertIsNone(summary["processes"]["provider"])
        self.assertGreater(summary["timing"]["observed_worker_seconds"], 0)

    def test_missing_run_does_not_create_state(self):
        result = self.cli("--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["error"], "RUN_MISSING")
        self.assertFalse(self.root.exists())
