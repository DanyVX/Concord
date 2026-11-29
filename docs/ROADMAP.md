# Development phases and release gates

GitHub is the source of truth. Complete each engineering gate before advancing. A separate external-validation gate may remain open only when later engineering work does not depend on that evidence; never claim the missing capability or release it as stable. Work in a branch and review the PR. CI must test the exact revision under review; never equate committed code with passing tests. Record evidence and limitations in the issue/PR. No unverified agent claims, synthetic benchmark claims or HCI conformance claims.

| Phase | Deliverable | Gate |
|---|---|---|
| 1 | Transactional coordination core | Atomic reservation batches, ownership validation, ordered checkpoint reports, persistence, rollback and concurrent writer tests; demo runs on CI. |
| 2 | Git workspace and submission integrity | Disposable repo tests prove same base, distinct worktrees/branches, scoped actual diffs, preserved work, and no unintended main changes. |
| 3 | Supervised worker lifecycle and CLI | Simulated concurrent processes, structured status, actionable errors, checkpoint pause, emergency stop, crash recovery and no silent takeover. |
| 4A | Agent adapters and MCP engineering | Real SDK stdio and cooperative subprocess exchange, bounded checkpoint reports, provider preflight and command compatibility tests. Provider adapters remain experimental and opt-in. |
| 4B | Authenticated provider validation (external release gate) | Actual authorized Codex and Claude Code sessions overlap, exchange a decision and pass scope checks. Mock tests cannot satisfy this gate. May run after Phases 5–6 engineering; blocks a verified provider release and real-agent benchmarking. |
| 5 | Contracts and integration | Version-pinned contracts, separate integration worktree, incompatible changes rejected even with clean merge, tests and explicit human approval before publishing. |
| 6A | Human-centered CLI engineering | Actual disposable CLI walkthroughs, non-color feedback, explicit approval, read-only evidence, recovery and regression tests. Author heuristic review; not a formal accessibility claim. |
| 6B | Human usability and independent review (external release gate) | Formative study with consenting users, independent review, accessibility testing as applicable, fix critical findings and retest. No claim of conformance before evidence. |
| 7A | Benchmark harness and preview readiness | Reproducible scripted A/B/C smoke cases, failure-aware metrics, CI and installation/release documentation. No synthetic model-performance claims. |
| 7B | Real benchmark and stable release (external gate) | Freeze and execute actual trials, report uncertainty and failures; complete 4B/6B, review licensing and release approval. |

## Decisions
Phase 1 uses only Python's standard library. One SQLite board per run, trusted caller identity, advisory path scopes, Linux/POSIX initial target. Real agent authentication, credentials, security isolation and usage availability remain unverified. No credentials in the repository or workflow logs. Use GitHub Actions with simulated workers until an authorized environment is available for real-client trials. Decision: owner delegated engineering judgment and reported no API keys. Separate the engineering and external validation gates; do not substitute simulations for live evidence. Do not advance past failed engineering gates. Keep 4B open until observed live evidence. No purchase or billing authorization implied.
