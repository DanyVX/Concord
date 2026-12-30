# Concord work plan

**Work solo. Do not spawn helpers or start another session.** Use the first unfinished task assigned to your session below. Continue through implementation, tests, review and handoff without asking the owner to choose routine steps. Stop at an explicit decision or when no work remains in your scope.

## Start or resume

A new chat needs one starting message. Use the first line for normal work. Use the second only when handing the study to another chat.

- **Release maintainer** · “Follow `plan.md` on `origin/main` for DanyVX/Concord as release maintainer. Work solo.”
- **Second chat** · “Follow `plan.md` on `origin/main` for DanyVX/Concord as study author. Work solo.”

A file cannot wake an idle chat. Keep one session active by default. To switch chats, finish or pause the current one first. Record the branch, last verified commit, checks, next action and blockers in the PR before handing off. The next chat can resume from that record. No ongoing supervision or repeated task prompts are needed while a session is running.

1. From your own checkout, run `git fetch --no-tags origin main`, `git show origin/main:plan.md` and `git status --short --branch`. Read [AGENTS.md](AGENTS.md), [development status](DEVELOPMENT_STATUS.md) and the relevant [audit entry](docs/AUDIT.md).
2. Check [open PRs](https://github.com/DanyVX/Concord/pulls), the task branch and the latest review for its exact base and head. Git refs and check logs determine what has actually landed. If the table is stale, follow verified GitHub evidence.
3. A matching branch or open PR is work in progress. Resume your own work. If another writer owns the task, leave it alone. Never share a writable checkout, overwrite another session's changes or force-push.
4. Keep the next step and blockers in the task's PR description. The release maintainer alone updates this file at integration milestones. Put a PR's own final SHA in its PR record, outside that commit.

## Work queue

| Order | Owner and branch | Work and exit condition |
| --- | --- | --- |
| 1 | Release maintainer | **Landed** through [#61](https://github.com/DanyVX/Concord/pull/61). All #54–60 heads are in [main](https://github.com/DanyVX/Concord/commit/afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee). [Core checks](https://github.com/DanyVX/Concord/actions/runs/52636376722) passed 202 tests per Python version. |
| 2 | Release maintainer · `fix/trial-boundary` | [#62](https://github.com/DanyVX/Concord/pull/62) verifies the reviewed source, isolated SDK, official CLI versions and complete MCP receipts. Require the damaged-inbox and broken-server tests, clean install, exact CI and post-merge checks. |
| 3 | Release maintainer · `build/verified-preview` | After #62, finish the locked build inputs and deterministic preview. Build twice, compare every delivered module and the wheel hash, reject stale files and altered dependencies, install offline and verify real CLI walkthroughs. |
| 4 | Release maintainer · `docs/release-operations` | Verify upgrade, rollback, quiescent backup and restore, failure recovery, metrics and supported limits on the integrated build. Record exact evidence and remaining decisions. Keep the preview available locally. |
| 5 | Study author · `docs/operator-study` | [#15](https://github.com/DanyVX/Concord/issues/15). Work only under `docs/operator-study/`. Use the study checklist below. The study has no dependency on paid clients. |

## Study author checklist

- Start from current main on the assigned branch. Record the base SHA, scope, design and checks in `docs/operator-study/README.md` before filling out the kit. Keep this assignment's notes there and in the draft PR. The release maintainer handles shared continuity files.
- Follow [the formative protocol](docs/HCI.md). Prepare voluntary consent and withdrawal wording, a facilitator guide, participant instructions, a counterbalanced manual Git worktree comparison, and blank forms. Cover onboarding, diagnosis, pause, stop, recovery and exact-commit review.
- Include success criteria, errors, elapsed time, assistance, workload, SUS and limitations. Check commands on disposable repositories and verify relative links. Use no real participant data. Leave examples clearly separate from observations.
- Open one draft PR against main and describe the checks, unresolved questions and next action. No runtime, policy, workflow or shared-file edits. Do not recruit, send messages, collect responses or merge. Stop after handoff unless the PR needs a correction.

## Release maintainer checklist

- Use one scoped branch per change. Preserve the user's files. Reproduce runtime problems, add regression tests first, then repair. Run targeted checks while iterating. Reuse valid evidence for unchanged revisions.
- Follow [the release guide](docs/RELEASE.md) and [the walkthrough](docs/QUICKSTART.md). Verify clean Python 3.11 and 3.12 suites with zero skips, install outside the checkout, exercise compatible, incompatible, named handoff and failed-worker cases, and compare metrics with recorded evidence.
- Verify the complete diff and exact PR head, base, test merge tree and applicable job logs. Fix failures before integration. For work authorized in this session, use a normal GitHub merge pinned to that head. Fetch and verify main afterward. If the base changes, reconcile and rerun affected checks.
- A study PR is a separate handoff. Check its contents, links and commands before any authorized integration. Never imply that a second AI is an independent human reviewer.
- At the end of an active task, follow the next available row for your role. Leave the study assignment unclaimed until explicitly handed over. If unfinished work requires an owner decision, list the exact item and continue any independent work. Do not create polling jobs or recurring tasks.

## Owner decisions and external evidence

- Keep the engineering preview local. No paid API or model commands, client authentication, credentials in chat or source, live workflow dispatch, changes to owner settings, destructive cleanup, license selection, public package publication or release tags.
- Keep older proposals [#50](https://github.com/DanyVX/Concord/pull/50), [#51](https://github.com/DanyVX/Concord/pull/51), [#52](https://github.com/DanyVX/Concord/pull/52) and [#53](https://github.com/DanyVX/Concord/pull/53) separate. The [engine tracker](https://github.com/DanyVX/Concord/issues/45) remains paused.
- The owner controls [branch and environment protections](SECURITY.md). [#11](https://github.com/DanyVX/Concord/issues/11) needs a separately authorized authenticated trial and spend controls. [#15](https://github.com/DanyVX/Concord/issues/15) needs consenting Git users and independent security and accessibility review. [#18](https://github.com/DanyVX/Concord/issues/18) needs an approved comparison protocol, resources, real results and a licensing and distribution decision.
- Do not close these gates based on scripts, AI review or a green build. Product workers never push or merge. This checklist records the active assignment and grants no additional permissions.
