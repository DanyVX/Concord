"""History audit and protected-file limits on real, disposable Git objects."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from concord import BoardError, contracts, workspaces
from concord.workspaces import Workspace, WorkspaceManager
from test_workspaces import git


def put(path, data="x", mode="100644"):
    return f"M {mode} inline {path}\ndata {len(data)}\n{data}\n"


class AuditLimitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.init("sha1")

    def init(self, algorithm):
        self.repo = self.root / algorithm
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main", "--object-format=" + algorithm)

    def history(self, edits):
        changes = [put("seed.txt"), *edits]
        commands = []
        for index, change in enumerate(changes):
            commands.append(
                "commit refs/heads/main\n"
                f"committer Concord <fixture@example.invalid> {1640995200+index} +0000\n"
                "data 1\nx\n" + change
            )
        subprocess.run(["git", "-C", str(self.repo), "fast-import", "--quiet"],
                       input="".join(commands).encode(), check=True, timeout=20)
        base = git(self.repo, "rev-parse", f"HEAD~{len(edits)}")
        self.manager = WorkspaceManager(self.repo, self.root / "workers", "probe", base_sha=base)
        self.workspace = Workspace("alpha", self.repo, "main", base)
        return git(self.repo, "rev-parse", "HEAD")

    def paths(self, head):
        return self.manager._changed_paths(self.workspace, head)

    def assert_error(self, code, head):
        with self.assertRaises(BoardError) as error:
            self.paths(head)
        self.assertEqual(error.exception.code, code)

    def test_linear_batches_audit_reverted_paths_and_empty_commits(self):
        for algorithm in ("sha1", "sha256"):
            with self.subTest(algorithm=algorithm):
                if algorithm != "sha1":
                    self.init(algorithm)
                edits = [put("backend/app.py", str(i)) for i in range(96)]
                edits[0] = edits[-1] = ""
                edits[31] = put("other/reverted")
                edits[32] = "D other/reverted\n"
                edits[63] = put("backend/" + "a" * 40)
                head = self.history(edits)
                with patch.object(workspaces, "_git", wraps=workspaces._git) as call:
                    self.assertEqual(self.paths(head), ("backend/" + "a" * 40, "backend/app.py", "other/reverted"))
                diffs = [c for c in call.call_args_list if c.args[1] == "diff-tree"]
                self.assertLessEqual(len(diffs), 4)
                self.assertTrue(all("--stdin" in c.args for c in diffs))

    def test_query_bounds_even_a_long_history_before_diffing(self):
        head = self.history([put("backend/code", str(i)) for i in range(1001)])
        with patch.object(workspaces, "_git", wraps=workspaces._git) as call:
            self.assert_error("DIFF_LIMIT", head)
        self.assertFalse(any(c.args[1] == "diff-tree" for c in call.call_args_list))
        [query] = [c.args for c in call.call_args_list if c.args[1] == "rev-list"]
        self.assertIn("--max-count=1001", query)
        self.assertEqual(self.paths(git(self.repo, "rev-parse", "HEAD^")), ("backend/code",))

    def test_distinct_path_limit_spans_batches(self):
        edits = ["".join(put(f"backend/p{i}") for i in range(4096))]
        head = self.history(edits + [""] * 31 + [put("backend/extra")])
        self.assertEqual(len(self.paths(git(self.repo, "rev-parse", "HEAD^"))), 4096)
        self.assert_error("DIFF_LIMIT", head)

    def test_reverted_symlink_rejected_even_across_batches(self):
        edits = [put("backend/ok")] + [""] * 30
        self.assert_error("UNSUPPORTED_DIFF", self.history(
            edits + [put("backend/link", "../external", "120000"), "D backend/link\n"]))

    def test_gitlink_cannot_be_hidden_by_repository_diff_preferences(self):
        git(self.repo, "config", "diff.ignoreSubmodules", "all")
        head = self.history([put("backend/ok"), "M 160000 " + "1"*40 + " backend/sub\n"])
        self.assert_error("UNSUPPORTED_DIFF", head)

    def test_missing_reordered_and_truncated_diff_records_fail_closed(self):
        head = self.history([put("backend/first"), put("backend/last")])
        original = workspaces._git

        def corrupt(path, command, *args, **kwargs):
            result = original(path, command, *args, **kwargs)
            if command == "diff-tree":
                result.stdout = mutate(result.stdout)
            return result

        for mutate in (lambda raw: raw.split(b"\0", 1)[1],
                       lambda raw: raw.replace(head.encode(), b"0" * len(head)),
                       lambda raw: raw[:-1],
                       lambda raw: raw + b"unexpected\0",
                       lambda raw: raw.replace(b":000000", b":junk")):
            with self.subTest(mutate=mutate), patch.object(workspaces, "_git", side_effect=corrupt):
                self.assert_error("INVALID_DIFF", head)

    def test_pin_limit_is_enforced_before_reading_blob_bytes(self):
        content = "a" * (1024 * 1024)
        head = self.history([put("exact", content) + put("large", content + "x")])
        self.assertEqual(contracts.blob(self.repo, head, "exact"), content.encode())
        with patch.object(contracts, "_git", wraps=contracts._git) as call:
            with self.assertRaises(BoardError) as error:
                contracts.blob(self.repo, head, "large")
        self.assertEqual(error.exception.code, "PIN_LIMIT")
        self.assertEqual([c.args[1] for c in call.call_args_list], ["ls-tree"])

    def test_incomplete_blob_read_never_pins_partial_bytes(self):
        head = self.history([put("contract", "expected")])
        original = contracts._git

        def short_read(path, command, *args, **kwargs):
            result = original(path, command, *args, **kwargs)
            if command == "cat-file":
                result.stdout = result.stdout[:-1]
            return result

        with patch.object(contracts, "_git", side_effect=short_read), self.assertRaises(BoardError) as error:
            contracts.blob(self.repo, head, "contract")
        self.assertEqual(error.exception.code, "INVALID_PIN")
