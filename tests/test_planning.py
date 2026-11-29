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

    def test_invalid_plan_keeps_existing_error_code(self):
        with self.assertRaises(BoardError) as ctx:
            validate_plan({})
        self.assertEqual(ctx.exception.code,"INVALID_PLAN")


if __name__=="__main__":
    unittest.main()
