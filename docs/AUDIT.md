# Sector 00 — baseline audit

## Immutable baseline
- Repository: DanyVX/Concord, main, commit eae40775398316a9eb563b0d6fff3fe4f59f5b1b.
- [CI 46232916677](https://github.com/DanyVX/Concord/actions/runs/46232916677): both Python 3.11 and 3.12 ran 71 tests and returned OK; installed wheel CLI walkthrough, two demos and nine scripted expected outcomes passed; provider calls zero. Git 2.56.1 and Python 3.12.16 observed in scripted summary. One run is not a performance baseline with uncertainty.
- 45 tracked files, 9 branches (including main), 0 open PRs, open issues #11/#15/#18 at baseline. main API protected=false. No new Codex changes since the prior engineering commit: comparison 585e1a65c9bd78aabdcf79981a603bc874115f2a..eae40775398316a9eb563b0d6fff3fe4f59f5b1b changes only DEVELOPMENT_STATUS.md.
- Review level: full production module/workflow source read, test inventory by methods and assertions, documentation and examples reviewed at baseline (some long docs reviewed by headings/excerpts). This is static triage plus observed existing CI, not a line-by-line independent test audit or reproduced vulnerability report.

## File inventory (45)
| File | Role / review focus |
|---|---|
| concord/__init__.py | Public Board and BoardError API; keep compatibility. |
| concord/__main__.py | CLI dispatch, approvals, JSON/text and errors. |
| concord/board.py | SQLite ownership, events, fencing and submission evidence. |
| concord/checkpoint.py | Fixed snapshot, outbox, report retries and sealing. |
| concord/contracts.py | Manifest pin validation, base blob hash, run descriptor. |
| concord/workspaces.py | Git subprocess boundary, worktree identity and committed path audit. |
| concord/supervisor.py | Runtime database, process groups, dispatch, checkpoints and recovery. |
| concord/providers.py | Experimental vendor arguments, credential filtering/preflight. |
| concord/mcp_server.py | Two worker-bound MCP tools, JSON text. |
| concord/integration.py | Revalidation, detached merge, pinned checks and review ref creation. |
| concord/inspection.py | Read-only activity, plan review fingerprint and evidence status. |
| concord/demo.py | Disposable demo setup. |
| concord/benchmark.py | Scripted A/B/C fixture, baselines, timing and summary. |
| concord/benchmark_worker.py | Deterministic synthetic task logic. |
| tests/test_board.py | 15 tests: scope, atomicity, rollback, contention, tokens, paging. |
| tests/test_workspaces.py | 16 tests: real Git, paths, history, preservation and identity. |
| tests/test_supervisor.py | 8 tests: concurrency, lifecycle, recovery, process groups and env. |
| tests/test_agent_mcp.py | 10 tests: real stdio, outbox, exchange, adapters and gate logic. |
| tests/test_integration.py | 11 tests: pins, behavior, staleness, approvals, timeout. |
| tests/test_human_interface.py | 9 tests: CLI journey, preview, activity and errors. |
| tests/test_benchmark.py | 2 tests: schedule, real scripted trials and failures. |
| examples/coordination_demo.py | Board conflict example. |
| examples/workspace_demo.py | Git isolation and scope rejection example. |
| examples/live_provider_trial.py | Opt-in authenticated feasibility, no credentials in CI. |
| .github/workflows/ci.yml | Regression matrix, wheel build and installed CLI. |
| .github/workflows/live-provider-trial.yml | Pinned paid-trial workflow; pin is historical. |
| .gitignore | Generated Python, SQLite and env outputs. |
| pyproject.toml | Alpha package, optional MCP SDK, console entry points. |
| README.md | Product scope, overview, installation. |
| DEVELOPMENT_STATUS.md | Verified engineering record, external gates. |
| docs/ARCHITECTURE.md | Original proposed architecture; needs as-built map. |
| docs/REQUIREMENTS.md | Proposed functional/nonfunctional scope. |
| docs/CORE_SPIKE.md | Historical first slice; not current capability list. |
| docs/WORKSPACES.md | Worktree assumptions and audit. |
| docs/SUPERVISION.md | Lifecycle, controls and safety limits. |
| docs/AGENT_MCP.md | Snapshot contract, provider limitations and live trial. |
| docs/INTEGRATION.md | Pinned checks, approval and ref integrity. |
| docs/HCI.md | Heuristics and human-AI applicability; human study outstanding. |
| docs/QUICKSTART.md | CLI walkthrough. |
| docs/BENCHMARK.md | Scripted trial methodology. |
| docs/EVALUATION.md | Draft real study protocol. |
| docs/RESEARCH.md | Prior-art audit backlog. |
| docs/ROADMAP.md | Original engineering phases and external gates. |
| docs/LIVE_TRIAL.md | Manual credential-gated workflow instructions. |
| docs/RELEASE.md | Alpha scope, distribution and validation limits. |

## Dependency and authority inventory
CLI -> inspection/supervisor/integration/demo/benchmark. Supervisor -> workspace manager, Board, Checkpoint, contracts, provider adapters. MCP and checkpoint CLI -> checkpoint inbox/outbox only. Integration -> worker history, Board evidence, pinned base blobs, Git ref transaction. Git owns code/ref identity; SQLite board owns reservations/events; runtime SQLite owns observed process state and control intent; run.json owns pinned plan metadata; integration-result.json records checks, not acceptance. Multiple stores are not a single atomic transaction. Standard-library Python plus Git/Linux process facilities; MCP 2.0.0 optional; pinned vendor CLIs only in experimental live workflow. Build requires setuptools>=68. No mandatory third-party runtime dependency in core.

## Findings register
Severity is triage priority within the cooperative threat model, not a CVSS rating. Status O=observed configuration/code fact; H=hypothesis requiring reproduction; E=external blocker. Record fixes and exact CI evidence in subsequent sectors.

| ID | Priority | Status | Evidence and proposed validation | Sector |
|---|---|---|---|---|
| A-001 | High | O | main protected=false in branch API; inspect ruleset and available permissions; require PR and exact-head checks if owner/admin access permits. | 03 |
| A-002 | High | O | live-provider-trial.yml checks out 8f7366ac535d213d23ced1b3cb2146c0d4bf8c23, older than alpha; prevent stale release evidence; repin/review and verify no paid PR execution. | 05 |
| A-003 | High | H | board.checkpoint_snapshot returns first 100 events; Checkpoint.read repeats frozen page; supervisor advances only at successful step exit. Construct >100 events and check whether relevant decision delivery stalls at a synchronized boundary; preserve no-mid-step-update invariant. | 04 |
| A-004 | High | H | supervisor initialization/save_run/Board occur before main cleanup try; runtime schema initialization is multi-step; inspect partial startup, missing state, SIGKILL and status/control errors using fault injection. | 04 |
| A-005 | High | H | integration copies pinned scripts outside target, chmod 0400, uses shared OS identity; verify script identity immediately before/after execution and candidate/check evidence integrity under allowed cooperative changes, do not claim hostile-worker protection. Also test ignored file effects and drift. | 06 |
| A-006 | Medium | O | ARCHITECTURE.md proposes eight agent tools, task dependencies and expired leases; actual worker MCP has two tools and no automatic lease/takeover. Separate as-built architecture from future proposals; requirement traceability. | 02 |
| A-007 | Medium | O | ci.yml mixes version tags with pinned action SHAs; setuptools lower bound and transitive MCP dependencies not locked. Review supply chain, reproducible builds and supported version policy. | 09 |
| A-008 | Medium | O | supervisor and integration discard stdout/stderr; generic process exit/check failure may be hard to diagnose. Explore safe bounded diagnostics, opt-in and redaction without leaking secrets or untrusted terminal controls. | 07 |
| A-009 | Medium | O | RESEARCH.md explicitly a backlog; verify prior art, alternatives and positioning before adding functionality. | 01 |
| A-010 | Medium | O | scripted trial C adds overhead (independent example A 0.26414 s, B 0.197975 s, C 0.540062 s in one observed CI run). These single samples are not performance claims; measure repeatably before optimizing. | 08 |
| A-011 | High | E | #11 actual provider interoperability not verified; no keys or paid authorization. | 05/11 |
| A-012 | High | O | shared OS/Git metadata means no adversarial isolation; maintain explicit threat model and review accidental cross-run interference. | 03 |
| A-013 | Medium | E | #15 human study/independent review and #18 real-model benchmarking/license/approval outstanding; do not claim stable/open-source release. | 07/11 |

No runtime code is changed in Sector 00. These findings are queued for investigation, not silently accepted as fixed. A confirmed blocker discovered later must be resolved or contained before closing its sector.

## Sector 01 disposition
A-009: static competitive triage completed against five pinned repositories; see RESEARCH.md. Product direction established; independent competitor execution, literature review and comparative evidence remain deferred under #18. No novelty claim. A-001–A-008 and A-010–A-013 retain their prior dispositions.

## Sector 02 disposition
A-006: replace proposed architecture with current module, authority, lifecycle and FR-01–09 traceability. Extract deterministic planning from supervisor/inspection, preserve legacy imports, add standalone import/read-only tests. Remaining runtime risks stay assigned to their sectors; no architecture-wide correctness claim.

## Sector 03 disposition
A-001: main protected=false, rulesets empty, branch protection GET 403; no exposed settings write action. Owner-only repository protection remains deferred. A-012: workspace roots now reject overlap with shared Git metadata, including linked worktrees; add real-Git regression and inherited GIT_* override test. Same-user isolation and independent per-run claims remain explicit limitations. A-007: core action refs pinned to immutable commits; dependency/build locking remains Sector 09.

## Sector 04 disposition
A-003: freeze full bounded backlog, serve 100-event pages with contiguous cursor, record actual observed cursor. Overflow and incomplete synchronized read fail rather than publish misleading progress. Test real MCP/CLI pages and two-worker >100-event exchange. A-004: atomically persist descriptor and initialize runtime schema/rows, provide explicit partial-startup status/control errors and fault injection. Remaining SIGKILL, filesystem durability and same-user mutation limits are not claimed solved; preserved runs remain inspection-only.

## Sector 05 disposition
A-002: removed historical hardcoded live checkout. Manual main-only dispatch requires reviewed SHA equal to event revision, verifies checkout before secrets, and records exact source revision; PR preflight is credential-free on current event. Gate now requires exact named distinct candidate commits, unique observations and independently read committed peer bytes. Actual live models remain external #11; no compatibility claim from preflight.

## Sector 06 disposition
A-005: enforce exact detached integration worktree identity, clean tracked/untracked/ignored state, no hidden index flags, and copied check hash integrity before/after execution and publication. Six new real-Git regression cases; failed artifacts retained. Same-user transient changes, trusted scripts and repository filters remain threat-model limitations, not solved by hashes alone.

## Sector 07 disposition
A-008: add safe structured worker explanations, integration failure stage/check identity and status guidance. Do not retain raw output (privacy tradeoff); test synthetic marker non-disclosure and create-only evidence. External human evaluation and independent security/accessibility review remain #15.

## Sector 08 disposition
A-010: avoid identical repeated worker-state writes inside a single supervisor. Paired installed-package probe counts idle update calls, checks persisted timestamps and resume, and repeats scripted outcome checks. Evidence in Sector 08 PR and CI; no real-agent speedup inference.

## Sector 09 disposition
A-007: core action pins from Sector 03 retained; exact setuptools backend and CI-only constraints from observed dual-version resolver output. CI checks Git availability before discovery, rejects skipped/empty/failed suites, verifies installed dependency consistency and prints actual resolver state. Live preflight uses same constraints. Version constraints do not guarantee byte-for-byte reproducibility, hashes, platform-independent artifacts or absence of vulnerabilities.

## Sector 10 disposition
Onboarding now includes installed-wheel browser walkthrough, explicit positive/negative fixtures, unchanged source and local review-ref checks, bounded JSON and human-readable summary. Fixed fixtures only, no external repo or provider input. Contributor instructions and as-built map updated; no user-study claim.

## Sector 11 — cumulative audit and release boundary
Compared immutable Sector 00 base eae40775398316a9eb563b0d6fff3fe4f59f5b1b against accepted Sector 10 main 4e4ee9a7e5ce95a40d9404302bf4b0634cadd985: 11 merged sector commits, 49 changed files (17 added, 32 modified, zero removed), +1585/-236 lines before this documentation/version-only sector. All preceding sector issues closed, PRs #21–#41 (odd numbers) merged. Core tests rose from 71 to 93, both supported Python versions, with installed wheel, credential-free MCP/provider preflight, paired overhead probe and both browser scenarios verified. Final candidate changes only package version and audit/release documentation; final exact-head and main CI evidence recorded in PR #43. No independent Codex execution or independent human audit claimed.

| Finding | Final engineering disposition |
|---|---|
| A-001 | Deferred owner-only repository protection; main still unprotected at inspection. |
| A-002–A-006 | Scoped fixes verified in Sectors 02, 04, 05 and 06. |
| A-007 | Action and dependency version pins, strict tests; not hash-locked or security attested. |
| A-008 | Structured diagnostics; raw transcript retention deliberately omitted. |
| A-009 | Static pinned-source triage; independent competitor testing remains #18. |
| A-010 | Paused-window redundant state calls 38 to 0 across three paired trials; no model speedup claim. |
| A-011 | Authenticated live providers unverified, #11. |
| A-012 | Scoped Git metadata guard; same-user hostile isolation remains out of scope. |
| A-013 | Independent HCI/security/accessibility study #15 and real evaluation/license/distribution #18 remain open. |

Engineering alpha only. No API billing, keys, license decision, public package upload or stable tag. Remaining gates are not waived. Do not add features merely to extend the revamp; use evidence from real evaluation before scope expansion.

## Recovery issue R1 · Evidence integrity and operator trust

**Baseline** `b1c6171004393f7c7816cfed8bf6b49ff98c8445`, 29 December 2026. The owner's recovery brief requests local implementation after the assessment. Related FR-05–08, [#49](https://github.com/DanyVX/Concord/issues/49) documentation categories B, E, F, G, N and the [recovery queue](ROADMAP.md#recovery-work-from-the-29-december-2026-assessment). This change is independent of the draft documentation PRs. It does not authorize a merge or agent takeover.

**Reproduced before editing** in disposable Git demos after both original 108-test suites passed. Empty checks, a failed pass flag and an empty candidate roster all returned `recorded_checks_passed`. A missing board was recreated by publication validation. An empty result caused a KeyError traceback. A malformed contract caused a text-status traceback. An integer pass flag with a contradictory accepted flag produced a review ref. Source main stayed unchanged. Damaged evidence can mislead the maintainer even in a cooperative environment.

**Design and scope.** Make run identity, roster, pins and evidence typed read boundaries in `concord/{evidence,contracts,board,supervisor,integration,inspection}.py`. Reuse Git and existing SQLite authorities. Bind new persisted descriptors to runtime state while preserving the old two-worker shape. Open prior boards read-only. Resolve the checked candidate against the actual submitted commits, pins, pristine checkout and copied scripts before recommending publication or creating a review ref. Failures must preserve evidence and provide useful CLI results. Include related CLI, Git and diagnostics helpers, regression tests, integration and architecture docs, decisions, changelog and status. No new dependency or provider call.

**Alternatives and risks.** Merely hiding tracebacks leaves false successes. A new database or signing service would not solve cooperative state drift across stores. Full revalidation costs additional Git reads. Measure that cost and avoid full audits of active runs. Same-user malicious rewriting and a transaction spanning Git and SQLite are outside the guarantees.

**Acceptance.** Valid 2–8 worker runs and legacy approvals still work. Wrong or missing identity, invalid types, changed check copies, contradictory decisions, broken runtime rows and drift fail closed. Existing-only inspection never creates a missing board. Both text and JSON remain actionable. Verify on real disposable repos, review full diff, execute strict local suites and installed demos. Independent review, exact CI and any authorized upstream integration are separate evidence.

**Author verification.** The original suite passed 108 tests on both Python versions. New regressions initially reproduced false passes, false approval advice and a publication with contradictory flags. A second pass found that matching but changed step counts and a redirected acceptance directory still looked valid. The updated binding covers the roster, normalized scopes and totals. Verification rejects redirected copies. All 14 focused cases in `tests/test_evidence_integrity.py` passed in the development environment. Clean matrix, wheel and GitHub verification for a particular revision belong to the PR. No acceptance is inferred from the focused suite.

## Recovery issue R2 · Unambiguous plans and approvals

**Starting point.** Base `e25f7184114d169f70301f86126b87e1e4df59f3` contains the R1 evidence reader and 14 passing focused regressions. This independently testable part of the recovery queue addresses FR-04, FR-05 and FR-08. Baseline argument parsing treated `--app --al` as both execution and provider approval. The check and publication commands also accepted abbreviations. The JSON decoder accepted a second worker list in the same object. Python argument and Git diagnostics can repeat input or private output.

**Design.** Reuse strict JSON decoding from `evidence.py` in the human CLI. Use one small argument parser in the supervisor, checkpoint, MCP and live-trial entry points. Require full option names and one value per option. Keep errors useful without reflecting arbitrary input. Bind provider launches to the exact reviewed plan. Reject ambiguous model identifiers and review changed source before worker startup. Cover CLI, planning, supervisor, provider arguments, workspaces, checkpoint, live trial, tests, and related operator and release docs. No credentials or real model invocations.

**Tradeoff and acceptance.** Silent selection of the last value can execute a different command. Keeping abbreviations adds risk if a new option is introduced. The intentional compatibility change affects ambiguous inputs and unbound provider execution only. Existing valid local fingerprints and complete options must continue to work. Regression tests must reject duplicate keys, repeated and partial options, missing or stale provider approval, or a changed source before any run directory, worktree, payment or ref creation. Verify JSON errors and synthetic-marker privacy, both supported versions, and the installed CLI. A fingerprint identifies reviewed bytes and inputs, it cannot make a command safe.

**Scope refinement before further edits.** Include the activity reader in `inspection.py` because it displays board metadata directly and may follow a redirected board. Reject damaged labels and timestamps, and read sensitive report bodies only for an explicit `--details`. Extend only the pull-request path filter of the existing live-trial workflow to cover changes to its entry point and adapters. A PR must still be incapable of running the paid job. Check the dispatch conditions and the unchanged job body, and exercise the missing-credential and source-mismatch cases without provider execution.

**Author verification.** Seven initial approval regressions reproduced 22 failing assertions in disposable runs. Two further cases showed that default activity parsed report bodies and displayed damaged metadata. After repair, the 24 focused approval, CLI journey and adapter tests passed. The pinned clients reported Codex 0.172.0 and Claude Code 2.1.326 and their expected help flags. With an empty credential environment, shortened consent, source-revision mismatch and missing authorization material all prevented trial creation. Dispatch conditions and job definitions compare byte-for-byte with the parent. No model command ran. Full exact-revision matrix and wheel results belong to the draft PR.

## Recovery issue R3 · Repository administration and command boundaries

**Starting point.** Base `7182df84c5124ee2da41d103315cf75568d6cbe0` passed 24 approval, interface and adapter cases plus both core-only installed demo scenarios. [R1](https://github.com/DanyVX/Concord/pull/54) passed 122 tests per supported Python locally. A-012 remains relevant because each run has its own database and worktrees share Git metadata. Per-run locks do not coordinate linked checkouts. In a disposable Git 2.56.1 fixture a default commit also detached a maintenance process. Disabling automatic maintenance per command prevented it. The old process-group scan reads every process state on every pass and ignores unreadable entries.

**Design.** In `workspaces.py`, `supervisor.py` and `integration.py`, hold a nonblocking Linux advisory lock on the Git common directory for supervision and for each integration or publication operation. Use the existing database intent transaction to order dispatch with stop and pause, including intent changes during command setup. Keep PID reuse precautions. Filter by process group before reading process status and fail closed on uncertainty. Prevent automatic Git maintenance for supervised work without editing Git configuration. Update diagnostics, related operational docs, audit, decisions and tests. No daemon, new service or automatic restart.

**Tradeoffs.** A lock in an individual worktree misses linked checkouts. Persistent leases would require an owner-recovery protocol. The directory lock lasts only while a cooperating administrator is alive. It cannot contain independently launched commands or descendants after abrupt supervisor loss. Human confirmation of quiescence remains mandatory. Serialize even disjoint new runs on the same repository and keep unrelated repositories independent.

**Acceptance.** Exercise concurrent Linux processes and linked checkouts using disposable repositories. The second operation must be declined without new run or candidate, and subsequent operations after release must work. Status and emergency controls stay accessible. Test a stop racing dispatch, lost supervisor, child processes, unverifiable membership and failed lock paths. Preserve files and never signal a reaped or recovered PID. Recheck existing suites, installed cases and docs.

**Further scope from race review.** Verify that a run launched from a linked source cannot write run evidence inside its sibling checkout. Treat every accepted stop as a veto on integration, including one received during the last audit. Cover a missed observation deadline and avoid signaling a process group after an external reaper collected its leader. Include CLI exit codes, status and the same deadline rule for trusted checks. Prefer explicit uncertainty to accepting success first observed too late. The Linux scheduler still cannot guarantee hard real-time termination.

**Author verification.** Reproduced a second active linked-source run, overlapping administration, redirected locks, a missed stop during dispatch, a reaped leader reaching the signal path, and ambiguous process state. Follow-up tests reproduced all four additional safety cases above. After repair, 60 focused supervisor, worktree and integration tests passed, including 12 new guards. An isolated seven-sample process-list probe on a Linux host with about 3,765 process entries measured median empty-group inspection of 175.7 ms before and 11.9 ms with group filtering. This measures one local scan under unusually high process count. It says nothing about model speed. Exact full-matrix and CI evidence belongs to the draft.

## Recovery issue R4 · Content-dependent handoffs

**Starting point.** Base `3d0fbce72130f9a9b97d0b42d8351cc6357c58ff` passed 60 focused lifecycle, worktree and integration tests and both installed demo cases. A successful checkpoint currently releases consumers even when the producer emitted no required information. An earlier inbox read can also consume the relevant event. The unmerged [named-handoff change](https://github.com/DanyVX/Concord/commit/6c83e71bbfb1a50f1ba580c6b31a96fa01cc3d0f) addresses this on an earlier scheduler. Adapt that work and its tests to the 2–8 worker, versioned-run and serialized-dispatch implementation. Preserve the existing branch and credits.

**Design and boundaries.** Allow an optional `report_id` on each already-supported dependency. Match only the specified source worker, one-based checkpoint, handoff kind and request ID after the board commits the sealed outbox. Deliver named inputs through the frozen destination snapshot, even when an earlier command read their events. Surface the missing identity in status without raw messages. Cover planning, supervisor runtime and dispatch, read-only inspection and validation, CLI and MCP tool descriptions, diagnostics, real Git and multi-worker tests and operator docs. No extra authority, retries, graph inference, takeover, or changes to work assignment.

**Alternatives and acceptance.** Rewinding the normal cursor duplicates unrelated reports. Matching by message text or request ID alone can use stale information. Keep the state bounded to the declared edges. Require successful isolated delivery, fan-in, correct trust labels and no launch for failed sources, wrong producer, wrong kind, wrong step or absent report. Recheck legacy handoffs, lockstep synchronization, fingerprints, cycle detection and integration. A reported decision is untrusted data and never proof of correctness.

**Author verification.** The earlier three tests and three new multi-worker cases first failed because the current planner lacked named edges. The adapted code passed 36 focused planning, supervisor and multi-worker cases, plus one real checkpoint CLI to MCP stdio exchange. Cases include a report already read by an earlier command, matching request IDs from two producers, a missing input blocking a downstream chain, rejected failed outboxes, corrupt runtime metadata and successful three-way integration. These are controlled processes without model calls.

## Recovery issue R5 · Observed run metrics

**Starting point.** Base `95650cb9590d7309409baa6218cc1311946eacd4` passed the 37 focused handoff and scheduler tests and both installed demo cases. FR-09 asks for per-run timing, outcomes, interventions and available usage. The baseline overwrites control intent. Existing benchmark aggregates describe fixed scripts only. Inferring costs, interventions or time spent reviewing from a last state would mislead operators.

**Design.** Extend the new-run schema in `supervisor.py`. Count dispatched processes separately from provider calls. Capture a monotonic duration through supervision and retain each accepted pause, resume and stop with its timestamp in the same intent transaction. A broken request log must not block emergency stop when intent can be safely committed. Derive a versioned read-only `metrics` CLI export in `metrics.py` from one runtime snapshot and the verified inspection path, including source and candidate commit IDs. No uploads. Exclude paths, worker and run names, untrusted messages, arguments, credentials, PID and raw output. Include relevant operator, evaluation, architecture, test and continuation docs.

**Alternatives and acceptance.** Avoid an external collector or a second database. Do not backfill old runs. Test zero versus unknown controls, repeated requests, atomic failure, failed workers, timeouts, stopped, active and interrupted runs, private text, damaged logs, failed checks and local publication. Keep unavailable usage, charges, human time and repair time null. Confirm that incomplete evidence cannot yield a successful outcome. Do not expand any live evaluation gate or infer how long a human worked.

**Timing review before expanding tests.** `examples/live_provider_trial.py` originally intersected command launch and exit-observation windows. The supervisor polled after other work and recorded the end after cleanup. This can overstate overlap even if both exits are genuine. Track the last time the leader was actually seen running in `supervisor.py` and optional timing fields in `board.py`. Require positive overlap of the confirmed intervals for a new live trial. Verify the exact report request IDs, types and observed cursor without storing the messages in metrics. Exercise deterministic negative records, real simultaneous local subprocesses and the existing synthetic gate tests. No workflow dispatch, credential or billing change. Keep the old two-field timing shape readable as historical evidence only.

**Trial consistency.** Rehearse the same plan, board, process timing and immutable result checks using local fixture commands in place of the provider adapters in `tests/test_agent_mcp.py`. Reject a stopped or interrupted run, conflicting event order or counts, and impossible stage timing. A script checking well-formed mock records alone could miss a mismatch with actual board output. This test provides no evidence of model or provider behavior.

**Author verification.** Early tests reproduced the missing export, inflated command overlap, acceptance of impossible timing and interrupted trial data. Injected SQLite errors exposed both a lost emergency stop after transaction rollback and a pause without a log entry. Recheck the live owner after rollback and reject silent insert failure. All 56 focused metrics, trial, lifecycle and scheduler tests passed locally, including two local fixture processes exchanging peer decisions and a separate trusted stage that verifies and commits each file. The trial gate remains open. No vendor command or credential was used by that fixture.

## Recovery issue R6a · Bounded history audits and checkpoint reads

**Baseline.** The metrics candidate at `99d96f6b8099db26496206baf6bea2b08b197ae2` passed 163 tests per Python version locally and both installed demo outcomes. On a disposable Linux fixture, checking 256 commits launched 258 Git processes. Reading 8,192 events in 82 pages deserialized the entire backlog on each request. A single first page allocated about 15 MB of Python objects at peak. The earlier supervisor also fetched protected blobs before applying the 1 MiB limit.

**Plan.** In `workspaces.py`, cap the history query at the existing limit plus one and validate the complete linear chain first. Read raw NUL-delimited `git diff-tree --stdin` records in bounded batches. Require an ordered identity marker even for empty commits. Keep checks for intermediate edits, deleted paths, modes and normalized scope. In `contracts.py` check the pinned blob size at tree lookup, then verify the returned length. In `checkpoint.py` freeze events separately by sequence in the same SQLite transaction as the header. Page by index, keep the legacy JSON reader, preserve named handoffs and guard cursors, missing data and invalid metadata. In `supervisor.py` seal the outbox without reconstructing delivered payloads. Evaluate a synthetic before/after probe and update tests and operating docs.

**Tradeoffs and acceptance.** A net tree diff misses reverted edits. Fetching live events would break the fixed revision. Larger batches trade memory for fewer launches. Record matching paths, content digests and setup/read/seal cost on identical inputs. Require fewer Git launches and less first-page memory for large backlogs. Test malformed and missing records, history and path limits, empty commits, symlinks, submodules, large blobs, cursor retries, legacy reads, partial consumption, stable errors and MCP. Recheck the Python matrix and clean installed CLI. Split packaging and walkthrough verification into R6b after this work.

**Verification and cost.** Tests first reproduced per-commit launches, a history query without a limit, a partial protected blob accepted as complete and the cost of reading a whole inbox for every page. Fault injection also exposed invalid read receipts, a redirected checkpoint, an impossible short first page and an extra event. After repair, 52 Git, pin, planning and integration cases passed. A further 68 checkpoint, board, worker and supervisor cases passed. All 17 storage and checkpoint cases passed again after the last two guard fixes.

Two paired runs in opposite order compared `99d96f6` with `4e94b35` on Linux with Python 3.12.14, SQLite 3.53.1 and Git 2.56.1. The 256-commit fixture changed 13 paths and added then deleted a fourteenth. The frozen inbox used approximately 500 characters per message. Both revisions returned identical path sets and page content digests. The table reports medians from ten audits per revision and six inbox trials per size. Allocation peaks use two first-page samples per revision with Python's tracemalloc.

| Operation | Before | After |
| --- | ---: | ---: |
| 256-commit audit | 258 Git launches, 790 ms | 10 Git launches, 35 ms |
| Read 2,048 events | 348 ms | 66 ms |
| Read 8,192 events | 2,202 ms | 283 ms |
| Create, page through and seal 8,192 events including returned payloads | 2,278 ms | 481 ms |
| First-page peak Python allocation with 8,192 events | 15,006,795 bytes | 162,100 bytes |

Returning the complete observed event list from `seal()` took 121 ms versus 29 ms before, owing to per-event checks. Normal supervision requests only receipt metadata. A 100-event database cost 8 KiB more, and timings for a single page varied by a few milliseconds in either direction. These results characterize the disposable local workloads. Apply operation and content assertions in CI because host speeds vary.

## Recovery issue R6b · Installable local preview

**Baseline and risk.** Base `f5669cc0c539657d939b300fe43f8dfffa25941a` passed focused history and checkpoint tests and both installed scenarios. The current wheel identifies itself with the earlier preview version. The installed two-worker walkthrough tests agreement on a hard-coded value. It misses a named report, a producer failure, recovery and the new metrics. [PyPI metadata for MCP 2.0.0](https://pypi.org/pypi/mcp/2.0.0/json) listed five advisories with 2.2.0 as the first fixed 2.x version. Exposure through Concord's limited stdio interface was not established. The GitHub job logs on #58 also report forced Node 24 execution of older action pins.

**Plan.** Give this local build a distinct development identifier, `0.1.0a3.dev0`. In `pyproject.toml` and CI constraints, update the optional MCP SDK and its paired types to 2.4.1. Preserve the dependency-free core. Use reviewed immutable Node 24 action references across workflows with the existing credential, approval, revision and event restrictions. In `demo.py` and the CLI, add an opt-in three-worker named handoff fixture under the existing disposable demo command. Keep old scenarios. Exercise installation outside the source tree through the existing CLI walkthrough script, tests and CI, including a producer that exits after buffering a report. Require an explicit integration check, inspection and exact SHA approval on success. Update the quick start, release notes, decision and continuity records.

**Acceptance.** Test the original compatible and rejected cases, real report delivery and failed-worker recovery. Compare metrics with actual launch counts, lifecycle and observed Git state. A failed producer must preserve work and block the consumer. No failed run may publish. Require a clean core install, reproducible wheel on the same toolchain, both Python versions with zero skipped tests, actual SDK stdio exchange, dependency checks, fresh CI evidence and a runnable manual guide. The opt-in extra avoids a new command surface or service for first-time users. Real-client studies, licensing, release and independent review require separate evidence.

**Installed-entrypoint finding.** The clean core wheel exposed an unhandled import error from `concord-mcp --checkpoint …` with a stack trace containing the installation path. In `mcp_server.py` reuse the existing `MCP_MISSING` diagnostic and JSON error boundary. Add a regression for a missing SDK in `tests/test_preview.py` and exercise the console script on the installed core wheel. Keep the real stdio exchange in the optional installation.

**SDK compatibility during validation.** The updated SDK classified expected checkpoint refusals as unexpected exceptions. The two negative stdio cases returned an opaque error and printed tracebacks. Extend those real protocol assertions in `test_agent_mcp.py`. Map anticipated checkpoint failures to the SDK's documented `ToolError` in `mcp_server.py`, with actionable stable codes. Keep raw arguments, database errors and paths private. Recover with the valid cursor or request after a refusal.

**Author verification.** Four preview cases initially exposed missing handoff preparation and absent metric checks. The first clean wheel with the new scenarios then passed all four. A follow-up SDK test reproduced generic failures for an invalid cursor and a refused report. The adapter now returns the original stable codes, protects private text and allows a valid retry. All 31 focused approval, preview and SDK cases passed after this fix. For the 29 exact build and CI dependency pins, PyPI version metadata on 29 December listed zero active advisories after upgrading both MCP packages. This is a point-in-time package check. Manual review of the four workflows confirmed stable events, permissions, paid gates and checkout credential controls. The action revisions declare Node 24. Use the candidate PR for the clean matrix, installed cases and workflow evidence.

## R7a · Complete event and checkpoint evidence

**Scope and finding.** Release work under [#18](https://github.com/DanyVX/Concord/issues/18) and [#15](https://github.com/DanyVX/Concord/issues/15), starting at [#60](https://github.com/DanyVX/Concord/pull/60) head `49418d8987a4713f18c520e6c0e61bf3e95bf1aa`. Core CI and local runs passed 187 tests on both versions. In a disposable three-worker run, the removal of the seventh event left a 12-row history ending at 13. Activity skipped over the missing handoff and status still recommended review. In a separate SQLite fault test a suppressed event insert returned ID zero as a successful report.

**Plan.** Require a continuous, append-only board history, checked writes and unambiguous payload decoding. At integration, recheck observed checkpoints and declared handoff receipts against the reviewed roster and durable delivery order. Do not expose report text or turn peer statements into authority. Cover board, checkpoint, inspection and integration modules, disposable regression fixtures, audit, status, change log and the relevant operational documentation. This slice does not authorize new agents, live calls, automatic retries, acceptance or release.

**Choices and risks.** Checking only the largest ID overlooks interior gaps and truncation. Counting IDs alone overlooks removal of a final row. Use the existing SQLite sequence and transaction boundaries instead of adding a service or migrating a live run. Bound review work by the declared roster and existing limits. Preserve valid older runs and avoid reading message bodies on ordinary activity requests. A shared account that can rewrite all stores remains outside the integrity guarantee.

**Acceptance.** Reproduce the missing event and ignored write before repair. A silent board or outbox failure must not acknowledge delivery or release a dependent worker. A broken event or receipt must not yield a successful review or publication. Keep prior files and refs, preserve valid retries, check failure and legacy paths, rerun supported suites with zero skips, and test installed fixtures. Report exact CI and review separately.

**Control-path amendment.** Inspection found the same unchecked write pattern in supervisor intent, worker state and launch accounting. Include `concord/supervisor.py`, stable error guidance, `tests/test_metrics.py` and the supervision guide. Exercise suppressed writes using disposable SQLite triggers. An ignored pause, resume or stop must fail visibly and roll back the request. Loss of an auxiliary counter or log alone must never veto an emergency stop. A missing launch or transition must stop dispatch and keep counts unknown on interrupted work. Retain the existing no-op optimization for a repeated worker state. A second journal or changes to the on-disk schema would add recovery risks without fixing unchecked acknowledgments.

**Author verification.** The original eight board cases exposed fourteen failing assertions including subcases. A later impossible cursor still passed review until the checkpoint reader and reviewer shared page bounds. Removing the open board created an empty replacement, and a redirected consumer directory could raise a raw path error. The missing and redirected paths are now refused. After correcting a repeated trigger in the launch fixture, six control assertions failed against the prior implementation. Checks now preserve an actual stop even if only its history fails. The final focused groups passed 85 board, integration, evidence and protocol tests plus 54 supervisor, control, metrics and interface tests. Use the draft for the exact clean matrix, installed paths and external CI.

## R7b · Verify the opt-in trial before any billable command

**Scope.** [#11](https://github.com/DanyVX/Concord/issues/11) and [#18](https://github.com/DanyVX/Concord/issues/18), based on main `afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee` after [#61](https://github.com/DanyVX/Concord/pull/61). The exact tree passed 202 tests per supported Python locally and on the PR. This work is limited to credential-free preparation. Live calls, provider access, branch settings, licensing and release are excluded.

**Findings.** In an isolated checkout, both omitting the reviewed source and modifying a tracked module at the expected commit still reached credential lookup. With synthetic variables and mocked children, the supervisor's Git process received both provider key names. Trial Git also inherited an unrelated repository override. The trial checked CLI versions after execution and reported arbitrary version output. An installed isolated worker could differ from the imported source.

**Plan and alternatives.** Use the local command environment allowlist for supervisor and trial Git, preserve hooks and prompt restrictions, require a full reviewed source and compare tracked modules to the isolated installation. Verify official client versions in a fresh environment and emit only recognized values. Require the sealed board observations and trusted commit steps in addition to the current exchange and Git evidence. Offer a separate credential-free installation check. In the workflow check repository, protected main, dispatch approval, first attempt and actual current revision before the only secret-bearing step. A pinned checkout by itself cannot detect stale installed Python files or a later main. CLI probes identify versions, without authenticating a model.

**Files and acceptance.** Cover `concord/workspaces.py`, supervisor/provider and MCP boundaries, `examples/live_provider_trial.py`, its workflow, focused tests, security, trial and operator guides, change log, decision and status records. Test missing consent, dirty and mismatched sources, wrong tool output, unexpected child environments, incomplete run evidence and invalid revisions. Check pinned CLI flags, isolated worker bytes, SDK exchange, clean wheels, supported matrices, workflow syntax and exact CI. The added refusals can surface older local setup drift. Use a fresh environment and current reviewed checkout. Keep shared-account risks explicit.

**Adapter evidence amendment.** The supervised local Python fixture produced the same read and report fields as a stdio tool. These fields alone cannot establish MCP use. Include `concord/checkpoint.py` and protocol tests. In new private checkpoints count successful adapter reads and retain the read cursor when the adapter first inserts a report. Keep ordinary APIs, retries and older checkpoints readable. For the opt-in trial only, require each initial report to follow a complete adapter read and reconcile the sealed records with the observed exchanges. Refuse direct-only, mixed, missing and out-of-order evidence. Verify a local stdio exchange through the actual SDK without vendor commands. This records adapter use in a cooperative account and cannot authenticate a client on its own.

**Author verification.** The first boundary tests exposed inherited variables, optional review, an unchecked working tree and absent adapter checks. After the changes, 51 boundary, workspace and approval cases and 63 protocol, checkpoint, board and measurement cases passed in overlapping groups. The two supervised SDK clients produced four verifiable exchanges. The same-shaped direct-call fixture was refused as MCP evidence. An initial isolated smoke omitted Node from PATH. Its generic error prompted a new failure case and an actionable diagnostic. The 13 focused cases then passed. A fresh clone with the pinned CLI binaries returned `executed=false`. Missing revision, stale worker code, checkout drift including a hidden edit, wrong revision and absent credentials all blocked before any trial directory. Use exact candidate and post-merge CI for acceptance. No trial credential or live provider command was used.

**R7b review amendment.** A second Codex agent reviewing `e5f34318c8c8d1e5ff2c8abc87834de9d70183ae` in a separate checkout reproduced two false positives. After the real SDK exchange, modifying a sealed peer value, deleting the matching row or emptying the inbox did not invalidate the trial evidence. In a disposable environment with the correct distribution metadata but missing SDK server code, setup still passed. This is an AI engineering review under a shared identity. Independent human validation remains open.

Check every sealed trial inbox against the exact ordered board slice in the existing receipt transaction. Reject missing, additional, malformed or changed input. Retain the lightweight ordinary status and paging paths. Verify the isolated SDK can actually construct Concord's MCP server in a clean home after checking the module bytes, without opening a checkpoint or connecting a client. Extend the real protocol tests, setup tests, trial guide and evidence for the new head. Reproduce both failures, rerun the original fault probes, both supported suites, fresh installs and exact CI.

**R7b second verification.** All nine executed jobs on the first PR head passed, yet the separate review found the two missing safeguards. The extended SDK test first accepted all five damaged inbox cases. The revised check now rejects changed, malformed, missing, empty and additional input while the restored checkpoint still verifies. Replaying the reviewer's original isolated probe confirmed all three corruptions were refused with `INVALID_CHECKPOINT`. The private environment with removed server code continued to pass dependency metadata checks. It now fails setup with `TRIAL_INSTALL_MISMATCH` and no trial command. All 37 focused cases passed. Consult the PR for the new head's local installation and CI evidence.

**Owner handoff amendment, 30 December.** The owner requested a root `plan.md` both sessions can follow, with one agent per session and no delegated helpers. Add the queue to this candidate, point to it from `AGENTS.md` and the continuation record, and leave the older governance drafts #50–53 unchanged. One maintainer owns integration, queue updates and release engineering. An independently started session can work in a separate checkout on bounded operator-study documentation. Keep claims, live work and owner-only gates distinct. A single shared checklist with two writers would itself create conflicts. Check file links, exact refs, non-overlap, and that the revised head preserves the same tested code. The queue cannot schedule or start another conversation.

## R7c · Verify the preview artifact and dependency files

**Scope.** Independent build preparation under [#18](https://github.com/DanyVX/Concord/issues/18) while [#62](https://github.com/DanyVX/Concord/pull/62) is reviewed. Main `afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee` passed 202 tests per Python. Starting tree from `e5f34318c8c8d1e5ff2c8abc87834de9d70183ae` passed 211 per version locally. Reconcile and verify again on the actual integrated main before proposing this slice. Keep #50–53 separate.

**Observed.** Two builds of the same revision and timestamp with the same Python and setuptools but different file creation masks produced different hashes. Permissions differed in 22 members. In a disposable checkout, leaving `build/lib/concord/obsolete.py` in the ignored build directory caused the old file to ship in the next wheel. The preview installation checked the application entry point but did not detect this extra module. CI pinned versions without validating dependency file hashes. The CLI installer ran package lifecycle scripts.

**Plan.** Build `0.1.0a3.dev1` from two fresh directories of allowlisted Git blobs with normalized permissions and the commit timestamp. Verify file membership, exact module bytes, metadata, console commands and the wheel's internal RECORD. Compare whole artifacts and emit a small revision and checksum manifest. Enforce hash-pinned binary installation in CI for the supported Linux x86-64 runners. Check the optional SDK closure and build backend against reviewed versions. Lock the official CLI dependencies and use their pinned platform binaries with installation scripts disabled. Retain a dependency-free core. Use the four existing workflows, `requirements/`, build example, tests, package metadata, README, changelog, security, quick start, trial, dependency, release and continuity documentation. No publication, licensing, live execution or new runtime dependency.

**Alternatives and acceptance.** Cleaning a developer's checkout risks losing work and does not verify wheel contents. A version pin alone does not identify an artifact. Constrain the CI platform explicitly and document that other platforms require separate validation. Exercise stale outputs, modified files, duplicated entries, changed entry points, invalid records, locked input drift and wrong dependency hashes. Build twice and verify installation outside the checkout with provider credentials absent. Check the real console scripts, both full suites, four walkthroughs, dependency consistency, workflow syntax, exact CI logs and a post-merge rebuild. Determinism on a fixed toolchain does not imply authenticity or universal byte identity.

**Integration and operator guidance amendment.** Main `5977954cc12b1369033a64a98f214394e6092618` now contains the corrected trial preflight and the owner's single-agent [work plan](../plan.md). The integrated build work starts from `b2a0fc6b1335f970f5b902c782bc136c04612077`. The owner asked how separate sessions discover current work. A private chat and local edits are invisible to the next session. In `plan.md` and `AGENTS.md`, require a visible branch claim, a scoped draft PR record and an explicit handoff before another writer takes over. Check the actual GitHub branch and PR from a fresh checkout. Do not add recurring jobs or trigger other sessions.

**R7d · Operator checks under #18.** Verify the build and accompanying operations guide together in the same PR. Extend `docs/RELEASE.md` with a safe quiescent backup, restoration at original absolute paths, version fallback and diagnosis. Link from the walkthrough, work plan and status. Copying only the SQLite file omits Git metadata, linked checkouts and uncommitted edits. Carry out disposable drills for success, expected rejection and worker failure, checking every saved file, SQLite integrity and foreign keys, Git objects, linked worktree paths, source main, review refs and metrics. Retest installed examples, controls and the supported local bounds. Preserve the prior preview. A successful drill does not certify other versions, live backups, remote storage, human acceptance or release readiness. Keep final SHA-bound verification outside the tested commit.

**Observed checks before the final candidate.** On the reconciled source, all six build and lock tests passed. Pip rejected an altered build wheel. npm rejected a changed integrity entry. The native tools passed version checks with lifecycle scripts disabled. The verified wheel from `b2a0fc6b1335f970f5b902c782bc136c04612077` passed all four installed examples. Three stopped fixtures created by `0.1.0a3.dev0` survived archive and restore at their original paths. Their 305 files matched byte for byte. All 13 SQLite databases and 13 worktrees passed consistency checks. Both CLIs reported the same recorded outcomes. The failed worker's unfinished edit survived. Repeat on the exact proposed revision and check GitHub evidence before integration.

## R9 · Single release queue

At main `eea1025672ab73bc0d554f0a837226f823b9bf37`, the work plan still assigns two sessions, lists merged #63 as unfinished and omits the release draft #65. The owner reassigned the work to one maintainer and prioritized two real coding agents within 24 hours. Keep the existing branches and [one ordered queue](../plan.md#work-queue). Retaining two competing queues risks repeating work and confusing a prepared study with human validation.

The first edit is [the plan](https://github.com/DanyVX/Concord/commit/c63018658077cf22f2da95481ea6774dc7529625). Align AGENTS.md and DEVELOPMENT_STATUS.md with it. Preserve referenced headings, verify links, open heads and CI, and distinguish local inference from the vendor-specific [#11 gate](LIVE_TRIAL.md). This documentation change does not authorize spending, participant contact, changes to settings or a release. The local demonstration has its own engineering review.
