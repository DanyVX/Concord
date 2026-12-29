"""Installed preview journeys for named reports, recovery and review."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.browser_demo import cli, git, walkthrough


class PreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="concord preview ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "example"

    def test_missing_sdk_reports_an_actionable_json_error(self):
        # Isolate a core-only import even in the full SDK test environment.
        result = subprocess.run([
            sys.executable, "-I", "-S", "-c",
            "import runpy, sys\nsys.path.insert(0, sys.argv.pop(1))\n"
            "runpy.run_module('concord.mcp_server', run_name='__main__')",
            str(Path(__file__).resolve().parents[1]), "--checkpoint", str(self.root),
        ], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        error = json.loads(result.stderr)
        self.assertEqual(error["error"], "MCP_MISSING")
        self.assertIn(".[mcp]", error["message"])
        self.assertNotIn(str(self.root), result.stderr)
        self.assertFalse(self.root.exists())

    def test_installed_handoff_runs_through_verified_review(self):
        result = walkthrough(self.root, "handoff")
        self.assertEqual(result["metric_outcome"], "published_for_review")
        self.assertEqual(result["worker_states"], {k: "scope_checked" for k in ("backend", "frontend", "docs")})
        self.assertEqual(result["worker_processes"], 3)
        self.assertEqual(result["handoff_reports"], 1)
        self.assertTrue(result["wrong_commit_rejected"])
        self.assertFalse(result["human_acceptance"])
        self.assertEqual(git(self.root / "source", "show", result["candidate_commit"] + ":frontend/format.txt"), "v1")

    def test_failed_producer_keeps_work_and_only_blocks_its_consumer(self):
        result = walkthrough(self.root, "failed-worker")
        self.assertEqual(result["metric_outcome"], "worker_failed")
        self.assertEqual(result["worker_states"], {"backend": "failed", "frontend": "failed", "docs": "scope_checked"})
        self.assertTrue(result["recovery_verified"])
        self.assertFalse(result["review_published_locally"])
        self.assertEqual(result["worker_processes"], 2)
        self.assertEqual(result["handoff_reports"], 0)
        self.assertIsNone(result["candidate_commit"])

    def test_consumer_uses_producer_value_and_rejection_preserves_candidate(self):
        demo = cli("demo", "--root", self.root, "--handoff")
        manifest, run = Path(demo["manifest"]), Path(demo["run_dir"])
        review = cli("plan", manifest)
        plan = review["plan"]
        self.assertTrue(plan["handoffs"])
        producer = next(w for w in plan["workers"] if w["id"] == "backend")
        producer["steps"][0]["argv"] = [
            sys.executable, "-I", "-c",
            "import os, subprocess\nfrom pathlib import Path\nfrom concord.checkpoint import Checkpoint\n"
            "Checkpoint(os.environ['CONCORD_CHECKPOINT']).report('handoff', 'v2', 'api-format')\n"
            "Path('backend/format.txt').write_text('v2\\n')\n"
            "subprocess.run(['git', 'commit', '-am', 'candidate v2'], check=True)\n"
        ]
        manifest.write_text(json.dumps(plan))
        stale = cli("run", manifest, "--run-dir", run, "--approve", "--expect-plan",
                    review["review"]["fingerprint"], expect=2)
        self.assertEqual(stale["error"], "PLAN_CHANGED")
        self.assertFalse(run.exists())
        fresh = cli("plan", manifest)
        result = cli("run", manifest, "--run-dir", run, "--approve", "--expect-plan", fresh["review"]["fingerprint"])
        worker = next(w for w in result["workers"] if w["id"] == "frontend")
        self.assertEqual(git(demo["source"], "show", worker["commit_sha"] + ":frontend/format.txt"), "v2")
        self.assertEqual(cli("integrate", run, "--approve-checks", expect=2)["error"], "CHECK_FAILED")
        self.assertEqual(cli("metrics", run)["outcome"], "integration_failed")
        self.assertEqual((run / "integration/frontend/format.txt").read_text(), "v2\n")
        git(demo["source"], "show-ref", "--verify", "--quiet", "refs/heads/concord-review/demo", expect=1)
        self.assertEqual(git(demo["source"], "rev-parse", "main"), demo["base"])

    def test_handoff_and_incompatible_switches_work_together(self):
        demo = cli("demo", "--root", self.root, "--incompatible", "--handoff")
        run = demo["run_dir"]
        plan = cli("plan", demo["manifest"])
        cli("run", demo["manifest"], "--run-dir", run, "--expect-plan", plan["review"]["fingerprint"], "--approve")
        self.assertEqual(cli("integrate", run, "--approve-checks", expect=2)["error"], "CHECK_FAILED")
        self.assertEqual(cli("metrics", run)["processes"], {"worker": 3, "provider": 0})
        result = subprocess.run([sys.executable, "-I", "-m", "concord", "recover", run],
                                capture_output=True, text=True, timeout=30, check=True)
        self.assertIn("CHECK_FAILED", result.stdout)
