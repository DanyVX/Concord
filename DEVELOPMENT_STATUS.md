# Development status

## Current phase
Phase 4: provider adapters and MCP. Issue #7, branch feat/agent-mcp. Offline implementation is under review; CI is not yet verified. Live provider gate is outstanding.

## Last verified main
Phase 3 merged at da655078965721bc9ba3c2cec355b7c0116aec58. [Post-merge CI](https://github.com/DanyVX/Concord/actions/runs/46177228809) passed 39 tests on Python 3.11 and 3.12 plus both prior demos. [PR #6](https://github.com/DanyVX/Concord/pull/6) and issue #5 closed. Phases 1–3 complete.

## Current work
Frozen checkpoint inbox/outbox, bounded report buffering and retries, observed checkpoint audit and timing, synchronized stages, worker-bound MCP stdio tools using the official SDK, CLI fallback, approved provider launcher arguments and credential preflight, credential-free tests, reproducible live trial. Run CI on exact head; inspect logs; fix failures. See docs/AGENT_MCP.md.

## Known limits and blockers
No authorized live provider runner or credentials confirmed in the current connector. The GitHub integration can change files and inspect CI, not launch authenticated Codex or Claude Code itself. Standard CI must remain credential-free. A real trial requires a private authorized Linux environment with installed official CLIs and explicit billing approval; do not paste secrets into chat. No automatic takeover, full sandbox, independent HCI evaluation or benchmarks yet. Provider flags and MCP behavior must be validated against actual installed versions. The entire Phase 4 PR remains unmerged until the live gate is satisfied.

## Exact next task
Finish credential-free CI on the Phase 4 branch and record evidence. Then run the opt-in examples.live_provider_trial on the reviewed branch using the documented authorized environment. If real provider evidence fails or is unavailable, keep Phase 4 open and do not advance to Phase 5.
