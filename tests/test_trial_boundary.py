"""Only local repositories, synthetic values and intercepted child invocations."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from concord import BoardError
from concord import mcp_server
from concord.providers import preflight, provider_argv
from concord.workspaces import _git
from examples import live_provider_trial as trial
from test_workspaces import git, init_repo

PRIVATE = {"CODEX_API_KEY": "synthetic-a", "ANTHROPIC_API_KEY": "synthetic-b",
           "OTHER_TOKEN": "unrelated", "GIT_DIR": "unrelated", "GIT_WORK_TREE": "unrelated"}


class TrialBoundaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.scratch = Path(tmp.name)
        self.target = self.scratch / "no-start"

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["trial", *args]), \
                patch.object(trial, "supervise", side_effect=AssertionError("Unexpected execution")), \
                redirect_stderr(err), redirect_stdout(out):
            status = trial.main()
        self.assertNotIn("PRIVATE", out.getvalue() + err.getvalue())
        self.assertFalse(self.target.exists())
        self.assertFalse(out.getvalue() and err.getvalue())
        return status, json.loads(err.getvalue() or out.getvalue())

    def test_unreviewed_or_modified_checkout_never_reaches_credentials(self):
        path = self.scratch / "repo"
        head = init_repo(path)
        (path / "backend/app.py").write_text("modified\n")
        with patch.object(trial, "__file__", str(path / "examples/live_provider_trial.py")), \
                patch.object(trial, "preflight", side_effect=BoardError("UNEXPECTED", "Unexpected preflight")) as seen:
            for args, code in (([], "INVALID_ARGUMENT"),
                               (["--expect-source", head[:8]], "SOURCE_REVISION_MISMATCH"),
                               (["--expect-source", head], "SOURCE_REVISION_MISMATCH")):
                with self.subTest(code=code, count=len(args)):
                    _, result = self.invoke("--root", str(self.target), "--execute", *args)
                    self.assertEqual(result["error"], code)
            seen.assert_not_called()

    def test_git_filters_credentials_and_repository_overrides(self):
        for command in (_git, trial.git):
            with self.subTest(command=command.__module__), patch.dict(os.environ, PRIVATE), \
                    patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout=b"ok")) as child:
                command(".", "status")
                env = child.call_args.kwargs.get("env", os.environ)
                self.assertFalse(set(PRIVATE).intersection(env))
                self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
                self.assertIn("core.hooksPath=/dev/null", child.call_args.args[0])
                self.assertEqual(os.environ["CODEX_API_KEY"], PRIVATE["CODEX_API_KEY"])

    def test_no_blank_credential_or_relative_executable_at_dispatch(self):
        step = {"provider": "codex", "prompt": "test", "timeout": 30}
        plan = {"workers": [{"steps": [step]}]}
        with patch.dict(os.environ, {"CODEX_API_KEY": "   "}), \
                patch("concord.providers.shutil.which", return_value="tools/codex"):
            with self.assertRaises(BoardError) as error:
                preflight(plan, True)
            self.assertEqual(error.exception.code, "PROVIDER_AUTH_MISSING")
            self.assertTrue(Path(provider_argv(step, self.target)[0]).is_absolute())

    def test_stdio_entrypoint_drops_accidental_keys_before_sdk_startup(self):
        def create(_):
            self.assertNotIn("CODEX_API_KEY", os.environ)
            self.assertNotIn("ANTHROPIC_API_KEY", os.environ)
            raise BoardError("MCP_MISSING", "Expected fixture exit")
        with patch.dict(os.environ, PRIVATE), patch.object(sys, "argv", ["mcp", "--checkpoint", str(self.target)]), \
                patch.object(mcp_server, "make_server", side_effect=create), redirect_stderr(io.StringIO()):
            self.assertEqual(mcp_server.main(), 2)

    def test_version_probes_have_empty_home_and_reject_unrecognized_output(self):
        expected = {"codex": "codex-cli 0.172.0", "claude": "2.1.326 (Claude Code)"}
        calls = []
        def probe(argv, **opts):
            self.assertFalse(set(PRIVATE).intersection(opts["env"]))
            self.assertEqual(argv[1:], ["--version"])
            self.assertEqual(Path(opts["cwd"]), Path(opts["env"]["HOME"]))
            self.assertNotEqual(Path(opts["cwd"]), Path.home())
            self.assertTrue(Path(argv[0]).is_absolute())
            self.assertIs(opts["stdin"], subprocess.DEVNULL)
            name = Path(argv[0]).name
            calls.append(name)
            return subprocess.CompletedProcess(argv, 0, (expected[name] + "\n").encode())

        with patch.dict(os.environ, PRIVATE), patch("shutil.which", side_effect=lambda n: "/example/" + n), \
                patch("subprocess.run", side_effect=probe):
            self.assertEqual(trial.checked_versions(), expected)
        self.assertEqual(sorted(calls), ["claude", "codex"])
        with patch("shutil.which", return_value="/example/fake"), \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"codex-cli 0.172.0\nPRIVATE\n")):
            with self.assertRaises(BoardError) as error:
                trial.checked_versions()
            self.assertEqual(error.exception.code, "PROVIDER_VERSION_MISMATCH")
            self.assertNotIn("PRIVATE", str(error.exception))

    def test_unrunnable_client_returns_an_actionable_private_setup_error(self):
        with patch("shutil.which", return_value="/example/fake"), \
                patch("subprocess.run", side_effect=subprocess.CalledProcessError(127, ["PRIVATE"])), \
                patch.object(trial, "reviewed_source", return_value="a" * 40):
            code, result = self.invoke("--expect-source", "a" * 40, "--preflight-only")
            self.assertEqual((code, result["error"]), (1, "PROVIDER_VERSION_UNAVAILABLE"))
            self.assertIn("PATH", result["message"])

    def test_installed_and_checked_out_code_must_match_reviewed_bytes(self):
        repo = self.scratch / "source"
        init_repo(repo)
        checkout = repo / "concord"
        checkout.mkdir()
        for name in ("__init__.py", "mcp_server.py"):
            (checkout / name).write_text("# reviewed\n")
        launcher = repo / "examples/live_provider_trial.py"
        launcher.parent.mkdir()
        launcher.write_text("# reviewed\n")
        git(repo, "add", ".")
        git(repo, "commit", "-m", "reviewed")
        head = git(repo, "rev-parse", "HEAD")
        installed = self.scratch / "installed"
        shutil.copytree(checkout, installed)
        with patch.object(trial, "__file__", str(launcher)), patch.object(trial, "concord") as active, \
                patch.object(trial, "isolated_package", return_value=installed):
            active.__file__ = str(checkout / "__init__.py")
            with patch.object(trial, "_probe", return_value=b"") as probe:
                self.assertEqual(trial.reviewed_source(head), head)
                probe.assert_called_once()
                self.assertIn("make_server", probe.call_args.args[0][-1])
            with patch.object(trial, "_probe", side_effect=subprocess.CalledProcessError(1, ["PRIVATE"])):
                with self.assertRaises(BoardError) as error:
                    trial.reviewed_source(head)
                self.assertEqual(error.exception.code, "TRIAL_INSTALL_MISMATCH")
                self.assertNotIn("PRIVATE", str(error.exception))
            for file in (installed / "mcp_server.py", installed / "extra.py"):
                with self.subTest(file=file.name):
                    file.write_text("# different\n")
                    with self.assertRaises(BoardError) as error:
                        trial.reviewed_source(head)
                    self.assertEqual(error.exception.code, "TRIAL_INSTALL_MISMATCH")
                    if file.name == "extra.py":
                        file.unlink()
                    else:
                        file.write_text("# reviewed\n")
            git(repo, "update-index", "--assume-unchanged", "concord/mcp_server.py")
            (checkout / "mcp_server.py").write_text("# hidden modification\n")
            self.assertEqual(git(repo, "status", "--porcelain"), "")
            with self.assertRaises(BoardError) as error:
                trial.reviewed_source(head)
            self.assertEqual(error.exception.code, "SOURCE_REVISION_MISMATCH")

    def test_preflight_only_is_disjoint_from_execution_and_never_asks_for_keys(self):
        head = "a" * 40
        with patch.object(trial, "reviewed_source", return_value=head), \
                patch.object(trial, "checked_versions", return_value={"codex": "tested", "claude": "tested"}), \
                patch.object(trial, "preflight", side_effect=AssertionError("Unexpected credentials lookup")):
            code, row = self.invoke("--preflight-only", "--expect-source", head)
            self.assertEqual(code, 0)
            self.assertEqual(row["source_revision"], head)
            self.assertFalse(row["executed"])
            for args in (["--preflight-only", "--execute"], ["--execute"], ["--preflight-only", "--root", str(self.target)]):
                code, row = self.invoke("--expect-source", head, *args)
                self.assertEqual((code, row["error"]), (2, "INVALID_ARGUMENT"))
