# Scripted benchmark harness — alpha preview

This is a **credential-free engineering smoke test**, not evidence that AI agents are faster or more accurate with Concord.

Run from an installed preview on Linux:

```sh
concord benchmark --root /tmp/concord-smoke-new --seed 2026 --repetitions 1 --json
```

The directory must not exist. Each repetition has three task blocks, each with one trial per condition. A seeded shuffle varies the order; each block clones the same immutable fixture commit for all three conditions. The same deterministic worker commands and pinned acceptance script run in each condition:

- A: sequential execution in one worktree, with prior file changes visible.
- B: two independently executing worktrees without peer reports, followed by a Git merge.
- C: two supervised worktrees with synchronized checkpoint reads and buffered reports, followed by Concord's integration gate.

The independent task requires a known fixed format. The coupled task requires the frontend to discover the backend's scripted format choice; A sees the written file, B cannot see it, and C reads the checkpoint report. The negative control deliberately violates the contract in all three conditions. These are constructed behaviors, **not sampled model outcomes**. A failed check in the expected negative cases is a successful harness assertion, not a successful candidate.

One repetition is nine trials: five expected candidate check passes and four expected check failures. Unexpected infrastructure failures are not counted as correct negative controls. Each trial measures elapsed time including clone, workspace preparation, execution and checks, with no automatic publication. Machine and filesystem effects make timings variable. Do not convert these smoke timings into performance or speedup claims.

The output contains `trials.jsonl` (append-only during execution, flushed per completed attempt), `summary.json` (aggregate counts and median all-attempt elapsed time), and preserved per-trial worktrees. If fixture setup or the process itself fails before a trial starts, the command can abort with partial evidence rather than invent an outcome. Existing output directories are never overwritten. Provider calls are zero; tokens, costs, human time and repair time are unavailable, represented as null rather than zero.

## Real study remains separate

Follow [EVALUATION.md](EVALUATION.md). Before scored trials freeze the task set, budgets, model/client versions, base SHAs, checks, randomization and failure policy. Use authorized real sessions, equal initial information and multiple repetitions. The synthetic harness verifies machinery and failure accounting only; its data must never be pooled with real model results. Report all failures, per-task distributions, uncertainty, missing telemetry and independent HCI findings.

## Supervisor transaction probe

The overhead workflow compares installed Sector 07 and Sector 08 packages on one runner, using the same probe script. Three 0.6-second paused intervals count actual `RunState.worker` calls and require unchanged persisted timestamps and successful resume. Candidate intervals must have zero redundant calls. Each variant also runs 27 scripted smoke trials with identical seeds and expected outcomes. Baseline-first timing order and runner noise limit interpretation; this is an operation-count optimization, not a real-agent speedup claim.
