# Reusable handoff formats
## Executor → Observer
```text
Task/gate ID and authorization:
Repository / timestamp UTC:
Base SHA / branch / PR / candidate SHA:
Design note; allowed paths; exclusions:
Actual changed paths; behavior before -> after:
Decision IDs, alternatives and rationale:
Tests added; legacy test preservation:
Commands/environment/exit codes/exact tested SHA:
CI run/job/attempt, actual checkout SHA, counts, skips, package/demo:
If synthetic PR merge: base/head parents, merge tree and head tree identity (or explain difference):
Docs-only: allowlist, removed paths, unchanged non-Markdown hashes, claim/source checks, relative path/fragment counts, external URLs checked/unchecked, EOF normalization:
N/A checks with rationale; no new runtime tests for prose-only fixes:
Failures, fixes, rechecks:
Evidence links (diff, files, logs, artifacts):
Unverified claims, local limitations, exception authorization:
Risks, security/HCI, preserved work:
Requested review checks; unresolved issues:
Merge state and post-merge SHA/CI, if applicable:
```
## Observer → Executor / Owner
```text
Review ID / date / task / base SHA / candidate SHA:
Verdict: PASS | CHANGES_REQUIRED | BLOCKED | STALE
Evidence independently examined (links and scope):
Observed / recorded / inferred / proposed / blocked:
Findings: ID, severity, path:line/link, why, reproduction, fix, acceptance test
Research: primary source, date/version, claim, applicability, alternative, tradeoff
Compatibility/concurrency/recovery/security/HCI/test adequacy:
Exact-SHA CI and local reproduction; gaps; actual checkout/merge parents/tree proof:
Docs-only: claim/source/link checks, allowlist, unchanged non-Markdown hashes; N/A rationale:
Prior authorship, shared identity and separate conversation disclosure:
Acceptance conditions, residual risks:
Owner decisions needed:
Next prompt:
```
Blocker prevents safe acceptance; high material correctness/security/recovery/regression; medium bounded improvement; low clarity/maintenance. Failed required check or stale SHA blocks acceptance regardless of severity.
## Next-task prompt
```text
Continue gate [ID] only; owner-approved scope [link].
Start from exact main [SHA]; fetch refs and stop on drift.
Previous gate verdict and evidence [links].
Problem, baseline and rationale:
Required changes and allowed paths:
Locked decisions and exclusions:
Read actual source, consumers, tests; commit design note before runtime edits.
Acceptance: applicable positive, negative, race/recovery, compatibility, full suite, exact CI; for docs-only use claim/source/link and scope checks, explain N/A runtime-specific checks. CI green is not prose verification.
Stop on missing authorization, design conflict, failed gate or unverifiable evidence.
No paid calls, secrets, GUI, later gates, force-push or direct main edits.
Open scoped draft PR and hand off. No merge absent authorization and exact-review gates; no acceptance without post-merge evidence.
```
