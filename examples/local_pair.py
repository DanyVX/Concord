"""Prepare and inspect Concord's opt-in local, two-model seating exercise."""
import argparse
import json
import math
from pathlib import Path
import re
import sqlite3
import sys

from concord import Board, BoardError
from concord.checkpoint import Checkpoint
from concord.contracts import blob, digest, load_run
from concord.evidence import strict_json
from concord.inspection import inspect_run
from concord.metrics import run_metrics
from concord.planning import review_plan, compile_handoffs
from concord.workspaces import _git
from examples import seats


def fixture_plan(repo, pins):
    plan = {"repository": str(repo), "run_id": "tickets", "workers": [], "handoffs": [],
            "contracts": [{"path": "venue.json", "version": "v1"}],
            "checks": [{"path": "seats.py", "timeout": 15}]}
    for role, peer in seats.ROLES.items():
        model, sha = pins[role]
        steps = [{"argv": [sys.executable, "-I", "-B", "seats.py", role, stage, str(model), sha],
                  "timeout": 600} for stage in ("brief", "code")]
        plan["workers"].append({"id": role, "scopes": [role], "steps": steps})
        plan["handoffs"].append({"from": {"worker": role, "step": 1}, "report_id": "brief",
                                 "to": {"worker": peer, "step": 2}})
    return plan


def validate_fixture(plan, repo):
    """Match all steps, edges, scopes and pins, including the reviewed Python executable."""
    pins = {}
    for worker in plan["workers"]:
        path, sha = worker["steps"][0]["argv"][-2:]
        require(Path(path).is_absolute() and re.fullmatch("[0-9a-f]{64}", sha))
        pins[worker["id"]] = (path, sha)
    require(set(pins) == set(seats.ROLES) and plan == fixture_plan(repo, pins))


def prepare(root, models, width, first):
    """Create only the fixture and plan. Starting the workers requires separate approval."""
    if root.is_symlink() or root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Choose a fresh directory outside the checkout")
    root = root.resolve()
    repo = root / "source"
    contract = {"width": seats.number("sales", width), "first": seats.number("doors", first)}
    briefs = {"sales": f"A full row has seats numbered 1 through {width}. How many seats fit in one row?",
              "doors": f"The first ticket, for row 1 seat 1, has ID {first}. What is the first ticket ID?"}
    pins = {}
    for role in seats.ROLES:
        model = models[role].resolve(strict=True)
        pins[role] = (model, seats.model_digest(model))
    plan = fixture_plan(repo, pins)
    root.mkdir(mode=0o700)
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    for key, value in (("user.name", "Concord Example"), ("user.email", "tickets@example.invalid"),
                       ("commit.gpgsign", "false")):
        _git(repo, "config", key, value)
    (repo / "seats.py").write_bytes(Path(seats.__file__).read_bytes())
    (repo / "venue.json").write_text(json.dumps(contract) + "\n")
    for role, brief in briefs.items():
        (repo / role).mkdir()
        (repo / role / "brief.txt").write_text(brief + "\n")
        (repo / role / "tickets.py").write_text("# Waiting for implementation\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Pin venue and independent ticket checks")
    (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    return plan


def require(condition):
    if not condition:
        raise ValueError("Incomplete or inconsistent local pair evidence")


def receipt(run, events, event, role, stage, expected_value, model_sha):
    """Reconcile the observed command, its preceding report and the sealed MCP inbox."""
    row = event["payload"]
    step = 0 if stage == "brief" else 1
    require(row["reports"] == 1 and row["provider"] is None and event["seq"] >= 2)
    prior = events[event["seq"] - 2]
    payload = prior["payload"]
    kind = "handoff" if step == 0 else "progress"
    require(prior["worker"] == role and prior["kind"] == kind and payload["request_id"] == stage)
    report = {"kind": kind, "message": payload["message"], "request_id": stage}
    Checkpoint(run / "checkpoints" / role / f"{step}.sqlite3").verify_mcp_report(role, row, report, events)
    stats = strict_json(payload["message"])
    require(type(stats["value"]) is int and stats["value"] == expected_value
            and stats["model_sha256"] == model_sha
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", stats["runtime"])
            and type(stats["inference_ns"]) is int and 0 < stats["inference_ns"] <= 600 * 10**9
            and type(stats["calls"]) is int and 1 <= stats["calls"] <= (1 if step == 0 else 3)
            and type(stats["generated_tokens"]) is int and 0 < stats["generated_tokens"] <= 96 * stats["calls"])
    return stats


def overlap(observed):
    starts, alive = [], []
    for role in seats.ROLES:
        timing = observed[role, 0]["payload"]["timing"]
        a, b, c = (timing[k] for k in ("started", "last_alive", "ended"))
        require(all(type(v) in (int, float) and math.isfinite(v) for v in (a, b, c)) and 0 <= a <= b <= c)
        starts.append(a)
        alive.append(b)
    seconds = min(alive) - max(starts)
    require(seconds > 0)
    return seconds


def verify(root):
    """Read-only review before publication. Missing or changed evidence cannot pass."""
    repo, run = root / "source", root / "run"
    plan = strict_json((root / "plan.json").read_text())
    validate_fixture(plan, repo.resolve())
    preview = review_plan(plan)
    state = inspect_run(run)
    meta = load_run(run, state)
    metrics = run_metrics(run)
    require(meta["plan_fingerprint"] == preview["fingerprint"] and not preview["source_dirty"]
            and preview["source_ref"] == "refs/heads/main" and not preview["providers"]
            and metrics["outcome"] == "ready_for_review" and metrics["processes"] == {"worker": 4, "provider": 0}
            and metrics["integration"]["passed_checks"] == 1
            and metrics["base_commit"] == preview["base"] and not state["supervisor_active"])
    base, candidate = preview["base"], metrics["candidate_commit"]
    require(blob(repo, base, "seats.py") == Path(seats.__file__).read_bytes())
    venue = strict_json(blob(repo, base, "venue.json").decode())
    facts = {"sales": seats.number("sales", venue["width"]), "doors": seats.number("doors", venue["first"])}
    board = Board(run / "board.sqlite3", read_only=True)
    page = board.read_updates(after=0, limit=100)
    events = page["events"]
    require(not page["has_more"] and all(e["seq"] == i for i, e in enumerate(events, 1)))
    observed = {(e["worker"], e["payload"]["checkpoint"]): e for e in events
                if e["kind"] == "checkpoint_observed"}
    require(set(observed) == {(role, i) for role in seats.ROLES for i in (0, 1)})
    deliveries = board.delivery_evidence(state["workers"], compile_handoffs(plan))
    require(len(deliveries) == 2)
    for name, i, row, required in deliveries:
        require(i == 1 and seats.peer_value(name, required) == facts[seats.ROLES[name]])
        Checkpoint(run / "checkpoints" / name / "1.sqlite3").verify_delivery(name, row, required)
    commits = {w["id"]: w["commit_sha"] for w in state["workers"]}
    require(set(commits) == set(seats.ROLES) and len(set(commits.values())) == 2)
    results = {}
    for worker in plan["workers"]:
        role = worker["id"]
        peer = seats.ROLES[role]
        model_sha = worker["steps"][0]["argv"][-1]
        brief = receipt(run, events, observed[role, 0], role, "brief", facts[role], model_sha)
        code = receipt(run, events, observed[role, 1], role, "code", facts[peer], model_sha)
        require(brief["runtime"] == code["runtime"])
        path = f"{role}/tickets.py"
        audit = board.submission_evidence(role, base, commits[role])
        content = blob(repo, commits[role], path)
        require(audit["changed_paths"] == [path] and digest(content) == code["code_sha256"]
                and content == blob(repo, candidate, path))
        results[role] = {"commit": commits[role], "model_sha256": model_sha,
                         "sent": brief["value"], "received": code["value"],
                         "code_attempts": code["calls"], "code_sha256": digest(content),
                         "reported_llama_cpp_python": brief["runtime"],
                         "reported_inference_seconds": (brief["inference_ns"] + code["inference_ns"]) / 1e9,
                         "reported_tokens": brief["generated_tokens"] + code["generated_tokens"]}
    return {"workers": results, "brief_process_overlap_seconds": overlap(observed),
            "sealed_mcp_exchanges": 4, "source_main": base, "source_unchanged": True,
            "checked_commit": candidate, "provider_processes": 0, "accepted": False,
            "supervision_seconds": metrics["timing"]["supervision_seconds"],
            "plan_fingerprint": preview["fingerprint"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="mode", required=True)
    create = commands.add_parser("prepare", allow_abbrev=False)
    create.add_argument("root", type=Path)
    create.add_argument("--sales-model", type=Path, required=True)
    create.add_argument("--doors-model", type=Path, required=True)
    create.add_argument("--width", type=int, default=12)
    create.add_argument("--first", type=int, default=101)
    commands.add_parser("verify", allow_abbrev=False).add_argument("root", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "prepare":
            plan = prepare(args.root, {"sales": args.sales_model, "doors": args.doors_model},
                           args.width, args.first)
            result = {"started": False, "plan_fingerprint": review_plan(plan)["fingerprint"]}
        else:
            result = verify(args.root)
        print(json.dumps(result, indent=2))
    except (BoardError, OSError, KeyError, IndexError, TypeError, ValueError, sqlite3.Error) as exc:
        print(f"{getattr(exc, 'code', type(exc).__name__)}: Check the model paths, "
              "fixture and run status. Preserve existing files.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
