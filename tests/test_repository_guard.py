"""Run, worker and integration races on disposable Linux Git repositories."""
from contextlib import contextmanager
import copy
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from concord import Board, BoardError
from concord.demo import prepare_demo
from concord.inspection import inspect_run
from concord.integration import check_command, integrate, publish
from concord.supervisor import RunState, _end_group, _exited, _group_members, supervise
from concord.workspaces import WorkspaceManager, _common
from test_workspaces import git


@contextmanager
def hold_common(repo):
    fd = os.open(_common(repo), os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


class RepositoryGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.demo = prepare_demo(self.base / "fixture")
        self.repo = Path(self.demo["source"])
        self.plan = json.loads(Path(self.demo["manifest"]).read_text())
        self.root = Path(self.demo["run_dir"])

    def blocked(self, fn, *args):
        with self.assertRaises(BoardError) as raised:
            fn(*args)
        self.assertEqual(raised.exception.code, "REPOSITORY_BUSY")
        self.assertEqual(git(self.repo, "rev-parse", "main"), self.demo["base"])

    def test_active_run_blocks_linked_checkout_but_keeps_control_available(self):
        linked = self.base / "linked"
        git(self.repo, "worktree", "add", "-b", "human", str(linked), "main")
        marker = self.base / "entered"
        active = copy.deepcopy(self.plan)
        for worker in active["workers"]:
            worker["steps"] = [{"argv": [sys.executable, "-c",
                f"import time, pathlib; pathlib.Path({str(marker)!r}).touch(); time.sleep(30)"], "timeout": 60}]
        manifest = self.base / "first.json"
        manifest.write_text(json.dumps(active))
        proc = subprocess.Popen([sys.executable, "-m", "concord", "run", str(manifest),
                                 "--run-dir", str(self.root), "--approve", "--json"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        state = RunState(self.root)
        second = {**self.plan, "repository": str(linked), "run_id": "second"}
        other = self.base / "second"
        try:
            deadline = time.monotonic() + 12
            while not marker.exists() and proc.poll() is None and time.monotonic() < deadline:
                time.sleep(.03)
            self.assertTrue(marker.is_file())
            self.assertTrue(state.snapshot()["supervisor_active"])
            self.blocked(supervise, second, other)
            self.assertFalse(other.exists())
            self.assertEqual(git(self.repo, "branch", "--list", "concord/second/*"), "")
        finally:
            if state.path.is_file() and state.active():
                state.control("stop")
            out, err = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 1, err)
        self.assertTrue(all(w["state"] == "stopped" for w in json.loads(out)["workers"]))
        self.assertTrue(all(w["state"] == "scope_checked" for w in supervise(second, other)["workers"]))
        self.assertEqual(git(linked, "rev-parse", "HEAD"), self.demo["base"])

    def test_other_repositories_can_run_while_one_is_busy(self):
        second = prepare_demo(self.base / "unrelated")
        with hold_common(self.repo):
            self.blocked(supervise, self.plan, self.root)
            self.assertFalse(self.root.exists())
            run = supervise(json.loads(Path(second["manifest"]).read_text()), second["run_dir"])
            self.assertTrue(all(w["state"] == "scope_checked" for w in run["workers"]))

    def test_integration_and_publication_need_an_exclusive_repository(self):
        supervise(self.plan, self.root)
        with hold_common(self.repo):
            self.blocked(integrate, self.root)
            self.assertFalse((self.root / "integration").exists())
            self.assertFalse((self.root / "integration-failure.json").exists())
        from concord.workspaces import _git

        def during_checks(*args):
            with self.assertRaises(BlockingIOError), hold_common(self.repo):
                self.fail("repository unlocked during checks")
            return check_command(*args)

        def during_approval(cwd, *args, **kwargs):
            if args[0] == "update-ref":
                with self.assertRaises(BlockingIOError), hold_common(self.repo):
                    self.fail("repository unlocked during publication")
            return _git(cwd, *args, **kwargs)

        with patch("concord.integration.check_command", side_effect=during_checks):
            result = integrate(self.root)
        with hold_common(self.repo):
            self.blocked(publish, self.root, result["commit"])
            self.assertEqual(git(self.repo, "branch", "--list", "concord-review/*"), "")
        with patch("concord.integration._git", side_effect=during_approval):
            self.assertTrue(publish(self.root, result["commit"])["published"])

    def test_redirected_lock_files_are_not_trusted(self):
        supervise(self.plan, self.root)
        target = self.root / "independent"
        target.write_text("keep")
        (self.root / "integration.lock").symlink_to(target)
        with self.assertRaises(BoardError) as raised:
            integrate(self.root)
        self.assertEqual(raised.exception.code, "INVALID_EVIDENCE")
        lock = self.root / "supervisor.lock"
        lock.rename(self.root / "old-lock")
        lock.symlink_to(target)
        with self.assertRaises(BoardError) as raised:
            RunState(self.root).active()
        self.assertEqual(raised.exception.code, "INVALID_EVIDENCE")
        self.assertEqual(target.read_text(), "keep")

    def test_stop_arriving_during_dispatch_preparation_prevents_launch(self):
        snapshot = Board.checkpoint_snapshot

        def stop_at_snapshot(*args):
            data = snapshot(*args)
            RunState(self.root).control("stop")
            return data

        with patch.object(Board, "checkpoint_snapshot", stop_at_snapshot), \
                patch("concord.supervisor.subprocess.Popen", wraps=subprocess.Popen) as launched:
            result = supervise(self.plan, self.root)
        commands = [w["steps"][0]["argv"] for w in self.plan["workers"]]
        self.assertFalse(any(call.args[0] in commands for call in launched.call_args_list))
        self.assertTrue(all(w["state"] == "stopped" for w in result["workers"]))
        self.assertFalse((self.root / "checkpoints").exists())

    def test_supervised_git_avoids_detached_maintenance_without_repo_edits(self):
        check = ("import subprocess\n"
                 "assert subprocess.check_output(['git','config','--bool','maintenance.auto']).strip() == b'false'\n")
        self.plan["workers"][0]["steps"].insert(0, {"argv": [sys.executable, "-c", check], "timeout": 10})
        result = supervise(self.plan, self.root)
        self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]))
        self.assertNotIn("maintenance.auto=", git(self.repo, "config", "--local", "--list"))

    def test_unreadable_member_is_not_assumed_to_be_quiet(self):
        entry = self.base / "123"
        entry.mkdir()
        (entry / "stat").write_bytes(b"unreadable")
        with patch.object(Path, "iterdir", return_value=[entry]), \
                patch("os.getpgid", return_value=987):
            self.assertEqual(_group_members(987), [123])
            self.assertEqual(_group_members(986), [])

    def test_already_reaped_leader_is_never_signaled(self):
        proc = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
        self.assertEqual(proc.wait(timeout=8), 0)
        with patch("os.killpg") as sent:
            self.assertFalse(_end_group(proc))
            sent.assert_not_called()

    def test_linked_source_cannot_write_a_run_inside_a_sibling_checkout(self):
        linked = self.base / "linked source"
        git(self.repo, "worktree", "add", "-b", "linked", str(linked), "main")
        target = self.repo / "misplaced"
        with self.assertRaises(BoardError) as raised:
            supervise({**self.plan, "repository": str(linked)}, target)
        self.assertEqual(raised.exception.code, "INVALID_ROOT")
        self.assertFalse(target.exists())
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_stop_accepted_during_final_audit_vetoes_integration(self):
        original = WorkspaceManager.submit
        audited = []

        def last_audit(*args):
            result = original(*args)
            audited.append(result)
            if len(audited) == 2:
                RunState(self.root).control("stop")
            return result

        with patch.object(WorkspaceManager, "submit", last_audit):
            state = supervise(self.plan, self.root)
        self.assertEqual(len(audited), 2)
        self.assertEqual(state["run"]["intent"], "stop")
        self.assertNotIn("approve-checks", inspect_run(self.root)["next_action"])
        with self.assertRaises(BoardError) as raised:
            integrate(self.root)
        self.assertEqual(raised.exception.code, "RUN_STOPPED")
        self.assertFalse((self.root / "integration").exists())

    def test_externally_collected_leader_is_never_signaled(self):
        proc = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
        os.waitpid(proc.pid, 0)
        try:
            with patch("os.killpg") as sent:
                self.assertFalse(_end_group(proc))
                sent.assert_not_called()
        finally:
            proc.wait(timeout=2)

    def test_deadline_is_not_waived_for_an_exit_first_observed_late(self):
        # Advance only Concord's clock when the first exit becomes observable.
        offset = [0]
        def late_exit(proc):
            exited = _exited(proc)
            if exited:
                offset[0] = 90
            return exited

        def clock():
            return time.monotonic() + offset[0]

        with patch("concord.supervisor._exited", side_effect=late_exit), \
                patch("concord.supervisor.time", wraps=time) as timer:
            timer.monotonic.side_effect = clock
            result = supervise(self.plan, self.root)
        self.assertTrue(all(w["code"] == "STEP_TIMEOUT" for w in result["workers"]))
        self.assertEqual(git(self.repo, "branch", "--list", "concord-review/*"), "")

        offset[0] = 0
        script = self.base / "check.py"
        script.write_text("pass\n")
        with patch("concord.supervisor._exited", side_effect=late_exit), \
                patch("concord.integration.time", wraps=time) as timer:
            timer.monotonic.side_effect = clock
            with self.assertRaises(BoardError) as raised:
                check_command(script, self.repo, 30)
        self.assertEqual(raised.exception.code, "CHECK_TIMEOUT")
