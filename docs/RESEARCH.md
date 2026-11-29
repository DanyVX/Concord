# Research and critical analysis — Sector 01

## Product decision

Retain a compact human-controlled coordination and evaluation framework. Worktrees, claims, MCP, verification and benchmark scenarios are not novel by themselves. Our research hypothesis concerns the circumstances in which checkpoint coordination and explicit human review reduce rework or supervision. Do not compete on feature count.

## Pinned primary sources (2026-11-29)

Reviewed GitHub metadata, READMEs, source/test inventories and selected implementation or test files. License identifiers are GitHub metadata; last push is an activity signal, not proof of maintenance. None was archived at inspection. D = documented; S = static evidence inspected; U = independently unverified. No competitor code was executed.

| Project / exact snapshot | License / last push | Evidence |
|---|---|---|
| [Foremerge](https://github.com/naw103/foremerge/tree/5e9222a411a0575e59c23e725257ecbccec663da) | Apache-2.0 / 2026-11-13 | D: advisory semantic claims, dependencies, worktrees, MCP/CLI/HTTP, verification and provenance. S: protocol lists 18 MCP tools; benchmark corpus describes five executable correctness cases and query timing harness. U: detector accuracy, live clients, relative performance. |
| [Dibs](https://github.com/polymatx/dibs/tree/a49f7a22c8adf19ad875d70a1b10c204790e43f3) | MIT / 2026-10-14 | D: file leases, hooks, handoff notes, MCP. S: lease implementation uses locked conflict scan, expiry pruning and renewal; tests for leases/hooks/conflicts exist. U: runtime races, hook bypasses, provider parity. |
| [Grit](https://github.com/rtk-ai/grit/tree/0f3c9d04abe9525b1884f3a0ade890e54a6d9ffe) | Apache-2.0 / 2026-06-14 | D: symbol claims, worktrees, serialized merges, storage backends, scaling experiments. S: synthetic, AI-agent and throughput scripts and benchmark data in tree. U: comparable results, actual merge behavior and semantic correctness. |
| [Shard](https://github.com/nihalgunu/Shard/tree/f368918de109b180a8da964c6f645bb5b15b9371) | Apache-2.0 / 2026-03-16 | D: TDD-driven planning, worktree dispatch, aggregation, automated repair and logs/abort. S: aggregator tests cover failure mapping and report parsing. U: end-to-end behavior and repair safety. |
| [AgentXFlow](https://github.com/harlixay7/agentxflow/tree/b616dbb9e4de70c94e36cb2229776a4ecf06059c) | MIT / 2026-09-24 | D: local MCP/desktop, path leases, SQLite, verification and FIFO CAS merge. S: merge authority test constructs Git fixture; concurrent/integrity tests exist. U: actual runtime guarantees, HCI/security results. |

### Source detail
- [Foremerge protocol](https://github.com/naw103/foremerge/blob/5e9222a411a0575e59c23e725257ecbccec663da/docs/protocol.md), [benchmark corpus](https://github.com/naw103/foremerge/blob/5e9222a411a0575e59c23e725257ecbccec663da/benchmarks/README.md).
- [Dibs lease implementation](https://github.com/polymatx/dibs/blob/a49f7a22c8adf19ad875d70a1b10c204790e43f3/internal/coord/lease.go).
- [Grit README](https://github.com/rtk-ai/grit/blob/0f3c9d04abe9525b1884f3a0ade890e54a6d9ffe/README.md), [scripts](https://github.com/rtk-ai/grit/tree/0f3c9d04abe9525b1884f3a0ade890e54a6d9ffe/scripts).
- [Shard aggregator tests](https://github.com/nihalgunu/Shard/blob/f368918de109b180a8da964c6f645bb5b15b9371/tests/test_aggregator.py).
- [AgentXFlow authority test](https://github.com/harlixay7/agentxflow/blob/b616dbb9e4de70c94e36cb2229776a4ecf06059c/src-tauri/tests/merge_target_authority_test.rs).

## Retain, investigate, defer

Retain two workers, local CLI, transactional reservations, frozen checkpoints, independent pinned checks, exact-SHA create-only review branch and scripted A/B/C harness. Raw Git remains a legitimate baseline.

Investigate semantic conflict fixtures and independent negative controls inspired by Foremerge, Dibs expiry/recovery tradeoffs without time-only takeover, Grit finer claims only if measured contention justifies them, Shard diagnostics and AgentXFlow integration safeguards. Do not copy implementation or add dependencies to match competitors. No GUI, automatic decomposition, automatic merge, symbol locks, distributed orchestration or automatic repair without evidence of user need.

Adopting an existing coordinator instead of extending Concord is a legitimate alternative. If real experiments show no benefit, publish negative findings and prefer the simpler method. Competitor execution remains deferred under #18: isolate third-party execution, review licenses, equalize task inputs, budgets and acceptance checks. No academic novelty or superiority claim from static inspection. Absence from reviewed documentation is not proof of absence.

## Study

Measure whether checkpoints reduce rework and supervision on interface-dependent tasks; sequential execution can win on tight coupling or small tasks. Separate verified success, elapsed time, repair, intervention, costs and human workload. Existing scripted trials test mechanisms only. Include independent negative controls and holdout real tasks. See EVALUATION.md and BENCHMARK.md. Actual comparative runs, literature review and user research remain outstanding.

Risks: stale context, claim hoarding, semantic conflicts, ignored instructions, hidden rework, cost blowup, false completion and untrusted reports. Advisory reservations are not security guarantees.
