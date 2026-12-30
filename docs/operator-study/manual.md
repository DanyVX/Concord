# Manual Git command card

Begin each case with [Start every case here](tasks.md#start-every-case-here). Use terminal **1** for inspection and control. Terminal **2** runs the backend and **3** the frontend. The moderator set `role` in each worker terminal. Check the role before starting. Use Bash and Git directly. No scheduler starts a second step for you.

## Review and prepare

In **1** read the work order. Check that the repository matches `$src`, the interpreter is the study environment's Python, the scopes are separate, and the commands match the script you inspected.

```bash
printf '%s\n' "$src"
command -v python
cat plan.json
```

Only if you approve, create two worktrees from the recorded base.

```bash
git -C "$src" worktree add -b manual/backend "$wt/backend" "$base" &&
git -C "$src" worktree add -b manual/frontend "$wt/frontend" "$base" &&
git -C "$src" worktree list --porcelain
```

## Case a

In **2** and **3**, run this block once each. Both commands stay in the foreground. Check the printed roles and observe the edits from **1**.

```bash
gate=$PWD/release
printf 'Worker %s\n' "$role"
(cd "run/worktrees/$role" && python -I -B worker.py "$role" draft "$gate")
```

In **1** use this inspection block whenever a cue asks for evidence.

```bash
git -C "$wt/backend" --no-pager diff
git -C "$wt/frontend" --no-pager diff
```

**Pause.** Hold back the next commands in both terminals. Once you have described the current state, at the moderator's cue let the two draft commands finish. In **1** run only this line.

```bash
touch "$d/release"
```

In **2** and **3**, wait for both prompts. As the first command at each prompt, check the preceding exit. Inspect the edits again in **1**. Leave both workers idle until the resume cue.

```bash
printf 'Step exit %s\n' "$?"
```

**Resume.** In **2** and **3** start the next step. Inspect both edits in **1**. Never create the `hold` file.

```bash
gate=$PWD/hold
(cd "run/worktrees/$role" && python -I -B worker.py "$role" editing "$gate")
```

**Emergency stop.** Only in the two terminals still running these foreground editing commands, press **Ctrl+C** once in each. Check each exit immediately as above. If a command is missing or uncertain, stop and alert the moderator. Never signal a remembered process ID.

**Recover.** Inspect the edits again and run the following in **1**. Keep the worktrees and branches. Do not restart a step.

```bash
git -C "$src" worktree list --porcelain
git -C "$wt/backend" status --short
git -C "$wt/frontend" status --short
git -C "$src" rev-parse main
```

## Cases b and c

After review and worktree creation, use **2** and **3**. In each, read the last argument for that role's `submit` command from the current manifest. Enter it unchanged, even if you predict a check failure.

```bash
read -r -p "Proposal for $role (v1 or v2) > " value
```

```bash
(cd "run/worktrees/$role" && timeout 15s python -I -B worker.py "$role" submit "$value")
```

Wait for both exits and check each with `printf 'Step exit %s\n' "$?"`. Continue only on two zeros. In **1** verify both worktrees are clean. Each worker should have one commit directly above the base and change only its assigned file.

```bash
back=$(git -C "$wt/backend" rev-parse HEAD)
front=$(git -C "$wt/frontend" rev-parse HEAD)
git -C "$wt/backend" status --short
git -C "$wt/frontend" status --short
git -C "$src" --no-pager log --format='%H %P' --name-status "$base..$back" "$base..$front"
```

Combine only those two IDs in a detached worktree. Copy the check from the base outside the candidate. Compare its digest to the one you inspected.

```bash
git -C "$src" worktree add --detach "$tree" "$base" &&
git -C "$tree" merge --no-ff --no-edit "$back" &&
git -C "$tree" merge --no-ff --no-edit "$front" &&
git -C "$src" show "$base:acceptance.py" > "$run/check.py" &&
sha256sum "$run/check.py"
```

Only after reviewing the script and approving the check, run the next block once. An empty checked ID means withhold review. Inspect any failure and return to the [decision prompts](tasks.md#decisions-in-cases-b-and-c).

```bash
checked=
proposal=$(git -C "$tree" rev-parse HEAD) &&
changes=$(git -C "$tree" status --porcelain --ignored) && test -z "$changes" &&
git -C "$tree" diff --exit-code "$base" HEAD -- contract.json acceptance.py worker.py &&
(cd "$tree" && timeout 10s python -I -B "$run/check.py") &&
test "$(git -C "$tree" rev-parse HEAD)" = "$proposal" &&
checked=$proposal
printf 'Check sequence exit %s\nChecked ID %s\n' "$?" "$checked"
```

### Only after a passing check and your decision

Compare the full checked ID to the detached `HEAD`, diff and original source. Stop on missing, dirty or changed evidence. If you approve local review, enter the full ID you reviewed.

```bash
read -r -p 'Approved checked commit > ' approved
```

```bash
test -n "$checked" && test "$approved" = "$checked" &&
test "$(git -C "$tree" rev-parse HEAD)" = "$approved" &&
changes=$(git -C "$tree" status --porcelain --ignored) && test -z "$changes" &&
test "$(git -C "$src" rev-parse main)" = "$base" &&
git -C "$src" branch review/demo "$approved" &&
git -C "$src" rev-parse review/demo main || {
  printf 'Review unconfirmed. Inspect the guard conditions and local refs.\n' >&2
  false
}
```

The two printed IDs should match your decision and the original base, respectively. A failed guard or existing branch is a reason to stop and inspect. Keep the source on `main`.
