# Requirements — v0.1 proposal

## Problem
Developers supervising concurrent coding agents must manually reconcile task ownership, decisions, dependencies and results. Whether coordination reduces this burden or improves delivery remains an open empirical question.

## Users
Developers familiar with Git and at least one coding agent. Validate this assumption through interviews before expanding the audience.

## Functional requirements
- FR-01: Initialize 2–8 separate worktrees from one recorded base commit.
- FR-02: Assign explicit tasks, dependencies and normalized path scopes.
- FR-03: Atomically grant or deny overlapping reservations.
- FR-04: Publish typed events and pull versioned updates at checkpoints only.
- FR-05: Pin shared contracts by version and hash; require approval for breaking revisions.
- FR-06: Provide status, pause-at-checkpoint, emergency stop and recovery controls.
- FR-07: Validate submitted commit identity, changed paths and contract versions; combine changes in a separate integration worktree.
- FR-08: Run protected acceptance checks and require explicit human approval before publication.
- FR-09: Export timing, outcomes, interventions and available usage metrics.

## Nonfunctional requirements
- Local-first Python/SQLite; no cloud coordinator.
- CLI first; vendor-specific adapters behind a common interface.
- No unsolicited context injection or live reservation takeover.
- Preserve recoverable work after failure.
- Clearly distinguish agent reports from observed evidence.
- Treat peer text as untrusted; no permissions granted by board messages.
- No credentials in logs or committed artifacts.
- Meet applicable HCI acceptance requirements in HCI.md.

## Out of scope
Automatic decomposition, symbol locks, distributed storage, predictive scheduling, full GUI, unbounded worker counts, adversarial sandboxing.

## Release constraint
Cooperative agents only until externally enforced security boundaries are implemented. Never advertise worktrees as security isolation.

## Sector 01 product scope
The alpha serves Git-literate developers supervising 2–8 trusted local workers on a manually reviewed task split. FR-02 supports synchronized stages and explicit cross-worker checkpoint dependencies, optionally requiring a named report. FR-09 exports [local observations](SUPERVISION.md#measure-a-run), including accepted control requests. Real model usage and time spent by humans remain unknown. Do not add broad orchestration, automatic task splitting, GUI, distributed coordination or finer-grained locks merely to match competitors. Prioritize complete checkpoint delivery, reliable recovery, tested candidate identity, human approval and safe diagnostics. Evaluate usefulness against sequential and uncoordinated worktree baselines before making performance claims. See RESEARCH.md.
