# Concord work plan

**Work solo. Do not spawn helpers or start another session.** Use the first unfinished task assigned to your session below. Continue through implementation, tests, review and handoff without asking the owner to choose routine steps. Stop at an explicit decision or when no work remains in your scope.

## Start or resume

For a new chat, send one line. Use the first for normal work and the second only for the study. In a chat that already knows its role, “Continue from plan.md” is enough.

- **Release maintainer** · “Follow `plan.md` on `origin/main` for DanyVX/Concord as release maintainer. Work solo.”
- **Second chat** · “Follow `plan.md` on `origin/main` for DanyVX/Concord as study author. Work solo.”

A file cannot wake an idle chat. Keep one session active by default. To switch chats, finish or pause the current one first. Sessions cannot see each other's private conversations or local edits.

1. From your own checkout, run `git fetch --no-tags origin main`, `git show origin/main:plan.md` and `git status --short --branch`. Read [AGENTS.md](AGENTS.md), [development status](DEVELOPMENT_STATUS.md) and the relevant [audit entry](docs/AUDIT.md).
2. Check [open PRs](https://github.com/DanyVX/Concord/pulls) and [remote branches](https://github.com/DanyVX/Concord/branches) for the exact branch in the queue. Compare the PR's base, head, latest review and CI. Git refs and logs determine what landed.
3. Pick the first unfinished item for your role. Continue until it passes its exit checks or is blocked. Never share a writable checkout, overwrite another session's changes or force-push.

## How each chat sees current work

**The branch reserves the task. The draft PR shows progress.** This file changes at integration milestones. To find the latest update between milestones, read the top of the matching PR.

- **Claim** a new task by creating its named branch on GitHub from the verified main commit before editing. If creation fails or the branch already exists, fetch again and inspect it. A branch without a PR is reserved. Never create a competing branch for the same work.
- **Record** the scoped plan in the first commit, push it and open one draft PR. Put this block at the top of its description. Replace the values at each milestone, failed check, pause and handoff. Use public-safe details only.
- **Resume** work you already own. A different chat may take over only after an explicit handoff or owner reassignment. Fetch the named branch, compare the recorded head, then update the owner and state before editing. A quiet chat or a stale timestamp gives no permission to take over.
- **Finish** by checking the remote head, recording the evidence and naming the next action. Only the release maintainer integrates authorized work and updates this queue. A merged PR means the branch's work landed. Check the main run separately. A closed, unmerged PR needs investigation.

```text
Owner       role and short session label
State       In progress | Blocked | Ready for handoff | Ready for review
Scope       branch, issue and files being changed
Revision    main base and last pushed head
Verified    last tested commit, checks and evidence links
Next        one concrete action and any blocker
```

Refresh before resuming, changing scope or merging. No background monitoring. If another session owns the only available work, stop.

## Work queue

| Order | Owner and branch | Work and exit condition |
| --- | --- | --- |
| 1 | Release maintainer | **Landed** through [#61](https://github.com/DanyVX/Concord/pull/61). All #54–60 heads are in [main](https://github.com/DanyVX/Concord/commit/afd1a2f0f68f1d6dcbed6c5ee695eb6fbfebbfee). [Core checks](https://github.com/DanyVX/Concord/actions/runs/52636376722) passed 202 tests per Python version. |
| 2 | Release maintainer · `fix/trial-boundary` | **Landed** in [#62](https://github.com/DanyVX/Concord/pull/62). [Main](https://github.com/DanyVX/Concord/commit/5977954cc12b1369033a64a98f214394e6092618) matches the [tested tree](https://github.com/DanyVX/Concord/actions/runs/52681882682). Source, isolated SDK, CLI versions and complete MCP receipts passed credential-free checks. |
| 3 | Release maintainer · `build/verified-preview` | [Preview build and operations PR](https://github.com/DanyVX/Concord/pulls?q=is%3Apr+head%3Abuild%2Fverified-preview). Require two identical verified builds, checked dependencies, an offline install and four real CLI walkthroughs. The [operations guide](docs/RELEASE.md#back-up-and-restore-a-stopped-run) travels with the wheel changes. |
| 4 | Same maintainer · same PR | After merge, verify the exact main wheel against CI, run recovery and controls, check metrics and supported limits, and preserve a tested local kit. Record the main SHA and result with the PR evidence. No separate documentation branch is needed. |
| 5 | Study author · `docs/operator-study` | [#15](https://github.com/DanyVX/Concord/issues/15). Check the [study PR](https://github.com/DanyVX/Concord/pulls?q=is%3Apr+head%3Adocs%2Foperator-study). Work only under `docs/operator-study/` after a handoff. Follow the study checklist below. |

## Study author checklist

- Start from current main on the assigned branch. Record the base SHA, scope, design and checks in `docs/operator-study/README.md` before filling out the kit. Keep this assignment's notes there and in the draft PR. The release maintainer handles shared continuity files.
- Follow [the formative protocol](docs/HCI.md). Prepare voluntary consent and withdrawal wording, a facilitator guide, participant instructions, a counterbalanced manual Git worktree comparison, and blank forms. Cover onboarding, diagnosis, pause, stop, recovery and exact-commit review.
- Include success criteria, errors, elapsed time, assistance, workload, SUS and limitations. Check commands on disposable repositories and verify relative links. Use no real participant data. Leave examples clearly separate from observations.
- Update the draft PR against main with the checks, unresolved questions and next action. No runtime, policy, workflow or shared-file edits. Do not recruit, send messages, collect responses or merge. Stop after handoff unless the PR needs a correction.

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
