"""Exercise the installed CLI on fixed disposable fixtures, never user repositories."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def cli(*args, expect=0):
    completed = subprocess.run(
        [sys.executable, "-I", "-m", "concord", *map(str, args), "--json"],
        capture_output=True, text=True, timeout=90,
    )
    require(completed.returncode == expect,
            f"{args[0]}: expected exit {expect}, got {completed.returncode}")
    return json.loads(completed.stderr if expect == 2 else completed.stdout)


def git(repo, *args, expect=0):
    completed = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20
    )
    require(completed.returncode == expect, f"Git check failed: {args[0]}")
    return completed.stdout.strip()


SCENARIOS = ("compatible", "incompatible", "handoff", "failed-worker")


def fail_producer(manifest):
    """Replace one generated command before review to exercise inspection-only recovery."""
    plan = json.loads(manifest.read_text(encoding="utf-8"))
    backend = next(worker for worker in plan["workers"] if worker["id"] == "backend")
    backend["steps"][0]["argv"] = [
        sys.executable, "-I", "-c",
        "from pathlib import Path\nimport os\nfrom concord.checkpoint import Checkpoint\n"
        "Path('backend/format.txt').write_text('unfinished\\n')\n"
        "Checkpoint(os.environ['CONCORD_CHECKPOINT']).report('handoff', 'v1', 'api-format')\n"
        "raise SystemExit(7)\n",
    ]
    manifest.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")


def verify_recovery(run):
    recovered = cli("recover", run)
    workers = {worker["id"]: worker for worker in recovered["workers"]}
    require(workers["backend"]["code"] == "PROCESS_EXIT_7"
            and workers["frontend"]["code"] == "HANDOFF_FAILED"
            and workers["docs"]["state"] == "scope_checked", "Incorrect failure propagation")
    original = Path(workers["backend"]["workspace"]) / "backend/format.txt"
    require(original.read_text() == "unfinished\n", "Incomplete producer work lost")
    blocked = cli("integrate", run, "--approve-checks", expect=2)
    require(blocked["error"] == "SUBMISSION_MISSING" and not (run / "integration").exists(),
            "Failed run reached integration")


def walkthrough(root, scenario):
    require(scenario in SCENARIOS, "Unknown scenario")
    coupled = scenario in ("handoff", "failed-worker")
    failed = scenario == "failed-worker"
    incompatible = scenario == "incompatible"
    flags = []
    if coupled:
        flags.append("--handoff")
    if incompatible:
        flags.append("--incompatible")
    demo = cli("demo", "--root", root, *flags)
    require(demo["provider_calls"] == 0 and not demo["started"], "Unexpected demo start")
    repo = Path(demo["source"])
    run = Path(demo["run_dir"])
    base = demo["base"]
    require(git(repo, "rev-parse", "refs/heads/main") == base, "Incorrect fixture base")
    if failed:
        fail_producer(Path(demo["manifest"]))
    review = cli("plan", demo["manifest"])
    require(not review["review"]["providers"], "Unexpected provider in local demo")
    fingerprint = review["review"]["fingerprint"]
    # Approval is scripted ONLY for this generated disposable manifest.
    observed = cli("run", demo["manifest"], "--run-dir", run,
                   "--expect-plan", fingerprint, "--approve", expect=1 if failed else 0)
    expected_workers = 3 if coupled else 2
    require(len(observed["workers"]) == expected_workers, "Incorrect worker count")
    if not failed:
        require(all(w["state"] == "scope_checked" for w in observed["workers"]), "Scope check failed")
    activity = cli("activity", run, "--limit", "100")
    reports = sum(event["kind"] == "handoff" for event in activity["events"])
    require(not activity["has_more"] and reports == int(scenario == "handoff"), "Unexpected handoff history")
    ref = "refs/heads/concord-review/demo"
    recovery_verified = wrong_commit_rejected = None
    if failed:
        verify_recovery(run)
        recovery_verified = True
        status = cli("status", run)
        git(repo, "show-ref", "--verify", "--quiet", ref, expect=1)
        candidate, published, outcome = None, False, "worker failure preserved"
        expected_outcome = "worker_failed"
    elif incompatible:
        failure = cli("integrate", run, "--approve-checks", expect=2)
        require(failure["error"] == "CHECK_FAILED", "Wrong rejection reason")
        status = cli("status", run)
        require(status["integration"]["failure"]["code"] == "CHECK_FAILED",
                "Missing recorded rejection evidence")
        git(repo, "show-ref", "--verify", "--quiet", ref, expect=1)
        candidate, published, outcome = None, False, "expected rejection"
        expected_outcome = "integration_failed"
    else:
        checked = cli("integrate", run, "--approve-checks")
        candidate = checked["commit"]
        require(checked["state"] == "awaiting_approval" and not checked["published"]
                and not checked["accepted"] and bool(checked["checks"]),
                "Candidate was not checked and awaiting approval")
        git(repo, "show-ref", "--verify", "--quiet", ref, expect=1)
        ready = cli("metrics", run)
        require(ready["outcome"] == "ready_for_review" and ready["candidate_commit"] == candidate,
                "Metrics did not identify the checked candidate")
        for worker in observed["workers"]:
            require(git(repo, "show", candidate + ":" + worker["id"] + "/format.txt") == "v1",
                    "Unexpected candidate contents")
        stale = cli("publish", run, "--commit", base, "--approve", expect=2)
        require(stale["error"] == "APPROVAL_MISMATCH", "A different commit was accepted for review")
        git(repo, "show-ref", "--verify", "--quiet", ref, expect=1)
        wrong_commit_rejected = True
        result = cli("publish", run, "--commit", candidate, "--approve")
        require(result["published"] and not result["accepted"]
                and result["commit"] == candidate and result["review_ref"] == ref,
                "Incorrect review publication")
        require(git(repo, "rev-parse", ref) == candidate, "Review ref mismatch")
        status = cli("status", run)
        require(status["integration"]["state"] == "published_for_review",
                "Incorrect recorded publication state")
        published, outcome = True, "review branch created"
        expected_outcome = "published_for_review"
    metrics = cli("metrics", run)
    require(metrics["outcome"] == expected_outcome and not metrics["accepted"]
            and metrics["base_commit"] == base and metrics["candidate_commit"] == candidate
            and metrics["integration"]["state"] == status["integration"]["state"]
            and metrics["processes"] == {"worker": expected_workers - int(failed), "provider": 0}
            and metrics["controls"]["total"] == 0 and metrics["timing"]["supervision_seconds"] > 0
            and all(item is None for item in metrics["usage"].values()), "Run metrics disagree with fixture")
    require(git(repo, "rev-parse", "refs/heads/main") == base, "Fixture main changed")
    require(git(repo, "status", "--porcelain") == "", "Fixture source changed")
    return {
        "provenance": "scripted_disposable_demo", "scenario": scenario,
        "plan_fingerprint": fingerprint, "fixture_base": base,
        "worker_states": {w["id"]: w["state"] for w in observed["workers"]},
        "integration_state": status["integration"]["state"],
        "outcome": outcome, "candidate_commit": candidate,
        "review_published_locally": published, "fixture_main_unchanged": True,
        "metric_outcome": metrics["outcome"], "worker_processes": metrics["processes"]["worker"],
        "handoff_reports": reports, "recovery_verified": recovery_verified, "wrong_commit_rejected": wrong_commit_rejected,
        "provider_calls": 0, "human_acceptance": False,
        "real_agent_validation": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--scenario", choices=SCENARIOS, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    require(not args.evidence.exists(), "Choose a new evidence file")
    evidence = walkthrough(args.root, args.scenario)
    with args.evidence.open("x", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(f"## {args.scenario.capitalize()} scripted demo")
    print(f"Outcome: {evidence['outcome']}.")
    print(f"Metrics: {evidence['metric_outcome']}. Worker launches: {evidence['worker_processes']}.")
    print(f"Integration state: {evidence['integration_state']}.")
    print("Fixture main unchanged. Provider calls: 0. Human acceptance: not performed.")
    print("Approvals are scripted for a disposable fixture only, not an external project.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
