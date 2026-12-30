# Concord release plan

**One maintainer owns the queue, implementation, verification and integration.** The owner reassigned both former sessions to that maintainer on 30 December 2026. Work solo. The two agents in the first milestone are workers inside Concord, separate from the maintainer.

**First priority · two real coding agents by 31 December 2026, 16:39 UTC.** Use local inference on a disposable repository. No paid calls without separate, explicit owner approval. Do not assume a client, subscription or key provides free inference. Keep the current cooperative Linux CLI in scope.

## Work queue

Start at the first unfinished row. If a prerequisite blocks part of a row, record the blocker and continue the available work. Read the linked PR for changes since the last integration.

| Order | Work | Exit evidence |
| --- | --- | --- |
| 1 | [Local agent pair](https://github.com/DanyVX/Concord/pulls?q=is%3Apr+head%3Afeat%2Flocal-agent-pair) · `feat/local-agent-pair` | Run two independent model workers under Concord. Verify overlap, a peer-dependent code change in each scope, both commits, a passing combined check and unchanged source. Follow the [proof below](#first-demonstration). |
| 2 | Recover [#65](https://github.com/DanyVX/Concord/pull/65) · `release/local-readiness` | Recover available commits first. Complete safe startup, termination, offline installation, diagnostics and installed MCP verification from the [R8 plan](https://github.com/DanyVX/Concord/blob/c2cd05b8839eb030a9532191af157c400fcb03ee/docs/AUDIT.md#r8--local-release-readiness). Test the exact installed artifact on Python 3.11 and 3.12. |
| 3 | Finish [#64](https://github.com/DanyVX/Concord/pull/64) · `docs/operator-study` | Rehearse the [study checklist](#study-author-checklist) against the release build. Fix discrepancies, review and integrate each scoped change. |
| 4 | Freeze a release candidate | Audit [requirements](docs/REQUIREMENTS.md), [security](SECURITY.md), recovery and known limits. Verify clean install, upgrade, rollback, full regression checks and the pair on the same candidate. Record the revision, artifact digests, open findings and retests. |
| 5 | [Authenticated trial #11](https://github.com/DanyVX/Concord/issues/11) and [human evaluation #15](https://github.com/DanyVX/Concord/issues/15) | Obtain the separate approvals below. Verify the named clients and collect independent human evidence. Fix critical findings, retest and repeat affected checks on any revised candidate. |
| 6 | [Comparative evaluation #18](https://github.com/DanyVX/Concord/issues/18) | After #11 and #15, freeze tasks, measures, budget and acceptance criteria with the owner. Compare sequential work, ordinary worktrees and Concord on equivalent tasks. Report correctness, failures, interventions, elapsed time, cost and uncertainty, including unfavorable results. |
| 7 | Stable release | Resolve remaining blockers. Verify the final revision, installation instructions, release notes, rollback and checksums. Obtain owner decisions on version, license, distribution and publication. After approved publication, verify a fresh install from the delivered artifact. |

## First demonstration

1. Establish the starting point and keep the source clean. Use reviewed, locally stored model weights and a local runtime. Record the model identities, digests, runtime version and code revision. Keep weights, caches and raw transcripts out of Git.
2. Have the workers infer their own solutions in distinct Git worktrees. Require both to exchange untrusted reports through Concord and use the peer's actual output. Bound commands, inputs and time. Never run model-generated shell instructions. Keep check code outside worker control.
3. Inspect the run evidence, two scoped diffs and commits, observed process overlap and the checked detached integration ID. Include a negative case that fails closed if peer evidence is wrong or missing. Preserve failures. Leave publication and acceptance to explicit review.
4. Deliver repeatable instructions and a concise evidence record. Identify shared models, constrained actions and other limits. Scripted fixtures alone cannot pass this milestone. A local demonstration leaves the authenticated Codex and Claude gate and performance claims open.

## Starting evidence

[Main `eea1025`](https://github.com/DanyVX/Concord/commit/eea1025672ab73bc0d554f0a837226f823b9bf37) includes [#61](https://github.com/DanyVX/Concord/pull/61), [#62](https://github.com/DanyVX/Concord/pull/62) and [#63](https://github.com/DanyVX/Concord/pull/63). The [core checks](https://github.com/DanyVX/Concord/actions/runs/52682967558) passed 217 tests per supported Python. [Walkthroughs](https://github.com/DanyVX/Concord/actions/runs/52682967604) and [overhead checks](https://github.com/DanyVX/Concord/actions/runs/52682967612) passed on the engineering preview. At reassignment, #65 had only a planning commit (`c2cd05b`) on GitHub. The [study draft](https://github.com/DanyVX/Concord/actions/runs/52793055451) was at `8b2b118`. Verify live refs before relying on any of these records.

## How each chat sees current work

- Resume with “Follow `plan.md` on `origin/main` as the sole release maintainer.” Fetch main and task refs. Read [AGENTS.md](AGENTS.md), [development status](DEVELOPMENT_STATUS.md), the relevant [audit entries](docs/AUDIT.md), open PRs, reviews and CI. Check the working tree before editing.
- Claim a new scoped branch from verified main before editing. Resume an existing assignment on its own branch. Preserve other work, inspect unexpected changes and never force-push. A branch without a PR is reserved. Reassignment requires an explicit owner instruction.
- Record the scope, risks and tests first. Use one draft PR per change. Keep its work record current with owner, state, scope, exact base and head, verified evidence, blockers and next action. Put the final SHA outside its own commit. Maintain this queue at integration milestones. No recurring jobs.

## Release maintainer checklist

- Reproduce defects, add regression tests first and review the full diff. For documentation changes, verify links, claims and commands. Follow the [release guide](docs/RELEASE.md) and [walkthrough](docs/QUICKSTART.md). Check both supported Python versions with zero skips. Reuse valid evidence for unchanged revisions.
- Check the PR head, base, test merge tree and actual job logs. If the base changes, reconcile and repeat affected checks. For authorized integration, use a normal PR merge pinned to the reviewed head. Verify main afterward. Never claim independent review from an author check. Product workers never push or merge.

## Study author checklist

Keep the kit under `docs/operator-study/`. Follow the [formative protocol](docs/HCI.md#deferred-external-study-6b). Check consent, withdrawal, matched tasks, blank forms, timing, errors, assistance, workload and SUS. Rehearse both methods and variants on disposable fixtures, including foreground Git interrupts, pause, recovery, failed checks and exact-commit review. Keep synthetic checks private and separate from observations.

## Owner decisions and external evidence

- No purchases, billable model commands, authentication, live workflow dispatch or changes to repository settings without specific authorization. The owner controls [branch and environment protections](SECURITY.md). Follow the [live trial safeguards](docs/LIVE_TRIAL.md) with protected credentials, spend controls and reviewed main. Never put credentials in chat or Git.
- No recruitment, participant contact or data collection without authorization. #15 needs consenting Git users and independent security, HCI and accessibility review. Keep #11, #15 and #18 open until their evidence requirements are met. Do not select a license, tag a release or publish packages without owner approval.
- Leave [#50](https://github.com/DanyVX/Concord/pull/50), [#51](https://github.com/DanyVX/Concord/pull/51), [#52](https://github.com/DanyVX/Concord/pull/52) and [#53](https://github.com/DanyVX/Concord/pull/53) untouched. [Engine expansion #45](https://github.com/DanyVX/Concord/issues/45) remains paused.
