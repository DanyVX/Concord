---
name: repository-audit
description: Establish a Concord baseline from exact Git refs, live trackers, source and verification evidence before proposing a scoped change.
---

# Repository audit

## Inputs

- Repository, active issue, owner decision, candidate PR if one exists, and requested scope.
- [Repository instructions](../../AGENTS.md), [audit register](../../docs/AUDIT.md), and [development status](../../DEVELOPMENT_STATUS.md).

## Procedure

1. Fetch main, the candidate base and head, and the active issue and PR conversation. Check that the reviewer’s verdict refers to those refs. Record date, exact revisions, and observed or recorded status.
2. Obtain a complete tree. If the result is truncated, read subtrees or enumerate the pinned checkout. Inventory code paths, consumers, tests, dependencies, CI and relevant docs. Identify external gates separately.
3. Select representative source and negative cases for each scoped claim. Review exact CI checkouts and jobs before attributing a result. Separate live metadata from historical notes.
4. Record discrepancies with a reproducible pointer, consequence, proposed scope and acceptance check. Preserve the original snapshot and link later dispositions.

## Evidence and acceptance

A new reader can locate the exact source and logs, distinguish confirmed behavior from hypotheses, and see the next permitted scope. Stop before edits when base or candidate has drifted, the allowed paths are ambiguous, or the relevant evidence cannot be read. Record the missing source and the role responsible for resolving it.
