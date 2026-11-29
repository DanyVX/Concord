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
    return json.loads(completed.stdout if expect == 0 else completed.stderr)


def git(repo, *args, expect=0):
    completed = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20
    )
    require(completed.returncode == expect, f"Git check failed: {args[0]}")
    return completed.stdout.strip()


def walkthrough(root, scenario):
    incompatible = scenario == "incompatible"
    demo = cli("demo", "--root", root, *(["--incompatible"] if incompatible else []))
    require(demo["provider_calls"] == 0 and not demo["started"], "Unexpected demo start")
    repo = Path(demo["source"])
    run = Path(demo["run_dir"])
    base = demo["base"]
    require(git(repo, "rev-parse", "refs/heads/main") == base, "Incorrect fixture base")
    review = cli("plan", demo["manifest"])
    fingerprint = review["review"]["fingerprint"]
    # Approval is scripted ONLY for this generated disposable manifest.
    observed = cli("run", demo["manifest"], "--run-dir", run,
                   "--expect-plan", fingerprint, "--approve")
    require(len(observed["workers"]) == 2 and
            all(w["state"] == "scope_checked" for w in observed["workers"]),
            "Workers did not both pass scope checks")
    ref = "refs/heads/concord-review/demo"
    if incompatible:
        failure = cli("integrate", run, "--approve-checks", expect=2)
        require(failure["error"] == "CHECK_FAILED", "Wrong rejection reason")
        status = cli("status", run)
        require(status["integration"]["failure"]["code"] == "CHECK_FAILED",
                "Missing recorded rejection evidence")
        git(repo, "show-ref", "--verify", "--quiet", ref, expect=1)
        candidate, published, outcome = None, False, "expected rejection"
    else:
        checked = cli("integrate", run, "--approve-checks")
        candidate = checked["commit"]
        require(checked["state"] == "awaiting_approval" and not checked["published"]
                and not checked["accepted"] and bool(checked["checks"]),
                "Candidate was not checked and awaiting approval")
        git(repo, "show-ref", "--verify", "--quiet", ref, expect=1)
        result = cli("publish", run, "--commit", candidate, "--approve")
        require(result["published"] and not result["accepted"]
                and result["commit"] == candidate and result["review_ref"] == ref,
                "Incorrect review publication")
        require(git(repo, "rev-parse", ref) == candidate, "Review ref mismatch")
        status = cli("status", run)
        require(status["integration"]["state"] == "published_for_review",
                "Incorrect recorded publication state")
        published, outcome = True, "review branch created"
    require(git(repo, "rev-parse", "refs/heads/main") == base, "Fixture main changed")
    require(git(repo, "status", "--porcelain") == "", "Fixture source changed")
    return {
        "provenance": "scripted_disposable_demo", "scenario": scenario,
        "plan_fingerprint": fingerprint, "fixture_base": base,
        "worker_states": {w["id"]: w["state"] for w in observed["workers"]},
        "integration_state": status["integration"]["state"],
        "outcome": outcome, "candidate_commit": candidate,
        "review_published_locally": published, "fixture_main_unchanged": True,
        "provider_calls": 0, "human_acceptance": False,
        "real_agent_validation": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--scenario", choices=["compatible", "incompatible"], required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    require(not args.evidence.exists(), "Choose a new evidence file")
    evidence = walkthrough(args.root, args.scenario)
    with args.evidence.open("x", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(f"## {args.scenario.capitalize()} scripted demo")
    print(f"Outcome: {evidence['outcome']}. Both workers passed scope checks.")
    print(f"Integration state: {evidence['integration_state']}.")
    print("Fixture main unchanged. Provider calls: 0. Human acceptance: not performed.")
    print("Approvals are scripted for a disposable fixture only, not an external project.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
