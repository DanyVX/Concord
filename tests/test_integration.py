"""Real Git and trusted acceptance scripts; no model credentials."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from concord import Board, BoardError
from concord.contracts import digest, verify_pins
from concord.integration import integrate, publish
from concord.supervisor import supervise, validate_plan
from test_workspaces import init_repo, git


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "source"
        init_repo(self.repo)
        self.run_dir = self.root / "run"
        self.contract = self.repo / "api.json"
        self.check = self.repo / "acceptance.py"
        self.contract.write_text('{"format":"v1"}\n')
        self.check.write_text(
            "from pathlib import Path\n"
            "assert Path('backend/app.py').read_text() == Path('frontend/app.py').read_text()\n"
        )
        self.commit_source("pin contract and check")

    def commit_source(self, message):
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", message)
        self.base = git(self.repo, "rev-parse", "HEAD")

    def plan(self, a="same", b="same"):
        workers = []
        for name, scope, value in (("alpha", "backend", a), ("beta", "frontend", b)):
            script = (
                "from pathlib import Path; import subprocess; "
                f"Path({(scope+'/app.py')!r}).write_text({value!r}); "
                "subprocess.run(['git','add','.'],check=True); "
                "subprocess.run(['git','commit','-m','candidate'],check=True)"
            )
            workers.append({"id": name, "scopes": [scope], "steps": [
                {"argv": [sys.executable, "-c", script], "timeout": 10}]})
        return {"repository": str(self.repo), "run_id": "trial",
                "contracts": [{"path": "api.json", "version": "v1"}],
                "checks": [{"path": "acceptance.py", "timeout": 5}], "workers": workers}

    def execute(self, a="same", b="same"):
        result = supervise(self.plan(a,b), self.run_dir)
        self.assertEqual([w["state"] for w in result["workers"]], ["scope_checked"]*2)

    def assert_code(self, code, fn, *args):
        with self.assertRaises(BoardError) as ctx:
            fn(*args)
        self.assertEqual(ctx.exception.code, code)

    def assert_source(self):
        self.assertEqual(git(self.repo,"rev-parse","main"), self.base)
        self.assertEqual(git(self.repo,"status","--porcelain"), "")

    def test_successful_combination_requires_exact_human_approval(self):
        self.execute()
        meta = json.loads((self.run_dir / "run.json").read_text())
        self.assertEqual(meta["contracts"], [{"path": "api.json","version": "v1",
                                                "sha256": digest(self.contract.read_bytes())}])
        result = integrate(self.run_dir)
        self.assertEqual(result["state"], "awaiting_approval")
        self.assertFalse(result["published"])
        self.assertFalse(result["accepted"])
        self.assertEqual(len(result["candidates"]),2)
        self.assertTrue(result["checks"][0]["passed"])
        self.assertEqual(git(self.repo,"branch","--list","concord-review/trial"), "")
        self.assert_code("APPROVAL_MISMATCH", publish, self.run_dir, self.base)
        published = publish(self.run_dir, result["commit"])
        self.assertTrue(published["published"])
        self.assertFalse(published["accepted"])
        self.assertEqual(git(self.repo,"rev-parse","concord-review/trial"),result["commit"])
        self.assertEqual((self.run_dir/"integration/backend/app.py").read_text(),"same")
        self.assertEqual((self.run_dir/"integration/frontend/app.py").read_text(),"same")
        self.assert_source()
        self.assert_code("GIT_FAILED",publish,self.run_dir,result["commit"])
        self.assert_source()

    def test_clean_merge_but_failed_behavior_never_publishes(self):
        self.execute("v1","v2")
        self.assert_code("CHECK_FAILED",integrate,self.run_dir)
        self.assertEqual((self.run_dir/"integration/backend/app.py").read_text(),"v1")
        self.assertEqual((self.run_dir/"integration/frontend/app.py").read_text(),"v2")
        self.assertFalse((self.run_dir/"integration-result.json").exists())
        self.assert_code("CHECKS_REQUIRED",publish,self.run_dir,self.base)
        self.assertEqual(git(self.repo,"branch","--list","concord-review/trial"),"")
        self.assert_source()

    def test_missing_contracts_or_checks_block_integration(self):
        plan=self.plan()
        del plan["checks"]
        supervise(plan,self.run_dir)
        self.assert_code("PINS_REQUIRED",integrate,self.run_dir)

    def test_protected_paths_outside_worker_scopes(self):
        plan=self.plan()
        plan["contracts"]=[{"path":"backend/app.py","version":"v2"}]
        self.assert_code("PROTECTED_PATH",validate_plan,plan)
        self.assertFalse(self.run_dir.exists())

    def test_stale_ownership_after_submission_blocks_integration(self):
        self.execute()
        board=Board(self.run_dir/"board.sqlite3")
        tokens=[r["token"] for r in board.status()["reservations"] if r["worker"]=="alpha"]
        board.release("alpha",tokens)
        board.claim("alpha",["backend"])
        self.assert_code("STALE_FENCE",integrate,self.run_dir)
        self.assertFalse((self.run_dir/"integration").exists())
        self.assert_source()

    def test_source_ref_moved_after_tests_blocks_publication(self):
        self.execute()
        result=integrate(self.run_dir)
        (self.repo/"human.txt").write_text("new human work")
        self.commit_source("human advance")
        self.assert_code("SOURCE_MOVED",publish,self.run_dir,result["commit"])
        self.assertEqual(git(self.repo,"branch","--list","concord-review/trial"),"")
        self.assert_source()

    def test_modified_integration_candidate_blocks_publication(self):
        self.execute()
        result=integrate(self.run_dir)
        (self.run_dir/"integration/backend/app.py").write_text("changed after tests")
        self.assert_code("DIRTY_WORKSPACE",publish,self.run_dir,result["commit"])
        self.assert_source()

    def test_worker_branch_movement_blocks_integration(self):
        self.execute()
        worker=self.run_dir/"worktrees/alpha"
        (worker/"backend/app.py").write_text("new commit")
        git(worker,"add",".")
        git(worker,"commit","-m","post submission")
        self.assert_code("WORKSPACE_CHANGED",integrate,self.run_dir)
        self.assert_source()

    def test_check_cannot_leave_dirty_candidate(self):
        self.check.write_text("from pathlib import Path; Path('backend/app.py').write_text('altered')")
        self.commit_source("update check")
        self.execute()
        self.assert_code("DIRTY_WORKSPACE",integrate,self.run_dir)
        self.assertFalse((self.run_dir/"integration-result.json").exists())
        self.assert_source()

    def test_ignored_check_artifacts_cannot_influence_later_checks(self):
        self.check.write_text("from pathlib import Path; Path('scratch').mkdir(); Path('scratch/result').write_text('ignored')")
        self.commit_source("check leaves ignored artifacts")
        self.execute()
        self.assert_code("IGNORED_ARTIFACTS",integrate,self.run_dir)
        self.assertTrue((self.run_dir/"integration/scratch/result").exists())
        self.assertFalse((self.run_dir/"integration-result.json").exists())
        self.assert_source()

    def test_hidden_index_flags_block_publication(self):
        self.execute()
        result=integrate(self.run_dir)
        target=self.run_dir/"integration"
        for flag,reset in (("--assume-unchanged","--no-assume-unchanged"),("--skip-worktree","--no-skip-worktree")):
            git(target,"update-index",flag,"backend/app.py")
            self.assert_code("HIDDEN_INDEX_STATE",publish,self.run_dir,result["commit"])
            git(target,"update-index",reset,"backend/app.py")
        self.assertEqual(git(self.repo,"branch","--list","concord-review/trial"),"")
        self.assert_source()

    def test_check_copy_rewrite_blocks_evidence(self):
        self.check.write_text("from pathlib import Path; p=Path(__file__); p.chmod(0o600); p.write_text('changed')")
        self.commit_source("self-rewriting check")
        self.execute()
        self.assert_code("CHECK_COPY_CHANGED",integrate,self.run_dir)
        self.assertEqual((self.run_dir/"acceptance/0.py").read_text(),"changed")
        self.assertFalse((self.run_dir/"integration-result.json").exists())
        self.assert_source()

    def test_check_copy_drift_after_tests_blocks_publication(self):
        self.execute()
        result=integrate(self.run_dir)
        script=self.run_dir/"acceptance/0.py"
        script.chmod(0o600)
        script.write_text("pass")
        self.assert_code("CHECK_COPY_CHANGED",publish,self.run_dir,result["commit"])
        self.assert_source()

    def test_attached_integration_branch_blocks_publication(self):
        self.execute()
        result=integrate(self.run_dir)
        git(self.run_dir/"integration","checkout","-b","unexpected-integration-branch")
        self.assert_code("CANDIDATE_CHANGED",publish,self.run_dir,result["commit"])
        self.assert_source()

    def test_ignored_artifact_after_checks_blocks_publication(self):
        self.execute()
        result=integrate(self.run_dir)
        scratch=self.run_dir/"integration/scratch"
        scratch.mkdir()
        (scratch/"keep").write_text("preserve")
        self.assert_code("IGNORED_ARTIFACTS",publish,self.run_dir,result["commit"])
        self.assertEqual((scratch/"keep").read_text(),"preserve")
        self.assert_source()

    def test_pin_digest_mismatch_is_rejected(self):
        self.execute()
        meta=json.loads((self.run_dir/"run.json").read_text())
        meta["contracts"][0]["sha256"]="0"*64
        self.assert_code("PIN_CHANGED",verify_pins,self.repo,self.base,meta["contracts"])

    def test_check_timeout_preserves_candidate(self):
        self.check.write_text("import time; time.sleep(10)")
        self.commit_source("slow check")
        plan=self.plan()
        plan["checks"][0]["timeout"]=1
        supervise(plan,self.run_dir)
        self.assert_code("CHECK_TIMEOUT",integrate,self.run_dir)
        self.assertTrue((self.run_dir/"integration/backend/app.py").exists())
        self.assert_source()


if __name__=="__main__":
    unittest.main()
