"""Recoverable evidence failures in real, disposable Git runs."""
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from concord import BoardError
from concord.demo import prepare_demo
from concord.inspection import inspect_run
from concord.integration import integrate, publish
from concord.supervisor import supervise
from test_workspaces import git


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        demo = prepare_demo(Path(tmp.name) / "demo")
        self.root = Path(demo["run_dir"])
        self.repo = Path(demo["source"])
        self.base = demo["base"]
        self.descriptor = self.root / "run.json"
        self.outcome = self.root / "integration-result.json"
        self.plan = json.loads(Path(demo["manifest"]).read_text())
        result = supervise(self.plan, self.root)
        self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]))

    def assert_rejected(self, commit):
        view = inspect_run(self.root)
        self.assertNotIn(view["integration"]["state"], {"published_for_review", "recorded_checks_passed"})
        self.assertNotIn("use publish", view["next_action"])
        with self.assertRaises(BoardError):
            publish(self.root, commit)
        self.assertEqual(git(self.repo, "branch", "--list", "concord-review/demo"), "")
        self.assertEqual(git(self.repo, "rev-parse", "main"), self.base)

    def cli(self, command, *args):
        return subprocess.run(
            [sys.executable, "-m", "concord", command, str(self.root), *args],
            capture_output=True, text=True, timeout=30, check=False,
        )

    def test_strict_result_validation_shared_by_status_and_publication(self):
        valid = integrate(self.root)
        commit = valid["commit"]
        cases = {
            "empty checks": {"checks": []},
            "failed": {"checks": [{**valid["checks"][0], "passed": False}]},
            "roster": {"candidates": []},
            "contracts": {"contracts": []},
            "base": {"base": "1" * 40},
            "wrong state": {"state": "published_for_review"},
            "numeric event": {"candidates": [
                {**c, "event_id": float(c["event_id"])} for c in valid["candidates"]
            ]},
            "unknown field": {"unexpected": True},
            "non-boolean check": {"checks": [{**valid["checks"][0], "passed": 1}]},
            "accepted": {"accepted": True},
            "published": {"published": True},
        }
        for label, patch in cases.items():
            with self.subTest(label=label):
                self.outcome.write_text(json.dumps({**valid, **patch}))
                self.assert_rejected(commit)
        self.outcome.write_text(json.dumps(valid))
        self.assertEqual(inspect_run(self.root)["integration"]["state"], "recorded_checks_passed")
        self.assertTrue(publish(self.root, commit)["published"])

    def test_duplicate_keys_missing_keys_and_non_objects_return_stable_errors(self):
        valid = integrate(self.root)
        for raw in ("{}", "[]", "null", "{", '{"state":"bad",' + json.dumps(valid)[1:]):
            with self.subTest(raw=raw[:25]):
                self.outcome.write_text(raw)
                reply = self.cli("publish", "--commit", valid["commit"], "--approve", "--json")
                self.assertEqual(reply.returncode, 2, reply.stderr)
                self.assertIn(json.loads(reply.stderr)["error"], {"INVALID_EVIDENCE", "APPROVAL_MISMATCH"})
                self.assertNotIn("Traceback", reply.stderr)
                self.assertEqual(inspect_run(self.root)["integration"]["state"], "evidence_unavailable")
                self.assertEqual(self.outcome.read_text(), raw)
        self.assertEqual(git(self.repo, "branch", "--list", "concord-review/demo"), "")

    def test_conflicting_attempt_records_are_not_success(self):
        valid = integrate(self.root)
        failure = self.root / "integration-failure.json"
        failure.write_text("{}")
        self.assert_rejected(valid["commit"])
        self.assertEqual(failure.read_text(), "{}")

    def test_descriptor_drift_is_detected_even_when_the_new_pin_is_valid(self):
        original = json.loads(self.descriptor.read_text())
        for section, key, value in (("checks", "timeout", 11), ("contracts", "version", "v2")):
            changed = copy.deepcopy(original)
            changed[section][0][key] = value
            self.descriptor.write_text(json.dumps(changed))
            with self.assertRaises(BoardError) as raised:
                integrate(self.root)
            self.assertEqual(raised.exception.code, "RUN_MISMATCH")
            self.assertFalse((self.root / "integration").exists())
        self.descriptor.write_text(json.dumps(original))
        self.assertTrue(integrate(self.root)["checks"][0]["passed"])

    def test_damaged_descriptors_have_safe_text_json_and_integration_results(self):
        original = json.loads(self.descriptor.read_text())
        for bad in ([], None, {}, {**original, "contracts": [{}]},
                    {**original, "checks": "bad"}, {**original, "schema_version": 999}):
            with self.subTest(bad=type(bad).__name__):
                self.descriptor.write_text(json.dumps(bad))
                reply = self.cli("status")
                self.assertEqual(reply.returncode, 0, reply.stderr)
                self.assertIn("evidence_unavailable", reply.stdout)
                data = self.cli("recover", "--json")
                self.assertEqual(json.loads(data.stdout)["integration"]["state"], "evidence_unavailable")
                attempt = self.cli("integrate", "--approve-checks", "--json")
                self.assertEqual(attempt.returncode, 2, attempt.stderr)
                self.assertIn("error", json.loads(attempt.stderr))
                self.assertFalse((self.root / "integration").exists())

    def test_missing_board_is_never_recreated_by_verification(self):
        valid = integrate(self.root)
        board = self.root / "board.sqlite3"
        kept = self.root / "kept.sqlite3"
        board.rename(kept)
        self.assert_rejected(valid["commit"])
        self.assertFalse(board.exists())
        self.assertTrue(kept.is_file())
        board.touch()
        self.assert_rejected(valid["commit"])
        self.assertEqual(board.stat().st_size, 0)

    def test_script_and_worker_drift_cannot_recommend_publication(self):
        valid = integrate(self.root)
        script = self.root / "acceptance/0.py"
        original = script.read_bytes()
        script.chmod(0o600)
        script.write_text("pass")
        self.assert_rejected(valid["commit"])
        script.write_bytes(original)
        worker = self.root / "worktrees/backend"
        (worker / "backend/uncommitted.txt").write_text("preserve")
        self.assert_rejected(valid["commit"])
        self.assertEqual((worker / "backend/uncommitted.txt").read_text(), "preserve")

    def test_runtime_drift_and_corrupt_submission_cannot_publish(self):
        valid = integrate(self.root)
        with sqlite3.connect(self.root / "runtime.sqlite3") as db:
            db.execute("UPDATE worker SET step=0 WHERE id='frontend'")
        for op in (lambda: inspect_run(self.root), lambda: publish(self.root, valid["commit"])):
            with self.assertRaises(BoardError) as raised:
                op()
            self.assertEqual(raised.exception.code, "RUN_MISMATCH")
        self.assertEqual(git(self.repo, "branch", "--list", "concord-review/demo"), "")
        with sqlite3.connect(self.root / "runtime.sqlite3") as db:
            db.execute("UPDATE worker SET step=1 WHERE id='frontend'")
        with sqlite3.connect(self.root / "board.sqlite3") as db:
            db.execute("UPDATE events SET payload='{}' WHERE kind='submission_scope_checked'")
        self.assert_rejected(valid["commit"])
        self.assertTrue(self.outcome.is_file())

    def test_legacy_two_worker_descriptor_still_supports_review(self):
        # Exercise the actual pre-recovery metadata layout without a runtime binding.
        old = json.loads(self.descriptor.read_text())
        for key in ("schema_version", "plan_fingerprint", "workers"):
            old.pop(key, None)
        self.descriptor.write_text(json.dumps(old))
        with sqlite3.connect(self.root / "runtime.sqlite3") as db:
            if "descriptor_sha256" in {r[1] for r in db.execute("PRAGMA table_info(control)")}:
                db.execute("ALTER TABLE control DROP COLUMN descriptor_sha256")
        result = integrate(self.root)
        self.assertEqual(inspect_run(self.root)["integration"]["state"], "recorded_checks_passed")
        self.assertTrue(publish(self.root, result["commit"])["published"])

    def test_changed_history_is_rejected_even_when_the_checkout_matches_the_record(self):
        valid = integrate(self.root)
        worker_sha = valid["candidates"][0]["sha"]
        git(self.root / "integration", "checkout", "--detach", worker_sha)
        self.outcome.write_text(json.dumps({**valid, "commit": worker_sha}))
        self.assert_rejected(worker_sha)
        self.assertEqual(inspect_run(self.root)["integration"]["code"], "CANDIDATE_CHANGED")

    def test_stale_source_before_integration_does_not_offer_checks(self):
        (self.repo / "human.txt").write_text("preserve")
        git(self.repo, "add", "human.txt")
        git(self.repo, "commit", "-m", "human update")
        view = inspect_run(self.root)
        self.assertEqual(view["integration"]["state"], "source_changed")
        self.assertNotIn("--approve-checks", view["next_action"])
        self.assertFalse((self.root / "integration").exists())

    def test_hidden_worker_files_are_preserved_and_block_integration(self):
        worker = self.root / "worktrees/backend"
        git(worker, "update-index", "--assume-unchanged", "backend/format.txt")
        pending = worker / "backend/format.txt"
        pending.write_text("local change")
        with self.assertRaises(BoardError) as raised:
            integrate(self.root)
        self.assertEqual(raised.exception.code, "HIDDEN_INDEX_STATE")
        self.assertEqual(pending.read_text(), "local change")
        self.assertFalse((self.root / "integration").exists())

    def test_valid_looking_runtime_counts_still_have_to_match_the_plan(self):
        with sqlite3.connect(self.root / "runtime.sqlite3") as db:
            db.execute("UPDATE worker SET step=2, total=2 WHERE id='backend'")
        self.assertEqual(inspect_run(self.root)["integration"].get("code"), "RUN_MISMATCH")
        with self.assertRaises(BoardError) as raised:
            integrate(self.root)
        self.assertEqual(raised.exception.code, "RUN_MISMATCH")
        self.assertFalse((self.root / "integration").exists())

    def test_redirected_check_directory_is_not_the_verified_copy(self):
        valid = integrate(self.root)
        checks = self.root / "acceptance"
        moved = self.root / "preserved"
        checks.rename(moved)
        checks.symlink_to(moved, target_is_directory=True)
        self.assert_rejected(valid["commit"])
        self.assertTrue((moved / "0.py").is_file())
