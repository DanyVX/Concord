# Engineering checkpoint — historical snapshot (2026-12-10)
Engineering baseline main 2bc0c9c1dedac7eada3cbc00aa454fa8f4ca204e (PR #47 normal merge, Dec 4); candidate a2c1274cd646c1113fb31f1d0292a4f6c7d2cf36; base a26323ff601b7895b34787887b0a6780d8d1ac7f. Main was re-fetched before this documentation change and no open PRs were returned. This is a dated engineering baseline, not live authorization or a permanent dispatch SHA. For current work use [development status](../../DEVELOPMENT_STATUS.md), [governance #49](https://github.com/DanyVX/Concord/issues/49), [PR #48](https://github.com/DanyVX/Concord/pull/48) and the [live lookup](COLLABORATION_PROTOCOL.md#live-lookup-and-precedence). The engine tracker #45 is canonical for engine gates.
Core post-merge workflow, both Python matrix jobs and scripted demo were successful by metadata. Tracker/PR acceptance records report 108/108 each on 3.11 and 3.12, 99 original tests unchanged, nine added tests, installed preview and scripted outcomes. Successor did not independently inspect raw logs/full diff or rerun tests. Prior exact-revision CI substitution for unavailable local reproduction was owner-authorized for that environment/job only; obtain fresh authorization when applicable.

| Gate | State | Required evidence |
|---|---|---|
| A: dependency-aware handoffs #46 | Accepted in tracker | 99/99 each, exact pre/post CI |
| 2.1 bounded N-worker #47 | Accepted in tracker | 108/108 each; roster, compatibility, 3/8-worker scripted concurrency |
| 2.2 dynamic assignment | Pending; draft only | failure-triggered reassignment, fencing, concurrent no-double-assignment |
| 2.3 verified code continuation | Pending | exact tested Git SHA, quiescence, transfer, clean stop/crash/rejected checks |
| 2.4 persistent cross-session memory | Pending | durable tasks/ownership/commit pointers; restart and stale/corrupt-state rejection; not chat persistence |
| 2.5 shared feature-branch queue | Pending | queue policy, same-target races, conflict isolation |
| 2.6 Planner/Executor | Pending | versioned goals/plans, accept/reject/resequence, scoped execution and exact SHA reports; multiple executors, reuse existing engine |

## Historical pending engine item 2.2 — paused, not the next authorized task

The governance assignment takes precedence; preserve this draft for later owner-authorized engine work. Do not assess or implement it as part of G0.
[Canonical draft](https://github.com/DanyVX/Concord/issues/45#issuecomment-7402897164): failure-only reassignment of an approved task after crash/nonzero exit/timeout/launch failure AND verified quiescence; deterministic eligible idle worker by ID, one reassignment maximum. Opt-in task/attempt representation in existing engine/Board transaction, immutable scope/eligible roster, monotonic fence and one winner; reject stale submissions. Reserve ownership before preparing new private attempt worktree from original approved base; preserve failed work and commits; explicit preparation failure. No inherited unfinished code until 2.3. Uncertain termination or supervisor loss blocks automatic reassignment. Preserve static plans/fingerprints/roster checks; distinguish successful task attempts from failed historical workers; no second scheduler or ownership authority.

When separately authorized to review 2.2, inspect Board immutable allowed scopes and one active batch per worker, worktree naming per worker/run, integration requiring every registered worker and possible later queue locking conflicts. Stop if safe extension incompatible. Tests: real subprocess crash and successor; original base retry and preserved failed work; concurrent one winner and stale fence rejection; no eligible successor/uncertain quiescence; explicit Git preparation failure; failed/missing tasks cannot imply acceptance. Keep 108-test baseline, exact pre/post CI on both Python versions; separate design note, branch, PR and checkpoint. No 2.3–2.6 work.
The earlier DEVELOPMENT_STATUS.md pending sentence was stale relative to tracker; correction in this documentation PR does not independently re-accept 2.1 or alter external Sector 12.
