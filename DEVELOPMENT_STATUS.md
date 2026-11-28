# Development status

## Current phase
Phase 3: supervisor and CLI — acceptance tests passed on candidate `5554ab142f4cefeb452d4439b2780f3a221c7adb`. [PR #6](https://github.com/DanyVX/Concord/pull/6) records the merge and final verification. Issue #5.

## Last verified main
Phase 2: 1b4995b2a2c829b6cb0736c7710e61e71ed77888; [CI](https://github.com/DanyVX/Concord/actions/runs/46176440673), 31 tests and both demos on Python 3.11/3.12. Phases 1–2 merged.

## Current work
Supervisor, trusted manifest, persistent runtime state, cooperative checkpoint controls, process-group stop and timeout, read-only recovery, CLI and real-subprocess tests. [Candidate CI run](https://github.com/DanyVX/Concord/actions/runs/46177120411): 39 tests on each of Python 3.11 and 3.12, both existing demos passed. Includes lingering-child rejection and cleanup. Verify the status-document revision before merging and check main afterward.

## Architectural decisions and known limits
Linux/POSIX only; cooperative workers and trusted supervisor/repository; no automatic takeover or reservation release; no agent secrets passed; no full sandbox, no actual provider sessions, no independent user study. See docs/SUPERVISION.md. Preserve worktree and both databases after failure.

## Next eligible task
After Phase 3 verification, implement Phase 4 provider adapter/MCP feasibility and perform actual authorized Codex + Claude Code trials. Provider credentials and environment access are not established; simulated tests alone cannot pass the gate. Phases 5–7 remain gated. No performance or accessibility conformance claims.
