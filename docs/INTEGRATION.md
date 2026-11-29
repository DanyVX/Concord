# Phase 5 — contracts and integration

A trusted plan may add "contracts": [{"path":"api.json","version":"v1"}] and "checks": [{"path":"acceptance.py","timeout":30}]. Paths must be regular files in the pinned base, unique and outside worker scopes. The supervisor records their SHA-256 before any worker dispatch. A version change requires a newly approved run; no automatic contract edits. Existing plans without pins can still run workers but cannot integrate.

After both workers are scope_checked, run:
```sh
python -m concord integrate /path/to/run --approve-checks --json
python -m concord publish /path/to/run --commit EXACT_TESTED_SHA --approve --json
```
Review the exact candidate and checks between commands. Integration verifies actual worker history, current ownership tokens, source base, and contract/check pins, combines commits in worker-ID order on a detached worktree, and executes pinned Python check scripts copied from the original base outside that worktree. Checks have bounded timeouts; unsuccessful attempts preserve their worktree without publishing. A clean merge is not success until checks pass. Publication uses a Git ref transaction to verify the original source branch and create a new concord-review/<run-id> branch; it never updates main, pushes, or accepts code. The owner may inspect the review branch and merge separately.

## Limits and critical review
- Trusted cooperative local processes only; protected check files and run metadata are not OS-level security boundaries. Checks execute trusted code and may import candidate code; no sandbox guarantee. Use disposable repositories.
- Version labels plus byte digests establish identity, not semantic compatibility or automatic compatibility detection. The approved checks determine tested behavior.
- Source and worker branches must remain unchanged and all workers quiescent. Git and SQLite are not an atomic distributed transaction; serialize administrative operations. Publication verifies the source ref and creates the new ref atomically.
- Deterministic merge order, not reproducible commit timestamps. No automatic conflict repair, forced cleanup, retry, or main update. Failed attempts require new approved run. Git ref is authoritative if publication output is lost.
- No raw check output retained, no secrets passed by supervisor environment allowlist. No actual agent compatibility or performance claim.
- HCI: explicit review/approval, exact tested SHA, clear awaiting_approval vs published_for_review vs accepted (always false here), non-color text and JSON, recovery guidance and no destructive cleanup. Formal user study remains outstanding.

## Test
`python -m unittest discover -s tests -v` after installing `.[mcp]`. Real Git disposable tests include clean merge with incompatible behavior, stale ownership, moved branches, dirty candidates, protected paths, failed/time-limited checks and explicit publication.

## Candidate and check integrity (Sector 06)
Integration requires the exact detached Git checkout from this repository before and after each successful check and again before publication. Hidden assume-unchanged/skip-worktree index flags and ignored output files are rejected; ordinary dirty/untracked files remain rejected. Checks run with isolated Python and bytecode writes disabled. Each copied regular check script is hash-verified immediately before execution, after successful execution (including previous copies) and before publication. Check scripts must leave the integration checkout pristine; place intentional temporary output outside it and manage it explicitly. No destructive cleanup or automatic retry. These guards detect persistent cooperative drift, not transient same-user tampering, malicious scripts or a cryptographic sandbox.
