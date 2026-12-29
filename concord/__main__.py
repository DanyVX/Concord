"""Plain-text and JSON CLI for trusted local supervisors."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shlex
import sqlite3
import subprocess
import sys

from .arguments import Parser
from .board import BoardError
from .evidence import strict_json
from .supervisor import RunState, supervise
from .planning import review_plan
from .integration import integrate, publish
from .inspection import activity, inspect_run
from .demo import prepare_demo
from .metrics import print_metrics, run_metrics
from .benchmark import run_smoke


def json_out(value, *, stream=None):
    print(json.dumps(value, ensure_ascii=True, sort_keys=True), file=stream or sys.stdout)


def timestamp(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds") if value is not None else "unknown"


def emit(data, as_json):
    if as_json:
        json_out(data)
        return
    print("Run: " + data["run"]["state"] + " | intent: " + data["run"]["intent"])
    print("Supervisor: " + ("active" if data["supervisor_active"] else "not active"))
    print("Base: " + data["run"]["base"])
    print("Observed at: " + data.get("observed_at","unknown"))
    for worker in data["workers"]:
        label = f"{worker['id']}: {worker['state']} | checkpoints {worker['step']}/{worker['total']}"
        if worker["code"]:
            label += " | " + worker["code"]
        print(label)
        for dependency in worker.get("waiting_on", []):
            report = f", report {dependency['report_id']}" if "report_id" in dependency else ""
            print(f"  Requires: {dependency['worker']} checkpoint {dependency['step']}{report}")
        if missing := worker.get("handoff_failure"):
            print(f"  Missing handoff: {missing['worker']} checkpoint {missing['step']}, report {missing['report_id']}")
        if worker.get("diagnostic"):
            print("  Reason: "+worker["diagnostic"]["reason"])
            print("  Next: "+worker["diagnostic"]["next_action"])
        print("  Last state change: " + timestamp(worker.get("updated")))
        print("  Workspace: " + repr(worker["workspace"]))
        print("  Assigned scopes: " + ", ".join(worker["scopes"]))
        if worker["commit_sha"]:
            print("  Scope-checked commit: " + worker["commit_sha"])
    for contract in data.get("contracts",[]):
        print("Contract: " + repr(contract["path"]) + " @ " + contract["version"] + " | SHA-256 " + contract["sha256"])
    integration = data.get("integration",{})
    print("Integration: " + integration.get("state","unknown"))
    if integration.get("commit"):
        print("  Recorded candidate: " + integration["commit"])
    if integration.get("diagnostic"):
        print("  Evidence: " + integration["code"] + " | " + integration["diagnostic"]["reason"])
    if integration.get("failure"):
        failure=integration["failure"]
        print("  Failure: "+failure["code"]+" | "+failure["stage"])
        if failure["check"] is not None:
            print("  Check: "+repr(failure["check"]))
        print("  Reason: "+failure["reason"])
        print("  Raw output was not retained.")
    if integration.get("review_ref"):
        print("  Review branch: " + integration["review_ref"])
    print("No work has been accepted or merged by this command.")
    print("Next: " + data.get("next_action",data["recovery"]))


def read_plan(path):
    if not path.is_file():
        raise BoardError("MANIFEST_UNAVAILABLE", "Choose a readable JSON manifest file.")
    try:
        return strict_json(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise BoardError("INVALID_PLAN", "Use valid UTF-8 JSON with unique keys and finite numbers.") from exc


def parser():
    p = Parser(prog="concord", description="Supervise 2–8 cooperative coding workers. Not a security sandbox.")
    from importlib.metadata import version, PackageNotFoundError
    try:
        package_version = version("concord-coordination")
    except PackageNotFoundError:
        package_version = "uninstalled source checkout"
    p.add_argument("--version", action="version", version="Concord " + package_version)
    commands = p.add_subparsers(dest="command", required=True)
    review = commands.add_parser("plan", help="Inspect repository, pinned inputs and commands without starting workers")
    review.add_argument("manifest", type=Path)
    review.add_argument("--json", action="store_true")
    start = commands.add_parser("run", help="Execute trusted manifest once; requires explicit approval")
    start.add_argument("manifest", type=Path)
    start.add_argument("--run-dir", required=True, type=Path)
    start.add_argument("--approve", required=True, action="store_true", help="Confirm you reviewed executable commands and scopes")
    start.add_argument("--expect-plan", help="Match the fingerprint from plan (required for provider steps)")
    start.add_argument("--allow-provider", action="store_true", help="Explicitly approve potentially billable provider steps")
    start.add_argument("--json", action="store_true")
    combine = commands.add_parser("integrate", help="Combine scope-checked commits and run pinned acceptance checks")
    combine.add_argument("run_dir", type=Path)
    combine.add_argument("--approve-checks", action="store_true", required=True, help="Approve execution of the pinned trusted check scripts")
    combine.add_argument("--json", action="store_true")
    release = commands.add_parser("publish", help="Create a review branch for the exact tested commit; never update main")
    release.add_argument("run_dir", type=Path)
    release.add_argument("--commit", required=True)
    release.add_argument("--approve", action="store_true", required=True)
    release.add_argument("--json", action="store_true")
    demo = commands.add_parser("demo", help="Prepare a disposable credential-free walkthrough without executing workers")
    demo.add_argument("--root", type=Path, required=True)
    demo.add_argument("--incompatible", action="store_true", help="Prepare a deliberate integration-check failure")
    demo.add_argument("--handoff", action="store_true", help="Prepare three workers with a named backend-to-frontend handoff")
    demo.add_argument("--json", action="store_true")
    benchmark = commands.add_parser("benchmark", help="Run scripted credential-free A/B/C smoke trials; not real-model performance")
    benchmark.add_argument("--root", type=Path, required=True)
    benchmark.add_argument("--seed", type=int, default=2026)
    benchmark.add_argument("--repetitions", type=int, default=1)
    benchmark.add_argument("--json", action="store_true")
    events = commands.add_parser("activity", help="Inspect ordered board evidence and unverified agent reports")
    events.add_argument("run_dir", type=Path)
    events.add_argument("--after", type=int, default=0)
    events.add_argument("--limit", type=int, default=20)
    events.add_argument("--details", action="store_true", help="Include untrusted payloads; avoid sharing sensitive reports")
    events.add_argument("--json", action="store_true")
    for command, help_text in [
        ("status", "Show observed state and checkpoint progress"),
        ("metrics", "Summarize one run, control requests and observed worker time without raw reports"),
        ("pause", "Request pause after current commands exit"),
        ("resume", "Allow further checkpoint commands"),
        ("stop", "Request emergency termination of process groups; closes this run"),
        ("recover", "Inspect preserved work; no process signaling or restart"),
    ]:
        item = commands.add_parser(command, help=help_text)
        item.add_argument("run_dir", type=Path)
        item.add_argument("--json", action="store_true")
    return p


def main(argv=None):
    raw = sys.argv[1:] if argv is None else argv
    as_json = "--json" in raw
    try:
        args = parser().parse_args(raw)
        if args.command == "benchmark":
            result=run_smoke(args.root,seed=args.seed,repetitions=args.repetitions)
            if args.json:
                json_out(result)
            else:
                print("Scripted smoke trials only — no real-model performance claim.")
                print(f"Trials: {result['trial_count']} | expected outcomes met: {result['expected_outcomes_met']} | provider calls: 0")
                for row in result["groups"]:
                    print(f"{row['scenario']} / {row['condition']}: {row['successes']}/{row['attempts']} checks passed; {row['failures']} failed")
                print("Evidence: " + repr(str(args.root.resolve()/'trials.jsonl')))
            return 0 if result["expected_outcomes_met"] else 1
        if args.command == "demo":
            result = prepare_demo(args.root, incompatible=args.incompatible, handoff=args.handoff)
            if args.json:
                json_out(result)
            else:
                print("Disposable demo prepared. No workers started; no provider calls.")
                print("Review: concord plan " + shlex.quote(result["manifest"]))
                print("Follow the displayed fingerprint and commands; all changes stay in the demo repository.")
            return 0
        if args.command == "metrics":
            result = run_metrics(args.run_dir)
            if args.json:
                json_out(result)
            else:
                print_metrics(result)
            return 0
        if args.command == "activity":
            result=activity(args.run_dir,args.after,args.limit,details=args.details)
            if args.json:
                json_out(result)
            else:
                for event in result["events"]:
                    print(f"{event['seq']} | {event['recorded_at']} UTC | {event['worker']} | {event['kind']} | {event['trust']}")
                    if args.details:
                        print("  " + json.dumps(event["payload"],ensure_ascii=True))
                print(f"Cursor {result['cursor']} of revision {result['revision']}. More: {result['has_more']}.")
                print("Reports are unverified; recorded events are not acceptance.")
            return 0
        if args.command in {"plan", "run"}:
            plan = read_plan(args.manifest)
            if args.command == "plan":
                review=review_plan(plan)
                if args.json:
                    json_out({"plan":plan,"review":review})
                else:
                    print("Valid plan shape and pinned inputs. Review all commands before approving execution.")
                    print(json.dumps({"plan":plan,"review":review},ensure_ascii=True,indent=2))
                    print("Only committed source files are used. Provider calls require separate approval.")
                    print("Next: concord run MANIFEST --run-dir NEW_DIRECTORY --expect-plan "
                          + review["fingerprint"] + " --approve")
                    if review["providers"]:
                        print("This plan may incur charges. Add --allow-provider only after separate billing approval.")
                return 0
            result = supervise(plan, args.run_dir, allow_provider=args.allow_provider, expect_plan=args.expect_plan)
            result=inspect_run(args.run_dir)
            emit(result, args.json)
            successful = result["run"]["intent"] != "stop" and all(
                w["state"] == "scope_checked" for w in result["workers"])
            return 0 if successful else 1
        if args.command in {"integrate", "publish"}:
            result = integrate(args.run_dir) if args.command == "integrate" else publish(args.run_dir, args.commit)
            if args.json:
                json_out(result)
            else:
                print("Integration: " + result["state"])
                print("Exact checked commit: " + result["commit"])
                for check in result["checks"]:
                    print("  Passed: " + repr(check["path"]))
                if result["published"]:
                    print("Review branch: " + result["review_ref"])
                else:
                    print("Next: inspect the candidate and explicitly approve this exact commit before publication.")
                print("Source branch unchanged; no acceptance or merge into main.")
            return 0
        state = RunState(args.run_dir)
        if args.command in {"pause", "resume", "stop"}:
            state.control({"pause": "pause", "resume": "run", "stop": "stop"}[args.command])
        emit(inspect_run(args.run_dir), args.json)
        return 0
    except (BoardError, OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        code = exc.code if isinstance(exc, BoardError) else "OPERATION_FAILED"
        message = str(exc) if isinstance(exc, BoardError) else "Cannot complete operation. Inspect the manifest and preserved run directory."
        if as_json:
            json_out({"error":code,"message":message},stream=sys.stderr)
        else:
            print(f"{code}: {message}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        message="Interrupted. Inspect preserved work with recover; no acceptance was performed."
        if as_json:
            json_out({"error":"INTERRUPTED","message":message},stream=sys.stderr)
        else:
            print(message,file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
