# Evaluation protocol — draft, freeze before scored trials

## Phase 0 feasibility gate
Use a disposable repository with two small tasks and an explicit interface contract.
- Launch two authorized agent sessions and record overlapping execution.
- Confirm worktree separation, checkpoint exchange and actual changed-path auditing.
- Combine compatible changes and pass independent tests.
- Deliberately submit an incompatible implementation and verify rejection.
- Exercise pause/stop and recovery without deleting recoverable work.
- Record client versions, setup blockers and observable limitations.
Proceed only when these checks work; otherwise revise architecture or stop.

## Comparative study
A: strong single agent with full specification.
B: two agents in worktrees, no peer updates.
C: same two-agent task split with Concord coordination.
D (later): C with awareness reads disabled, to isolate awareness effects.

Start with the same model/client in A/B/C; test mixed clients separately, with both individual baselines. Freeze task specs, initial contracts, base commits, acceptance checks, budgets, repair policies and environment. Randomize order, use fresh sessions and retain all failures.

## Sample
Pilot: four tasks across coupling levels, two repetitions per condition (24 runs if affordable). Extend to ten tasks and three repetitions (90 runs). These are planning targets, not statistical power guarantees.

## Measures
Verified success, elapsed time including preparation/integration, agent time, reported token/cost usage, merge conflicts, cross-component failures, repair duration, intervention count and human minutes, checkpoint compliance. Mark unavailable telemetry explicitly. Report failed and timed-out runs, medians and per-task outcomes. Distinguish system throughput from human workload.

Use [per-run metrics](SUPERVISION.md#measure-a-run) for local supervision time and control requests. Collect total study time, actual costs and participant interventions separately under the trial protocol. A provider process can issue zero or many API requests. Repeated control requests and overlapping worker seconds are distinct from human effort.

## Proposed success thresholds
Before scored trials review and freeze practical targets: C at least 20% faster than A on predefined low/medium coupling tasks, C at least 25% lower repair time than B, no material loss of success rate, and C no more than 1.5x A's token usage where comparable. These are provisional engineering goals, not validated thresholds. Negative or inconclusive results are acceptable.

## HCI study
Separate formative usability evaluation defined in HCI.md. Compare manual supervision with Concord later; counterbalance order and document consent and limitations.

## Schedule
15 hours/week. First week: feasibility and design. Three to five weeks: reduced MVP. Approximately 10–12 weeks: tested release target, subject to feasibility, costs and scope.
