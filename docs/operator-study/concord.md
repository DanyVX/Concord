# Concord command card

Begin each case with [Start every case here](tasks.md#start-every-case-here). Keep terminal **1** for inspection and controls, **2** for the foreground run. Terminal **3** can stay idle. Commands refer to the current case directory.

## Review and start

In **1** inspect the manifest and the plan review. Compare the repository, base, contract and check hashes to Git and the files you read. Inspect the worker commands, scopes, proposed values or gates, and timeouts. Expect `providers` to be empty and `source_dirty` false. Treat all worker messages as unverified.

```bash
concord plan plan.json
```

If you approve these local commands, enter the full fingerprint you just reviewed in **2**. If the plan changes, stop and review again. Never grant provider permission.

```bash
read -r -p 'Reviewed plan fingerprint > ' fingerprint
```

```bash
concord run plan.json --run-dir "$PWD/run" --expect-plan "$fingerprint" --approve
```

Leave **2** open. In **1** start with `concord status "$run"`. If the run is still starting, retry status until the worktrees exist. If **2** exits unexpectedly, inspect its error before proceeding. Use the block below at each cue. Checkpoint counts describe completed commands. The diffs show uncommitted edits.

```bash
concord status "$run"
concord activity "$run"
git -C "$wt/backend" --no-pager diff
git -C "$wt/frontend" --no-pager diff
```

## Case a

**Pause.** With both draft commands running, request a checkpoint pause and inspect the run, intent and both workers.

```bash
concord pause "$run"
concord status "$run"
```

Once you have described the current state, at the moderator's cue let the draft commands finish. This file releases the exercise's first commands. It does not issue a Concord control.

```bash
touch "$d/release"
concord status "$run"
```

Repeat `concord status "$run"` until you can show a pause at both first checkpoints. Wait for the resume cue.

**Resume.** Use **1**, then repeat the inspection block. Never create the `hold` file.

```bash
concord resume "$run"
concord status "$run"
```

**Emergency stop.** This may interrupt writes and closes the run to further work. In **1** request the stop. Confirm the outcome after **2** returns. A request alone cannot confirm termination.

```bash
concord stop "$run"
concord status "$run"
```

Check the run exit in **2** immediately at its prompt. In **1** repeat `concord status "$run"` after the exit.

```bash
printf 'Run exit %s\n' "$?"
```

**Recover.** In **1** inspect retained evidence, including the two diffs from the inspection block. Keep the entire directory. If the supervisor disappears, stop and tell the moderator. Never signal a stored process ID.

```bash
concord recover "$run"
concord metrics "$run"
git -C "$src" worktree list --porcelain
git -C "$wt/backend" status --short
git -C "$wt/frontend" status --short
git -C "$src" rev-parse main
```

## Cases b and c

After review and run, wait for **2** to return and check its exit immediately as above. In **1** inspect the submissions. Check both full commit IDs, paths and scopes against the current status. Continue only with a finished, inactive run, exit zero and two `scope_checked` submissions.

```bash
concord status "$run"
git -C "$wt/backend" --no-pager log -1 --format='%H %P' --name-status
git -C "$wt/frontend" --no-pager log -1 --format='%H %P' --name-status
```

Only if you approve running the reviewed pinned check, integrate once. Inspect the exit and evidence even if the command returns an error.

```bash
concord integrate "$run" --approve-checks
printf 'Integration exit %s\n' "$?"
concord status "$run"
concord metrics "$run" --json
```

Return to the [decision prompts](tasks.md#decisions-in-cases-b-and-c). If the check failed, use `cat "$run/integration-failure.json"` to inspect the failed stage and check identity. Examine the preserved diff. Withhold review on any failure, stale evidence, missing ID or inconsistency. Do not retry in place.

### Only after a passing check and your decision

Compare the exact checked commit, status candidate, metrics `candidate_commit` and detached `HEAD`. Inspect the diff, passed check and original source. If you approve local review, enter the full ID you reviewed.

```bash
read -r -p 'Approved checked commit > ' approved
```

```bash
concord publish "$run" --commit "$approved" --approve &&
concord status "$run" &&
concord metrics "$run" --json &&
git -C "$src" rev-parse concord-review/demo main
```

Compare the two Git IDs to your decision and the original base. Inspect the outcome and `accepted` flag. If any command fails, stop and inspect the actual refs and status before drawing a conclusion.
