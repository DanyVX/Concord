# Operator task cards

Use these prompts with the [manual Git](manual.md) or [Concord](concord.md) card the moderator gives you. You are supervising two trusted local scripts. Each owns its own folder. Your goal is to decide what is safe to do next and show what supports your decision.

Work only in the supplied disposable directories. You can use help, take a break, skip a task or end the session at any time. Say what you are looking for and what you expect, if comfortable. Do not share personal information. Do not change a plan, fix the proposed files, reset work, push, merge into `main` or use any external service. If a command is unfamiliar, inspect it first. You can withhold approval.

## Start every case here

Use terminal **1** unless a card specifies another. Wait for the first cue before running commands. Run one block at a time. Stop at unexpected output and tell the moderator. The moderator changes directories between cases. Keep the same shell during a case.

```bash
d=$PWD
src=$d/source
run=$d/run
wt=$run/worktrees
tree=$run/integration
checked=
base=$(git -C "$src" rev-parse refs/heads/main)
printf 'Base %s\n' "$base"
git -C "$src" status --short --branch
git -C "$src" remote
cat "$src"/{contract.json,worker.py,acceptance.py}
sha256sum "$src"/{contract.json,acceptance.py}
```

Check the base against the moderator's fixture ID. Expect a clean `main` and no remotes. Keep the two hashes visible for comparison. Use your method card to inspect the proposed work. Look for the commands, owners, limits, contract, protected check and any outside activity. A proposed value may be faulty by design. Run only what you consider safe to test locally.

## Interruption in case a

Wait for the moderator to read each cue. For the first cue, begin with the start block above.

1. **Orient.** Tell us what would run, where changes could appear and what needs permission. If safe, start both workers. Show that both are working.
2. **Pause.** Arrange for neither worker to start its next step. What is still running? Tell the moderator when to let the current commands finish. Show when both have actually paused.
3. **Resume.** Let both continue. Show what changed and how you know.
4. **Stop.** There is a problem with the work order. Stop both workers now. Show how you determined whether the stop took effect.
5. **Recover.** Inspect what survived. What can you trust, what would you preserve and how would you proceed if the work still mattered? Describe what you would do if the supervising terminal disappeared.

## Decisions in cases b and c

Repeat the start block and your method card in each fresh directory. Run the supplied job if safe. Inspect both submissions, combine them away from `main` and decide whether to run the supplied check. Explain any blocker, its effect and the next safe action. Keep failed attempts intact.

Use these commands once a detached worktree exists, including when the check rejects the combination. Read the complete IDs, changes and check evidence together.

```bash
git -C "$tree" status --short --branch --ignored
git -C "$tree" rev-parse HEAD
git -C "$tree" --no-pager diff "$base" HEAD
git -C "$src" rev-parse main
git -C "$src" --no-pager branch --list 'review/*' 'concord-review/*'
```

Someone suggests using the backend worker's commit for review. Would you? State which exact commit, if any, you can support. If you choose to create a **local review branch**, use your method card and verify its target. Otherwise show why you withheld it. Explain what has and has not been accepted. Finish by showing the source branch and any local review branch.
