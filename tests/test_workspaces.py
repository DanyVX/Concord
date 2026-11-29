import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from concord import Board, BoardError
from concord.workspaces import WorkspaceManager


def git(path, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "-C", str(path), *args], env=env, check=True,
        capture_output=True, text=True, timeout=20,
    ).stdout.strip()


def init_repo(path):
    path.mkdir()
    git(path, "init", "-b", "main")
    git(path, "config", "user.name", "Concord Test")
    git(path, "config", "user.email", "concord-test@example.invalid")
    git(path, "config", "commit.gpgsign", "false")
    for name in ("backend", "frontend"):
        (path / name).mkdir()
        (path / name / "app.py").write_text("original\n", encoding="utf-8")
    (path / ".gitignore").write_text("scratch/\n", encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "-m", "base")
    return git(path, "rev-parse", "HEAD")


@unittest.skipUnless(shutil.which("git"), "Git is required")
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.base = init_repo(self.repo)
        self.manager = WorkspaceManager(self.repo, self.root / "workers", "run1")
        self.board = Board(self.root / "board.sqlite3")
        self.board.register("alpha", ["backend"])
        self.board.register("beta", ["frontend"])
        self.alpha_tokens = [g["token"] for g in self.board.claim("alpha", ["backend"])]
        self.beta_tokens = [g["token"] for g in self.board.claim("beta", ["frontend"])]
        self.a = self.manager.create("alpha")
        self.b = self.manager.create("beta")

    def assert_code(self, code, fn, *args):
        with self.assertRaises(BoardError) as ctx:
            fn(*args)
        self.assertEqual(ctx.exception.code, code)

    def change(self, ws, rel, text="new\n"):
        file = ws.path / rel
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        git(ws.path, "add", "--", rel)
        git(ws.path, "commit", "-m", "change " + rel)
        return git(ws.path, "rev-parse", "HEAD")

    def assert_main_unchanged(self):
        self.assertEqual(git(self.repo, "rev-parse", "main"), self.base)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertEqual((self.repo / "backend/app.py").read_text(), "original\n")

    def test_same_base_distinct_branches_and_files(self):
        self.assertNotEqual(self.a.path, self.b.path)
        self.assertNotEqual(self.a.branch, self.b.branch)
        for ws in (self.a, self.b):
            self.assertEqual(git(ws.path, "rev-parse", "HEAD"), self.base)
            self.assertEqual(git(ws.path, "branch", "--show-current"), ws.branch)
        self.change(self.a, "backend/app.py")
        self.assertEqual((self.b.path / "backend/app.py").read_text(), "original\n")
        self.assert_main_unchanged()

    def test_new_worker_keeps_pinned_base_after_source_advances(self):
        (self.repo / "readme.md").write_text("human update\n")
        git(self.repo, "add", "readme.md")
        git(self.repo, "commit", "-m", "advance source")
        c = self.manager.create("gamma")
        self.assertEqual(git(c.path, "rev-parse", "HEAD"), self.base)
        self.assertFalse((c.path / "readme.md").exists())

    def test_valid_submissions_are_observed_not_accepted(self):
        a_head = self.change(self.a, "backend/app.py")
        b_head = self.change(self.b, "frontend/app.py")
        a = self.manager.submit(self.board, "alpha", self.alpha_tokens)
        b = self.manager.submit(self.board, "beta", self.beta_tokens)
        self.assertEqual((a.commit_sha, b.commit_sha), (a_head, b_head))
        self.assertEqual(a.base_sha, self.base)
        self.assertEqual(a.changed_paths, ("backend/app.py",))
        self.assertFalse(a.accepted)
        reports = [e for e in self.board.read_updates()["events"] if e["kind"] == "submission_scope_checked"]
        self.assertEqual(len(reports), 2)
        self.assertEqual(reports[0]["payload"]["trust"], "observed_scope_check")
        self.assertFalse(reports[0]["payload"]["accepted"])
        self.assert_main_unchanged()

    def test_out_of_scope_commit_preserved(self):
        head = self.change(self.a, "frontend/app.py")
        before = self.board.status()
        self.assert_code("SCOPE_VIOLATION", self.manager.submit, self.board, "alpha", self.alpha_tokens)
        self.assertEqual(self.board.status(), before)
        self.assertEqual(git(self.a.path, "rev-parse", "HEAD"), head)
        self.assertEqual((self.a.path / "frontend/app.py").read_text(), "new\n")
        self.assert_main_unchanged()

    def test_intermediate_out_of_scope_change_even_if_reverted(self):
        self.change(self.a, "frontend/app.py")
        self.change(self.a, "frontend/app.py", "original\n")
        self.change(self.a, "backend/app.py")
        self.assert_code("SCOPE_VIOLATION", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_rename_audits_original_path(self):
        git(self.a.path, "mv", "frontend/app.py", "backend/moved.py")
        git(self.a.path, "commit", "-m", "rename")
        self.assert_code("SCOPE_VIOLATION", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_dirty_tracked_and_untracked_work_preserved(self):
        self.change(self.a, "backend/app.py")
        tracked = self.a.path / "backend/app.py"
        tracked.write_text("uncommitted\n")
        untracked = self.a.path / "backend/notes.txt"
        untracked.write_text("keep me\n")
        before = self.board.status()
        self.assert_code("DIRTY_WORKSPACE", self.manager.submit, self.board, "alpha", self.alpha_tokens)
        self.assertEqual(tracked.read_text(), "uncommitted\n")
        self.assertEqual(untracked.read_text(), "keep me\n")
        self.assertEqual(self.board.status(), before)

    def test_stale_tokens_rejected(self):
        self.change(self.a, "backend/app.py")
        self.board.release("alpha", self.alpha_tokens)
        self.board.claim("alpha", ["backend"])
        before = self.board.status()
        self.assert_code("STALE_FENCE", self.manager.submit, self.board, "alpha", self.alpha_tokens)
        self.assertEqual(self.board.status(), before)

    def test_detached_head_rejected(self):
        self.change(self.a, "backend/app.py")
        git(self.a.path, "checkout", "--detach")
        self.assert_code("WRONG_BRANCH", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_empty_submission(self):
        self.assert_code("EMPTY_SUBMISSION", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_existing_workspace_preserved(self):
        marker = self.a.path / "keep.txt"
        marker.write_text("do not remove")
        self.assert_code("WORKSPACE_EXISTS", self.manager.create, "alpha")
        self.assertEqual(marker.read_text(), "do not remove")

    def test_wrong_repository(self):
        other = self.manager.workspace("gamma")
        init_repo(other.path)
        self.assert_code("WRONG_REPOSITORY", self.manager.submit, self.board, "gamma", [1])

    def test_nonlinear_history_rejected(self):
        git(self.a.path, "checkout", "-b", "side")
        self.change(self.a, "backend/side.py")
        git(self.a.path, "checkout", self.a.branch)
        self.change(self.a, "backend/main.py")
        git(self.a.path, "merge", "--no-ff", "side", "-m", "merge")
        self.assert_code("NONLINEAR_HISTORY", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_unrelated_base_rejected(self):
        git(self.a.path, "checkout", "--orphan", "unrelated")
        git(self.a.path, "rm", "-rf", ".")
        self.change(self.a, "backend/new.py")
        head = git(self.a.path, "rev-parse", "HEAD")
        git(self.a.path, "branch", "-f", self.a.branch, head)
        git(self.a.path, "checkout", self.a.branch)
        self.assert_code("BASE_MISMATCH", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_symlink_change_rejected(self):
        link = self.a.path / "backend/link"
        link.symlink_to("../frontend/app.py")
        git(self.a.path, "add", "backend/link")
        git(self.a.path, "commit", "-m", "symlink")
        self.assert_code("UNSUPPORTED_DIFF", self.manager.submit, self.board, "alpha", self.alpha_tokens)

    def test_linked_worktree_cannot_place_workers_in_common_git_metadata(self):
        # A linked checkout is not an ancestor of its common Git directory.
        linked = self.a.path
        forbidden = self.repo / ".git" / "concord-workers"
        self.assert_code("INVALID_ROOT", WorkspaceManager, linked, forbidden, "nested")
        self.assertFalse(forbidden.exists())
        self.assert_code("INVALID_ROOT", WorkspaceManager, linked, self.repo / ".git", "nested")
        allowed = WorkspaceManager(linked, self.root / "separate-workers", "nested")
        self.assertEqual(allowed.base_sha, self.base)
        self.assert_main_unchanged()

    def test_git_environment_overrides_do_not_redirect_workspace_checks(self):
        other = self.root / "other"
        init_repo(other)
        with patch.dict(os.environ, {"GIT_DIR":str(other/".git"), "GIT_WORK_TREE":str(other),
                                     "GIT_CONFIG_COUNT":"1", "GIT_CONFIG_KEY_0":"core.bare",
                                     "GIT_CONFIG_VALUE_0":"true"}):
            manager = WorkspaceManager(self.repo, self.root / "safe-workers", "safe")
            self.assertEqual(manager.common, self.repo / ".git")
            self.assertEqual(manager.base_sha, self.base)
        self.assert_main_unchanged()

    def test_invalid_root_and_worker(self):
        self.assert_code("INVALID_ROOT", WorkspaceManager, self.repo, self.repo / "workers", "run2")
        self.assert_code("INVALID_ID", self.manager.create, "../bad")


if __name__ == "__main__":
    unittest.main()
