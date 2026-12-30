"""Credential-free tests of the actual MCP protocol and supervisor checkpoints."""
import asyncio
import copy
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client
from concord import Board, BoardError
from concord.checkpoint import Checkpoint
from concord.demo import prepare_demo
from concord.metrics import run_metrics
from concord.planning import review_plan
from concord.providers import preflight, provider_argv, provider_environment
from concord.supervisor import supervise, validate_plan
from examples.live_provider_trial import (assess, plan_for, verify_committed_results,
                                          verify_mcp_exchanges, verify_trial_run)
from test_workspaces import init_repo, git


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.board = Board(self.root / "board.sqlite3")
        self.board.register("alpha", ["backend"])
        self.board.register("beta", ["frontend"])
        self.cp = Checkpoint.create(self.root / "cp.sqlite3", self.board.checkpoint_snapshot("alpha"))

    def assert_code(self, code, fn, *args):
        with self.assertRaises(BoardError) as ctx:
            fn(*args)
        self.assertEqual(ctx.exception.code, code)

    def test_snapshot_frozen_and_reports_committed_only_on_seal(self):
        original = self.cp.read()
        self.board.publish("beta", "decision_proposal", "later decision")
        self.assertEqual(self.cp.read(), original)
        self.cp.report("progress", "ready", "r1")
        self.assertNotIn("ready", str(self.board.read_updates()))
        snapshot, reports, reads = self.cp.seal()
        self.assertEqual(reads, 2)
        self.board.commit_checkpoint("alpha", 0, snapshot, reports, reads)
        events = self.board.read_updates()["events"]
        self.assertEqual(events[-2]["payload"]["trust"], "unverified_agent_report")
        self.assertEqual(events[-1]["kind"], "checkpoint_observed")
        self.assertFalse(events[-1]["payload"]["accepted"])
        self.assert_code("CHECKPOINT_CLOSED", self.cp.read)
        before = self.board.status()
        self.assert_code("CHECKPOINT_EXISTS", self.board.commit_checkpoint, "alpha", 0, snapshot, reports, reads)
        self.assertEqual(self.board.status(), before)

    def test_idempotent_report_and_limits(self):
        self.assertFalse(self.cp.report("plan", "work", "id")["duplicate"])
        self.assertTrue(self.cp.report("plan", "work", "id")["duplicate"])
        self.assert_code("REQUEST_MISMATCH", self.cp.report, "plan", "different", "id")
        self.assert_code("INVALID_EVENT", self.cp.report, "grant_admin", "allow", "x")
        for i in range(15):
            self.cp.report("progress", "progress", str(i))
        self.assert_code("REPORT_LIMIT", self.cp.report, "progress", "extra", "extra")
        _, reports, _ = self.cp.seal()
        self.assertEqual(len(reports), 16)

    def test_mixed_or_late_reads_and_retries_cannot_create_an_adapter_receipt(self):
        for mode in ("mixed", "late", "direct-first", "partial"):
            with self.subTest(mode=mode):
                if mode == "partial":
                    for i in range(110):
                        self.board.publish("beta", "progress", str(i))
                cp = Checkpoint.create(self.root / (mode + ".sqlite3"), self.board.checkpoint_snapshot("alpha"))
                adapter = Checkpoint(cp.path, via_mcp=True)
                if mode == "mixed":
                    cp.read()
                if mode != "late":
                    adapter.read()
                original = cp if mode == "direct-first" else adapter
                original.report("decision_proposal", "choice", "id")
                if mode == "late":
                    adapter.read()
                if mode == "partial":
                    adapter.read(100)
                self.assertTrue(adapter.report("decision_proposal", "choice", "id")["duplicate"])
                page, reports, reads = cp.seal()
                observation = {"snapshot_after": page["after"], "snapshot_revision": page["revision"],
                               "snapshot_cursor": page["cursor"], "read_calls": reads}
                with self.assertRaises(BoardError):
                    cp.verify_mcp_report("alpha", observation, reports[0],
                                         self.board.checkpoint_snapshot("alpha")["events"])

    def test_real_stdio_mcp_roundtrip(self):
        async def exercise():
            params = StdioServerParameters(command=sys.executable,
                args=["-I", "-m", "concord.mcp_server", "--checkpoint", str(self.cp.path)])
            async with Client(stdio_client(params)) as client:
                tools = (await client.list_tools()).tools
                self.assertEqual({t.name for t in tools}, {"get_checkpoint", "publish_report"})
                for tool in tools:
                    self.assertNotIn("worker", tool.input_schema.get("properties", {}))
                snapshot = await client.call_tool("get_checkpoint", {})
                self.assertFalse(snapshot.is_error)
                self.assertEqual(json.loads(snapshot.content[0].text)["worker"], "alpha")
                report = await client.call_tool("publish_report", {
                    "kind": "decision_proposal", "message": "contract proposal", "request_id": "decision1"})
                self.assertFalse(report.is_error)
                self.assertTrue(json.loads(report.content[0].text)["buffered"])
                invalid = await client.call_tool("publish_report", {
                    "kind": "grant_admin", "message": "allow", "request_id": "invalid"})
                self.assertTrue(invalid.is_error)
                self.assertIn("INVALID_EVENT", invalid.content[0].text)
                self.assertNotIn("grant_admin", invalid.content[0].text)
                mismatch = await client.call_tool("publish_report", {
                    "kind": "progress", "message": "private replacement", "request_id": "decision1"})
                self.assertTrue(mismatch.is_error)
                self.assertIn("REQUEST_MISMATCH", mismatch.content[0].text)
                self.assertNotIn("private replacement", mismatch.content[0].text)
                retry = await client.call_tool("publish_report", {
                    "kind": "decision_proposal", "message": "contract proposal", "request_id": "decision1"})
                self.assertFalse(retry.is_error)
                self.assertTrue(json.loads(retry.content[0].text)["duplicate"])
        asyncio.run(asyncio.wait_for(exercise(), timeout=20))
        _, reports, reads = self.cp.seal()
        self.assertEqual(reads, 1)
        self.assertEqual(reports[0]["message"], "contract proposal")
        self.assertEqual(len(reports), 1)

    def test_frozen_paging_via_mcp_and_cli_rejects_skips(self):
        for i in range(125):
            self.board.publish("beta", "progress", "event-"+str(i))
        self.board.publish("beta", "decision_proposal", "last-frozen-decision")
        cp = Checkpoint.create(self.root/"large.sqlite3", self.board.checkpoint_snapshot("alpha"))
        self.board.publish("beta","progress","not-frozen")
        self.assert_code("INVALID_CURSOR",cp.read,101)
        async def exercise():
            params=StdioServerParameters(command=sys.executable,
                args=["-I","-m","concord.mcp_server","--checkpoint",str(cp.path)])
            async with Client(stdio_client(params)) as client:
                r=await client.call_tool("get_checkpoint",{})
                self.assertFalse(r.is_error)
                first=json.loads(r.content[0].text)
                self.assertEqual(len(first["events"]),100)
                self.assertTrue(first["has_more"])
                r=await client.call_tool("get_checkpoint",{"after":first["cursor"]+1})
                self.assertTrue(r.is_error)
                self.assertIn("INVALID_CURSOR", r.content[0].text)
                self.assertNotIn(str(self.root), r.content[0].text)
                r=await client.call_tool("get_checkpoint",{"after":first["cursor"]})
                self.assertFalse(r.is_error)
                return first,json.loads(r.content[0].text)
        first,last=asyncio.run(asyncio.wait_for(exercise(),timeout=20))
        self.assertFalse(last["has_more"])
        self.assertEqual(first["revision"],last["revision"])
        self.assertEqual(last["events"][-1]["payload"]["message"],"last-frozen-decision")
        self.assertNotIn("not-frozen",str(last))
        r=subprocess.run([sys.executable,"-I","-m","concord.checkpoint","--checkpoint",str(cp.path),
                          "read","--after",str(first["cursor"])],text=True,capture_output=True,check=True,timeout=10)
        self.assertEqual(json.loads(r.stdout),last)
        observed,_,reads=cp.seal()
        self.assertEqual(observed["cursor"],last["revision"])
        self.assertEqual(reads,3)

    def test_backlog_bound_fails_without_truncating(self):
        with patch("concord.board.MAX_CHECKPOINT_EVENTS",1):
            self.assert_code("CHECKPOINT_BACKLOG_LIMIT",self.board.checkpoint_snapshot,"alpha")

    def test_cli_fallback(self):
        r = subprocess.run([sys.executable, "-I", "-m", "concord.checkpoint",
                            "--checkpoint", str(self.cp.path), "read"], text=True,
                           capture_output=True, check=True, timeout=10)
        self.assertEqual(json.loads(r.stdout)["worker"], "alpha")


class AdapterTests(unittest.TestCase):
    def test_provider_argv_and_permission_defaults(self):
        for provider in ("codex", "claude"):
            argv = provider_argv({"provider": provider, "prompt": "test", "timeout": 10},
                                 "/tmp/example.sqlite3", executable="/usr/bin/" + provider)
            self.assertIn("/usr/bin/" + provider, argv)
            self.assertIn("concord.mcp_server", " ".join(argv))
            self.assertNotIn("danger", " ".join(argv))
            self.assertNotIn("bypassPermissions", argv)
            if provider == "codex":
                self.assertIn("workspace-write", argv)
            else:
                self.assertIn("dontAsk", argv)
                self.assertIn("--strict-mcp-config", argv)

    def test_provider_approval_and_credential_filtering(self):
        plan = {"workers": [{"steps": [{"provider": "codex"}]}]}
        with self.assertRaises(BoardError) as ctx:
            preflight(plan, False)
        self.assertEqual(ctx.exception.code, "PROVIDER_APPROVAL_REQUIRED")
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,
                {"CODEX_API_KEY": "synthetic-a", "ANTHROPIC_API_KEY": "synthetic-b"}):
            env = provider_environment("codex", {"ANTHROPIC_API_KEY": "synthetic-b"}, root)
            self.assertEqual(env["CODEX_API_KEY"], "synthetic-a")
            self.assertNotIn("ANTHROPIC_API_KEY", env)
            self.assertEqual(env["HOME"], str(Path(root).resolve()))
        with patch("concord.providers.shutil.which", return_value="/bin/codex"), patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(BoardError) as ctx:
                preflight(plan, True)
        self.assertEqual(ctx.exception.code, "PROVIDER_AUTH_MISSING")

    def test_live_trial_gate_rejects_missing_or_incorrect_evidence(self):
        decisions = {"alpha": "FORMAT_a", "beta": "FORMAT_b"}
        plan = plan_for("/tmp/disposable", decisions, {})
        validate_plan(plan)
        self.assertNotIn(decisions["beta"], plan["workers"][0]["steps"][1]["prompt"])
        self.assertNotIn(decisions["alpha"], plan["workers"][1]["steps"][1]["prompt"])
        result = {"run": {"state": "finished", "intent": "run"},
                  "workers": [{"id":"alpha","state":"scope_checked","commit_sha":"a"*40},
                              {"id":"beta","state":"scope_checked","commit_sha":"b"*40}]}
        with self.assertRaises(BoardError) as ctx:
            assess(result, [], decisions)
        self.assertEqual(ctx.exception.code, "LIVE_GATE_FAILED")
        events = []
        for name, peer, provider, seq in (("alpha", "beta", "codex", 1), ("beta", "alpha", "claude", 3)):
            events.append({"worker": name, "kind": "decision_proposal", "seq": seq,
                           "payload": {"checkpoint": 0, "message": decisions[name], "request_id": "decision",
                                       "trust": "unverified_agent_report"}})
            events.append({"worker": name, "kind": "handoff", "seq": seq+4,
                           "payload": {"checkpoint": 1, "message": decisions[peer], "request_id": "ack",
                                       "trust": "unverified_agent_report"}})
            for i in (0, 1):
                events.append({"worker": name, "kind": "checkpoint_observed", "seq": seq+1+i*4,
                               "payload": {"checkpoint": i, "provider": provider, "read_calls": 1,
                                           "snapshot_after": 0, "snapshot_cursor": 4*i, "snapshot_revision": 4*i,
                                           "reports": 1, "trust": "observed_checkpoint", "accepted": False,
                                           "timing": {"started": i, "last_alive": i+0.75, "ended": i+1}}})
        # Synthetic records exercise the gate logic; never count as real evidence.
        self.assertTrue(assess(result, events, decisions)["peer_exchange_verified"])
        self.assertEqual(assess(result, events, decisions)["provider_overlap_seconds"], 0.75)
        for index, change in (
            (0, {"request_id": "other"}), (1, {"request_id": "not-ack"}),
            (2, {"read_calls": True}), (3, {"snapshot_cursor": 4.0}), (3, {"snapshot_after": 1}),
            (3, {"timing": {"started": 0.8, "last_alive": 1.3, "ended": 2}}), (2, {"reports": 2}),
            (2, {"accepted": True}), (0, {"trust": "observed_checkpoint"}),
            (2, {"timing": {"started": 0, "ended": 1}}),
            (2, {"timing": {"started": 0, "last_alive": 0, "ended": 1}}),
            (2, {"timing": {"started": 0, "last_alive": 2, "ended": 1}}),
            (2, {"timing": {"started": 0, "last_alive": float("nan"), "ended": 1}}),
            (2, {"timing": None}),
        ):
            with self.subTest(change=change):
                changed = copy.deepcopy(events)
                changed[index]["payload"].update(change)
                with self.assertRaises(BoardError) as invalid:
                    assess(result, changed, decisions)
                self.assertEqual(invalid.exception.code, "LIVE_GATE_FAILED")
        for invalid in ([], result["workers"][:1], [result["workers"][0]]*2,
                        [{**result["workers"][0],"commit_sha":"b"*40},result["workers"][1]]):
            with self.assertRaises(BoardError):
                assess({**result, "workers": invalid}, events, decisions)
        with self.assertRaises(BoardError):
            assess(result,events+[events[-1]],decisions)
        for state, intent in (("finished", "stop"), ("recovery_required", "run")):
            with self.assertRaises(BoardError):
                assess({**result, "run": {"state": state, "intent": intent}}, events, decisions)
        for index, seq in ((0, 0), (1, 3), (3, 20)):
            changed = copy.deepcopy(events)
            changed[index]["seq"] = seq
            with self.assertRaises(BoardError):
                assess(result, changed, decisions)
        events[1]["payload"]["message"] = "wrong"
        with self.assertRaises(BoardError):
            assess(result, events, decisions)

    def test_trial_verifier_consumes_actual_local_board_and_commits_without_providers(self):
        # Test the recording path, never provider behavior. Only local Python
        # fixtures run. Neither vendor code nor a credential is needed.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, run = root / "repo", root / "run"
            base = init_repo(repo)
            decisions = {"alpha": "FORMAT_abc", "beta": "FORMAT_xyz"}
            plan = plan_for(repo, decisions, {})
            fingerprint = review_plan(plan)["fingerprint"]

            def fixture(step, path):
                name = path.parent.name
                peer = "beta" if name == "alpha" else "alpha"
                scope = "backend" if name == "alpha" else "frontend"
                code = (
                    "from pathlib import Path\nimport os, time\n"
                    "from concord.checkpoint import Checkpoint\n"
                    "cp = Checkpoint(os.environ['CONCORD_CHECKPOINT'])\n"
                    "page = cp.read()\n"
                )
                if path.stem == "0":
                    code += (
                        f"Path({str(root / name)!r}).touch()\n"
                        f"while not Path({str(root / peer)!r}).exists(): time.sleep(.01)\n"
                        "time.sleep(.2)\n"
                        f"cp.report('decision_proposal', {decisions[name]!r}, 'decision')\n"
                    )
                else:
                    code += (
                        f"[value] = [e['payload']['message'] for e in page['events'] "
                        f"if e['worker'] == {peer!r} and e['kind'] == 'decision_proposal']\n"
                        "cp.report('handoff', value, 'ack')\n"
                        f"Path('{scope}/result.txt').write_text(value + '\\n')\n"
                    )
                return [sys.executable, "-I", "-c", code]

            with patch("concord.supervisor.preflight"), \
                    patch("concord.supervisor.provider_argv", side_effect=fixture) as argv, \
                    patch("concord.supervisor.provider_environment", side_effect=lambda vendor, env, home: env):
                result = supervise(plan, run, allow_provider=True, expect_plan=fingerprint)
            self.assertEqual(argv.call_count, 4)
            events = Board(run / "board.sqlite3", read_only=True).read_updates()["events"]
            report = assess(result, events, decisions)
            self.assertGreater(report["provider_overlap_seconds"], 0)
            self.assertTrue(report["peer_exchange_verified"])
            self.assertFalse(report["accepted"])
            verify_committed_results(repo, result, decisions)
            metrics = run_metrics(run)
            self.assertEqual(metrics["processes"], {"worker": 6, "provider": 4})
            self.assertIsNone(metrics["usage"]["api_calls"])
            self.assertEqual(git(repo, "rev-parse", "main"), base)
            self.assertEqual(git(repo, "status", "--porcelain"), "")

            # Direct Python reads have no stdio provenance, despite identical messages.
            with self.assertRaises(BoardError):
                verify_mcp_exchanges(run, events)
            board = Board(run / "board.sqlite3", read_only=True)
            verify_trial_run(board, result, events)
            for changed in (events[:-2], [e for e in events if e["kind"] != "submission_scope_checked"]):
                with self.assertRaises(BoardError):
                    verify_trial_run(board, result, changed)
            altered = copy.deepcopy(events)
            final = next(e for e in altered if e["kind"] == "checkpoint_observed" and e["payload"]["checkpoint"] == 2)
            final["payload"]["provider"] = "claude"
            with self.assertRaises(BoardError):
                verify_trial_run(board, result, altered)
            with self.assertRaises(BoardError):
                verify_trial_run(board, {**result, "supervisor_active": True}, events)
            with self.assertRaises(BoardError):
                verify_trial_run(board, {**result, "run": {**result["run"], "intent": "pause"}}, events)

    def test_live_trial_independently_verifies_committed_peer_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            repo=root/"repo"
            base=init_repo(repo)
            decisions={"alpha":"FORMAT_A","beta":"FORMAT_B"}
            rows=[]
            for name,scope,peer in (("alpha","backend","beta"),("beta","frontend","alpha")):
                git(repo,"checkout","-b","concord/live-trial/"+name,base)
                (repo/scope/"result.txt").write_text(decisions[peer]+"\n")
                git(repo,"add","--",scope+"/result.txt")
                git(repo,"commit","-m","candidate")
                rows.append({"id":name,"state":"scope_checked","commit_sha":git(repo,"rev-parse","HEAD")})
            git(repo,"checkout","main")
            verify_committed_results(repo,{"workers":rows},decisions)
            with self.assertRaises(BoardError):
                verify_committed_results(repo,{"workers":rows},{**decisions,"beta":"WRONG"})
            git(repo,"branch","-f","concord/live-trial/alpha",base)
            with self.assertRaises(BoardError):
                verify_committed_results(repo,{"workers":rows},decisions)
            self.assertEqual(git(repo,"rev-parse","main"),base)


class ExchangeTests(unittest.TestCase):
    def test_synchronized_checkpoint_exchange(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            base = init_repo(repo)
            workers = []
            for name, peer, scope in (("alpha", "beta", "backend"), ("beta", "alpha", "frontend")):
                stage1 = (
                    "import os; from concord.checkpoint import Checkpoint; "
                    "cp=Checkpoint(os.environ['CONCORD_CHECKPOINT']); cp.read(); "
                    f"cp.report('decision_proposal','decision-{name}','decision'); "
                    "import time; time.sleep(.15)"
                )
                stage2 = (
                    "import os; from concord.checkpoint import Checkpoint; "
                    "cp=Checkpoint(os.environ['CONCORD_CHECKPOINT']); events=cp.read()['events']; "
                    f"assert any(e['worker']=={peer!r} and e['kind']=='decision_proposal' for e in events); "
                    f"cp.report('handoff','decision-{peer}','ack'); "
                    "from pathlib import Path; import subprocess; "
                    f"Path({scope!r}+'/app.py').write_text('candidate'); "
                    "subprocess.run(['git','add','.'],check=True); "
                    "subprocess.run(['git','commit','-m','candidate'],check=True)"
                )
                workers.append({"id": name, "scopes": [scope], "steps": [
                    {"argv": [sys.executable, "-I", "-c", stage1], "timeout": 10},
                    {"argv": [sys.executable, "-I", "-c", stage2], "timeout": 10}]})
            run = root / "run"
            result = supervise({"repository": str(repo), "run_id": "exchange",
                                "synchronize_checkpoints": True, "workers": workers}, run)
            self.assertEqual([w["state"] for w in result["workers"]], ["scope_checked", "scope_checked"])
            events = Board(run / "board.sqlite3").read_updates()["events"]
            acks = {e["worker"]: e["payload"]["message"] for e in events if e["kind"] == "handoff"}
            self.assertEqual(acks, {"alpha": "decision-beta", "beta": "decision-alpha"})
            checkpoints = [e["payload"] for e in events if e["kind"] == "checkpoint_observed"]
            self.assertEqual(len(checkpoints), 4)
            self.assertTrue(all(p["read_calls"] == 1 for p in checkpoints))
            self.assertEqual(git(repo, "rev-parse", "main"), base)

    def test_named_handoff_from_checkpoint_cli_reaches_real_stdio_consumer(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo = prepare_demo(Path(tmp) / "named")
            plan = json.loads(Path(demo["manifest"]).read_text())
            plan["workers"][0]["steps"].insert(0, {
                "argv": [sys.executable, "-I", "-m", "concord.checkpoint", "report",
                         "handoff", "wire-v3", "--request-id", "wire"], "timeout": 15})
            consumer = """
import asyncio, json, os, sys
from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client
async def receive():
    params = StdioServerParameters(command=sys.executable, args=[
        '-I', '-m', 'concord.mcp_server', '--checkpoint', os.environ['CONCORD_CHECKPOINT']])
    async with Client(stdio_client(params)) as client:
        reply = await client.call_tool('get_checkpoint', {})
        assert not reply.is_error
        assert json.loads(reply.content[0].text)['required_handoffs'] == [
            {'worker': 'backend', 'step': 1, 'report_id': 'wire',
             'message': 'wire-v3', 'trust': 'unverified_agent_report'}]
asyncio.run(receive())
"""
            plan["workers"][1]["steps"].insert(0, {
                "argv": [sys.executable, "-I", "-c", consumer], "timeout": 30})
            plan["handoffs"] = [{"from": {"worker": "backend", "step": 1},
                                 "to": {"worker": "frontend", "step": 1}, "report_id": "wire"}]
            result = supervise(plan, demo["run_dir"])
            self.assertTrue(all(w["state"] == "scope_checked" for w in result["workers"]), result)
            self.assertNotIn("wire-v3", json.dumps(result))
            self.assertEqual(git(demo["source"], "rev-parse", "main"), demo["base"])

    def test_two_supervised_mcp_clients_exchange_at_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            base = init_repo(repo)
            workers = []
            for name, peer, scope in (("alpha", "beta", "backend"), ("beta", "alpha", "frontend")):
                prefix = (
                    "import asyncio, json, os, sys\n"
                    "from mcp import Client, StdioServerParameters\n"
                    "from mcp.client.stdio import stdio_client\n"
                    "async def main():\n"
                    "    params = StdioServerParameters(command=sys.executable,args=['-I','-m','concord.mcp_server','--checkpoint',os.environ['CONCORD_CHECKPOINT']])\n"
                    "    async with Client(stdio_client(params)) as client:\n"
                    "        r=await client.call_tool('get_checkpoint',{})\n"
                    "        assert not r.is_error\n"
                    "        snapshot=json.loads(r.content[0].text)\n"
                )
                first = prefix + (
                    f"        r=await client.call_tool('publish_report',{{'kind':'decision_proposal','message':'mcp-{name}','request_id':'d'}})\n"
                    "        assert not r.is_error and json.loads(r.content[0].text)['buffered']\n"
                    "asyncio.run(main())\n"
                )
                second = prefix + (
                    f"        proposals=[e['payload']['message'] for e in snapshot['events'] if e['worker']=={peer!r} and e['kind']=='decision_proposal']\n"
                    f"        assert proposals==['mcp-{peer}']\n"
                    "        r=await client.call_tool('publish_report',{'kind':'handoff','message':proposals[0],'request_id':'ack'})\n"
                    "        assert not r.is_error\n"
                    "asyncio.run(main())\n"
                    "from pathlib import Path\nimport subprocess\n"
                    f"Path({scope!r}+'/app.py').write_text('mcp candidate')\n"
                    "subprocess.run(['git','add','.'],check=True)\n"
                    "subprocess.run(['git','commit','-m','candidate'],check=True)\n"
                )
                workers.append({"id": name, "scopes": [scope], "steps": [
                    {"argv": [sys.executable, "-I", "-c", first], "timeout": 30},
                    {"argv": [sys.executable, "-I", "-c", second], "timeout": 30}]})
            run = root / "run"
            result = supervise({"repository": str(repo), "run_id": "mcp-exchange",
                                "synchronize_checkpoints": True, "workers": workers}, run)
            self.assertEqual([w["state"] for w in result["workers"]], ["scope_checked", "scope_checked"], result)
            events = Board(run / "board.sqlite3").read_updates()["events"]
            acks = {e["worker"]: e["payload"]["message"] for e in events if e["kind"] == "handoff"}
            self.assertEqual(acks, {"alpha": "mcp-beta", "beta": "mcp-alpha"})
            observed = [e["payload"] for e in events if e["kind"] == "checkpoint_observed"]
            self.assertEqual(len(observed), 4)
            self.assertTrue(all(row["read_calls"] == 1 for row in observed))
            verify_mcp_exchanges(run, events)
            with self.assertRaises(BoardError):
                verify_mcp_exchanges(run, [])
            changed = copy.deepcopy(events)
            next(e for e in changed if e["kind"] == "handoff")["payload"]["message"] = "different"
            with self.assertRaises(BoardError):
                verify_mcp_exchanges(run, changed)
            with sqlite3.connect(run / "checkpoints/alpha/1.sqlite3") as db:
                saved = db.execute("SELECT seq,event FROM inbox ORDER BY seq").fetchall()
                peer, = [(seq, json.loads(raw)) for seq, raw in saved
                         if json.loads(raw)["kind"] == "decision_proposal" and json.loads(raw)["worker"] == "beta"]
                seq, proposal = peer
                proposal["payload"]["message"] = "PRIVATE"
                for sql, params in (
                    ("UPDATE inbox SET event=? WHERE seq=?", (json.dumps(proposal), seq)),
                    ("UPDATE inbox SET event='{}' WHERE seq=?", (seq,)),
                    ("DELETE FROM inbox WHERE seq=?", (seq,)),
                    ("DELETE FROM inbox", ()),
                    ("INSERT INTO inbox VALUES (9999, '{}')", ()),
                ):
                    with self.subTest(sql=sql):
                        db.execute(sql, params)
                        db.commit()
                        try:
                            with self.assertRaises(BoardError) as error:
                                verify_mcp_exchanges(run, events)
                            self.assertNotIn("PRIVATE", str(error.exception))
                        finally:
                            db.execute("DELETE FROM inbox")
                            db.executemany("INSERT INTO inbox VALUES (?,?)", saved)
                            db.commit()
                        verify_mcp_exchanges(run, events)
                db.execute("UPDATE reports SET mcp_read_cursor=NULL")
            with self.assertRaises(BoardError):
                verify_mcp_exchanges(run, events)
            self.assertEqual(git(repo, "rev-parse", "main"), base)

    def run_backlog_exchange(self, partial):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            repo=root/"repo"
            base=init_repo(repo)
            workers=[]
            for name,peer,scope in (("alpha","beta","backend"),("beta","alpha","frontend")):
                steps=[]
                for stage in range(4):
                    code=("import os; from concord.checkpoint import Checkpoint; "
                          "cp=Checkpoint(os.environ['CONCORD_CHECKPOINT']); "
                          f"[cp.report('decision_proposal' if i==15 else 'progress', {name!r}+'-'+str({stage})+'-'+str(i),str(i)) for i in range(16)]")
                    steps.append({"argv":[sys.executable,"-I","-c",code],"timeout":15})
                code=("import os; from concord.checkpoint import Checkpoint; "
                      "cp=Checkpoint(os.environ['CONCORD_CHECKPOINT']); page=cp.read(); "
                      "events=list(page['events']); assert page['has_more']; ")
                if not(partial and name=="alpha"):
                    code+="\nwhile page['has_more']:\n page=cp.read(page['cursor']); events.extend(page['events'])\n"
                    code+=f"assert any(e['payload'].get('message')=={(peer+'-3-15')!r} for e in events)\n"
                else:
                    code+="\n"
                code+=("cp.report('handoff','final-"+name+"','final')\n"
                       "from pathlib import Path\nimport subprocess\n"
                       f"Path({scope!r}+'/app.py').write_text('candidate')\n"
                       "subprocess.run(['git','add','.'],check=True)\n"
                       "subprocess.run(['git','commit','-m','candidate'],check=True)\n")
                steps.append({"argv":[sys.executable,"-I","-c",code],"timeout":15})
                workers.append({"id":name,"scopes":[scope],"steps":steps})
            run=root/"run"
            state=supervise({"repository":str(repo),"run_id":"backlog",
                             "synchronize_checkpoints":True,"workers":workers},run)
            board=Board(run/"board.sqlite3")
            events=[]; after=0
            while True:
                page=board.read_updates(after,100)
                events.extend(page["events"])
                if not page["has_more"]: break
                after=page["cursor"]
            self.assertEqual(git(repo,"rev-parse","main"),base)
            if partial:
                self.assertEqual(state["workers"][0]["code"],"CHECKPOINT_UNREAD_PAGES")
                self.assertFalse(any(e["payload"].get("message")=="final-alpha" for e in events))
                with Checkpoint(run/"checkpoints/alpha/4.sqlite3").transaction() as db:
                    self.assertEqual(db.execute("SELECT message FROM reports").fetchone()[0],"final-alpha")
            else:
                self.assertEqual([w["state"] for w in state["workers"]],["scope_checked"]*2,state)
                final=[e["payload"] for e in events if e["kind"]=="checkpoint_observed" and e["payload"]["checkpoint"]==4]
                self.assertEqual(len(final),2)
                self.assertTrue(all(e["read_calls"]>=2 and e["snapshot_cursor"]==e["snapshot_revision"] for e in final))

    def test_supervised_backlog_exchange_all_pages(self):
        self.run_backlog_exchange(False)

    def test_partial_synchronized_backlog_preserves_reports_without_publishing(self):
        self.run_backlog_exchange(True)

    def test_failed_step_never_publishes_and_peer_does_not_advance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            init_repo(repo)
            bad = ("import os; from concord.checkpoint import Checkpoint; "
                   "Checkpoint(os.environ['CONCORD_CHECKPOINT']).report('progress','discard me','r'); raise SystemExit(7)")
            plan = {"repository": str(repo), "run_id": "failed", "synchronize_checkpoints": True, "workers": [
                {"id": "alpha", "scopes": ["backend"], "steps": [
                    {"argv": [sys.executable, "-I", "-c", bad], "timeout": 10},
                    {"argv": [sys.executable, "-c", "raise SystemExit(99)"], "timeout": 10}]},
                {"id": "beta", "scopes": ["frontend"], "steps": [
                    {"argv": [sys.executable, "-c", "pass"], "timeout": 10},
                    {"argv": [sys.executable, "-c", "raise SystemExit(99)"], "timeout": 10}]}]}
            result = supervise(plan, root / "run")
            self.assertEqual([w["code"] for w in result["workers"]], ["PROCESS_EXIT_7", "PEER_CHECKPOINT_FAILED"])
            events = Board(root / "run/board.sqlite3").read_updates()["events"]
            self.assertNotIn("discard me", str(events))
            path = root / "run/checkpoints/alpha/0.sqlite3"
            self.assertTrue(path.is_file())
            with self.assertRaises(BoardError) as ctx:
                Checkpoint(path).report("progress", "late report", "late")
            self.assertEqual(ctx.exception.code, "CHECKPOINT_CLOSED")
            with Checkpoint(path).transaction() as db:
                self.assertEqual(db.execute("SELECT message FROM reports").fetchone()[0], "discard me")


if __name__ == "__main__":
    unittest.main()
