# Architecture and revamp decision log

| ID | Decision | Rationale / alternatives | Status |
|---|---|---|---|
| D-001 | Keep CLI-first, cooperative local Linux alpha | Existing system works without cloud or GUI; a broad rewrite would increase scope before real usability evidence. Revisit only with evidence. | Retained |
| D-002 | Separate engineering gates and external validation | Allows independent testing without credentials or participants, while preserving real interoperability, security/HCI and stable release evidence requirements. | Retained |
| D-003 | GitHub is source of truth; one branch/PR per sector or scoped change | Traceable exact refs, diffs, CI and recovery; avoid direct main updates or relying on conversation memory. Actual admin enforcement remains A-001. | Adopted |
| D-004 | Sector 00 documents only | Establish baseline and acceptance gates before modifying behavior; no speculative refactor. | Adopted |
| D-005 | Keep prior-art investigation ahead of feature expansion | Compare existing tools and actual user needs before adding functionality. Do not assume novelty. | Adopted |
| D-006 | Review independently of implementer summaries | Actual diff, source, test evidence and scope review required. Author-side review must not be misrepresented as independent human review. | Adopted |
| D-007 | No paid calls, credential provisioning, license or stable release decision | Owner has no API keys; deferred external gates #11/#15/#18 remain explicit. | Retained |

Add a new entry only for a meaningful architectural or scope decision. Include alternatives, evidence, consequences and superseded decisions where applicable.

### D-008 — Focus over feature parity (Sector 01)
Retain the two-worker CLI as an experimental comparison framework. Foremerge, Dibs, Grit, Shard and AgentXFlow overlap materially; adopting an existing tool is a valid alternative if real trials show insufficient value. Reject broad feature parity, automatic merge and speculative semantic scheduling. Keep human approval, checkpoint boundaries and evidence-based evaluation as design constraints, not uniqueness claims. Source pins and unknowns in RESEARCH.md. External competitor execution and empirical claims remain deferred under #18.

### D-009 — Independent planning boundary
Move validation and read-only plan review into planning.py; preserve legacy imports and fingerprint semantics. Remove duplicate CLI validation. This avoids the supervisor/inspection import cycle without introducing an abstraction layer or new dependency. Keep separate Git/SQLite authorities and other module boundaries; no broad rewrite. Regression and isolated-import tests establish the boundary.

### D-010 — Protect Git metadata and pin CI actions
Reject workspace roots that intersect Git common metadata in addition to the source checkout; linked worktrees make the prior check insufficient. Keep trusted Git configuration rather than promise a hardened sandbox. Pin core checkout/setup-python/upload-artifact to exact reviewed commit refs. Branch protection is an owner-only deferred gate (403; no write action). Do not silently change bypass or review policy.

### D-011 — Page within an immutable checkpoint, not live board
Freeze a bounded 2048-event inbox (greater than maximum events from two 32-step workers with 16 reports each) and serve at most 100 events per read. Track contiguous observed cursor; reject skipped pages and partial synchronized reads. No unsolicited updates, live context mutation, or unlimited response size. Older incomplete checkpoints are inspection-only. Atomically initialize descriptor/runtime schema instead of introducing a cross-store transaction or automatic takeover.

### D-012 — Bind live evidence to reviewed dispatch revision
Replace stale fixed source pin with explicit full reviewed SHA matching main dispatch event; checkout is immutable and verified before secrets. Keep pinned CLI versions and main-only environment, explicit billing consent. Verify candidate Git bytes independently and reject duplicate or missing worker evidence. No automatic paid trial or subscription-auth assumptions.

### D-013 — Pristine integration checkout and copied check integrity
Require detached exact SHA, clean index/worktree including ignored artifacts and no hidden index flags. Check copied regular script hashes around execution and before publication; use -B to prevent Python cache drift. Reject rather than silently clean. This intentionally narrows check output behavior; trusted scripts may use separately managed temporary directories. Avoid per-check duplicate worktrees or unsupported adversarial guarantees.

### D-014 — Structured diagnostics instead of raw transcripts
Persist bounded semantic failure data, not raw subprocess output. Shared atomic create-only JSON writer avoids duplicated evidence implementation. User receives reason and next step; no secret-bearing logs by default. Full opt-in raw diagnostics deferred pending a safe design and user evidence.

### D-015 — Suppress identical state transactions
Cache only last successful worker update per supervisor, including details. Meaningful transitions remain persisted. Prefer a measured operation-count reduction over scheduling changes or batching that could compromise observed lifecycle. Paired probe measures idle transaction attempts and confirms resume and scripted outcomes.

### D-016 — Constrain the tested environment without adding core dependencies
Pin setuptools 84.2.1 (https://pypi.org/project/setuptools/84.2.1/) and constrain the optional MCP graph observed in CI 46236830524. Keep constraints CI-only rather than impose the full graph on all consumers. Require pip check, resolver evidence, Git availability and no unexpected skipped tests. Version pinning is not a full hash lock or security attestation; review dependency updates in separate PRs.

### D-017 — Browser demo without a hosted agent service
Use a fixed credential-free Actions workflow instead of an unnecessary web server or GUI. It exercises the installed CLI on two disposable repositories and scripts approvals only for those fixtures. Public completed runs are inspectable; manual dispatch requires repository access. No arbitrary user commands, external project execution or live agent claim.

### D-018 — Finish a tested engineering preview, not a stable release
Increment to 0.1.0a2 after cumulative audit. Keep verified source, wheel and demos in GitHub Actions; no registry publication, license grant or release tag. No runtime expansion without new evidence. External gates remain explicit and separate from engineering acceptance.

### D-019 — Worker and snapshot bounds

[Milestone 2.1](MILESTONE_2.md) supersedes the two-worker limit in D-008 and the 2,048-event bound in D-011. The scheduler accepts 2–8 workers. At most 8 × 32 × 17 = 4,352 step reports and observations, plus registration, claims and submissions, fit in an 8,192-event frozen inbox. The page size remains 100. These bounds apply to supervised runs, not to arbitrary direct board calls.

### D-020 — One evidence check for review advice and publication

[R1](AUDIT.md#recovery-issue-r1--evidence-integrity-and-operator-trust) reproduced optimistic status and inconsistent results. Status reuses the read-only verification path for completed runs. The cost is extra Git reads when evaluating a candidate. Favor consistent approval advice over a stale cached result. Bind new descriptors to runtime state, keep historical two-worker reads, validate records and verify the actual ordered merge parents. A digest can catch drift across stores. It cannot authenticate a shared OS account. No changes to the reviewed plan fingerprint algorithm, live-provider permissions or source branch.

### D-021 — Exact execution consent

Require full, unique CLI options and unique JSON keys. One shared parser handles user commands, worker entry points and the experimental trial. Keep the fingerprint algorithm unchanged. A legacy local command can still be invoked without a fingerprint, but a potentially billable provider plan needs the reviewed fingerprint and separate permission before setup. Omit raw arguments and Git stderr from failures, and exclude event bodies from default activity queries. The useful tradeoff is less diagnostic detail in exchange for lower disclosure risk. See [R2](AUDIT.md#recovery-issue-r2--unambiguous-plans-and-approvals).

### D-022 — Lock shared Git administration and order worker launch

Use the existing Linux and SQLite facilities. A nonblocking lock on the Git common directory coordinates all linked sources without a stale lease file. Serialize actual dispatch with accepted controls. A stop vetoes downstream integration. Command completion has to be observed within its deadline. Filtering processes by group before opening status files reduces unnecessary reads. Uncertain membership blocks success, and abrupt supervisor loss still requires manual quiescence checks. See [R3](AUDIT.md#recovery-issue-r3--repository-administration-and-command-boundaries).

### D-023 — Reuse the named report proposal

Adapt [6c83e71](https://github.com/DanyVX/Concord/commit/6c83e71bbfb1a50f1ba580c6b31a96fa01cc3d0f) to the current scheduler. A handoff may require a specific buffered report after the producer checkpoint commits. The consumer receives it even after an earlier ordinary read, with the same trust label as the original event. Retain only named bindings in memory. Successful command completion alone remains sufficient for unnamed edges. This gives content-dependent steps an explicit prerequisite without giving messages control authority. See [R4](AUDIT.md#recovery-issue-r4--content-dependent-handoffs).

### D-024 — Count recorded control requests and report uncertainty

[Per-run metrics](SUPERVISION.md#measure-a-run) reuse inspection and a single runtime read transaction. Keep intent and the accepted request together. If logging breaks, an emergency stop can still be recorded with unknown history after rechecking the supervisor. Use a monotonic clock for elapsed time and a wall clock for timestamps. Intersect confirmed lifetimes when testing process overlap. An exit observed after polling delay can inflate measured concurrency. Provider launches, API calls and human effort are separate quantities. See [R5](AUDIT.md#recovery-issue-r5--observed-run-metrics).

### D-025 — Preserve intermediate edits and page the fixed inbox

Validate up to 1,000 single-parent commits before feeding groups of 32 to Git. Require ordered commit markers, including empty commits, and inspect both sides of renames. Store each new frozen event by sequence in the existing checkpoint database. Read only the requested range and retain the original reader for earlier JSON snapshots. Before seal, compare the inbox bounds and size against the recorded revision. This adds a small table and keeps the public cursor and event format stable. See [R6a measurements](AUDIT.md#recovery-issue-r6a--bounded-history-audits-and-checkpoint-reads).

### D-026 — Identify the local build and exercise the installed interface

Use a development version to distinguish the new wheel from the earlier 0.1.0a2 artifact. Keep real client dependencies optional. Pin the MCP SDK and corresponding types at 2.4.1 to move beyond the advisories on 2.0.0, and expose safe, actionable checkpoint errors through the SDK's supported tool error. Upgrade the workflow action pins to Node 24 revisions. Exercise consent, real worktrees, a named dependency, a failed command and recovery through the installed CLI. [R6b scope](AUDIT.md#recovery-issue-r6b--installable-local-preview)

### D-027 — Check durable receipts before relying on them

A maximum event ID alone missed a removed handoff. Combine continuity and checked row counts with the bounded checkpoint history already retained by the supervisor. Validate named inputs using the consumer's sealed copy and verify cursor order across steps. A suppressed control write must roll back its request. An emergency stop can still proceed if the auxiliary history is unavailable. Keep evidence for diagnosis and preserve the cooperative trust boundary. [R7a evidence](AUDIT.md#r7a--complete-event-and-checkpoint-evidence)

### D-028 — Prove setup separately from authenticated execution

Keep local verification free and isolate external version probes from the operator's private environment. Bind the trial to an explicit reviewed checkout and the Python sources used by isolated workers. Refuse stale installs and arbitrary version output. Retain adapter read counts and first-insert cursors locally to distinguish tool use from fallback activity without logging extra message text. Keep older ordinary checkpoints readable. Only the optional live evidence gate requires these new observations. [R7b scope](AUDIT.md#r7b--verify-the-opt-in-trial-before-any-billable-command)

### D-029 — Build from reviewed inputs and keep stopped runs together

An ignored build directory changed package membership. The creation mask changed archive bytes. Build twice in isolated directories from the reviewed Git blobs, with fixed modes and the commit timestamp. Verify every member independently and record the source and digest. Keep the core free of runtime dependencies. Lock the tested Python wheel files and optional CLI tarballs for Linux CI. Roll back by selecting the retained environment. Restore the complete stopped Git and run trees at their original paths. [Build and recovery procedure](RELEASE.md#build-verify-and-roll-back)
