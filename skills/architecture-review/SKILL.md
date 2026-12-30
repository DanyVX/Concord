---
name: architecture-review
description: Review Concord code changes against the authority model, lifecycle, compatibility and failure behavior.
---

# Architecture and code review

## Inputs

- Approved change and actual base-to-head diff.
- [Architecture](../../docs/ARCHITECTURE.md), [decisions](../../docs/DECISIONS.md), relevant interface and test files, and [security policy](../../SECURITY.md).

## Procedure

1. Trace each entry point through consumers and data stores. Identify which layer owns Git commit identity, reservations, runtime observation, checkpoint data and recorded acceptance evidence. Compare declared scopes and pins with actual write paths.
2. Review normal operation and the reachable failure paths. Check what is preserved after a partial write, process timeout or supervisor loss. Identify concurrency, stale input and target drift cases that affect the modified path.
3. Check 2–8 worker bounds, legacy manifests and existing CLI/output contracts where applicable. Distinguish a completed checkpoint, a scope-checked submission, a passing integration check and publication of a review ref.
4. Link each material claim to before/after source and a positive or negative check. Document whether the finding is observed in source, reproduced by a test or inferred from a reachable path.

## Evidence and acceptance

Give the exact reviewed revisions, affected consumers, risk and reproducible acceptance checks. Stop if a required design decision is missing or the change crosses the cooperative trust boundary, breaks an existing contract, or silently advances acceptance. Escalate admitted design changes to the owner’s scoped gate.
