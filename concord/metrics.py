"""Allowlisted observations of a single local run. No external collection."""
from datetime import datetime, timezone
import math
import re
import sqlite3

from .diagnostics import MESSAGES


def _valid_time(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value < 253402300799


def _controls(db, state):
    """Count only a complete, contiguous history in the runtime read transaction."""
    unknown = dict.fromkeys(("total", "pause", "resume", "stop"))
    if "request_count" not in state:
        return {**unknown, "state": "legacy"}
    counts = {"total": 0, "pause": 0, "resume": 0, "stop": 0}
    intent = "run"
    try:
        for seq, action, stamp in db.execute("SELECT seq, action, requested FROM control_request ORDER BY seq"):
            if (type(seq) is not int or seq != counts["total"] + 1 or intent == "stop"
                    or action not in {"pause", "resume", "stop"} or not _valid_time(stamp)):
                return {**unknown, "state": "unavailable"}
            intent = "run" if action == "resume" else action
            counts[action] += 1
            counts["total"] += 1
    except sqlite3.DatabaseError:
        return {**unknown, "state": "unavailable"}
    if (type(state["request_count"]) is not int or state["request_count"] != counts["total"]
            or intent != state["intent"]):
        return {**unknown, "state": "unavailable"}
    return {**counts, "state": "recorded"}


def measurements(db, state, workers):
    """Never infer a start time or intervention count from a last update."""
    started, duration = state.get("started"), state.get("duration")
    launches, providers = state.get("launches"), state.get("provider_launches")
    if (type(launches) is not int or type(providers) is not int or not 0 <= providers <= launches
            or not sum(w["step"] for w in workers) <= launches <= sum(w["total"] for w in workers)):
        launches = providers = None
    return {
        "controls": _controls(db, state),
        "processes": {"worker": launches, "provider": providers},
        "timing": {
            "started_at": datetime.fromtimestamp(started, timezone.utc).isoformat() if _valid_time(started) else None,
            "supervision_seconds": round(duration, 6) if state["state"] == "finished" and _valid_time(duration) else None,
            "observed_worker_seconds": round(sum(w["elapsed"] for w in workers), 6),
        },
    }


def _public_code(code):
    if code is None or code in MESSAGES or re.fullmatch(r"PROCESS_EXIT_-?[0-9]{1,3}", code):
        return code
    return "UNKNOWN"


def _outcome(data):
    run, workers, integration = data["run"], data["workers"], data["integration"]
    if run["state"] == "recovery_required" or any(w["state"] == "recovery_required" for w in workers):
        return "recovery_required"
    if run["state"] != "finished":
        return "in_progress"
    if run["intent"] == "stop":
        return "stopped"
    if any(w["state"] != "scope_checked" for w in workers):
        return "worker_failed"
    if integration.get("failure"):
        return "integration_failed"
    return {"not_started": "scope_checked", "recorded_checks_passed": "ready_for_review",
            "published_for_review": "published_for_review"}.get(integration["state"], "unverified")


def run_metrics(root):
    """Project only public fields. Never export the run directory or raw status."""
    from .inspection import inspect_run
    data = inspect_run(root, include_metrics=True)
    measured = data["measurements"]
    if data["run"]["state"] == "recovery_required":
        # A process can be launched just before an unobserved supervisor loss.
        measured["processes"] = {"worker": None, "provider": None}
    integration = data["integration"]
    phase = integration["state"]
    verified = phase in {"recorded_checks_passed", "published_for_review"}
    return {
        "schema_version": 1, "provenance": "local_run_observations",
        "observed_at": data["observed_at"], "run_state": data["run"]["state"],
        "outcome": _outcome(data), "accepted": False,
        "base_commit": data["run"]["base"],
        "candidate_commit": integration["commit"] if verified else None,
        "workers": [
            {"position": i, "state": w["state"], "code": _public_code(w["code"]),
             "completed_steps": w["step"], "planned_steps": w["total"],
             "observed_seconds": round(w["elapsed"], 6)}
            for i, w in enumerate(data["workers"], start=1)
        ],
        "integration": {
            "state": phase, "code": _public_code(integration.get("failure", integration).get("code")),
            "passed_checks": integration.get("recorded_checks") if verified else None,
            "review_published": phase == "published_for_review" if verified else None,
        },
        **measured,
        "usage": {"api_calls": None, "tokens": None, "cost": None, "human_seconds": None, "repair_seconds": None},
    }


def print_metrics(summary):
    def show(value):
        return "unknown" if value is None else str(value)

    print(f"Run outcome: {summary['outcome']} | state: {summary['run_state']}")
    print("Base: " + summary["base_commit"])
    if summary["candidate_commit"]:
        print("Checked candidate: " + summary["candidate_commit"])
    print("Integration: " + summary["integration"]["state"])
    if summary["integration"]["code"]:
        print("  Reason: " + summary["integration"]["code"])
    for worker in summary["workers"]:
        print(f"Worker {worker['position']}: {worker['state']} | steps {worker['completed_steps']}/{worker['planned_steps']}"
              f" | observed seconds {worker['observed_seconds']}" + (f" | {worker['code']}" if worker["code"] else ""))
    timing, controls, processes = summary["timing"], summary["controls"], summary["processes"]
    print("Supervision seconds: " + show(timing["supervision_seconds"]))
    print("Worker processes started: " + show(processes["worker"]) + " | provider processes: " + show(processes["provider"]))
    print("Control requests (" + controls["state"] + "): " +
          " | ".join(f"{k} {show(controls[k])}" for k in ("pause", "resume", "stop")))
    print("API calls, tokens, cost, human and repair time: unknown. No human acceptance recorded.")
