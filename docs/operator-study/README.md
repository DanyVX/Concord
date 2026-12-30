# Operator study kit

**Preparation for [#15](https://github.com/DanyVX/Concord/issues/15).** Can a Git user tell what two workers are doing, intervene safely and decide which commit deserves review? This is a formative think-aloud study of the local CLI. The kit contains no observations, participant ratings or independent review. The release gate remains open.

## Design and verification plan

Study assignment OS-15 starts from [main at `afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee`](https://github.com/DanyVX/Concord/commit/afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee). Scope is Markdown under `docs/operator-study/` on `docs/operator-study`. The [HCI protocol](../HCI.md#deferred-external-study-6b) calls for a counterbalanced comparison. The [quick start](../QUICKSTART.md) has no matched manual work order and its short commands can finish before an operator intervenes.

Each person will supervise two local scripts with ordinary Git worktrees and with Concord. Both methods use the same committed base, disjoint scopes, check and terminal layout. A release file holds a command open for observation, following the [supervisor test](../../tests/test_supervisor.py). This avoids measuring reaction to a short timer. Separate repositories preserve interrupted, rejected and successful work. Variants change the order and location of a mismatch to reduce recall.

Before handoff, rehearse both variants with both methods on disposable repositories. Check paused versus requested state, resumed writes, stop and recovery, a rejected clean merge, exact-ID review, unchanged source and absence of provider steps. Check links, blank forms, scope and the existing suite. Record exact candidate checks and limitations in the draft PR. No runtime or test changes, participant contact, paid calls or integration into the project are part of this assignment.
