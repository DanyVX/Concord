---
name: documentation
description: Maintain Concord’s canonical docs, requirements traceability, and evidence or gap labels.
---

# Documentation and traceability

## Inputs

- The scoped change, owner docs requirements, current statements, relevant code and test evidence.
- [Documentation scope](https://github.com/DanyVX/Concord/issues/49#issuecomment-7587016100), [requirements](../../docs/REQUIREMENTS.md), and [decisions](../../docs/DECISIONS.md).

## Procedure

1. Identify canonical files and live trackers. Note what users, maintainers and reviewers need to do or verify. Preserve FR and decision IDs and historical snapshots.
2. Compare statements with the actual implemented interface, CI, tests and limits. Locate live issue records for pending work. Mark claims observed, recorded, inferred, proposed or blocked as appropriate.
3. Map each material requirement or change to code, tests or evidence. For any gap, record the responsible role, what remains, and the observable closure criterion. Distinguish pending external evidence from omitted documentation.
4. Read the finished diff, resolve paths and heading anchors, and check that status pointers and applicability notes match the governing scope. Keep stable docs separate from volatile PR and issue state.

## Evidence and acceptance

The exact diff remains within the allowed Markdown paths. Claims, references and residual gaps are traceable. Stop on an unsupported status or capability claim, contradictory live authority, missing owner approval, or an intended correction requiring runtime scope.
