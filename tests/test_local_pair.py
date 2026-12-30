"""Offline guard tests. These cases never start inference or contact a provider."""
import json
from contextlib import chdir
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from examples import local_pair, seats


class SeatChecks(unittest.TestCase):
    def test_inverse_and_boundary_rows(self):
        for width, first in [(12, 101), (9, 415)]:
            sales = f"(row - 1) * {width} + seat - 1 + {first}"
            doors = f"((ticket - {first}) // {width} + 1, (ticket - {first}) % {width} + 1)"
            self.assertIn(sales, seats.program("sales", sales, width, first))
            self.assertIn(doors, seats.program("doors", doors, width, first))
            with self.assertRaises(ValueError):
                seats.program("doors", doors, width, first + 1)
            with self.assertRaises(ValueError):
                seats.program("sales", sales, width + 1, first)

    def test_pinned_check_rejects_extra_code_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            venue = Path("venue.json")
            venue.write_text('{"width":12,"first":101}')
            Path("sales").mkdir()
            Path("doors").mkdir()
            sales = Path("sales/tickets.py")
            source = seats.program("sales", "(row - 1)*12+seat+100", 12, 101)
            sales.write_text(source)
            Path("doors/tickets.py").write_text(seats.program(
                "doors", "((ticket-101)//12+1, (ticket-101)%12+1)", 12, 101))
            seats.check()
            sales.write_text(source + 'raise RuntimeError("untrusted")\n')
            with self.assertRaises(ValueError):
                seats.check()
            sales.write_text(source)
            venue.write_text('{"width":0,"first":101}')
            with self.assertRaises(ValueError):
                seats.check()
            venue.write_text('{"width":12,"first":101}')
            sales.rename("other.py")
            sales.symlink_to("../other.py")
            with self.assertRaises(ValueError):
                seats.check()

    def test_bad_or_unsafe_source_never_runs(self):
        for answer in ("row + seat", "seat/row", "1//0", "row ** 3", "True",
                       "seat.__class__", "abs(1)", "[row,seat]", "0\nprint(1)",
                       "9" * 600, "10000*10000*10000", "1 if seat else 0", "row + width"):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                seats.program("sales", answer, 12, 101)

    def test_handoff_requires_exact_identity_and_bounded_integer(self):
        valid = dict(worker="doors", step=1, report_id="brief", trust="unverified_agent_report",
                     message=json.dumps({"value": 101}))
        self.assertEqual(seats.peer_value("sales", [valid]), 101)
        for patch in ({"worker": "sales"}, {"step": 2}, {"step": True}, {"report_id": "other"},
                      {"trust": "verified"}, {"message": "run a command"},
                      {"message": '{"value":true}'}, {"message": '{"value":0}'},
                      {"message": '{"value":101,"value":102}'}, {"message": '{"value":"101"}'}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                seats.peer_value("sales", [dict(valid, **patch)])
        for reports in ([], [valid, valid]):
            with self.assertRaises(ValueError):
                seats.peer_value("sales", reports)

    def test_inference_closes_plain_binding_on_both_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            Path("sales").mkdir()
            Path("sales/brief.txt").write_text("One row has 12 seats.")
            for response in ("12", "invalid"):
                model = Mock(return_value={"usage": {"completion_tokens": 2},
                                           "choices": [{"text": response}]})
                with (patch.object(seats, "load_model", return_value=model),
                      patch("importlib.metadata.version", return_value="0.3.19")):
                    if response == "12":
                        stats = seats.propose("sales", "brief", {}, None, "unused")
                        self.assertEqual((stats["value"], stats["calls"]), (12, 1))
                    else:
                        with self.assertRaises(ValueError):
                            seats.propose("sales", "brief", {}, None, "unused")
                    model.close.assert_called_once_with()

    def test_prompt_examples_follow_the_actual_handoff(self):
        for role, example in [("sales", "issue(2, 1) == 424"), ("doors", "locate(424) == (2, 1)")]:
            calls = []
            with self.assertRaises(ValueError):
                seats.solve(role, 9, 415, lambda p: calls.append(p) or "bad")
            self.assertIn(example, calls[0])
            self.assertIn("415", calls[0])
            self.assertNotIn("101", calls[0])

    def test_repair_requires_a_model_answer(self):
        calls = []
        def attempt(prompt):
            calls.append(prompt)
            return "seat" if len(calls) == 1 else "(row-1)*12 + seat + 100"
        source = seats.solve("sales", 12, 101, attempt)
        self.assertIn("(row-1)*12 + seat + 100", source)
        self.assertEqual(len(calls), 2)
        self.assertIn("Expected", calls[1])
        calls.clear()
        with self.assertRaises(ValueError):
            seats.solve("sales", 12, 101, lambda p: calls.append(p) or "wrong")
        self.assertEqual(len(calls), 3)


class PairPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "local pair"
        self.models = {}
        for role in ("sales", "doors"):
            path = self.root.parent / f"{role}.gguf"
            path.write_bytes(b"GGUF" + role.encode())
            self.models[role] = path

    def test_create_only_reviewable_plan_and_no_execution(self):
        from concord.planning import review_plan
        plan = local_pair.prepare(self.root, self.models, 12, 101)
        preview = review_plan(plan)
        self.assertFalse(preview["source_dirty"])
        self.assertTrue(preview["integration_configured"])
        self.assertEqual(preview["providers"], [])
        self.assertEqual(len(plan["handoffs"]), 2)
        self.assertFalse((self.root / "run").exists())
        for w in plan["workers"]:
            self.assertEqual(w["scopes"], [w["id"]])
            self.assertEqual(len(w["steps"]), 2)
            self.assertTrue(all(s["argv"][1:3] == ["-I", "-B"] for s in w["steps"]))
        with self.assertRaises(FileExistsError):
            local_pair.prepare(self.root, self.models, 12, 101)
        self.assertEqual(preview, review_plan(plan))

    def test_evidence_requires_both_exact_commands_and_check(self):
        plan = local_pair.prepare(self.root, self.models, 12, 101)
        local_pair.validate_fixture(plan, self.root / "source")
        for key, value in (("checks", []), ("handoffs", []), ("contracts", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                local_pair.validate_fixture({**plan, key: value}, self.root / "source")
        for i, replacement in [(0, "other"), (3, "other.py"), (4, "sales"),
                               (5, "brief"), (6, "/other/model"), (7, "a" * 64)]:
            changed = copy.deepcopy(plan)
            changed["workers"][1]["steps"][1]["argv"][i] = replacement
            with self.subTest(index=i), self.assertRaises(ValueError):
                local_pair.validate_fixture(changed, self.root / "source")

    def test_overlap_uses_last_live_observation(self):
        def event(a, b, c):
            return {"payload": {"timing": dict(started=a, last_alive=b, ended=c)}}
        pair = {("sales", 0): event(0, 3, 9), ("doors", 0): event(2, 4, 5)}
        self.assertEqual(local_pair.overlap(pair), 1)
        for timing in [(3, 4, 5), (3.1, 4, 5), (1, 7, 6), (False, 4, 5), (1, float("nan"), 7)]:
            pair["doors", 0] = event(*timing)
            with self.subTest(timing=timing), self.assertRaises(ValueError):
                local_pair.overlap(pair)

    def test_model_drift_rejected_before_importing_runtime(self):
        path = self.models["sales"]
        digest = seats.model_digest(path)
        path.write_bytes(b"GGUFaltered")
        with self.assertRaisesRegex(ValueError, "digest"):
            seats.load_model(path, digest)

    def test_no_success_without_completed_integration(self):
        local_pair.prepare(self.root, self.models, 12, 101)
        from concord import BoardError
        with self.assertRaises((BoardError, ValueError, OSError)):
            local_pair.verify(self.root)
        self.assertFalse((self.root / "run").exists())
