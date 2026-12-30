# Changelog

## Unreleased · 0.1.0a3.dev1

- R7c builds two clean wheels from the same Git revision, checks every member and publishes the preview checksum and source manifest in CI. Pin Linux build, SDK and provider CLI inputs by digest. The core has no runtime dependencies.

- R7b adds a credential-free trial preflight. Verify reviewed checkout and installed worker bytes, isolate Git and CLI probes, corroborate adapter use and require a fresh, explicitly approved run on protected main in GitHub.

- R7a refuses review when board history is incomplete or a required handoff disagrees with the sealed input. Detect unsaved control, launch, board and outbox writes. Preserve emergency stop if only the request log fails.

- R6b adds `demo --handoff` and verifies four installed scenarios, including recovery after a failed worker. Update the optional MCP SDK and matching types to 2.4.1, return actionable tool errors and pin GitHub actions to Node 24 versions.

- R6a batches Git audits, bounds protected file reads and retrieves each frozen inbox page by sequence. Older checkpoint snapshots remain readable.

- R5 adds `concord metrics RUN_DIR [--json]` for observed duration, launches, control requests and verified outcomes. The opt-in trial requires confirmed process overlap and consistent checkpoint records.

- R4 lets a dependent step require a named handoff from a specific worker and checkpoint. Both CLI and MCP expose the bound input without rewinding the regular inbox.

- R3 serializes active Concord operations across linked Git worktrees, orders controls against dispatch and rejects late exits. Keep new run directories outside all registered checkouts.

- R2 rejects duplicate manifest keys and partial or repeated CLI options. Provider runs require the reviewed plan fingerprint. Argument and Git errors omit raw input and stderr. Activity reads payloads only on explicit request.

- R1 checks run identity, worker scopes, Git history, board evidence and every recorded check before recommending or creating a review branch. Preserve damaged evidence, report a recovery action and reject hidden index flags in worker worktrees.

## 0.1.0a2 — engineering preview (2026-11-29)

### Sector 11
- Final cumulative audit and preview version alignment. No stable release, licensing grant, tag or package-registry publication.

### Sector 10
- Add browser-only installed-CLI walkthrough with compatible and rejected fixed cases, bounded evidence, and refreshed onboarding/contributor docs.

### Sector 09
- Pin build backend, constrain observed optional MCP versions in CI, verify dependency consistency and require a nonempty, unskipped regression suite.

### Sector 08
- Suppress identical worker-state updates; paired installed-package overhead probe verifies idle call reduction, timestamps and resume.

### Sector 07
- Add human-readable worker failures and structured integration failure evidence, safe status/JSON guidance, and shared create-only evidence persistence. No raw subprocess output retained.

### Sector 06
- Guard integration against ignored artifacts, hidden index flags, attached or moved checkout and copied-check drift. Require pristine candidate and hash evidence at publication. Preserve failed output; no cleanup.

### Sector 05
- Bind authorized live trials to an explicitly reviewed current main SHA instead of stale source; verify exact candidate commits and peer bytes. Credential-free gate regressions; live model test remains deferred.

### Sector 04
- Added bounded frozen checkpoint pagination over MCP and CLI, actual read cursor evidence and incomplete synchronized-read rejection. Atomically persist run descriptor and initialize runtime state; explicit startup recovery errors. Added backlog and injected-failure regression tests.

### Sector 03
- Reject workspace locations overlapping common Git metadata; add linked-worktree and Git environment regression tests. Pin all core CI action references. Document owner-only branch protection and remaining trust limitations.

### Sector 02
- Extracted plan validation and read-only review into a dedicated module, preserving prior API imports and manifest fingerprint. Removed redundant CLI validation. Added architectural boundary tests and as-built documentation.

### Sector 01
- Reviewed five pinned competitor repositories and narrowed product direction to supervised checkpoint coordination and verifiable review. No runtime change or performance claim. Real comparisons remain deferred.

### Sector 00
- Added maintainer/agent instructions, sector acceptance gates, baseline inventory and risk register, decision log, security boundaries, and continuity record.
- No runtime behavior, tests, dependencies or CI workflow changes in this sector.
- Baseline: eae40775398316a9eb563b0d6fff3fe4f59f5b1b; verification and exact changes tracked in issue #20 and its PR.

## 0.1.0a1 — engineering alpha (2026-11-29)
- Transactional SQLite coordination, separate Git worktrees, cooperative process supervision, checkpoint exchange and experimental provider adapters.
- Pinned contracts and acceptance checks, explicit exact-commit approval, create-only review branch.
- CLI plan/status/activity/recovery, disposable demo and scripted comparative smoke harness.
- 71 tests passed on Python 3.11/3.12; clean installed wheel and nine expected scripted outcomes verified in CI 46232916677.
- Authenticated provider validation, independent HCI/security evaluation, real-model benchmarks, license and stable release remain outstanding. No verified model speedup or adversarial sandbox claim.
