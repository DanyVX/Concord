"""Planning stays independently importable; legacy entry points remain compatible."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from concord import BoardError
from concord.planning import review_plan, validate_plan
from concord.demo import prepare_demo


class PlanningTests(unittest.TestCase):
    def test_legacy_imports_are_same_functions(self):
        from concord.supervisor import validate_plan as old_validate
        from concord.inspection import review_plan as old_review
        self.assertIs(old_validate, validate_plan)
        self.assertIs(old_review, review_plan)

    def test_standalone_planning_does_not_import_supervisor(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo = prepare_demo(Path(tmp)/"demo")
            script = (
                "import json, sys; "
                "from concord.planning import review_plan; "
                "plan=json.load(open(sys.argv[1])); "
                "result=review_plan(plan); "
                "assert 'concord.supervisor' not in sys.modules; "
                "assert 'concord.inspection' not in sys.modules; "
                "print(json.dumps(result))"
            )
            result = subprocess.run([sys.executable,"-I","-c",script,demo["manifest"]],
                                    text=True,capture_output=True,timeout=20,check=True)
            self.assertEqual(json.loads(result.stdout)["base"], demo["base"])
            self.assertFalse(Path(demo["run_dir"]).exists())

    def test_review_is_deterministic_and_does_not_mutate_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo=prepare_demo(Path(tmp)/"demo")
            manifest=Path(demo["manifest"])
            plan=json.loads(manifest.read_text())
            before=json.dumps(plan,sort_keys=True)
            first=review_plan(plan)
            self.assertEqual(first,review_plan(plan))
            self.assertEqual(before,json.dumps(plan,sort_keys=True))
            self.assertFalse(Path(demo["run_dir"]).exists())
            self.assertEqual(len(first["fingerprint"]),64)

    def handoff_plan(self):
        step = {"argv": ["true"], "timeout": 1}
        return {"repository": "/disposable", "run_id": "handoffs", "workers": [
            {"id": "alpha", "scopes": ["backend"], "steps": [step, step]},
            {"id": "beta", "scopes": ["frontend"], "steps": [step, step, step]},
        ]}

    def test_handoffs_allow_uneven_steps_and_bidirectional_acyclic_flow(self):
        plan = self.handoff_plan()
        plan["handoffs"] = [
            {"from": {"worker": "alpha", "step": 1}, "to": {"worker": "beta", "step": 2}},
            {"from": {"worker": "beta", "step": 2}, "to": {"worker": "alpha", "step": 2}},
        ]
        self.assertIs(validate_plan(plan), plan)

    def test_handoff_cycle_including_local_step_order_is_rejected(self):
        plan = self.handoff_plan()
        plan["handoffs"] = [
            {"from": {"worker": "alpha", "step": 2}, "to": {"worker": "beta", "step": 1}},
            {"from": {"worker": "beta", "step": 3}, "to": {"worker": "alpha", "step": 1}},
        ]
        with self.assertRaises(BoardError) as raised:
            validate_plan(plan)
        self.assertEqual(raised.exception.code, "HANDOFF_CYCLE")

    def test_handoff_shape_range_duplicates_and_lockstep_conflict(self):
        source = {"worker": "alpha", "step": 1}
        target = {"worker": "beta", "step": 2}
        edge = {"from": source, "to": target}
        for invalid in (None, [edge, edge], [edge] * 129, [{"from": source}], [
            {**edge, "from": {"worker": "alpha", "step": True}},
        ], [{**edge, "to": {"worker": "beta", "step": 4}}],
            [{**edge, "from": {"worker": "missing", "step": 1}}],
            [{**edge, "to": {"worker": "alpha", "step": 2}}],
        ):
            with self.subTest(invalid=invalid), self.assertRaises(BoardError) as raised:
                validate_plan({**self.handoff_plan(), "handoffs": invalid})
            self.assertEqual(raised.exception.code, "INVALID_HANDOFF")
        with self.assertRaises(BoardError) as raised:
            validate_plan({**self.handoff_plan(), "handoffs": [edge], "synchronize_checkpoints": True})
        self.assertEqual(raised.exception.code, "INVALID_HANDOFF")

    def test_handoff_report_id_uses_existing_request_id_shape(self):
        edge = {"from": {"worker": "alpha", "step": 1}, "to": {"worker": "beta", "step": 2}}
        plan = self.handoff_plan()
        plan["handoffs"] = [{**edge, "report_id": "data_contract-v2"}]
        self.assertIs(validate_plan(plan), plan)
        for invalid in (None, "", True, "spaces in id", "a" * 65):
            with self.subTest(report_id=invalid), self.assertRaises(BoardError) as raised:
                validate_plan({**plan, "handoffs": [{**edge, "report_id": invalid}]})
            self.assertEqual(raised.exception.code, "INVALID_HANDOFF")

    def test_review_fingerprint_changes_with_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo = prepare_demo(Path(tmp) / "demo")
            plan = self.handoff_plan()
            plan["repository"] = json.loads(Path(demo["manifest"]).read_text())["repository"]
            before = review_plan(plan)["fingerprint"]
            plan["handoffs"] = [{"from": {"worker": "alpha", "step": 1},
                                 "to": {"worker": "beta", "step": 2}}]
            self.assertNotEqual(before, review_plan(plan)["fingerprint"])

    def test_invalid_plan_keeps_existing_error_code(self):
        with self.assertRaises(BoardError) as ctx:
            validate_plan({})
        self.assertEqual(ctx.exception.code,"INVALID_PLAN")


if __name__=="__main__":
    unittest.main()
