# Phase 2 — Git workspace and submission integrity

## API and user mental model
A trusted supervisor creates a WorkspaceManager with a source repository, separate workspace root and run ID. The manager pins the current committed HEAD (or a supplied full commit SHA). Each worker receives a deterministic branch and path. Existing paths or branches are never overwritten. An interrupted creation is preserved for manual inspection rather than silently deleted.

Workers edit and commit within their own worktrees. After the supervisor has stopped all worker writes, submit(board, worker, active_tokens) inspects the expected repository and branch, rejects dirty tracked/untracked files, verifies ancestry, and checks every commit in the linear history. Both sides of a rename are audited by disabling rename detection. Changes to symlinks and submodules are rejected for manual review. Path checks use the conservative ASCII, case-insensitive policy from Phase 1. The board checks the complete active reservation batch and records the immutable commit and audited paths transactionally.

A successful submission is **scope checked**, not accepted, merged, safe to execute, or verified by tests. Main stays unchanged. Combined behavior is tested separately in [integration](INTEGRATION.md).

## HCI traceability
- Visibility: worktree identity, base SHA, candidate SHA, changed paths and evidence event ID.
- Prevention: no force-overwrite, dirty-work rejection, current reservation check, wrong-repository and wrong-branch checks.
- Recovery: no deletion or reset; rejection explains the next action. Existing work remains available.
- Trust: no agent-reported success is promoted to acceptance.

## Audit cost and limits

A submission may contain up to 1,000 commits and 4,096 distinct changed paths. Concord validates every parent first, then requests batches of 32 raw diffs. An ordered marker identifies each commit. An edit still counts when a later commit undoes it. For protected files, the supervisor checks the 1 MiB size cap before reading the Git blob and verifies the returned byte count. A rejected history stays available for review.

## Explicit limits
- Linux/POSIX, modern Git, trusted repository configuration and trusted supervisor. Worktrees share Git metadata and are not a security boundary. No untrusted agent can safely receive unrestricted shell access based on this mechanism.
- Supervisor must quiesce all worker writes and prevent concurrent administrative changes during submission. The Git read and SQLite write are not a distributed atomic transaction. Phase 3 supplies process supervision; Phase 5 revalidates immutable submissions before integration.
- Worker cleanliness rejects hidden index flags and ordinary tracked or untracked changes. Ignored artifacts are additionally rejected in the integration checkout. Committed history is always audited. There is no cleanup or branch removal API.
- A scope check cannot detect semantic bugs or behavioral incompatibilities. Workers may not edit protected contract and check paths. Automatic acceptance, a security sandbox and runtime port allocation are outside this component.
- Tests use disposable repos. Do not use valuable repositories for early experiments.

## Shared repository administration

Concord takes an exclusive, nonblocking Linux `flock` on the repository's Git common directory during a run, an integration or a publication. Linked worktrees share that directory. A second operation receives `REPOSITORY_BUSY` before making worker or integration worktrees. Choose a new run directory outside every registered checkout and shared Git metadata. Other repositories remain usable.

This lock coordinates these foreground operations only. Low-level `WorkspaceManager` calls, manual Git commands, background services and other tools can ignore it. Use a trusted local filesystem with working advisory locks. Keep administration quiescent. Concord suppresses automatic Git maintenance for its children through process-local Git configuration. It never edits maintenance settings in the source. Schedule any needed repository maintenance separately.

## Safe startup

Choose a fresh run ID and output directory. Before creating new run files, Concord holds the common-directory lock and checks every planned `concord/<run>/<worker>` and `concord-review/<run>` name. A matching branch, an enclosing branch or a branch below a planned name produces `BRANCH_EXISTS`. This also covers packed branches and branch names currently held in linked worktrees. Similar names separated by a hyphen are allowed. A plan can still be inspected after a run.

Choose a different ID and review the new fingerprint when names conflict. Preserve existing refs and worktrees. A noncooperating writer can still change a ref later. Git checks creation again, and a late failure may leave partial work. Inspect it with `concord recover` before making any new attempt.

New demo, benchmark and run directories cannot be links. Parent links to existing directories are supported. For `REDIRECTED_OUTPUT` choose a fresh destination with intact parents. For `INVALID_PATH` check path permissions and link loops. An existing run directory stays available for inspection.

## Verification
Run `python -m unittest discover -s tests -v` and `python -m examples.workspace_demo` at the repository root. CI runs both on Python 3.11 and 3.12 with Git installed. No provider credentials required.
