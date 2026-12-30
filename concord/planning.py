"""Pure manifest validation and read-only repository plan review.

Planning does not import process supervision or create run state.
"""
import hashlib
import json
import re
from pathlib import Path

from .board import BoardError, scopes_for, overlaps, MAX_WORKERS
from .contracts import validate_specs, pins
from .evidence import resolved_path
from .providers import validate_provider_step
from .workspaces import _identifier, _git, _head, _line


def compile_handoffs(plan):
    """Validate cross-worker edges, including implicit local step order."""
    handoffs = plan.get("handoffs", [])
    if not isinstance(handoffs, list) or len(handoffs) > 128:
        raise BoardError("INVALID_HANDOFF", "Use a list of up to 128 handoffs.")
    if not handoffs:
        return {}
    if plan.get("synchronize_checkpoints"):
        raise BoardError("INVALID_HANDOFF", "Choose explicit handoffs or lockstep synchronization, not both.")

    counts = {w["id"]: len(w["steps"]) for w in plan["workers"]}

    def endpoint(value):
        if (not isinstance(value, dict) or set(value) != {"worker", "step"}
                or not isinstance(value["worker"], str) or value["worker"] not in counts
                or type(value["step"]) is not int or not 1 <= value["step"] <= counts[value["worker"]]):
            raise BoardError("INVALID_HANDOFF", "Choose an existing worker and a one-based step number.")
        return value["worker"], value["step"]

    needs = {}
    for edge in handoffs:
        if not isinstance(edge, dict) or not {"from", "to"} <= set(edge) <= {"from", "to", "report_id"}:
            raise BoardError("INVALID_HANDOFF", "Each handoff needs a from checkpoint and a to step.")
        source, target = endpoint(edge["from"]), endpoint(edge["to"])
        report_id = edge.get("report_id")
        if "report_id" in edge and (not isinstance(report_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", report_id)):
            raise BoardError("INVALID_HANDOFF", "Use a report ID of 1–64 letters, digits, underscores or hyphens.")
        if source[0] == target[0]:
            raise BoardError("INVALID_HANDOFF", "Handoffs must cross workers; local steps already run in order.")
        if source in needs.get(target, ()):
            raise BoardError("INVALID_HANDOFF", "Remove the duplicate handoff.")
        needs.setdefault(target, {})[source] = report_id

    remaining = {(name, number): set(needs.get((name, number), ())) |
                 ({(name, number - 1)} if number > 1 else set())
                 for name, count in counts.items() for number in range(1, count + 1)}
    while remaining:
        ready = {node for node, dependencies in remaining.items() if not dependencies}
        if not ready:
            raise BoardError("HANDOFF_CYCLE", "Handoffs and local step order form a cycle; revise the plan before running.")
        remaining = {node: dependencies - ready for node, dependencies in remaining.items() if node not in ready}
    return {target: tuple((*source, report_id) for source, report_id in sorted(sources.items()))
            for target, sources in needs.items()}


def validate_plan(plan):
    if (not isinstance(plan, dict) or not {"repository", "run_id", "workers"} <= set(plan)
            or set(plan) - {"repository", "run_id", "workers", "synchronize_checkpoints", "handoffs", "contracts", "checks"}):
        raise BoardError("INVALID_PLAN", "Provide repository, run_id and workers.")
    if not isinstance(plan["repository"], str) or not plan["repository"] or "\0" in plan["repository"]:
        raise BoardError("INVALID_PLAN", "Provide a repository path.")
    _identifier(plan["run_id"])
    if type(plan.get("synchronize_checkpoints", False)) is not bool:
        raise BoardError("INVALID_PLAN", "synchronize_checkpoints must be true or false.")
    workers = plan["workers"]
    if not isinstance(workers, list) or not 2 <= len(workers) <= MAX_WORKERS:
        raise BoardError("INVALID_PLAN", f"Provide 2 to {MAX_WORKERS} workers.")
    ids, assigned = set(), []
    for w in workers:
        if not isinstance(w, dict) or set(w) != {"id", "scopes", "steps"}:
            raise BoardError("INVALID_PLAN", "Each worker needs id, scopes and steps.")
        name = _identifier(w["id"])
        if name.casefold() in ids:
            raise BoardError("INVALID_PLAN", "Worker IDs must be distinct.")
        ids.add(name.casefold())
        scopes = scopes_for(w["scopes"])
        if any(overlaps(a, b) for a in scopes for b in assigned):
            raise BoardError("CLAIM_CONFLICT", "Worker scopes overlap. Revise the plan before starting.")
        assigned.extend(scopes)
        if not isinstance(w["steps"], list) or not 1 <= len(w["steps"]) <= 32:
            raise BoardError("INVALID_PLAN", "Provide 1 to 32 checkpoint steps per worker.")
        for step in w["steps"]:
            if not isinstance(step, dict) or type(step.get("timeout")) is not int or not 1 <= step["timeout"] <= 3600:
                raise BoardError("INVALID_PLAN", "Each step needs a timeout of 1–3600 seconds.")
            if "provider" in step:
                validate_provider_step(step)
            else:
                if set(step) != {"argv", "timeout"}:
                    raise BoardError("INVALID_PLAN", "Each command step needs argv and timeout.")
                argv = step["argv"]
                if (not isinstance(argv, list) or not 1 <= len(argv) <= 128
                        or any(not isinstance(a, str) or not a or "\0" in a or len(a) > 16000 for a in argv)):
                    raise BoardError("INVALID_PLAN", "Use a nonempty argument array.")
    compile_handoffs(plan)
    if plan.get("synchronize_checkpoints") and len({len(w["steps"]) for w in workers}) != 1:
        raise BoardError("INVALID_PLAN", "Synchronized workers need equal numbers of steps.")
    validate_specs(plan.get("contracts", []), plan.get("checks", []), assigned)
    return plan



def review_plan(plan):
    """Inspect real repository and pinned inputs without creating workspaces."""
    validate_plan(plan)
    repo = resolved_path(plan["repository"])
    if not repo.is_dir():
        raise BoardError("INVALID_REPOSITORY", "Choose an existing Git repository root.")
    if Path(_line(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
        raise BoardError("INVALID_REPOSITORY", "Choose the repository root, not a subdirectory.")
    base = _head(repo)
    branch = _git(repo, "symbolic-ref", "--quiet", "HEAD", allowed=(0, 1))
    source_ref = branch.stdout.decode("utf-8").strip() if branch.returncode == 0 else None
    preview = {
        "repository": str(repo), "base": base, "source_ref": source_ref,
        "contracts": pins(repo, base, plan.get("contracts", [])),
        "checks": pins(repo, base, plan.get("checks", [])),
        "providers": sorted({s["provider"] for w in plan["workers"] for s in w["steps"] if "provider" in s}),
        "maximum_command_seconds": sum(s["timeout"] for w in plan["workers"] for s in w["steps"]),
        "integration_configured": bool(source_ref and plan.get("contracts") and plan.get("checks")),
        "source_dirty": bool(_git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout),
    }
    approved = {"plan": plan, "repository": preview["repository"], "base": base,
                "source_ref": source_ref, "contracts": preview["contracts"], "checks": preview["checks"]}
    preview["fingerprint"] = hashlib.sha256(json.dumps(approved, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return preview

