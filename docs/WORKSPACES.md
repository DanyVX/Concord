# Phase 2 — Git workspace and submission integrity

## API and user mental model
A trusted supervisor creates a WorkspaceManager with a source repository, separate workspace root and run ID. The manager pins the current committed HEAD (or a supplied full commit SHA). Each worker receives a deterministic branch and path. Existing paths or branches are never overwritten. An interrupted creation is preserved for manual inspection rather than silently deleted.

Workers edit and commit within their own worktrees. After the supervisor has stopped all worker writes, submit(board, worker, active_tokens) inspects the expected repository and branch, rejects dirty tracked/untracked files, verifies ancestry, and checks every commit in the linear history. Both sides of a rename are audited by disabling rename detection. Changes to symlinks and submodules are rejected for manual review. Path checks use the conservative ASCII, case-insensitive policy from Phase 1. The board checks the complete active reservation batch and records the immutable commit and audited paths transactionally.

A successful submission is **scope checked**, not accepted, merged, safe to execute, or verified by tests. Main is not updated. The integration gate is a later phase.

## HCI traceability
- Visibility: worktree identity, base SHA, candidate SHA, changed paths and evidence event ID.
- Prevention: no force-overwrite, dirty-work rejection, current reservation check, wrong-repository and wrong-branch checks.
- Recovery: no deletion or reset; rejection explains the next action. Existing work remains available.
- Trust: no agent-reported success is promoted to acceptance.

## Explicit limits
- Linux/POSIX, modern Git, trusted repository configuration and trusted supervisor. Worktrees share Git metadata and are not a security boundary. No untrusted agent can safely receive unrestricted shell access based on this mechanism.
- Supervisor must quiesce all worker writes and prevent concurrent administrative changes during submission. The Git read and SQLite write are not a distributed atomic transaction. Phase 3 supplies process supervision; Phase 5 revalidates immutable submissions before integration.
- Ignored files are not included in cleanliness checks; committed changes are always audited. No cleanup or branch removal API yet. No network access or model execution required.
- No automatic merge, acceptance, sandbox, runtime port allocation, contracts or actual agent interoperability yet. A scope check cannot detect semantic bugs, malicious code or behavioral incompatibilities.
- Tests use disposable repos. Do not use valuable repositories for early experiments.

## Verification
Run `python -m unittest discover -s tests -v` and `python -m examples.workspace_demo` at the repository root. CI runs both on Python 3.11 and 3.12 with Git installed. No provider credentials required.
