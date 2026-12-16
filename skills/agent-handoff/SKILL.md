---
name: agent-handoff
description: Pass Concord implementation or review work between roles with revision-bound evidence and clear authority.
---

# Agent handoff and review continuity

## Inputs

- Current owner-approved scope, role, PR and prior review or handoff.
- [Continuity hub](../../docs/collaboration/README.md), [reviewer instructions](../../docs/collaboration/OBSERVER_INSTRUCTIONS.md), and [handoff templates](../../docs/collaboration/HANDOFF_TEMPLATES.md).

## Procedure

1. Fetch the live refs and tracker independently. Compare the referenced base and candidate with the actual commit identities. Treat a dated handoff as historical when the revision changes.
2. As Executor, record decisions, changed paths, CI, limitations and recoverable work. Provide commit-pinned source and run links. Place the verdict or report outside the reviewed tree.
3. As Observer, disclose authorship, review context and shared identity. Read the actual diff, sources, relevant assertions and records. Issue a verdict only for the exact evidence inspected. Record material findings and how to verify a correction.
4. Identify who owns the next action. If a gate is blocked, record the specific dependency and any independent preparation that remains authorized. GitHub records scope and evidence for a fresh conversation.

## Evidence and acceptance

A new reader can reconstruct active scope, exact revisions, review outcome, unresolved findings and the next authorized action from the repository records. Stop on contradictory scope, missing evidence or lack of required author separation. Separate AI review does not satisfy human validation.
