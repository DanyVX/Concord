# Concord CLI walkthrough

## Browser-only demonstration

Open [Try Concord — scripted demo](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml). Inspect a completed run's summary and JSON artifacts, or use **Run workflow** on `main` if you have write access. Both compatible and incompatible fixtures execute; expected rejection is a passing demonstration, not accepted code. No user repository, arbitrary command or provider credential is accepted. Scripted approvals are fixture-only. The runner is disposable and artifacts expire after 14 days. For a real project, use the CLI and review each approval yourself.

## Local walkthrough

Supported on Linux with Git and tested on Python 3.11 and 3.12. Use a virtual environment. Concord coordinates trusted cooperative workers; it is not a sandbox.

```sh
python -m pip install .
concord demo --root /tmp/concord-demo-new
concord plan /tmp/concord-demo-new/plan.json
```

The demo only creates a disposable repository and manifest. No worker or provider runs until separately approved. Review the plan, including the committed base, scopes, commands, timeout totals, contract/check pins and fingerprint. Copy the displayed fingerprint:

```sh
concord run /tmp/concord-demo-new/plan.json --run-dir /tmp/concord-demo-new/run --expect-plan FINGERPRINT --approve
concord status /tmp/concord-demo-new/run
concord activity /tmp/concord-demo-new/run
concord integrate /tmp/concord-demo-new/run --approve-checks
```

Read the exact tested commit from the integration result, inspect the candidate in the integration worktree, then approve if appropriate:

```sh
concord publish /tmp/concord-demo-new/run --commit TESTED_SHA --approve
concord status /tmp/concord-demo-new/run
```

Publication only creates a local review branch; it never pushes, updates main or claims acceptance. To exercise rejection, prepare a different demo directory using --incompatible, then review and run its manifest; integration must fail. No provider credentials are required.

In another terminal during a long run, use status, activity, pause, resume, stop or recover with the run directory. Pause means a request to stop dispatching after current commands exit. Stop is emergency termination and can interrupt writes; it closes the run. After supervisor loss, recovery is inspection only; manually confirm that processes have stopped before touching preserved work. Never kill a recorded PID merely because it appears in state.

Use --json for automation and --details with activity only when necessary. Peer reports are unverified and may contain sensitive data. The plan is trusted input: do not put credentials in commands or prompts. Use the `--expect-plan` fingerprint for every human-approved run. Legacy local commands can use `--approve` alone. Experimental provider steps require the fingerprint and separate billing approval. Use full option names once and a UTF-8 JSON manifest with unique keys. For `PLAN_CHANGED`, inspect the current branch and run `concord plan` again before deciding. Source worktree dirty files are not included in the pinned committed base. The preview timeout total is a sum of command limits, not an elapsed-time prediction or cost cap.

The activity cursor and revision are ordered event IDs, not a percent complete. Status distinguishes recorded tests from acceptance, and publication revalidates scope, pin and commit evidence. Last-state-change timestamps are not heartbeats. A graphical interface, user study and formal accessibility validation are not part of this engineering preview.

After a failed run, status includes a reason and next action for each failed worker. Failed integration records the stage, check path and stable error code in integration-failure.json when storage permits. No raw process output is retained. Review the preserved candidate and check source; do not infer a passed test or automatically clean/retry. A failure record is create-only.
