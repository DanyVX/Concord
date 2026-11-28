"""Plain-text and JSON CLI for trusted local supervisors."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

from .board import BoardError
from .supervisor import RunState, supervise, validate_plan
from .integration import integrate, publish


def emit(data, as_json):
    if as_json:
        print(json.dumps(data, ensure_ascii=True, sort_keys=True))
    else:
        print("Run: " + data["run"]["state"] + " | intent: " + data["run"]["intent"])
        print("Supervisor: " + ("active" if data["supervisor_active"] else "not active"))
        print("Base: " + data["run"]["base"])
        for worker in data["workers"]:
            text = f"{worker['id']}: {worker['state']} | checkpoints {worker['step']}/{worker['total']}"
            if worker["code"]:
                text += " | " + worker["code"]
            print(text)
            print("  Workspace: " + repr(worker["workspace"]))
            print("  Assigned scopes: " + ", ".join(worker["scopes"]))
            if worker["state"] in {"failed", "timed_out", "stopped", "unknown", "recovery_required"}:
                print("  Next: inspect preserved work; do not reuse this run or release ownership automatically.")
            if worker["commit_sha"]:
                print("  Scope-checked commit: " + worker["commit_sha"])
        print("No work has been accepted or merged by this command.")
        print(data["recovery"])


def parser():
    p = argparse.ArgumentParser(prog="concord", description="Supervise two cooperative coding workers. Not a security sandbox.")
    commands = p.add_subparsers(dest="command", required=True)
    review = commands.add_parser("plan", help="Validate trusted plan without starting workers")
    review.add_argument("manifest", type=Path)
    review.add_argument("--json", action="store_true")
    start = commands.add_parser("run", help="Execute trusted manifest once; requires explicit approval")
    start.add_argument("manifest", type=Path)
    start.add_argument("--run-dir", required=True, type=Path)
    start.add_argument("--approve", required=True, action="store_true", help="Confirm you reviewed executable commands and scopes")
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
    for command, help_text in [
        ("status", "Show observed state and checkpoint progress"),
        ("pause", "Request pause after current commands exit"),
        ("resume", "Allow further checkpoint commands"),
        ("stop", "Request immediate termination of supervised process groups"),
        ("recover", "Inspect preserved work; no process signaling or restart"),
    ]:
        item = commands.add_parser(command, help=help_text)
        item.add_argument("run_dir", type=Path)
        item.add_argument("--json", action="store_true")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command in {"plan", "run"}:
            plan = validate_plan(json.loads(args.manifest.read_text(encoding="utf-8")))
            if args.command == "plan":
                if args.json:
                    print(json.dumps(plan, ensure_ascii=True, sort_keys=True))
                else:
                    print("Valid plan shape. Review all commands before approving execution.")
                    print(json.dumps(plan, ensure_ascii=True, indent=2))
                return 0
            result = supervise(plan, args.run_dir, allow_provider=args.allow_provider)
            emit(result, args.json)
            return 0 if all(w["state"] == "scope_checked" for w in result["workers"]) else 1
        if args.command in {"integrate", "publish"}:
            result = integrate(args.run_dir) if args.command == "integrate" else publish(args.run_dir, args.commit)
            if args.json:
                print(json.dumps(result, ensure_ascii=True, sort_keys=True))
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
        result = state.snapshot()
        emit(result, args.json)
        return 0
    except (BoardError, OSError, ValueError, sqlite3.Error) as exc:
        code = exc.code if isinstance(exc, BoardError) else "OPERATION_FAILED"
        message = str(exc) if isinstance(exc, BoardError) else "Cannot complete operation. Inspect the manifest and preserved run directory."
        if args.json:
            print(json.dumps({"error": code, "message": message}, ensure_ascii=True), file=sys.stderr)
        else:
            print(f"{code}: {message}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted. Inspect preserved work with recover; no acceptance was performed.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
