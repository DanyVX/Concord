"""Pure manifest validation and read-only repository plan review.

Planning does not import process supervision or create run state.
"""
import hashlib
import json
from pathlib import Path

from .board import BoardError, scopes_for, overlaps
from .contracts import validate_specs, pins
from .providers import validate_provider_step
from .workspaces import _identifier, _git, _head, _line


def validate_plan(plan):
    if (not isinstance(plan, dict) or not {"repository", "run_id", "workers"} <= set(plan)
            or set(plan) - {"repository", "run_id", "workers", "synchronize_checkpoints", "contracts", "checks"}):
        raise BoardError("INVALID_PLAN", "Provide repository, run_id and two workers.")
    if not isinstance(plan["repository"], str) or not plan["repository"]:
        raise BoardError("INVALID_PLAN", "Provide a repository path.")
    _identifier(plan["run_id"])
    if type(plan.get("synchronize_checkpoints", False)) is not bool:
        raise BoardError("INVALID_PLAN", "synchronize_checkpoints must be true or false.")
    workers = plan["workers"]
    if not isinstance(workers, list) or len(workers) != 2:
        raise BoardError("INVALID_PLAN", "Exactly two workers are supported.")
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
    if plan.get("synchronize_checkpoints") and len({len(w["steps"]) for w in workers}) != 1:
        raise BoardError("INVALID_PLAN", "Synchronized workers need equal numbers of steps.")
    validate_specs(plan.get("contracts", []), plan.get("checks", []), assigned)
    return plan



def review_plan(plan):
    """Inspect real repository and pinned inputs without creating workspaces."""
    validate_plan(plan)
    repo = Path(plan["repository"]).resolve()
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

