# Development status

## Current phase
Phase 3: supervisor and CLI — implementation in review, CI not yet verified. Issue #5, branch feat/supervisor-cli.

## Last verified main
Phase 2: 1b4995b2a2c829b6cb0736c7710e61e71ed77888; [CI](https://github.com/DanyVX/Concord/actions/runs/46176440673), 31 tests and both demos on Python 3.11/3.12. Phases 1–2 merged.

## Current work
Supervisor, trusted manifest, persistent runtime state, cooperative checkpoint controls, process-group stop and timeout, read-only recovery, CLI and real-subprocess tests. Review and run CI on the exact branch head, fix failures, merge after green, then verify main. Do not mark Phase 3 complete before evidence.

## Architectural decisions and known limits
Linux/POSIX only; cooperative workers and trusted supervisor/repository; no automatic takeover or reservation release; no agent secrets passed; no full sandbox, no actual provider sessions, no independent user study. See docs/SUPERVISION.md. Preserve worktree and both databases after failure.

## Next eligible task
After Phase 3 verification, implement Phase 4 provider adapter/MCP feasibility and perform actual authorized Codex + Claude Code trials. Provider credentials and environment access are not established; simulated tests alone cannot pass the gate. Phases 5–7 remain gated. No performance or accessibility conformance claims.
