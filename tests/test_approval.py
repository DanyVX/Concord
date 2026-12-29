"""Human approval and non-secret error paths. These tests never call a model."""
import contextlib
import io
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from concord import Board, BoardError
from concord.__main__ import parser
from concord.demo import prepare_demo
from concord.planning import review_plan, validate_plan
from concord.supervisor import supervise
from concord.workspaces import _git
from examples import live_provider_trial
from test_workspaces import git


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        demo = prepare_demo(Path(tmp.name) / "fixture")
        self.repo = Path(demo["source"])
        self.manifest = Path(demo["manifest"])
        self.plan = json.loads(self.manifest.read_text())
        self.root = Path(demo["run_dir"])

    def command(self, *args, module="concord"):
        env = {k: v for k, v in os.environ.items()
               if k not in {"CODEX_API_KEY", "ANTHROPIC_API_KEY", "CONCORD_CHECKPOINT"}}
        return subprocess.run([sys.executable, "-m", module, *map(str, args)],
                              env=env, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=20)

    def error(self, result, code):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(json.loads(result.stderr)["error"], code)
        self.assertFalse(self.root.exists())

    def test_every_approval_and_identity_option_must_be_unambiguous(self):
        start = ["run", "plan", "--run-dir", "target"]
        release = ["publish", "run", "--commit", "a" * 40]
        for args in [
            start + ["--app", "--al"],
            start + ["--approve", "--allow"],
            start + ["--approve", "--run-dir=another"],
            start + ["--approve", "--expect-plan=a", "--expect-plan", "b"],
            start + ["--approve", "--approve"],
            ["integrate", "run", "--a"],
            release + ["--app"],
            release + ["--approve", "--commit=" + "b" * 40],
            ["activity", "run", "--det"],
        ]:
            with self.subTest(args=args):
                with self.assertRaises(BoardError) as ctx:
                    parser().parse_args(args)
                self.assertEqual(ctx.exception.code, "INVALID_ARGUMENT")

    def test_live_trial_rejects_shortened_consent_before_any_preflight(self):
        with patch.object(sys, "argv", ["live", "--root", str(self.root), "--exe"]), \
                patch.object(live_provider_trial, "git", return_value="a" * 40), \
                patch.object(live_provider_trial, "preflight",
                             side_effect=BoardError("UNEXPECTED", "preflight reached")) as preflight, \
                contextlib.redirect_stderr(io.StringIO()) as error:
            result = live_provider_trial.main()
        preflight.assert_not_called()
        self.assertEqual(result, 2)
        self.assertEqual(json.loads(error.getvalue())["error"], "INVALID_ARGUMENT")
        self.assertFalse(self.root.exists())

    def test_duplicate_or_invalid_json_never_reaches_approval(self):
        raw = json.dumps(self.plan)
        for text in (
            '{"workers":[],' + raw[1:],
            raw.replace('"argv":', '"argv":["synthetic-sensitive"],"argv":', 1),
            raw.replace('"timeout":', '"timeout":NaN,"timeout":', 1),
            r'{"bad":"\ud800"}',
            '{"repository": 1e1000}',
            '{"synthetic-sensitive":',
        ):
            self.manifest.write_text(text)
            with self.subTest(index=text[:15]):
                result = self.command("plan", self.manifest, "--json")
                self.error(result, "INVALID_PLAN")
                self.assertNotIn("synthetic-sensitive", result.stderr)
        self.manifest.write_text('{"workers":[],' + raw[1:])
        self.error(self.command("run", self.manifest, "--run-dir", self.root,
                                "--approve", "--json"), "INVALID_PLAN")
        self.assertEqual(git(self.repo, "branch", "--list", "concord/*"), "")

    def test_invalid_argument_git_and_checkpoint_errors_do_not_echo_input(self):
        marker = "synthetic-sensitive\x1b[31m"
        for args, module in (([marker, "--json"], "concord"),
                             (["report", marker, "text", "--request-id", "x"], "concord.checkpoint"),
                             (["--check", marker], "concord.mcp_server")):
            result = self.command(*args, module=module)
            self.assertNotIn("synthetic-sensitive", result.stderr)
            self.error(result, "INVALID_ARGUMENT")
        with patch("concord.workspaces.subprocess.run",
                   return_value=subprocess.CompletedProcess([], 1, b"", marker.encode())):
            with self.assertRaises(BoardError) as raised:
                _git(self.repo, "status")
        self.assertEqual(raised.exception.code, "GIT_FAILED")
        self.assertNotIn("synthetic-sensitive", str(raised.exception))

    def test_provider_requires_explicit_and_current_plan_before_preflight(self):
        self.plan["workers"][0]["steps"] = [{"provider": "codex", "prompt": "task", "timeout": 30}]
        fingerprint = review_plan(self.plan)["fingerprint"]
        self.plan["workers"][0]["steps"][0]["prompt"] = "new task"
        with patch("concord.supervisor.preflight",
                   side_effect=BoardError("UNEXPECTED", "preflight reached")) as preflight:
            for expected, code in [(None, "PLAN_APPROVAL_REQUIRED"), (fingerprint, "PLAN_CHANGED")]:
                with self.subTest(expected=expected):
                    with self.assertRaises(BoardError) as raised:
                        supervise(self.plan, self.root, allow_provider=True, expect_plan=expected)
                    self.assertEqual(raised.exception.code, code)
            preflight.assert_not_called()
        with self.assertRaises(BoardError) as raised:
            supervise(self.plan, self.root, expect_plan=review_plan(self.plan)["fingerprint"])
        self.assertEqual(raised.exception.code, "PROVIDER_APPROVAL_REQUIRED")
        self.assertFalse(self.root.exists())

    def test_model_cannot_be_an_option_and_repository_must_be_a_valid_path(self):
        for key, value in (("repository", "repo\x00name"), ("model", "--version")):
            invalid = {**self.plan}
            if key == "repository":
                invalid[key] = value
            else:
                invalid["workers"][0]["steps"] = [
                    {"provider": "claude", "prompt": "task", "timeout": 5, key: value}]
            with self.subTest(key=key):
                with self.assertRaises(BoardError) as raised:
                    validate_plan(invalid)
                self.assertEqual(raised.exception.code, "INVALID_PLAN")

    def test_branch_advance_between_review_and_setup_does_not_start_workers(self):
        reviewed = review_plan(self.plan)
        git(self.repo, "commit", "--allow-empty", "-m", "maintainer change")
        with patch("concord.supervisor.review_plan", return_value=reviewed):
            with self.assertRaises(BoardError) as raised:
                supervise(self.plan, self.root, expect_plan=reviewed["fingerprint"])
        self.assertEqual(raised.exception.code, "PLAN_CHANGED")
        self.assertFalse(self.root.exists())
        self.assertEqual(git(self.repo, "branch", "--list", "concord/*"), "")

    def test_activity_uses_valid_labels_and_an_existing_local_board(self):
        self.root.mkdir()
        path = self.root / "board.sqlite3"
        Board(path).register("alpha", ["backend"])
        with sqlite3.connect(path) as db:
            db.execute("UPDATE events SET kind=?", ("synthetic-sensitive\x1b[31m",))
        result = self.command("activity", self.root, "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["error"], "INVALID_EVIDENCE")
        self.assertNotIn("synthetic-sensitive", result.stdout + result.stderr)
        kept = path.with_name("kept.sqlite3")
        path.rename(kept)
        path.symlink_to(kept)
        result = self.command("activity", self.root, "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["error"], "BOARD_MISSING")
        self.assertTrue(kept.is_file())

    def test_activity_only_reads_report_bodies_when_requested(self):
        self.root.mkdir()
        path = self.root / "board.sqlite3"
        board = Board(path)
        board.register("alpha", ["backend"])
        board.publish("alpha", "progress", "report")
        with sqlite3.connect(path) as db:
            db.execute("UPDATE events SET payload=? WHERE kind='progress'", ('{"message":',))
        result = self.command("activity", self.root, "--json")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("payload", json.loads(result.stdout)["events"][-1])
        result = self.command("activity", self.root, "--details", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["error"], "INVALID_EVIDENCE")
