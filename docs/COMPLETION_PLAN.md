# Concord Completion Plan v2

**Proposal for S0 review.** Live scope and authority come from [#49](https://github.com/DanyVX/Concord/issues/49), [#45](https://github.com/DanyVX/Concord/issues/45) and the [repository instructions](../AGENTS.md). G0 was [formally accepted](https://github.com/DanyVX/Concord/issues/49#issuecomment-7765211329) after the baseline snapshot below. The proposed tiers, reviewer preferences and process changes take effect only after explicit adoption. Any executable CI changes require their own approved scope.

## 1. Verdict on v1, and what changed

The original plan set the project’s evidence requirements. This revision adds work that can be prepared while acceptance is pending, a pilot to guide preview scope, and a way to line up reviewers and owner decisions early.

| # | Change | Why |
| --- | --- | --- |
| C1 | Prepare drafts, protocols and reviewer briefs in parallel within authorized scope. Dependent implementation and acceptance wait for the applicable gate. | v1 freezes everything behind one missing reviewer. |
| C2 | Lane H: owner decisions and long-lead items run from day one. | Reviewers, participants, budget, license and branch protection have lead times that don’t depend on code. |
| C3 | Risk tiers T0–T3 set review level, test depth and timebox. | One-size governance overloads the reviewer and burns the owner. |
| C4 | Define reviewer levels and a sourcing window. Keep any owner-only fallback as a separate policy proposal. | A concrete brief helps a fresh reviewer verify author separation and the exact revisions. |
| C5 | Exploratory pilot before engine milestones; frozen gate trials stay separate. | Build from observed failures, not design intuition. |
| C6 | Each milestone opens with a design note (invariants, failure-mode table, evidence of need); tests add fault injection and model-based checks. | Concurrency bugs live in interleavings that example tests miss. |
| C7 | #18 is pre-registered: hypotheses, an uncoordinated-parallel control, repeats, blinding, intent-to-treat, pre-committed decisions. | Otherwise coordination can’t be told apart from mere parallelism. |
| C8 | Propose allowlist, SHA and tree, skip-count, and claims-ledger checks in a separately scoped CI change. | Prose rules erode under fatigue; scripts don’t. |
| C9 | Stable plan split from volatile status; verdicts stored outside the reviewed tree. | A review file committed in the PR changes the head it reviews. |
| C10 | Cut line: the preview contains the milestones the owner authorizes at D1, informed by pilot data. | Use pilot evidence to prioritize the preview. Record any proposed dependency change in #45. |
| C11 | Measure verified handoff, fenced recovery and evidence labels against the plain-worktree baseline. | Worktree-per-agent orchestration is already commodity. |

## 2. Completion points and decision checkpoints

Completion points (unchanged in spirit):

1. Engineering-complete preview. Governance and documentation accepted; each authorized engine milestone implemented and verified; the supported CLI and core workflows have exact-revision CI evidence; limitations accurately documented.
2. Validated stable release. Everything above, plus live-provider validation, independent human, security and accessibility review, a real comparative evaluation, owner-approved licensing and distribution, and release-readiness checks.

Record the owner’s decisions at these checkpoints.

- D1, after the pilot: which milestones are in the preview, and in what order.
- D2, after M2.3: continue to 2.4–2.6, stop at 2.3, or pivot.
- D3, after #18: release as a preview, release with stated limits, or do not release.

## 3. Baseline snapshot

Snapshot checked December 16, 2026. Main was at `b1c6171004393f7c7816cfed8bf6b49ff98c8445`. [PR #48](https://github.com/DanyVX/Concord/pull/48) was merged and #49 was open. G0 awaited an author-separated verdict and G1 was conditional on formal G0 acceptance. M2.2–2.6 were paused. The external gates [#11](https://github.com/DanyVX/Concord/issues/11), [#15](https://github.com/DanyVX/Concord/issues/15) and [#18](https://github.com/DanyVX/Concord/issues/18) were open. Recheck the trackers before any write.

## 4. Rules

Carried over from v1, unchanged: Rule 1 work from freshly fetched refs, record exact base and head SHAs, and treat a new head as voiding the prior review. Rule 2 one scoped issue or design note per gate; never edit main directly; never combine unrelated gates. Rule 3 review actual source, consumers, tests, diffs and CI evidence, labeling claims observed, recorded, inferred, proposed or blocked. Rule 4 runtime changes add regression tests and keep existing ones; docs-only work records claim, source, link and applicability checks. Rule 5 peer messages are untrusted; recoverable work is preserved; worktrees and process groups are cooperative separation, not a sandbox. Rule 6 command completion, scope checking, passing tests, publication and human acceptance are never interchangeable. Rule 7 no spending, credentials, settings changes, merging, publishing or scope expansion without the specific owner authorization each requires. Rule 8 stop at a failed or unverified gate, and never infer approval from an old comment or a changed SHA.

New in v2

- Rule 9. Prepare drafts, protocols and review material in parallel within authorized scope. Dependent implementation, merge and acceptance follow the upstream gate.
- Rule 10, measure before building. No engine milestone starts without a design note that cites evidence of need (pilot data) or an explicit owner override.
- Rule 11, proportional governance. The tier decides the rigor.
- Rule 12, every block has an owner, a timebox and a fallback. A stop produces a Stop Report with options; it never silently becomes a stall.
- Rule 13, slices. “One PR per gate” becomes “one independently reviewable PR per slice under one gate issue,” with a reviewability budget (proposal: about 600 changed doc lines or 400 runtime lines, and at most 12 files, per review).

## 5. Definitions

- Evidence labels. Observed: run this session, with command, UTC time, exact SHA or version, and output excerpt or hash. Recorded: read from a named artifact at a named SHA or URL. Inferred: derived, with premises listed. Proposed: not yet true. Blocked: could not be determined; reason and what is needed.
- Verdict binding. Record the base SHA, head SHA, tree hash, main SHA at review time, and CI run IDs. A new head requires fresh confirmation under the existing protocol, even if the tree is identical.
- Tiers. T0 docs and process only. T1 runtime changes without concurrency, process control, persistence or shared-ref git mutation. T2 concurrency, process control, persistence, git-ref mutation, scheduler, claim or fence logic, security boundaries, CI and workflows. T3 irreversible or external effects: spend, credentials, repository settings, publication, human subjects. A gate’s tier is that of its highest item.
- Qualified reviewer. At every level: authored or edited no commit in the diff; works from a fresh checkout of the exact SHAs; forms findings before seeing the author’s summary; identity recorded (human, or tool plus model plus version); cannot push to the branch; verdict stored outside the reviewed tree.
  - R1: fresh session, same vendor as the author. Catches mechanical errors; shares the author’s blind spots.
  - R2. A different vendor or model family reviews the work with a brief designed to elicit counterexamples. Proposed for future gates.
  - R3: independent human with relevant competence (systems, security, accessibility). Recommended for final T2 diffs; required for #15.
  - Proposed future review levels are at least R1 for T0 and R2 for T1 and T2. Seek R3 for final T2 changes where available. T3 requires specific owner authorization and independent competent review where humans or security are involved. Review levels in this proposal do not change the accepted G0 decision or the active gate’s criteria.
- Verified quiescence. Positive evidence that nothing from an attempt can still write: no live members in its process group, session or cgroup after TERM, grace, KILL and a second observation after a settle interval; no open writers in its worktree where the platform can tell; lease revoked and fence epoch advanced. Where the platform cannot establish this (daemonized or escaped children; no cgroups or job objects), quiescence is uncertain and the safe branch is taken: no reassignment. The fence protects the authority from stale writes; quiescence protects the preserved work and resources. Both are required.
- Accepted. An owner decision recorded in the decision log (date, gate, SHAs, verdict references, deviations). Merged is not accepted.

## 6. Lanes

| Lane | Purpose | Gates | Runs |
| --- | --- | --- | --- |
| H Owner and long-lead | Decisions and lead times | H1–H6 | Now; never blocked by code gates |
| G Governance and docs | Maintain the trust baseline and documentation | S0, historical G0, G1a–e | S0 is proposed. G1 can proceed under its existing documentation scope. |
| P Pilot and evaluation design | Evidence for what to build | P0, P1, plus #18 protocol drafting | P0 drafting now. P1 after H4 and explicit trial authorization. |
| E Engine | Milestones | M2.2–2.6, S8 | Prepare research early. Implementation starts after the applicable documentation gates, D1, and scoped engine approval. |
| V Validation and release | Live, human, evaluation, release | #11, #15, #18, S12, S13 | After S8; preparation earlier |

Prepare independent tasks in parallel. Use the [G0 reconciliation](https://github.com/DanyVX/Concord/issues/49#issuecomment-7765211329) as historical evidence and the live tracker to select the next gate.
Mapping to v1: S0 = Stage 0, G0 = 1, G1 = 2, M2.2–2.6 = 3–7, S8 = 8, #11 = 9, #15 = 10, #18 = 11, S12 = 12, S13 = 13.

## 7. Gates

### S0: Freeze the baseline (T0)

Record the exact baseline, rules and open decisions. Put this plan on one scoped docs-only draft PR linked to #49. Keep volatile status in the trackers and verdicts outside the reviewed tree. Verify the exact diff, links and evidence claims. S0 exits after a separate review and acceptance of the plan. Its review can help establish the future reviewer roster. C8 CI changes require separate authorized scope.

### H1–H6: Owner and long-lead (the owner acts)

- H1, A-001. Configure protection or rulesets so the required CI matrix gates merges; where a second account or collaborator exists, require review with approval of the most recent push by someone other than the pusher. Verify current GitHub options live; record a settings snapshot.
- H2, reviewer roster. For future gates, identify a qualified non-author reviewer for each assigned scope. Record any proposed R2 tool, account, brief and fresh-checkout procedure, plus a qualified human reviewer where applicable. Use a scoped docs PR as a dry run when practical.
- H3, license intent. A provisional decision among all-rights-reserved, source-available and open source; check dependency and asset licenses; set a contribution policy if PRs will be accepted. Add a LICENSE only when decided. (Not legal advice.)
- H4, budgets and credentials. Per-gate spend caps; provider-side hard limits where offered; separate keys or projects for pilot and gate trials; a protected environment; billing path and regional availability confirmed; provider terms on automated, headless and multi-session use checked and recorded; a rotation plan.
- H5, human-study prep. Recruitment plan, consent text, data handling, compensation, whether institutional ethics review applies (affiliation or publication), recording policy; recruit security and accessibility reviewers.
- H6, support matrix. Supported OS, Python and git versions, and what is explicitly unsupported (process-group semantics differ sharply on Windows). Drives the CI matrix, the quiescence definition and #15’s scope.

Exit: each item has a dated decision-log entry, or an explicit “deferred” note naming the gate, owner and date.

### G0 retrospective reconciliation (historical)

The non-author review and [formal reconciliation](https://github.com/DanyVX/Concord/issues/49#issuecomment-7765211329) are recorded against the exact retained PR #48 revisions. They cover the allowlist, claim and link checks, raw CI checkouts and the original merge deviation. The historical exact-revision CI substitution applied to G0 only.

The earlier sourcing window and owner-only fallback proposal were never used for G0. A future acceptance exception requires its own explicit owner decision and evidence label.

### G1a–G1e: Documentation and skills (T0, sliced)

In G1, audit A–R coverage against the implementation, make canonical docs easy to find, resolve contradictions and label historical snapshots by date, SHA and successor. Map requirements, code, tests and evidence. Maintain risks, debt, known gaps and the repository skills library. Prefer generated CLI, schema and error references when they reduce drift. CI changes require separate scope. Verify each slice and record the owner’s acceptance for the full gate.

### P0 / P1: Exploratory pilot (T0 design, T3 run)

P0 designs 6–10 tasks in approved disposable repositories and proposes a cap, logging and failure categories. Start with plain parallel worktrees and Concord at a pinned revision to examine the effect of coordination. Add a single-agent comparison if the approved budget supports it. Classify crashes, timeouts, launch failures, scope violations, altered checks, merge conflicts, rate limits, auth failures, interactive hangs and false completion claims. P1 runs the frozen pilot after authorization. Report failures, cost, time and interventions as exploratory evidence for D1. #11 and #18 require separate evidence.

### M2.2–M2.6: Engine (T2, one at a time)

Each milestone requires (a) a design note accepted before implementation: problem, invariants, state machine, failure-mode table (fault, expected behavior, test), platform matrix, non-goals, rollback, and evidence of need from P1 or an owner override; (b) implementation PR(s); (c) the v1 tests for that milestone plus fault injection at every state transition and write boundary (kill the worker and the supervisor), forced-interleaving or model-based tests of claim and fence logic, real subprocess tests including SIGTERM-ignoring, orphaned and daemonized children, legacy plans, fingerprints and 2–8 worker regression, and exact pre- and post-merge CI on the declared Python matrix.

- M2.2 Safe dynamic assignment. Failure-only reassignment (launch failure, nonzero exit, timeout) after verified quiescence; immutable scope and roster; one deterministic idle successor; at most one reassignment; transactional claim and monotonic fence, checked at the authority that accepts writes; failed work preserved under named refs; retry from the approved base; no reassignment if termination is uncertain or the supervisor is lost. v1 tests: crash, timeout and launch failure; preservation; single successor; concurrent single-winner claims; stale-fence rejection; no eligible successor; uncertain quiescence; Git preparation failure.
- M2.3 Verified code continuation. Transfer by exact verified commit, changed-path evidence, tests, open work and dependency state; predecessor quiescent and fenced; successor starts from the approved commit; uncommitted files are never copied silently or called verified. v1 tests: success; exact-SHA mismatch; dirty-work preservation; predecessor still running; stop and crash recovery; rejected checks; stale ownership; logs and UI distinguish proposed, observed, checked and accepted.
- M2.4 Durable cross-session state. Persist task, ownership and commit pointers in a versioned durable store with atomic persistence and an explicit recovery path. Reuse the authoritative store where practical. Verify restart, rejection of stale or corrupt records, partial writes and incompatible versions, and exact state and commit provenance. Resumed execution requires fresh supervision.
- M2.5 Shared feature-branch integration queue. Supervisor-controlled; pinned expected target SHA; compare-and-swap on same-target races; rebuild and rerun checks after drift; semantic-conflict warnings advisory, checks authoritative; never updates main. Tests: concurrent same-target race; drift, rebuild and retest; conflict preservation; exact tested commit published; no main-ref change; reproducible integration evidence.
- M2.6 Planner/Executor. Versioned goals and plans; accept, reject, resequence; bounded assignment; executor-only scoped work; plans are proposals until approved; reuse the existing engine (no second scheduler or storage authority). Tests: plan versioning and edits; explicit approval, rejection and resequence; out-of-scope rejection; multiple executors; exact SHA reports; recovery; document which decisions need a human.

Order: 2.2, then 2.3, then 2.4, then 2.5; 2.6 after the engine gates it reuses; D2 follows 2.3.

### S8: Engine-wide verification (T2)

v1, plus: zero skipped tests; a randomized fault-injection soak run; dependency audit (licenses and known vulnerabilities); the declared support matrix actually tested; independent full-diff review (R2, R3 recommended); post-merge verification of the exact reviewed tree. Exit = engineering-complete preview.

### #11 Live-provider validation (T3)

v1, plus: a no-cost dry run first with recorded or fake provider binaries; exact model IDs and CLI versions pinned, auto-update off, abort on mismatch; hard spend cap and kill switch; secret scrubbing of transcripts; a failed trial is evidence and is not retried automatically. A rerun needs new authorization and a recorded reason.

### #15 Security, HCI and accessibility (T3)

v1, plus: protocol frozen before the first session; participants, tasks and measures stated; consent and data handling documented; findings severity-scaled with retest; ethics requirements checked (H5). No fabricated ratings; no blanket conformance claims.

### #18 Evaluation and release decision (T3)

v1, plus the §8 protocol, a pre-committed decision rule, and outcomes reported with uncertainty and failures.

### S12: Release readiness (T3)

v1, plus: dependency and asset license audit; security policy and reporting channel; support statement; yank and rollback plan; artifact provenance where available; tag equals reviewed SHA.

### S13: Optional GUI

Deferred. Separate product scope, only if the owner confirms it belongs in the finished product.

## 8. Evaluation protocol skeleton (P0/P1 exploratory; #18 confirmatory)

Published work on cooperative coding agents reports a “curse of coordination”: paired agents scored lower than a single agent performing both tasks in CooperBench. Concord needs its own evidence. Pre-register before any confirmatory run (freeze it, hash it, commit it):

- Hypotheses (owner sets thresholds). H1, time: on parallelizable tasks, Concord with k workers reaches a verified-correct result faster than a single agent, at no worse correctness. H2, cost: token and dollar overhead within a stated multiple. H3, reliability: fewer unrecoverable runs, false completion claims and human interventions than uncoordinated parallel agents. H4, negative control: on non-parallelizable tasks Concord is not materially worse, or advises against parallelizing.
- Conditions. A single agent. B uncoordinated parallel agents (same k, same model, plain worktrees, no supervisor). C Concord. B is what lets you attribute gains to coordination rather than parallelism, and it is the baseline users already have.
- Tasks. Stratified (bugfix, feature, refactor, tests, cross-module; parallelizable vs serial). Prefer private or post-cutoff repositories to limit contamination. Hidden acceptance tests written before the runs by someone other than the agents. Identical starting SHA per task.
- Runs. Several repeats per cell (LLM variance). Randomized, interleaved order to absorb provider load. Fresh environment per run. Record model IDs, CLI versions, prompts and seeds where exposed.
- Measures. Verified correctness; rework (changes after first green, reverts); human interventions (count and type); wall-clock; tokens and cost; merge conflicts and resolution effort; scope violations; crash and timeout rates; false completion claims.
- Analysis. Intent-to-treat: every started run counts and failures are outcomes. Paired per-task comparisons; bootstrap confidence intervals and effect sizes; every per-task result published; a deviations log; no post-hoc metric swaps.
- Blinding where feasible: strip tool and branch names before grading.
- Budget-first design. Choose the number of tasks and repeats to fit the cap; report an underpowered result as underpowered.
- Decision rule committed in advance (D3): which outcomes mean release as a preview, release with stated limits, pivot, or stop.

Scripted fixtures never substitute for live evidence.

## 9. Risk register

| # | Risk | Mitigation |
| --- | --- | --- |
| 1 | Review bottleneck | H2, reviewer levels, sourcing window and escalation. Any owner fallback requires a separate decision. |
| 2 | Building the wrong thing | P1 feeds D1; “evidence of need” in every design note |
| 3 | Provider or CLI drift | Pinned versions and model IDs; recorded-transcript contract tests; canary run before each live gate |
| 4 | LLM nondeterminism, flaky evidence | Repeats; intent-to-treat; no auto-retry masking |
| 5 | False quiescence | Declared support matrix; containment verified on the supported platform. Uncertain termination blocks reassignment. |
| 6 | Lost preserved work | Named refs; backup bundles; no forced removal |
| 7 | State corruption on crash | Atomic writes; schema versions; checksums; fault injection |
| 8 | Prompt injection via peer messages, repo content, logs | Untrusted-data rule; no authority from messages; allowlisted actions |
| 9 | Secrets in logs, transcripts, worktrees | Scrubbing; environment allowlist; local-only default; rotation |
| 10 | Cost overrun | Caps; dry run first; kill switch; no automatic retries |
| 11 | Doc drift, invented evidence | Generated reference; claims-ledger CI |
| 12 | Scope creep (GUI, planner) | Decision checkpoints; cut line |
| 13 | License, asset, dependency conflicts | H3; S12 audit |
| 14 | Governance fatigue | Tiers; executable checks; slices |
| 15 | Crowded category, no differentiator | Position on the trust layer and measure it (C11, §8) |

## 10. Per-PR proof packet

- Record the issue, allowed paths, tier, exact base and head, and tree hash.
- Explain the problem, before and after behavior, risks, and alternatives considered.
- Link CI runs, job conclusions, test and skip counts, expected failures, base failures, and checks left outstanding. For prose, record claim and link checks.
- Record the separate reviewer’s level, provenance, exact revision, findings and verdict outside the reviewed tree.
- Record deviations, merge-tree identity and post-merge verification where applicable. Update the governing tracker while preserving historical evidence.

## 11. Owner decisions needed now

- O-1 Set the timeboxes for future reviews, milestones and the pilot.
- O-2 Who or what is the R2 pipeline; any R3 human.
- O-3 If a future gate needs an exception, decide its scope and evidence requirements separately.
- O-4 Spend caps and billing path for the pilot and gate trials.
- O-5 Supported platforms (H6).
- O-6 License intent (provisional is fine).
- O-7 Pilot scope, and who writes the hidden acceptance tests.
- O-8 Confirm the GUI is out of scope for the preview.

Record each in the decision log with date and scope.
[Khatua et al., CooperBench, arXiv:2601.13295v2](https://arxiv.org/abs/2601.13295v2). See [Concord’s evaluation draft](EVALUATION.md) for existing baselines and measures.
