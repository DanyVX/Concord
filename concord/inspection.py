"""Read-only human-facing views. Reports are not proof of completed work."""
from contextlib import closing
from datetime import datetime, timezone
import json
import re
from pathlib import Path
import sqlite3

from .board import BoardError, REPORT_TYPES
from .diagnostics import explain
from .planning import review_plan  # legacy review_plan import remains supported
from .workspaces import SHA, _git, _head, _line


def activity(root, after=0, limit=20, *, details=False):
    if type(after) is not int or not 0 <= after <= 2**63-1 or type(limit) is not int or not 1 <= limit <= 100:
        raise BoardError("INVALID_CURSOR", "Use a nonnegative cursor and a limit from 1 to 100.")
    path = Path(root).resolve() / "board.sqlite3"
    if not path.is_file():
        raise BoardError("BOARD_MISSING", "No board is available yet. Inspect run status; no database was created.")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        revision = db.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0]
        if after > revision:
            raise BoardError("INVALID_CURSOR", "Cursor exceeds the board revision. Refresh from zero.")
        rows = db.execute("SELECT seq,worker,kind,payload,recorded_at FROM events WHERE seq>? ORDER BY seq LIMIT ?", (after,limit))
        events=[]
        for row in rows:
            entry = dict(row)
            payload=json.loads(entry.pop("payload"))
            entry["trust"] = "unverified_agent_report" if entry["kind"] in REPORT_TYPES else "recorded_board_event"
            if details:
                entry["payload"]=payload
            events.append(entry)
        cursor=events[-1]["seq"] if events else after
        return {"events":events,"cursor":cursor,"revision":revision,"has_more":cursor<revision,
                "details":details,"accepted":False}


def integration_view(root, meta):
    target = root / "integration"
    result = root / "integration-result.json"
    if not result.exists():
        failure_path = root/"integration-failure.json"
        if failure_path.is_file():
            try:
                failure=json.loads(failure_path.read_text(encoding="utf-8"))
                code=failure["code"]
                if (failure["base"]!=meta["base"] or not isinstance(code,str) or not re.fullmatch(r"[A-Z0-9_-]{1,80}",code)
                        or failure["stage"] not in {"prepare_worktree","merge","candidate_validation","acceptance_check","revalidation","record_evidence"}
                        or failure["check"] not in [None]+[p["path"] for p in meta["checks"]]
                        or (failure["commit"] is not None and not SHA.fullmatch(failure["commit"]))):
                    raise ValueError("invalid failure record")
                return {"state":"attempt_unverified","commit":failure["commit"],"review_ref":None,"accepted":False,
                        "failure":{"code":code,"stage":failure["stage"],"check":failure["check"],**explain(code)}}
            except (OSError,ValueError,KeyError,TypeError):
                return {"state":"evidence_unavailable","commit":None,"review_ref":None,"accepted":False}
        return {"state":"attempt_unverified" if target.exists() else "not_started",
                "commit":None,"review_ref":None,"accepted":False}
    try:
        evidence=json.loads(result.read_text(encoding="utf-8"))
        sha=evidence["commit"]
        if not SHA.fullmatch(sha) or evidence["base"]!=meta["base"] or evidence["state"]!="awaiting_approval":
            raise ValueError("invalid evidence")
        repo=meta["repository"]
        ref="refs/heads/concord-review/"+meta["run_id"]
        existing=_git(repo,"show-ref","--verify","--quiet",ref,allowed=(0,1))
        published=existing.returncode==0 and _line(repo,"rev-parse","--verify",ref)==sha
        state="published_for_review" if published else "recorded_checks_passed"
        if existing.returncode==0 and not published:
            state="review_ref_changed"
        elif not published:
            try:
                if _head(target)!=sha or _git(target,"status","--porcelain=v1","-z","--untracked-files=all").stdout:
                    state="candidate_changed"
                elif _head(repo)!=meta["base"] or _line(repo,"symbolic-ref","HEAD")!=meta["source_ref"]:
                    state="source_changed"
            except (BoardError,OSError):
                state="evidence_unavailable"
        return {"state":state,"commit":sha,"review_ref":ref if published else None,
                "recorded_checks":len(evidence["checks"]),"accepted":False}
    except (OSError,ValueError,KeyError,TypeError,BoardError):
        return {"state":"evidence_unavailable","commit":None,"review_ref":None,"accepted":False}


def inspect_run(root):
    from .supervisor import RunState
    root=Path(root).resolve()
    data=RunState(root).snapshot()
    data["observed_at"]=datetime.now(timezone.utc).isoformat()
    for worker in data["workers"]:
        worker["diagnostic"]=explain(worker["code"])
    try:
        meta=json.loads((root/"run.json").read_text(encoding="utf-8"))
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
        data["integration"]=integration_view(root,meta)
    except (OSError,ValueError,KeyError,TypeError):
        data.update(contracts=[],checks=[],integration={"state":"evidence_unavailable","accepted":False})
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
    elif any(w["state"]!="scope_checked" for w in data["workers"]):
        action="Inspect failed workers and preserved files. Start a new reviewed run for retries."
    elif phase=="published_for_review":
        action="Inspect the review branch; merging remains a separate human decision."
    elif phase=="recorded_checks_passed":
        action="Review the exact checked commit and use publish with explicit approval; publication revalidates evidence."
    elif phase=="not_started" and data["contracts"] and data["checks"]:
        action="Use integrate --approve-checks after reviewing pinned check scripts."
    elif phase=="not_started":
        action="Scope checks passed, but integration requires a new plan with contract and check pins."
    elif data["integration"].get("failure"):
        action=data["integration"]["failure"]["next_action"]+" Concord performs no automatic retry, cleanup or approval."
    else:
        action="Inspect preserved integration evidence; no automatic retry, cleanup or approval."
    data["next_action"]=action
    return data
