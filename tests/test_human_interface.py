"""Human-facing CLI journeys, failure recovery, and read-only evidence views."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from concord import Board, BoardError
from concord.demo import prepare_demo
from concord.evidence import write_evidence
from concord.inspection import activity, inspect_run, review_plan
from concord.supervisor import supervise, validate_plan
from test_workspaces import git


class HumanInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def cli(self, *args, check=True):
        return subprocess.run([sys.executable, "-m", "concord", *map(str,args)],
                              text=True, capture_output=True, timeout=30, check=check)

    def setup_demo(self, incompatible=False):
        demo = prepare_demo(self.root/"demo", incompatible=incompatible)
        manifest = Path(demo["manifest"])
        return demo, json.loads(manifest.read_text())

    def run_demo(self, incompatible=False):
        demo, plan = self.setup_demo(incompatible)
        review = json.loads(self.cli("plan", demo["manifest"], "--json").stdout)["review"]
        result = json.loads(self.cli("run",demo["manifest"],"--run-dir",demo["run_dir"],
                                    "--expect-plan",review["fingerprint"],"--approve","--json").stdout)
        self.assertFalse(result["accepted"])
        return demo,plan,result

    def test_complete_cli_walkthrough_and_review_state(self):
        demo,plan,run=self.run_demo()
        self.assertTrue(all(w["state"]=="scope_checked" and w["updated"]>0 for w in run["workers"]))
        self.assertEqual(run["integration"]["state"],"not_started")
        self.assertIn("integrate",run["next_action"])
        self.assertEqual(run["contracts"][0]["version"],"v1")
        self.assertIn("Observed at:",self.cli("status",demo["run_dir"]).stdout)
        result=json.loads(self.cli("integrate",demo["run_dir"],"--approve-checks","--json").stdout)
        self.assertEqual(result["state"],"awaiting_approval")
        status=json.loads(self.cli("status",demo["run_dir"],"--json").stdout)
        self.assertEqual(status["integration"]["state"],"recorded_checks_passed")
        self.assertIn("exact checked commit",status["next_action"])
        result=json.loads(self.cli("publish",demo["run_dir"],"--commit",result["commit"],"--approve","--json").stdout)
        self.assertTrue(result["published"])
        self.assertEqual(inspect_run(demo["run_dir"])["integration"]["state"],"published_for_review")
        self.assertEqual(git(Path(demo["source"]),"rev-parse","main"),demo["base"])

    def test_failed_demo_is_explicitly_unverified(self):
        demo,_,_=self.run_demo(True)
        failed=self.cli("integrate",demo["run_dir"],"--approve-checks","--json",check=False)
        self.assertEqual(failed.returncode,2)
        self.assertEqual(json.loads(failed.stderr)["error"],"CHECK_FAILED")
        view=inspect_run(demo["run_dir"])
        self.assertEqual(view["integration"]["state"],"attempt_unverified")
        self.assertIn("no automatic retry",view["next_action"])
        self.assertEqual(view["integration"]["failure"]["code"],"CHECK_FAILED")
        self.assertEqual(view["integration"]["failure"]["check"],"acceptance.py")
        self.assertEqual(view["integration"]["failure"]["stage"],"acceptance_check")
        self.assertFalse(view["integration"]["failure"]["raw_output_retained"])
        text=self.cli("status",demo["run_dir"]).stdout
        self.assertIn("Failure: CHECK_FAILED",text)
        self.assertIn("Raw output was not retained.",text)
        self.assertFalse(view["accepted"])
        self.assertEqual(git(Path(demo["source"]),"rev-parse","main"),demo["base"])

    def test_worker_failure_explanation_does_not_retain_raw_output(self):
        demo,plan=self.setup_demo()
        marker="synthetic-private-worker-output"
        plan["workers"][0]["steps"][0]["argv"]=[sys.executable,"-c",
            f"import sys; print({marker!r}); print({marker!r},file=sys.stderr); raise SystemExit(7)"]
        Path(demo["manifest"]).write_text(json.dumps(plan))
        result=self.cli("run",demo["manifest"],"--run-dir",demo["run_dir"],"--approve","--json",check=False)
        self.assertEqual(result.returncode,1)
        self.assertNotIn(marker,result.stdout+result.stderr)
        worker=json.loads(result.stdout)["workers"][0]
        self.assertEqual(worker["code"],"PROCESS_EXIT_7")
        self.assertIn("code 7",worker["diagnostic"]["reason"])
        self.assertFalse(worker["diagnostic"]["raw_output_retained"])

    def test_failed_check_output_is_not_persisted_or_displayed(self):
        demo,plan=self.setup_demo()
        repo=Path(demo["source"])
        marker="synthetic-private-check-output"
        (repo/"acceptance.py").write_text(f"print({marker!r}); raise SystemExit(8)")
        git(repo,"add","acceptance.py")
        git(repo,"commit","-m","synthetic failed check")
        self.cli("run",demo["manifest"],"--run-dir",demo["run_dir"],"--approve")
        result=self.cli("integrate",demo["run_dir"],"--approve-checks","--json",check=False)
        self.assertEqual(json.loads(result.stderr)["error"],"CHECK_FAILED")
        evidence=Path(demo["run_dir"])/"integration-failure.json"
        self.assertNotIn(marker,evidence.read_text()+result.stdout+result.stderr)
        self.assertEqual(json.loads(evidence.read_text())["check"],"acceptance.py")
        self.assertNotIn(marker,self.cli("status",demo["run_dir"]).stdout)
        before=evidence.read_bytes()
        with self.assertRaises(FileExistsError):
            write_evidence(evidence,{"replacement":True})
        self.assertEqual(evidence.read_bytes(),before)

    def test_stale_plan_fingerprint_blocks_without_creating_run(self):
        demo,plan=self.setup_demo()
        old=review_plan(plan)["fingerprint"]
        plan["workers"][0]["steps"][0]["timeout"]=20
        Path(demo["manifest"]).write_text(json.dumps(plan))
        result=self.cli("run",demo["manifest"],"--run-dir",demo["run_dir"],"--expect-plan",old,
                        "--approve","--json",check=False)
        self.assertEqual(json.loads(result.stderr)["error"],"PLAN_CHANGED")
        self.assertFalse(Path(demo["run_dir"]).exists())

    def test_missing_pin_fails_before_creating_run(self):
        demo,plan=self.setup_demo()
        plan["contracts"][0]["path"]="missing.json"
        with self.assertRaises(BoardError) as ctx:
            supervise(plan,demo["run_dir"])
        self.assertEqual(ctx.exception.code,"PIN_MISSING")
        self.assertFalse(Path(demo["run_dir"]).exists())

    def test_missing_activity_does_not_create_database(self):
        with self.assertRaises(BoardError) as ctx:
            activity(self.root)
        self.assertEqual(ctx.exception.code,"BOARD_MISSING")
        self.assertFalse((self.root/"board.sqlite3").exists())

    def test_activity_labels_reports_and_paginates_without_payloads(self):
        board=Board(self.root/"board.sqlite3")
        board.register("worker",["src"])
        board.publish("worker","progress","untrusted\x1b[31m text")
        first=activity(self.root,limit=1)
        self.assertTrue(first["has_more"])
        second=activity(self.root,after=first["cursor"],details=True)
        self.assertEqual(second["events"][0]["trust"],"unverified_agent_report")
        self.assertIn("untrusted",second["events"][0]["payload"]["message"])
        self.assertNotIn("payload",activity(self.root,after=first["cursor"])["events"][0])
        output=self.cli("activity",self.root,"--details").stdout
        self.assertNotIn("\x1b",output)
        self.assertIn("unverified_agent_report",output)

    def test_casefold_worker_ids_rejected(self):
        _,plan=self.setup_demo()
        plan["workers"][0]["id"]="Alpha"
        plan["workers"][1]["id"]="alpha"
        with self.assertRaises(BoardError):
            validate_plan(plan)

    def test_demo_never_overwrites_and_needs_no_credential(self):
        demo,_=self.setup_demo()
        original=Path(demo["manifest"]).read_bytes()
        with self.assertRaises(BoardError):
            prepare_demo(self.root/"demo")
        self.assertEqual(Path(demo["manifest"]).read_bytes(),original)
        self.assertEqual(demo["provider_calls"],0)
        self.assertFalse(Path(demo["run_dir"]).exists())

    def test_json_argument_error(self):
        result=self.cli("run","missing.json","--json",check=False)
        self.assertEqual(result.returncode,2)
        self.assertEqual(json.loads(result.stderr)["error"],"INVALID_ARGUMENT")


if __name__=="__main__":
    unittest.main()
