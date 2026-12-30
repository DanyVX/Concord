# Development status

## Active release work · 30 December 2026

The [release plan](plan.md#work-queue) is the single queue. One maintainer owns implementation, verification and integration. First demonstrate two local model workers exchanging reports and producing a checked change in a disposable repository. [#11](https://github.com/DanyVX/Concord/issues/11) still requires a separately approved authenticated trial. The next work is tracked in [the pair PR](https://github.com/DanyVX/Concord/pulls?q=is%3Apr+head%3Afeat%2Flocal-agent-pair), [#65](https://github.com/DanyVX/Concord/pull/65) and [#64](https://github.com/DanyVX/Concord/pull/64).

[#63](https://github.com/DanyVX/Concord/pull/63) landed at `eea1025672ab73bc0d554f0a837226f823b9bf37`. [Main CI](https://github.com/DanyVX/Concord/actions/runs/52682967558) passed 217 tests per Python version. A verified build, a study protocol and a narrow coding demonstration each provide different evidence. The [live trial](docs/LIVE_TRIAL.md), [human study](https://github.com/DanyVX/Concord/issues/15) and [release evaluation](https://github.com/DanyVX/Concord/issues/18) remain open.

## Recovery and release preparation · 30 December 2026

Start with the [shared work plan](plan.md) for current assignments, continuation instructions and owner-only decisions.

[Recovery roadmap](docs/ROADMAP.md#recovery-work-from-the-29-december-2026-assessment) for the cooperative CLI. The records below describe earlier assignments. [#49](https://github.com/DanyVX/Concord/issues/49) governs the separate documentation work. This branch grants no merge, release or automatic takeover.

- The pre-recovery main `b1c6171004393f7c7816cfed8bf6b49ff98c8445` passed [core CI](https://github.com/DanyVX/Concord/actions/runs/48551720089) and local clean runs of 108 tests per Python 3.11 and 3.12 with zero skips.
- [R1 #54](https://github.com/DanyVX/Concord/pull/54) at `e25f7184114d169f70301f86126b87e1e4df59f3` reconciles evidence. [Core CI](https://github.com/DanyVX/Concord/actions/runs/52488307016) and local checks passed 122 tests per Python version.
- [R2 #55](https://github.com/DanyVX/Concord/pull/55) at `7182df84c5124ee2da41d103315cf75568d6cbe0` requires explicit approval. [Core CI](https://github.com/DanyVX/Concord/actions/runs/52489004390) and local checks passed 131 tests per version. Both branches passed the installed compatible and incompatible demos.
- [R3 #56](https://github.com/DanyVX/Concord/pull/56) at `3d0fbce72130f9a9b97d0b42d8351cc6357c58ff` coordinates linked worktrees and process lifecycles. Both clean local suites and [core CI](https://github.com/DanyVX/Concord/actions/runs/52489989242) passed 143 tests per version plus installed-wheel scenarios.
- [R4 #57](https://github.com/DanyVX/Concord/pull/57) at `95650cb9590d7309409baa6218cc1311946eacd4` adapts the [earlier handoff proposal](https://github.com/DanyVX/Concord/commit/6c83e71bbfb1a50f1ba580c6b31a96fa01cc3d0f). Both clean local suites and [core CI](https://github.com/DanyVX/Concord/actions/runs/52490861740) passed 150 tests per version. GitHub preflight also passed without launching a provider.
- [R5 #58](https://github.com/DanyVX/Concord/pull/58) at `99d96f6b8099db26496206baf6bea2b08b197ae2` adds [run metrics](docs/SUPERVISION.md#measure-a-run) and conservative process timing. Clean local runs and [core CI](https://github.com/DanyVX/Concord/actions/runs/52587898025) passed 163 tests per version. The installed wheel reported both demo outcomes correctly.
- [R6a #59](https://github.com/DanyVX/Concord/pull/59) at `f5669cc0c539657d939b300fe43f8dfffa25941a` passed 182 tests per version locally and in [core CI](https://github.com/DanyVX/Concord/actions/runs/52589474110). [Paired measurements](docs/AUDIT.md#recovery-issue-r6a--bounded-history-audits-and-checkpoint-reads) cover batched Git audits and indexed checkpoint pages.
- [R6b #60](https://github.com/DanyVX/Concord/pull/60) at `49418d8987a4713f18c520e6c0e61bf3e95bf1aa` passed 187 tests per version locally and in [core CI](https://github.com/DanyVX/Concord/actions/runs/52590971656). All nine executed jobs passed. Four [installed scenarios](docs/QUICKSTART.md#check-failure-and-recovery) cover success, rejection, handoff and worker failure.
- [R7a #61](https://github.com/DanyVX/Concord/pull/61) integrated all the above heads and checked board continuity, handoffs, controls and launches. Verified main `afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee` matched the [tested PR tree](https://github.com/DanyVX/Concord/actions/runs/52635929669). [Post-merge core checks](https://github.com/DanyVX/Concord/actions/runs/52636376722) passed 202 tests per version, with four successful [walkthroughs](https://github.com/DanyVX/Concord/actions/runs/52636376788) and a passing [overhead comparison](https://github.com/DanyVX/Concord/actions/runs/52636376773).
- [R7b #62](https://github.com/DanyVX/Concord/pull/62) verifies source, isolated SDK, CLI versions and adapter receipts without authentication. Main `5977954cc12b1369033a64a98f214394e6092618` matches the reviewed tree. Both [core jobs](https://github.com/DanyVX/Concord/actions/runs/52682275964) passed 211 tests each. Four [installed cases](https://github.com/DanyVX/Concord/actions/runs/52682276139) and the [paired probe](https://github.com/DanyVX/Concord/actions/runs/52682276080) passed. The [credential-free trial job](https://github.com/DanyVX/Concord/actions/runs/52681882570) ran on the PR only.
- R7c and R7d under [#18](https://github.com/DanyVX/Concord/issues/18) cover verified preview builds, pinned dependency files and [stopped-run recovery](docs/RELEASE.md#back-up-and-restore-a-stopped-run). See the [build PR record](https://github.com/DanyVX/Concord/pulls?q=is%3Apr+head%3Abuild%2Fverified-preview) for exact revisions, verification and the next step. The separate governance drafts #50–53 are outside this work.
- Authenticated providers #11, human validation #15, real comparisons and distribution #18, and owner-managed branch controls remain open.

## Previous target · Concord 0.1.0a2 engineering preview

The credential-free alpha and all revamp Sectors 00–11 are accepted within engineering scope. [Final acceptance in PR #43](https://github.com/DanyVX/Concord/pull/43#issuecomment-7252557998) records the merged revision and verification. Sector 12 is a separate external authenticated live-validation gate, blocked on owner-authorized credentials and billing consent.

## Earlier governance assignment

[Issue #49](https://github.com/DanyVX/Concord/issues/49) and its [OBS-49-01 review](https://github.com/DanyVX/Concord/issues/49#issuecomment-7586512665) define the documentation assignment. Owner authorization is limited to G0 remediation of [draft PR #48](https://github.com/DanyVX/Concord/pull/48); G1 and later governance gates require separate authorization. Consult live issue/PR state and exact-SHA handoff/review comments, not this dated description, for current verdict and candidate. Engine item 2.2 remains pending and paused; external gates remain open and are not the current task.

## Dependency-aware scheduling (H-001; Checkpoint A accepted)

[PR #46](https://github.com/DanyVX/Concord/pull/46) merged at `a26323ff601b7895b34787887b0a6780d8d1ac7f`; [main CI](https://github.com/DanyVX/Concord/actions/runs/47275639171) passed 99 tests on both Python versions. Checkpoint A closed. [Dependency checkpoints](docs/SUPERVISION.md#wait-only-for-declared-handoffs) prove command completion, not test-passing Git commits. Historical owner-authorized local-test substitution applied only to that job/environment; no standing exception for subsequent tasks.

## Accepted Sector 11 engineering revision
`4ca015ad28cdcae13e3d47c57dd83265350304e2` — [core CI](https://github.com/DanyVX/Concord/actions/runs/46238535201), [browser demo](https://github.com/DanyVX/Concord/actions/runs/46238535224), [candidate provider preflight](https://github.com/DanyVX/Concord/actions/runs/46238407894). Final acceptance records 93 regression tests per Python 3.11 and 3.12, no skips, installed wheel and nine scripted outcomes, successful review-only publication and expected rejection. Core matrix, package and both browser jobs succeeded; preflight succeeded and paid job was skipped. No provider calls. This is an evidence anchor, not a permanent dispatch SHA; review actual current main before any live run.

## Revamp evidence

| Sector | Merged PR | Main verification |
|---|---|---|
| 00 Baseline | [#21](https://github.com/DanyVX/Concord/pull/21) | [CI](https://github.com/DanyVX/Concord/actions/runs/46234002748) |
| 01 Product strategy | [#23](https://github.com/DanyVX/Concord/pull/23) | [CI](https://github.com/DanyVX/Concord/actions/runs/46234651968) |
| 02 Architecture | [#25](https://github.com/DanyVX/Concord/pull/25) | [CI](https://github.com/DanyVX/Concord/actions/runs/46234987833) |
| 03 Security | [#27](https://github.com/DanyVX/Concord/pull/27) | [CI](https://github.com/DanyVX/Concord/actions/runs/46235282581) |
| 04 Core | [#29](https://github.com/DanyVX/Concord/pull/29) | [CI](https://github.com/DanyVX/Concord/actions/runs/46235780824) |
| 05 Agent interoperability | [#31](https://github.com/DanyVX/Concord/pull/31) | [CI](https://github.com/DanyVX/Concord/actions/runs/46236161421), [preflight](https://github.com/DanyVX/Concord/actions/runs/46236043463) |
| 06 Integration | [#33](https://github.com/DanyVX/Concord/pull/33) | [CI](https://github.com/DanyVX/Concord/actions/runs/46236485760) |
| 07 HCI | [#35](https://github.com/DanyVX/Concord/pull/35) | [CI](https://github.com/DanyVX/Concord/actions/runs/46236830524) |
| 08 Efficiency | [#37](https://github.com/DanyVX/Concord/pull/37) | [CI](https://github.com/DanyVX/Concord/actions/runs/46237394871), [probe](https://github.com/DanyVX/Concord/actions/runs/46237394886) |
| 09 Infrastructure | [#39](https://github.com/DanyVX/Concord/pull/39) | [CI](https://github.com/DanyVX/Concord/actions/runs/46237766892), [preflight](https://github.com/DanyVX/Concord/actions/runs/46237629668) |
| 10 Onboarding | [#41](https://github.com/DanyVX/Concord/pull/41) | [CI](https://github.com/DanyVX/Concord/actions/runs/46238158274), [browser](https://github.com/DanyVX/Concord/actions/runs/46238158267) |
| 11 Preview | [#43](https://github.com/DanyVX/Concord/pull/43) | [CI](https://github.com/DanyVX/Concord/actions/runs/46238535201), [browser](https://github.com/DanyVX/Concord/actions/runs/46238535224) |

Original baseline: [71-test CI](https://github.com/DanyVX/Concord/actions/runs/46232916677). Paired overhead probe: 38 redundant state updates per paused window before, zero after, three repetitions each, unchanged timestamps and successful resume. No real-model speedup inference. See [audit](docs/AUDIT.md), [decisions](docs/DECISIONS.md) and [changelog](CHANGELOG.md).

## Try Concord

[Browser demo](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml), [CLI quickstart](docs/QUICKSTART.md), [latest CI and wheel artifact](https://github.com/DanyVX/Concord/actions), [release boundaries](docs/RELEASE.md). Artifacts expire. No local installation or credentials needed to inspect the browser demo.

## External gates — open, not waived

- [#11](https://github.com/DanyVX/Concord/issues/11): actual authenticated providers; no keys or billing authorization.
- [#15](https://github.com/DanyVX/Concord/issues/15): independent HCI/security/accessibility review and human study.
- [#18](https://github.com/DanyVX/Concord/issues/18): real comparative evaluation, license and stable distribution approval.
- A-001: owner-only branch protection; main unprotected and connector lacks settings permission.

Trusted cooperative Linux processes only. No sandbox, production readiness, real-model performance or formal accessibility claim. Author-side implementation and review, not independent Codex execution or independent human review. No registry publication, license grant, automatic push, merge into main or takeover by Concord workers.

## Milestone 2 — engine tracker (paused during governance)

[Master tracker #45](https://github.com/DanyVX/Concord/issues/45), [item 2.1 PR #47](https://github.com/DanyVX/Concord/pull/47), [design](docs/MILESTONE_2.md). Item 2.1 generalizes the scheduler's existing worker list and integration roster to 2–8; acceptance is recorded in [PR #47](https://github.com/DanyVX/Concord/pull/47#issuecomment-7402869997) and [tracker #45](https://github.com/DanyVX/Concord/issues/45#issuecomment-7402875878): engineering merge `2bc0c9c1dedac7eada3cbc00aa454fa8f4ca204e`, [pre-merge CI](https://github.com/DanyVX/Concord/actions/runs/47276922468) and [post-merge CI](https://github.com/DanyVX/Concord/actions/runs/47277153986) recorded 108/108 each on Python 3.11/3.12. Item 2.2 has a [draft design only](https://github.com/DanyVX/Concord/issues/45#issuecomment-7402897164). Items 2.2–2.6 remain gated. No paid calls, live authentication or GUI work.

## External validation (separate gate)

Sector 12: follow [live trial instructions](docs/LIVE_TRIAL.md) and [issue #11](https://github.com/DanyVX/Concord/issues/11). Record the authorized attempt and evidence against the reviewed current revision. Missing credentials, declined consent, failed execution or missing evidence are not a pass. Do not retry automatically or close #11 without authenticated evidence. Independent HCI/security review (#15), real comparative evaluation (#18), licensing and release remain open. Product UI work requires actual usability findings and a reviewed scope decision.

## Two-AI continuity
See [collaboration hub](docs/collaboration/README.md). Use its live lookup to locate the separate Observer's current exact-revision review and next authorized prompt. This document does not issue a verdict or authorize 2.2.
