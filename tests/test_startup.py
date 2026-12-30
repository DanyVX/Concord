"""Preflight must preserve other branches and all existing recovery evidence."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from concord import BoardError
from concord.__main__ import main
from concord.demo import prepare_demo
from concord.inspection import inspect_run
from concord.integration import integrate
from concord.planning import review_plan
from concord.supervisor import supervise
from concord.workspaces import WorkspaceManager
from test_workspaces import git


class SafeStartup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="operator work ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.demo = prepare_demo(self.home / "demo")
        self.run_dir = Path(self.demo["run_dir"])
        self.repo = Path(self.demo["source"])
        self.plan = json.loads(Path(self.demo["manifest"]).read_text())

    def refused(self, operation, *args, code):
        with self.assertRaises(BoardError) as raised:
            operation(*args)
        self.assertEqual(raised.exception.code, code)

    def cli_error(self, *args, code):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out):
            result = main([*map(str, args), "--json"])
        self.assertEqual((result, out.getvalue()), (2, ""))
        self.assertEqual(json.loads(err.getvalue())["error"], code)
        self.assertNotIn(str(self.home), err.getvalue())

    def check_conflict(self):
        before = git(self.repo, "show-ref"), git(self.repo, "worktree", "list", "--porcelain")
        self.refused(supervise, self.plan, self.run_dir, code="BRANCH_EXISTS")
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(before, (git(self.repo, "show-ref"), git(self.repo, "worktree", "list", "--porcelain")))
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_worker_namespace_conflicts_before_run_even_on_last_worker(self):
        git(self.repo, "branch", "concord/demo/frontend")
        self.check_conflict()

    def test_packed_ancestor(self):
        git(self.repo, "branch", "concord/demo")
        git(self.repo, "pack-refs", "--all")
        self.check_conflict()

    def test_nested_worker_ref(self):
        git(self.repo, "branch", "concord/demo/frontend/draft")
        self.check_conflict()

    def test_review_ref_exact(self):
        git(self.repo, "branch", "concord-review/demo")
        self.check_conflict()

    def test_review_ref_prefix(self):
        git(self.repo, "branch", "concord-review")
        self.check_conflict()

    def test_review_ref_nested(self):
        git(self.repo, "branch", "concord-review/demo/human")
        self.check_conflict()

    def test_unborn_branch_held_in_other_worktree(self):
        other = str(self.home / "held")
        git(self.repo, "worktree", "add", "--detach", other, "main")
        git(other, "switch", "--orphan", "concord/demo/frontend")
        self.check_conflict()

    def test_nearby_names_and_ordinary_parent_link(self):
        for branch in ("concord/demo/frontend-fix", "concord/demo2", "concord-review/demo-old"):
            git(self.repo, "branch", branch)
        parent = self.home / "alias"
        parent.symlink_to(self.run_dir.parent, target_is_directory=True)
        nested = parent / "new path" / "run"
        base = review_plan(self.plan)
        supervise(self.plan, nested)
        self.assertEqual(inspect_run(nested)["run"]["state"], "finished")
        self.assertEqual(integrate(nested)["state"], "awaiting_approval")
        self.assertEqual(review_plan(self.plan), base)
        self.refused(supervise, self.plan, nested, code="RUN_EXISTS")
        self.assertEqual(inspect_run(nested)["integration"]["state"], "recorded_checks_passed")

    def test_late_ref_does_not_get_replaced(self):
        create = WorkspaceManager.create

        def occupy(manager, worker):
            if worker == "frontend":
                git(self.repo, "branch", "concord/demo/frontend")
            return create(manager, worker)

        with patch.object(WorkspaceManager, "create", occupy):
            self.refused(supervise, self.plan, self.run_dir, code="BRANCH_EXISTS")
        self.assertEqual(git(self.repo, "rev-parse", "concord/demo/frontend"), self.demo["base"])
        self.assertTrue((self.run_dir / "worktrees/backend").is_dir())
        self.assertFalse((self.run_dir / "worktrees/frontend").exists())
        self.assertEqual(inspect_run(self.run_dir)["run"]["state"], "recovery_required")

    def test_redirected_creation_is_refused(self):
        for command, args in [("demo", ["--root"]), ("benchmark", ["--root"]),
                              ("run", [self.demo["manifest"], "--approve", "--run-dir"])]:
            with self.subTest(command=command):
                target = self.home / (command + "-missing")
                link = self.home / (command + "-link")
                link.symlink_to(target, target_is_directory=True)
                self.cli_error(command, *args, link, code="REDIRECTED_OUTPUT")
                self.assertFalse(target.exists())
                self.assertTrue(link.is_symlink())

    def test_dangling_parent_is_never_created(self):
        target = self.home / "missing"
        link = self.home / "via"
        link.symlink_to(target, target_is_directory=True)
        self.cli_error("demo", "--root", link / "subdir" / "demo", code="REDIRECTED_OUTPUT")
        self.assertFalse(target.exists())

    def test_existing_target_is_preserved(self):
        path = self.home / "existing"
        path.mkdir()
        marker = path / "keep"
        marker.write_text("work")
        link = self.home / "link"
        link.symlink_to(path, target_is_directory=True)
        self.cli_error("demo", "--root", link, code="REDIRECTED_OUTPUT")
        self.assertEqual(marker.read_text(), "work")
        self.assertEqual(list(path.iterdir()), [marker])

    def test_loops_report_structured_errors_on_every_run_command(self):
        loop = self.home / "unprintable-loop"
        loop.symlink_to(loop)
        for command in ("status", "recover", "activity", "metrics", "pause", "resume", "stop",
                        "integrate", "publish"):
            args = {"integrate": ["--approve-checks"], "publish": ["--commit", "a" * 40, "--approve"]}
            with self.subTest(command=command):
                self.cli_error(command, loop, *args.get(command, []), code="INVALID_PATH")
        broken = self.home / "plan.json"
        broken.write_text(json.dumps({**self.plan, "repository": str(loop)}))
        self.cli_error("plan", broken, code="INVALID_PATH")
        self.assertTrue(loop.is_symlink())
