"""Read-only human-facing views. Reports are not proof of completed work."""
from contextlib import closing
from datetime import datetime, timezone
import re
from pathlib import Path
import sqlite3

from .board import BoardError, REPORT_TYPES
from .contracts import load_run
from .diagnostics import explain
from .evidence import read_evidence, strict_json
from .integration import checked_result, context, source_current, verify_review_tree
from .planning import review_plan as review_plan  # legacy public import
from .workspaces import IDENT, SHA, _git, _line


def activity(root, after=0, limit=20, *, details=False):
    if type(after) is not int or not 0 <= after <= 2**63-1 or type(limit) is not int or not 1 <= limit <= 100:
        raise BoardError("INVALID_CURSOR", "Use a nonnegative cursor and a limit from 1 to 100.")
    path = Path(root).resolve() / "board.sqlite3"
    if path.is_symlink() or not path.is_file():
        raise BoardError("BOARD_MISSING", "No board is available yet. Inspect run status; no database was created.")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        revision = db.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0]
        if after > revision:
            raise BoardError("INVALID_CURSOR", "Cursor exceeds the board revision. Refresh from zero.")
        columns = "seq, worker, kind, recorded_at" + (", payload" if details else "")
        rows = db.execute(f"SELECT {columns} FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after, limit))
        events = []
        kinds = REPORT_TYPES | {"registered", "claimed", "released", "checkpoint_observed", "submission_scope_checked"}
        for row in rows:
            entry = dict(row)
            if (entry["kind"] not in kinds or not isinstance(entry["worker"], str)
                    or not IDENT.fullmatch(entry["worker"]) or not isinstance(entry["recorded_at"], str)
                    or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", entry["recorded_at"])):
                raise BoardError("INVALID_EVIDENCE", "Board event metadata is inconsistent. Preserve the run for inspection.")
            entry["trust"] = "unverified_agent_report" if entry["kind"] in REPORT_TYPES else "recorded_board_event"
            if details:
                try:
                    entry["payload"] = strict_json(entry["payload"])
                    if not isinstance(entry["payload"], dict):
                        raise ValueError("Expected event payload")
                except (TypeError, ValueError) as exc:
                    raise BoardError("INVALID_EVIDENCE", "Cannot read this board event. Preserve the run for inspection.") from exc
            events.append(entry)
        cursor=events[-1]["seq"] if events else after
        return {"events":events,"cursor":cursor,"revision":revision,"has_more":cursor<revision,
                "details":details,"accepted":False}


def integration_view(root, meta, state):
    target = root / "integration"
    result = root / "integration-result.json"
    if not result.exists() and not result.is_symlink():
        failure_path = root/"integration-failure.json"
        if failure_path.exists() or failure_path.is_symlink():
            try:
                failure = read_evidence(failure_path)
                code=failure["code"]
                if (failure.get("accepted") is not False or failure.get("published") is not False
                        or failure["base"]!=meta["base"] or not isinstance(code,str) or not re.fullmatch(r"[A-Z0-9_-]{1,80}",code)
                        or failure["stage"] not in {"prepare_worktree","merge","candidate_validation","acceptance_check","revalidation","record_evidence"}
                        or failure["check"] not in [None]+[p["path"] for p in meta["checks"]]
                        or (failure["commit"] is not None and not SHA.fullmatch(failure["commit"]))):
                    raise ValueError("invalid failure record")
                return {"state":"attempt_unverified","commit":failure["commit"],"review_ref":None,"accepted":False,
                        "failure":{"code":code,"stage":failure["stage"],"check":failure["check"],**explain(code)}}
            except (BoardError, OSError, ValueError, KeyError, TypeError):
                return {"state":"evidence_unavailable","commit":None,"review_ref":None,"accepted":False}
        if any(p.exists() or p.is_symlink() for p in (target, root / "acceptance")):
            return {"state": "attempt_unverified", "commit": None, "review_ref": None, "accepted": False}
        if (state["run"]["state"] != "finished" or state["supervisor_active"]
                or not meta["contracts"] or not meta["checks"] or not meta["source_ref"]
                or any(w["state"] != "scope_checked" for w in state["workers"])):
            return {"state": "not_started", "commit": None, "review_ref": None, "accepted": False}
    try:
        current, manager, candidates = context(root, state=state)
        if current != meta:
            raise BoardError("RUN_MISMATCH", "Run records changed during inspection.")
        if not result.exists() and not result.is_symlink():
            source_current(meta, manager.repository)
            return {"state": "not_started", "commit": None, "review_ref": None, "accepted": False}
        evidence = checked_result(root, meta, manager, candidates)
        sha = evidence["commit"]
        ref = "refs/heads/concord-review/" + meta["run_id"]
        existing = _git(manager.repository, "show-ref", "--verify", "--quiet", ref, allowed=(0, 1))
        if existing.returncode == 0:
            published = _line(manager.repository, "rev-parse", "--verify", ref) == sha
            phase = "published_for_review" if published else "review_ref_changed"
        else:
            published = False
            source_current(meta, manager.repository)
            verify_review_tree(root, meta, manager, sha)
            phase = "recorded_checks_passed"
        return {"state": phase, "commit": sha, "review_ref": ref if published else None,
                "recorded_checks": len(evidence["checks"]), "accepted": False}
    except BoardError as exc:
        if exc.code in {"SOURCE_MOVED", "SOURCE_DETACHED"}:
            phase = "source_changed"
        elif exc.code in {"DIRTY_WORKSPACE", "CANDIDATE_CHANGED", "HIDDEN_INDEX_STATE",
                          "IGNORED_ARTIFACTS", "CHECK_COPY_CHANGED", "WORKSPACE_CHANGED"}:
            phase = "candidate_changed"
        else:
            phase = "evidence_unavailable"
        return {"state": phase, "commit": None, "review_ref": None, "accepted": False,
                "code": exc.code, "diagnostic": explain(exc.code)}


def inspect_run(root, *, include_metrics=False):
    from .supervisor import RunState
    root=Path(root).resolve()
    data = RunState(root).snapshot(include_metrics=include_metrics)
    data["observed_at"]=datetime.now(timezone.utc).isoformat()
    for worker in data["workers"]:
        worker["diagnostic"]=explain(worker["code"])
    try:
        meta = load_run(root, data)
        data["contracts"]=meta["contracts"]
        data["checks"]=meta["checks"]
        if meta.get("handoffs"):
            completed = {worker["id"]: worker["step"] for worker in data["workers"]}
            for worker in data["workers"]:
                if worker["state"] != "waiting_for_peer" and worker["code"] != "HANDOFF_FAILED":
                    continue
                worker["waiting_on"] = [
                    {**edge["from"], **({"report_id": edge["report_id"]} if "report_id" in edge else {})}
                    for edge in meta["handoffs"]
                    if edge["to"] == {"worker": worker["id"], "step": worker["step"] + 1}
                    and completed[edge["from"]["worker"]] < edge["from"]["step"]
                ]
        data["integration"] = integration_view(root, meta, data)
    except (BoardError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        code = exc.code if isinstance(exc, BoardError) else "INVALID_EVIDENCE"
        data.update(contracts=[], checks=[], integration={
            "state": "evidence_unavailable", "accepted": False, "code": code, "diagnostic": explain(code),
        })
    state=data["run"]["state"]
    phase=data["integration"]["state"]
    if state=="recovery_required":
        action="Inspect preserved work and confirm process termination manually; never reuse recorded PIDs."
    elif state=="pause_requested":
        action="Wait for current commands to reach checkpoints, or use stop for emergency termination."
    elif state=="paused":
        action="Use resume to allow new commands, or stop to close this run."
    elif state!="finished":
        action="Use status or activity to monitor. Pause at checkpoints; stop interrupts writes."
    elif data["run"]["intent"] == "stop":
        action = explain("RUN_STOPPED")["next_action"]
    elif any(w["state"]!="scope_checked" for w in data["workers"]):
        action="Inspect failed workers and preserved files. Start a new reviewed run for retries."
    elif phase=="published_for_review":
        action="Inspect the review branch; merging remains a separate human decision."
    elif phase=="recorded_checks_passed":
        action="Review the exact checked commit and use publish with explicit approval; publication revalidates evidence."
    elif phase == "not_started" and meta["source_ref"] is None:
        action = "Integration requires a source branch. Preserve this run and review a new plan from a branch."
    elif phase=="not_started" and data["contracts"] and data["checks"]:
        action="Use integrate --approve-checks after reviewing pinned check scripts."
    elif phase=="not_started":
        action="Scope checks passed, but integration requires a new plan with contract and check pins."
    elif data["integration"].get("diagnostic"):
        action = data["integration"]["diagnostic"]["next_action"]
    elif data["integration"].get("failure"):
        action=data["integration"]["failure"]["next_action"]+" Concord performs no automatic retry, cleanup or approval."
    else:
        action="Inspect preserved integration evidence; no automatic retry, cleanup or approval."
    data["next_action"]=action
    return data
