---
name: github-governance
description: Prepare scoped Concord draft PRs and verify review, merge authorization and acceptance records.
---

# GitHub governance

## Inputs

- The owner-approved task, allowlist, actual main, issue, and candidate revisions.
- [Repository instructions](../../AGENTS.md), [collaboration protocol](../../docs/collaboration/COLLABORATION_PROTOCOL.md), [governance tracker](https://github.com/DanyVX/Concord/issues/49), and [engine tracker](https://github.com/DanyVX/Concord/issues/45).

## Procedure

1. Recheck live scope and exact refs before writes. Record the plan, alternatives, material risks and acceptance tests. Use a scoped branch and draft PR with the relevant issue and allowed paths.
2. Recheck the actual diff after committing. Identify which checks ran on which revision, who did the work and what remained outstanding. Request a separate review where the gate requires it.
3. Confirm the reviewer’s exact base and head, date, provenance and verdict. A review is an evidence record. The authorized maintainer handles merge permission and execution under the active scope.
4. After an authorized merge, verify main and applicable checks. Update the governing issue and continuation record with the acceptance status. Preserve prior verdicts and deviations as historical evidence.

## Evidence and acceptance

The draft and tracker state agree on the task, refs, scope, review and next action. Stop on drift, conflicting instructions or stale or missing approval. Escalate repository settings, release and billing decisions to their authorized owner.
