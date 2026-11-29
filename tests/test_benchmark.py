"""Scripted benchmark correctness and failure accounting; no model calls."""
import json
from pathlib import Path
import tempfile
import unittest

from concord.board import BoardError
from concord.benchmark import CONDITIONS, PROVENANCE, SCENARIOS, run_smoke, schedule


class BenchmarkTests(unittest.TestCase):
    def test_balanced_seeded_schedule(self):
        first=schedule(42,3)
        self.assertEqual(first,schedule(42,3))
        self.assertEqual(len(first),9)
        self.assertEqual({(n,t) for n,t,_,_ in first},
                         {(n,t) for n in range(3) for t in SCENARIOS})
        for _,_,_,arms in first:
            self.assertEqual(set(arms),set(CONDITIONS))
            self.assertEqual(len(arms),3)
        for seed,reps in [(-1,1),(2**32,1),(1,0),(1,6),(True,1)]:
            with self.assertRaises(BoardError):
                schedule(seed,reps)

    def test_actual_git_trials_retain_expected_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"smoke"
            result=run_smoke(root,seed=42)
            self.assertEqual(result["provenance"],PROVENANCE)
            self.assertEqual(result["trial_count"],9)
            rows=[json.loads(line) for line in (root/"trials.jsonl").read_text().splitlines()]
            self.assertTrue(result["expected_outcomes_met"],rows)
            self.assertEqual(len(rows),9)
            self.assertEqual(sum(r["verified_success"] for r in rows),5)
            self.assertEqual(sum(not r["verified_success"] for r in rows),4)
            self.assertEqual({(r["scenario"],r["condition"]) for r in rows if not r["verified_success"]},
                             {("coupled","B"),("negative","A"),("negative","B"),("negative","C")})
            for task in SCENARIOS:
                selected=[r for r in rows if r["scenario"]==task]
                self.assertEqual(len({r["base_sha"] for r in selected}),1)
                self.assertEqual(len({r["scripted_backend_decision"] for r in selected}),1)
            for row in rows:
                self.assertTrue(row["source_unchanged"])
                self.assertFalse(row["published"])
                self.assertEqual(row["provider_calls"],0)
                self.assertIsNone(row["tokens"])
                self.assertIsNone(row["cost_usd"])
                self.assertGreaterEqual(row["elapsed_seconds"],0)
            self.assertFalse(result["real_model_performance_claim"])
            before=(root/"trials.jsonl").read_bytes()
            with self.assertRaises(BoardError):
                run_smoke(root)
            self.assertEqual((root/"trials.jsonl").read_bytes(),before)


if __name__=="__main__":
    unittest.main()
