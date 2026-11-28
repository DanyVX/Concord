# Development phases and release gates

GitHub is the source of truth. Complete the current phase and verify its acceptance gate before starting another. Work in a branch and review the PR. CI must test the exact revision under review; never equate committed code with passing tests. Record evidence and limitations in the issue/PR. No unverified agent claims, synthetic benchmark claims or HCI conformance claims.

| Phase | Deliverable | Gate |
|---|---|---|
| 1 | Transactional coordination core | Atomic reservation batches, ownership validation, ordered checkpoint reports, persistence, rollback and concurrent writer tests; demo runs on CI. |
| 2 | Git workspace and submission integrity | Disposable repo tests prove same base, distinct worktrees/branches, scoped actual diffs, preserved work, and no unintended main changes. |
| 3 | Supervised worker lifecycle and CLI | Simulated concurrent processes, structured status, actionable errors, checkpoint pause, emergency stop, crash recovery and no silent takeover. |
| 4 | Agent adapters and MCP feasibility | Actual authorized Codex and Claude Code sessions run concurrently, exchange a decision at a controllable checkpoint, and report observed limitations. Mock tests alone do not satisfy the real-client gate. |
| 5 | Contracts and integration | Version-pinned contracts, separate integration worktree, incompatible changes rejected even with clean merge, tests and explicit human approval before publishing. |
| 6 | Human-centered UX and reliability | CLI walkthrough and formative user tests; fix critical defects; document applicable heuristics, accessibility checks and security boundaries. A web UI is optional and requires separate WCAG evaluation. |
| 7 | Benchmarks and release | Reproducible A/B/C pilot, honest failed runs and unavailable telemetry, documented installation and release limitations. |

## Decisions
Phase 1 uses only Python's standard library. One SQLite board per run, trusted caller identity, advisory path scopes, Linux/POSIX initial target. Real agent authentication, credentials, security isolation and usage availability remain unverified. No credentials in the repository or workflow logs. Use GitHub Actions with simulated workers until an authorized environment is available for real-client trials. Do not advance past a failed or blocked gate; diagnose and resolve or explicitly revise scope with the project owner.
