"""Real Git/process regression coverage of the generalized worker path."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from concord import Board, BoardError
from concord.inspection import inspect_run
from concord.integration import integrate, publish
from concord.planning import review_plan, validate_plan
from concord.supervisor import supervise
from test_workspaces import git, init_repo


class NWorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "source"
        init_repo(self.repo)
        self.run_dir = self.root / "run"

    def step(self, code, timeout=20):
        return {"argv": [sys.executable, "-c", code], "timeout": timeout}

    def plan(self, count, *, rendezvous=False):
        workers = []
        for i in range(count):
            name = f"worker{i}"
            folder = self.repo / name
            folder.mkdir()
            (folder / "app.py").write_text("original\n")
            code = ""
            if rendezvous:
                # Every worker must be alive before any can advance. This
                # fails on a sequential scheduler, even if all files merge.
                marker = self.root / (name + ".ready")
                code = ("from pathlib import Path\nimport time\n"
                        f"Path({str(marker)!r}).touch()\n"
                        f"root=Path({str(self.root)!r})\n"
                        f"while len(list(root.glob('worker*.ready'))) != {count}: time.sleep(.02)\n")
            code += ("from pathlib import Path\nimport subprocess\n"
                     f"Path({(name+'/app.py')!r}).write_text('candidate\\n')\n"
                     "subprocess.run(['git','add','.'],check=True)\n"
                     "subprocess.run(['git','commit','-m','candidate'],check=True)\n")
            workers.append({"id": name, "scopes": [name], "steps": [self.step(code)]})
        (self.repo / "contract.json").write_text('{"version":1}\n')
        (self.repo / "acceptance.py").write_text(
            "from pathlib import Path\n"
            f"for i in range({count}):\n"
            "    assert Path(f'worker{i}/app.py').read_text() == 'candidate\\n'\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "fixture")
        self.base = git(self.repo, "rev-parse", "HEAD")
        return {"repository": str(self.repo), "run_id": "nworkers", "workers": workers,
                "contracts": [{"path": "contract.json", "version": "v1"}],
                "checks": [{"path": "acceptance.py", "timeout": 10}]}

    def assert_code(self, code, fn, *args):
        with self.assertRaises(BoardError) as raised:
            fn(*args)
        self.assertEqual(raised.exception.code, code)

    def assert_source(self):
        self.assertEqual(git(self.repo, "rev-parse", "main"), self.base)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def execute(self, plan):
        preview = review_plan(plan)
        return supervise(plan, self.run_dir, expect_plan=preview["fingerprint"])

    def assert_happy(self, count):
        plan = self.plan(count, rendezvous=True)
        result = self.execute(plan)
        self.assertEqual([w["state"] for w in result["workers"]], ["scope_checked"]*count)
        self.assertEqual(len({w["commit_sha"] for w in result["workers"]}), count)
        roster = [w["id"] for w in plan["workers"]]
        descriptor = json.loads((self.run_dir/"run.json").read_text())
        self.assertEqual(descriptor["workers"], roster)
        board = Board(self.run_dir/"board.sqlite3")
        self.assertEqual(board.status()["workers"], roster)
        self.assertEqual(len(board.status()["reservations"]), count)
        checked = integrate(self.run_dir)
        self.assertEqual([c["worker"] for c in checked["candidates"]], roster)
        self.assertTrue(all(c["passed"] for c in checked["checks"]))
        self.assertFalse(checked["published"])
        published = publish(self.run_dir, checked["commit"])
        self.assertTrue(published["published"])
        self.assertFalse(published["accepted"])
        self.assertEqual(git(self.repo, "rev-parse", "concord-review/nworkers"), checked["commit"])
        for name in roster:
            self.assertEqual(git(self.repo, "show", f"{checked['commit']}:{name}/app.py"), "candidate")
        self.assert_source()

    def test_three_workers_happy_path(self):
        self.assert_happy(3)

    def test_eight_workers_upper_bound_happy_path(self):
        self.assert_happy(8)

    def test_worker_limit_is_hard(self):
        plan = self.plan(9)
        self.assert_code("INVALID_PLAN", validate_plan, plan)
        self.assert_code("INVALID_PLAN", supervise, plan, self.run_dir)
        self.assertFalse(self.run_dir.exists())
        self.assert_source()

    @staticmethod
    def edge(source, target, source_step=1, target_step=1):
        return {"from": {"worker": source, "step": source_step},
                "to": {"worker": target, "step": target_step}}

    def test_three_worker_dependency_chain(self):
        plan = self.plan(3)
        # The worker list is reversed, so list order cannot satisfy this chain.
        plan["workers"].reverse()
        plan["handoffs"] = [self.edge("worker0", "worker1"),
                            self.edge("worker1", "worker2")]
        result = self.execute(plan)
        self.assertEqual([w["state"] for w in result["workers"]], ["scope_checked"]*3)
        events = Board(self.run_dir/"board.sqlite3").read_updates(limit=100)["events"]
        observations = [e for e in events if e["kind"] == "checkpoint_observed"]
        self.assertEqual([e["worker"] for e in observations], ["worker0", "worker1", "worker2"])
        for previous, following in zip(observations, observations[1:]):
            self.assertLessEqual(previous["payload"]["timing"]["ended"],
                                 following["payload"]["timing"]["started"])
            self.assertGreaterEqual(following["payload"]["snapshot_revision"], previous["seq"])
        self.assertEqual(len(integrate(self.run_dir)["candidates"]), 3)
        self.assert_source()

    def test_three_worker_mid_task_failure_preserves_work_and_blocks_dependent(self):
        plan = self.plan(3)
        plan["workers"][0]["steps"].append(self.step(
            "from pathlib import Path; Path('worker0/unfinished.txt').write_text('keep'); raise SystemExit(7)"))
        plan["handoffs"] = [self.edge("worker0", "worker1", source_step=2)]
        result = self.execute(plan)
        workers = {w["id"]: w for w in result["workers"]}
        self.assertEqual(workers["worker0"]["code"], "PROCESS_EXIT_7")
        self.assertEqual(workers["worker0"]["step"], 1)
        self.assertEqual(workers["worker1"]["code"], "HANDOFF_FAILED")
        self.assertEqual(workers["worker1"]["step"], 0)
        self.assertEqual(workers["worker2"]["state"], "scope_checked")
        workspace = self.run_dir/"worktrees/worker0"
        self.assertEqual(git(workspace, "show", "HEAD:worker0/app.py"), "candidate")
        self.assertEqual((workspace/"worker0/unfinished.txt").read_text(), "keep")
        self.assertEqual(git(self.run_dir/"worktrees/worker1", "rev-parse", "HEAD"), self.base)
        self.assert_code("SUBMISSION_MISSING", integrate, self.run_dir)
        self.assertFalse((self.run_dir/"integration").exists())
        self.assert_source()

    def test_timeout_propagates_through_three_worker_chain(self):
        plan = self.plan(3)
        plan["workers"][0]["steps"] = [self.step("import time; time.sleep(30)", timeout=1)]
        plan["handoffs"] = [self.edge("worker0", "worker1"), self.edge("worker1", "worker2")]
        result = self.execute(plan)
        self.assertEqual([w["code"] for w in result["workers"]],
                         ["STEP_TIMEOUT", "HANDOFF_FAILED", "HANDOFF_FAILED"])
        self.assertEqual([w["step"] for w in result["workers"]], [0, 0, 0])
        self.assert_source()

    def test_missing_runtime_worker_rejected_before_integration(self):
        plan = self.plan(3)
        self.execute(plan)
        with sqlite3.connect(self.run_dir/"runtime.sqlite3") as db:
            db.execute("DELETE FROM worker WHERE id='worker2'")
        self.assert_code("RUN_MISMATCH", integrate, self.run_dir)
        self.assertFalse((self.run_dir/"integration").exists())
        self.assert_source()

    def test_board_roster_drift_rejected_before_integration(self):
        plan = self.plan(3)
        self.execute(plan)
        Board(self.run_dir/"board.sqlite3").register("unexpected", ["unassigned"])
        self.assert_code("RUN_MISMATCH", integrate, self.run_dir)
        self.assertFalse((self.run_dir/"integration").exists())
        self.assert_source()

    def named_edge(self, source, target, report="format"):
        return {"from": {"worker": f"worker{source}", "step": 1},
                "to": {"worker": f"worker{target}", "step": 1}, "report_id": report}

    def send(self, value, *, report="format", fail=False):
        return self.step(
            "import os; from concord.checkpoint import Checkpoint; "
            "cp = Checkpoint(os.environ['CONCORD_CHECKPOINT']); "
            f"cp.report('handoff', {value!r}, {report!r}); "
            + ("raise SystemExit(9)" if fail else "")
        )

    def test_fan_in_delivers_only_the_requested_producer_and_report_pairs(self):
        plan = self.plan(3)
        plan["handoffs"] = [self.named_edge(1, 2), self.named_edge(0, 2)]
        for i in (0, 1):
            plan["workers"][i]["steps"].insert(0, self.send(f"private-{i}"))
        plan["workers"][2]["steps"].insert(0, self.step(
            "import json,sys,subprocess\n"
            "r = subprocess.check_output([sys.executable,'-I','-m','concord.checkpoint','read'])\n"
            "assert json.loads(r)['required_handoffs'] == ["
            "{'worker':f'worker{i}', 'step':1, 'report_id':'format', "
            "'message':f'private-{i}', 'trust':'unverified_agent_report'} for i in (0,1)]\n"))
        fingerprint = review_plan(plan)["fingerprint"]
        changed = {**plan, "handoffs": [self.named_edge(1, 2, "other"), self.named_edge(0, 2)]}
        self.assertNotEqual(fingerprint, review_plan(changed)["fingerprint"])
        result = self.execute(plan)
        self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]), result)
        self.assertNotIn("private-", json.dumps(inspect_run(self.run_dir)))
        self.assertEqual(len(integrate(self.run_dir)["candidates"]), 3)
        self.assert_source()

    def test_wrong_producer_and_wrong_id_block_downstream_workers(self):
        plan = self.plan(4)
        plan["workers"][1]["steps"].insert(0, self.send("other-producer"))
        plan["workers"][0]["steps"].insert(0, self.send("wrong-id", report="other"))
        plan["handoffs"] = [self.named_edge(1, 0), self.named_edge(0, 2), self.named_edge(2, 3)]
        result = self.execute(plan)
        self.assertEqual([w["code"] for w in result["workers"]],
                         [None, None, "HANDOFF_REPORT_MISSING", "HANDOFF_FAILED"])
        view = inspect_run(self.run_dir)
        self.assertEqual(view["workers"][2]["handoff_failure"],
                         {"worker": "worker0", "step": 1, "report_id": "format"})
        self.assertEqual(view["workers"][3]["waiting_on"],
                         [{"worker": "worker2", "step": 1, "report_id": "format"}])
        for name in ("worker2", "worker3"):
            self.assertFalse((self.run_dir / "checkpoints" / name).exists())
        self.assertNotIn("other-producer", json.dumps(view))
        self.assert_code("SUBMISSION_MISSING", integrate, self.run_dir)
        with sqlite3.connect(self.run_dir / "runtime.sqlite3") as db:
            db.execute("UPDATE worker SET handoff_failure=? WHERE id='worker2'",
                       (json.dumps({"worker":"worker0","step":True,"report_id":"format"}),))
        self.assert_code("RUN_MISMATCH", inspect_run, self.run_dir)
        self.assert_source()

    def test_matching_report_from_a_failed_command_is_never_delivered(self):
        plan = self.plan(3)
        plan["workers"][0]["steps"] = [self.send("failed-secret", fail=True)]
        plan["handoffs"] = [self.named_edge(0, 1)]
        result = self.execute(plan)
        self.assertEqual([w["code"] for w in result["workers"]], ["PROCESS_EXIT_9", "HANDOFF_FAILED", None])
        self.assertFalse((self.run_dir / "checkpoints/worker1").exists())
        page = Board(self.run_dir / "board.sqlite3", read_only=True).read_updates()
        self.assertNotIn("failed-secret", json.dumps(page))
        self.assert_source()

    def test_legacy_two_worker_descriptor_and_fingerprint(self):
        plan = self.plan(2)
        review = review_plan(plan)
        # Exact canonical approval payload used by the pre-N-worker planner.
        old_payload = {"plan": plan, **{key: review[key] for key in
                       ("repository", "base", "source_ref", "contracts", "checks")}}
        legacy_fingerprint = hashlib.sha256(json.dumps(
            old_payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(review["fingerprint"], legacy_fingerprint)
        result = supervise(plan, self.run_dir, expect_plan=legacy_fingerprint)
        self.assertEqual([w["state"] for w in result["workers"]], ["scope_checked"]*2)
        path = self.run_dir/"run.json"
        old_descriptor = json.loads(path.read_text())
        del old_descriptor["workers"]
        path.write_text(json.dumps(old_descriptor))
        self.assertEqual(len(integrate(self.run_dir)["candidates"]), 2)
        self.assert_source()


if __name__ == "__main__":
    unittest.main()
