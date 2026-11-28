# Research and critical analysis

## Hypothesis
Checkpoint-based coordination may reduce rework and human supervision, especially for tasks with explicit interfaces. Parallelism may lose to a strong single agent on tightly coupled tasks or when overhead dominates.

## Prior art audit backlog
Investigate Dibs, Foremerge, Grit and Shard using pinned repository revisions and runnable examples. Record documented and observed capabilities separately: claims, worktrees, dependency tracking, checkpoint awareness, integration, security, usability and benchmarking. Verify licenses and maintenance status. Do not claim novelty based on missing documentation.

## Foundations
Blackboard architectures; optimistic concurrency control; leases and fencing; DAG scheduling and critical paths; Amdahl's law; build-system invalidation; computer-supported cooperative work; human-AI interaction. CRDT/OT are background, not MVP requirements.

## Differentiation to test
Reproducible comparison of coordination strategies, evidence-based developer supervision and explicit human control. No superiority or academic novelty claim until a proper literature and implementation review.

## Alternatives
Benchmark existing coordinators rather than duplicate them if their interfaces support the experiment. Keep the evaluation harness separable from Concord's implementation.

## Risks
Stale context, claim hoarding, semantic conflicts, ignored instructions, hidden rework, cost blowup, false completion and prompt injection. Record failures, not just successful demos.
