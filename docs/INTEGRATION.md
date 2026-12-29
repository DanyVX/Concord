# Phase 5 — contracts and integration

A trusted plan may add "contracts": [{"path":"api.json","version":"v1"}] and "checks": [{"path":"acceptance.py","timeout":30}]. Paths must be regular files in the pinned base, unique and outside worker scopes. The supervisor records their SHA-256 before any worker dispatch. A version change requires a newly approved run; no automatic contract edits. Existing plans without pins can still run workers but cannot integrate.

Once every worker is scope_checked, review the scripts and use these commands.
```sh
python -m concord integrate /path/to/run --approve-checks --json
python -m concord publish /path/to/run --commit EXACT_TESTED_SHA --approve --json
```
Review the exact candidate and checks between commands. Integration verifies actual worker history, current ownership tokens, source base, and contract/check pins, combines commits in worker-ID order on a detached worktree, and executes pinned Python check scripts copied from the original base outside that worktree. Checks have bounded timeouts; unsuccessful attempts preserve their worktree without publishing. A clean merge is not success until checks pass. Publication uses a Git ref transaction to verify the original source branch and create a new concord-review/<run-id> branch; it never updates main, pushes, or accepts code. The owner may inspect the review branch and merge separately.

## Limits and critical review
- Trusted cooperative local processes only; protected check files and run metadata are not OS-level security boundaries. Checks execute trusted code and may import candidate code; no sandbox guarantee. Use disposable repositories.
- Version labels plus byte digests establish identity, not semantic compatibility or automatic compatibility detection. The approved checks determine tested behavior.
- An accepted stop closes integration even if every worker has already submitted. Integration and publication each hold the [shared repository lock](WORKSPACES.md#shared-repository-administration). Source and worker branches must remain unchanged and all workers quiescent. Git and SQLite are not an atomic distributed transaction; serialize administrative operations. Publication verifies the source ref and creates the new ref atomically.
- Deterministic merge order, not reproducible commit timestamps. No automatic conflict repair, forced cleanup, retry, or main update. Failed attempts require new approved run. Git ref is authoritative if publication output is lost.
- No raw check output retained, no secrets passed by supervisor environment allowlist. No actual agent compatibility or performance claim.
- HCI: explicit review/approval, exact tested SHA, clear awaiting_approval vs published_for_review vs accepted (always false here), non-color text and JSON, recovery guidance and no destructive cleanup. Formal user study remains outstanding.

## Test
`python -m unittest discover -s tests -v` after installing `.[mcp]`. Real Git disposable tests include clean merge with incompatible behavior, stale ownership, moved branches, dirty candidates, protected paths, failed/time-limited checks and explicit publication.

## Candidate and check integrity (Sector 06)
Integration requires the exact detached Git checkout from this repository before and after each successful check and again before publication. Hidden assume-unchanged/skip-worktree index flags and ignored output files are rejected; ordinary dirty/untracked files remain rejected. Checks run with isolated Python and bytecode writes disabled. Each copied regular check script is hash-verified immediately before execution, after successful execution (including previous copies) and before publication. Check scripts must leave the integration checkout pristine; place intentional temporary output outside it and manage it explicitly. No destructive cleanup or automatic retry. These guards detect persistent cooperative drift, not transient same-user tampering, malicious scripts or a cryptographic sandbox.

## Reading old and interrupted runs

A new `run.json` contains a schema version and the reviewed plan fingerprint. Runtime state stores a SHA-256 digest of the canonical descriptor, normalized scopes and step counts. Commands, prompts and credentials stay out of the descriptor. A historical runtime without this digest still uses the original shape checks. Only a two-worker descriptor may omit its roster. A missing database is never initialized as part of verification. An incompatible or contradictory record requires inspection, not an in-place repair.

Before offering publication, status compares the scope-checked workers, active tokens, ordered merge parents, pinned contracts, pass flags, copied scripts, source and detached checkout. A changed workspace, hidden index flags, inconsistent record, or contradictory failure prevents that recommendation. The same checks run again at publication. A matching existing review ref records local publication, even if source has since advanced. It never means human acceptance.

| Observation | Safe response |
| --- | --- |
| `recorded_checks_passed` | Inspect the displayed commit and pinned scripts, then explicitly approve that SHA if appropriate. |
| `attempt_unverified` | Read the failed stage, preserve the directory and both sets of worker changes. A new attempt needs a new run. |
| `source_changed` or `candidate_changed` | Inspect the original source or worker history and local edits. Review a new plan without resetting preserved work. |
| `evidence_unavailable`, `RUN_MISMATCH` or `INVALID_EVIDENCE` | Preserve the runtime, board, worktrees, JSON and Git refs together. Do not reconstruct a success record from saved output. |
| `review_ref_changed` | Inspect the current ref and its history before making any further decision. Concord will not overwrite it. |

These checks detect persistent inconsistencies on a trusted local system. They provide neither authenticated state nor a guarantee against a user who can rewrite all stores.

## Checkpoint evidence before review

On a finished run the supervisor's recorded steps, board receipts and observed checkpoints must agree. The board event sequence must be continuous through its recorded high-water mark. Each step starts at the worker's prior cursor and a read must be possible within the reported page count. A declared predecessor must have committed by the frozen revision. For a named handoff, the adjacent report, worker, step, ID, message and trust label must match the consumer's sealed input. This checks delivery. It cannot establish that the worker understood that input or used it correctly.

Integration, review advice and publication repeat these checks. If status reports `evidence_unavailable`, preserve the full run, checkpoints, worktrees and Git refs. Inspect the reported code. Do not fill in missing events or recreate a missing database. After recovery, use a fresh reviewed run for new work. Older runs still need the original records required for verification. Someone who can rewrite every local record can bypass these consistency checks.
