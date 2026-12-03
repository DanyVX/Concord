"""End-to-end CLI tests using real Git worktrees and cooperative subprocesses."""
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from test_workspaces import init_repo, git
from concord import Board, BoardError
from concord.supervisor import RunState, supervise


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "source"
        self.base = init_repo(self.repo)
        self.run_dir = self.root / "run"
        self.manifest = self.root / "plan.json"
        self.procs = []
        self.addCleanup(self.cleanup_procs)

    def cleanup_procs(self):
        for p in self.procs:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()

    def step(self, code, timeout=10):
        return {"argv": [sys.executable, "-c", code], "timeout": timeout}

    def commit(self, folder):
        return self.step(
            "from pathlib import Path; import subprocess; "
            f"Path({folder!r}+'/app.py').write_text('candidate\\n'); "
            "subprocess.run(['git','add','.'],check=True); "
            "subprocess.run(['git','commit','-m','candidate'],check=True)"
        )

    def barrier(self, name):
        own, other = self.root / name, self.root / ("beta" if name == "alpha" else "alpha")
        gate = self.root / "gate"
        return self.step(
            "from pathlib import Path; import time; "
            f"Path({str(own)!r}).touch(); "
            f"other=Path({str(other)!r}); gate=Path({str(gate)!r}); "
            "\nwhile not (other.exists() and gate.exists()): time.sleep(.02)"
        )

    def plan(self, alpha, beta):
        data = {"repository": str(self.repo), "run_id": "example", "workers": [
            {"id": "alpha", "scopes": ["backend"], "steps": alpha},
            {"id": "beta", "scopes": ["frontend"], "steps": beta},
        ]}
        self.manifest.write_text(json.dumps(data))
        return data

    def cli(self, *args, check=True):
        return subprocess.run([sys.executable, "-m", "concord", *map(str,args)],
                              text=True, capture_output=True, timeout=15, check=check)

    def start(self):
        p = subprocess.Popen([sys.executable, "-m", "concord", "run", str(self.manifest),
                              "--run-dir", str(self.run_dir), "--approve", "--json"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.procs.append(p)
        return p

    def status(self):
        return json.loads(self.cli("status", self.run_dir, "--json").stdout)

    def wait_for(self, predicate, timeout=12):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if (self.run_dir / "runtime.sqlite3").exists():
                r = self.cli("status", self.run_dir, "--json", check=False)
                if r.returncode == 0:
                    data = json.loads(r.stdout)
                    if predicate(data):
                        return data
            time.sleep(.04)
        self.fail("State did not reach expected checkpoint.")

    def finish(self, p, expected=0):
        out, err = p.communicate(timeout=20)
        self.assertEqual(p.returncode, expected, err + out)
        return json.loads(out)

    def assert_main(self):
        self.assertEqual(git(self.repo, "rev-parse", "main"), self.base)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_concurrent_pause_resume_and_scope_checked(self):
        self.plan([self.barrier("alpha"), self.commit("backend")],
                  [self.barrier("beta"), self.commit("frontend")])
        p = self.start()
        self.wait_for(lambda s: all(w["state"] == "running" for w in s["workers"]))
        # Both processes must reach a barrier; serial execution cannot pass.
        deadline = time.monotonic() + 5
        while not all((self.root / n).exists() for n in ("alpha", "beta")):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.03)
        self.cli("pause", self.run_dir)
        s = self.status()
        self.assertEqual(s["run"]["state"], "pause_requested")
        (self.root / "gate").touch()
        s = self.wait_for(lambda s: s["run"]["state"] == "paused")
        self.assertEqual([w["step"] for w in s["workers"]], [1, 1])
        self.assertEqual(git(self.run_dir / "worktrees/alpha", "rev-parse", "HEAD"), self.base)
        self.cli("resume", self.run_dir)
        result = self.finish(p)
        self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]))
        self.assertFalse(result["accepted"])
        self.assert_main()
        self.assertEqual(len(Board(self.run_dir / "board.sqlite3").status()["reservations"]), 2)

    def add_handoff(self, plan, *, after=1, before=2):
        plan["handoffs"] = [{"from": {"worker": "alpha", "step": after},
                             "to": {"worker": "beta", "step": before}}]
        self.manifest.write_text(json.dumps(plan))

    def checkpoint_code(self):
        source = str(Path(__file__).resolve().parents[1])
        return (
            f"import os, sys; sys.path.insert(0,{source!r}); "
            "from concord.checkpoint import Checkpoint; "
            "cp=Checkpoint(os.environ['CONCORD_CHECKPOINT']); "
        )

    def test_only_dependent_step_waits_and_receives_committed_handoff(self):
        gate = self.root / "release-backend"
        unrelated = self.root / "independent-frontend"
        released = self.root / "dependent-frontend"
        hold = self.root / "finish-backend"
        producer = self.step(
            "from pathlib import Path; import time; " + self.checkpoint_code() +
            "cp.report('handoff','wire-format-v2','format-v2'); " +
            f"gate=Path({str(gate)!r}); " +
            "\nwhile not gate.exists(): time.sleep(.02)"
        )
        consumer = self.step(
            "from pathlib import Path; " + self.checkpoint_code() +
            "assert any(e['worker']=='alpha' and e['kind']=='handoff' and "
            "e['payload']['message']=='wire-format-v2' for e in cp.read()['events']); " +
            f"Path({str(released)!r}).touch(); " + self.commit("frontend")["argv"][2]
        )
        backend_commit = self.step(
            "from pathlib import Path; import time; " +
            f"hold=Path({str(hold)!r}); " +
            "\nwhile not hold.exists(): time.sleep(.02)\n" + self.commit("backend")["argv"][2]
        )
        plan = self.plan([producer, backend_commit], [
            self.step(f"from pathlib import Path; Path({str(unrelated)!r}).touch()"),
            consumer, self.step("pass"),
        ])
        self.add_handoff(plan)
        p = self.start()
        status = self.wait_for(lambda s: s["workers"][1]["state"] == "waiting_for_peer")
        self.assertTrue(unrelated.exists())
        self.assertFalse(released.exists())
        self.assertEqual(status["workers"][1]["waiting_on"], [{"worker": "alpha", "step": 1}])
        self.assertIn("Requires: alpha checkpoint 1", self.cli("status", self.run_dir).stdout)
        gate.touch()
        status = self.wait_for(lambda s: s["workers"][1]["state"] == "scope_checked")
        self.assertTrue(released.exists())
        self.assertEqual(status["workers"][0]["state"], "running")
        hold.touch()
        result = self.finish(p)
        self.assertEqual([w["step"] for w in result["workers"]], [2, 3])
        self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]))
        self.assert_main()

    def test_failed_handoff_does_not_launch_consumer_or_publish_report(self):
        failed = self.step(self.checkpoint_code() +
                           "cp.report('handoff','not published','discarded'); raise SystemExit(7)")
        marker = self.root / "consumer-ran"
        plan = self.plan([failed], [self.step(f"from pathlib import Path; Path({str(marker)!r}).touch()")])
        self.add_handoff(plan, before=1)
        result = self.finish(self.start(), 1)
        self.assertEqual([w["code"] for w in result["workers"]], ["PROCESS_EXIT_7", "HANDOFF_FAILED"])
        self.assertFalse(marker.exists())
        self.assertEqual(result["workers"][1]["waiting_on"], [{"worker": "alpha", "step": 1}])
        activity = self.cli("activity", self.run_dir, "--json", "--details").stdout
        self.assertNotIn("not published", activity)
        self.assert_main()

    def test_required_handoff_is_bound_to_destination_even_after_general_read(self):
        producer = self.step(self.checkpoint_code() +
                             "cp.report('handoff','wire-v3','api-format'); " + self.commit("backend")["argv"][2])
        read_first = self.step(self.checkpoint_code() +
                               "assert any(e['kind']=='handoff' for e in cp.read()['events'])")
        read_bound = self.step(
            self.checkpoint_code() +
            "page=cp.read(); assert all(e['kind']!='handoff' for e in page['events']); "
            "assert page['required_handoffs']==[{'worker':'alpha','step':1,'report_id':'api-format',"
            "'message':'wire-v3','trust':'unverified_agent_report'}]; " + self.commit("frontend")["argv"][2]
        )
        plan = self.plan([producer], [read_first, read_bound])
        producer_ref = {"worker": "alpha", "step": 1}
        plan["handoffs"] = [
            {"from": producer_ref, "to": {"worker": "beta", "step": 1}},
            {"from": producer_ref, "to": {"worker": "beta", "step": 2}, "report_id": "api-format"},
        ]
        self.manifest.write_text(json.dumps(plan))
        preview = json.loads(self.cli("plan", self.manifest, "--json").stdout)
        self.assertEqual(preview["plan"]["handoffs"], plan["handoffs"])
        result = self.finish(self.start())
        self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]))
        self.assertNotIn("wire-v3", json.dumps(result))
        self.assert_main()

    def test_clean_exit_wrong_kind_and_other_checkpoint_do_not_satisfy_report(self):
        early = self.step(self.checkpoint_code() + "cp.report('handoff','old-version','api-format')")
        wrong_kind = self.step(self.checkpoint_code() + "cp.report('decision_proposal','proposal','api-format'); "
                               + self.commit("backend")["argv"][2])
        marker = self.root / "consumer-ran"
        destination = self.step(f"from pathlib import Path; Path({str(marker)!r}).touch()")
        plan = self.plan([early, wrong_kind], [destination])
        plan["handoffs"] = [
            {"from": {"worker": "alpha", "step": 2}, "to": {"worker": "beta", "step": 1}, "report_id": "api-format"},
        ]
        self.manifest.write_text(json.dumps(plan))
        result = self.finish(self.start(), 1)
        self.assertEqual(result["workers"][0]["state"], "scope_checked")
        self.assertEqual(result["workers"][1]["code"], "HANDOFF_REPORT_MISSING")
        self.assertEqual(result["workers"][1]["handoff_failure"],
                         {"worker": "alpha", "step": 2, "report_id": "api-format"})
        output = self.cli("status", self.run_dir).stdout
        self.assertIn("Missing handoff: alpha checkpoint 2, report api-format", output)
        self.assertNotIn("old-version", output)
        self.assertFalse(marker.exists())
        self.assert_main()

    def test_stop_preserves_uncommitted_work_and_reservations(self):
        self.plan([self.step("from pathlib import Path; import time; Path('backend/keep.txt').write_text('keep'); time.sleep(30)", 60)],
                  [self.step("import time; time.sleep(30)", 60)])
        p = self.start()
        self.wait_for(lambda s: all(w["state"] == "running" for w in s["workers"]))
        marker = self.run_dir / "worktrees/alpha/backend/keep.txt"
        deadline = time.monotonic() + 5
        while not marker.exists():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.02)
        self.cli("stop", self.run_dir)
        result = self.finish(p, 1)
        self.assertTrue(all(w["state"] == "stopped" for w in result["workers"]))
        self.assertEqual(marker.read_text(), "keep")
        self.assertEqual(len(Board(self.run_dir / "board.sqlite3").status()["reservations"]), 2)
        self.assert_main()
        closed = self.cli("resume", self.run_dir, "--json", check=False)
        self.assertEqual(json.loads(closed.stderr)["error"], "RUN_CLOSED")

    def test_timeout_and_process_crash(self):
        self.plan([self.step("import time; time.sleep(30)", 1)],
                  [self.step("raise SystemExit(7)")])
        result = self.finish(self.start(), 1)
        self.assertEqual([w["state"] for w in result["workers"]], ["timed_out", "failed"])
        self.assertEqual([w["code"] for w in result["workers"]], ["STEP_TIMEOUT", "PROCESS_EXIT_7"])
        self.assertEqual(len(Board(self.run_dir / "board.sqlite3").status()["reservations"]), 2)
        self.assert_main()

    def test_supervisor_loss_requires_recovery_no_takeover(self):
        self.plan([self.barrier("alpha"), self.commit("backend")],
                  [self.barrier("beta"), self.commit("frontend")])
        p = self.start()
        self.wait_for(lambda s: all(w["state"] == "running" for w in s["workers"]))
        self.cli("pause", self.run_dir)
        (self.root / "gate").touch()
        self.wait_for(lambda s: s["run"]["state"] == "paused")
        p.kill()
        p.communicate(timeout=5)
        result = json.loads(self.cli("recover", self.run_dir, "--json").stdout)
        self.assertEqual(result["run"]["state"], "recovery_required")
        self.assertFalse(result["supervisor_active"])
        self.assertEqual([w["state"] for w in result["workers"]], ["unknown", "unknown"])
        self.assertEqual(len(Board(self.run_dir / "board.sqlite3").status()["reservations"]), 2)
        self.assertEqual(json.loads(self.cli("run", self.manifest, "--run-dir", self.run_dir,
                            "--approve", "--json", check=False).stderr)["error"], "RUN_EXISTS")
        self.assert_main()

    def test_failed_submission_is_not_accepted(self):
        self.plan([self.commit("frontend")], [self.commit("frontend")])
        result = self.finish(self.start(), 1)
        self.assertEqual([w["state"] for w in result["workers"]], ["failed", "scope_checked"])
        self.assertEqual(result["workers"][0]["code"], "SCOPE_VIOLATION")
        self.assert_main()

    def test_preflight_and_explicit_approval(self):
        data = self.plan([self.commit("backend")], [self.commit("frontend")])
        self.assertIn("Valid plan shape", self.cli("plan", self.manifest).stdout)
        self.assertNotEqual(self.cli("run", self.manifest, "--run-dir", self.run_dir, check=False).returncode, 0)
        data["workers"][1]["scopes"] = ["backend/app.py"]
        self.manifest.write_text(json.dumps(data))
        result = self.cli("run", self.manifest, "--run-dir", self.run_dir, "--approve", "--json", check=False)
        self.assertEqual(json.loads(result.stderr)["error"], "CLAIM_CONFLICT")
        self.assertFalse(self.run_dir.exists())

    def test_lingering_child_rejected_and_terminated(self):
        # Parent exits while a cooperative child stays in its process group.
        # The supervisor must not treat this as a quiescent checkpoint.
        script = (
            "import subprocess,sys; from pathlib import Path; "
            "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); "
            "Path('backend/child.pid').write_text(str(p.pid))"
        )
        self.plan([self.step(script), self.commit("backend")], [self.commit("frontend")])
        result = self.finish(self.start(), 1)
        self.assertEqual(result["workers"][0]["state"], "recovery_required")
        self.assertEqual(result["workers"][0]["code"], "LINGERING_PROCESS")
        pid = int((self.run_dir / "worktrees/alpha/backend/child.pid").read_text())
        try:
            state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
        except FileNotFoundError:
            state = "gone"
        self.assertIn(state, {"gone", "Z", "X"})
        self.assertEqual(git(self.run_dir / "worktrees/alpha", "rev-parse", "HEAD"), self.base)
        self.assert_main()

    def test_partial_startup_state_returns_actionable_error(self):
        self.run_dir.mkdir()
        state=RunState(self.run_dir)
        for existing in (False, True):
            if existing:
                state.path.touch()
            for cmd in ("status","recover","pause"):
                r=self.cli(cmd,self.run_dir,"--json",check=False)
                self.assertEqual(r.returncode,2)
                self.assertEqual(json.loads(r.stderr)["error"],"RUN_INCOMPLETE")
            self.assertEqual(state.path.exists(),existing)
        self.assert_main()

    def test_startup_failure_after_state_init_preserves_recovery_evidence(self):
        plan=self.plan([self.commit("backend")],[self.commit("frontend")])
        with patch("concord.supervisor.Board",side_effect=OSError("injected startup failure")):
            with self.assertRaises(OSError):
                supervise(plan,self.run_dir)
        self.assertTrue((self.run_dir/"run.json").is_file())
        self.assertFalse((self.run_dir/"worktrees").exists())
        result=RunState(self.run_dir).snapshot()
        self.assertEqual(result["run"]["state"],"recovery_required")
        self.assertFalse(result["supervisor_active"])
        self.assertEqual([w["state"] for w in result["workers"]],["unknown"]*2)
        self.assert_main()

    def test_runtime_initialization_rolls_back_partial_schema(self):
        self.run_dir.mkdir()
        state=RunState(self.run_dir)
        row={"id":"same","scopes":["backend"],"steps":[self.commit("backend")]}
        with self.assertRaises(sqlite3.IntegrityError):
            state.initialize([row,row],self.base)
        with sqlite3.connect(state.path) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),[])
        with self.assertRaises(BoardError) as ctx:
            state.snapshot()
        self.assertEqual(ctx.exception.code,"RUN_INCOMPLETE")

    def test_environment_secrets_not_inherited(self):
        key = "CONCORD_TEST_SECRET"
        os.environ[key] = "never-pass"
        try:
            self.plan([self.step("import os; assert 'CONCORD_TEST_SECRET' not in os.environ"), self.commit("backend")],
                      [self.commit("frontend")])
            self.finish(self.start())
        finally:
            os.environ.pop(key, None)


if __name__ == "__main__":
    unittest.main()
