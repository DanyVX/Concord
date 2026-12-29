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

## Recovery work from the 29 December 2026 assessment

This is the local engineering queue for the owner's recovery brief at `b1c6171004393f7c7816cfed8bf6b49ff98c8445`. It covers the existing cooperative CLI. The project history above, open documentation proposals in [#49](https://github.com/DanyVX/Concord/issues/49), and separately gated engine expansion in [#45](https://github.com/DanyVX/Concord/issues/45) remain distinct. Check [current status](../DEVELOPMENT_STATUS.md) before starting a new slice.

| Priority | Change, prerequisite and code | Deliverable and test to exit | Estimated focused days |
| --- | --- | --- | --- |
| P0 | R1, verified baseline. Evidence, contracts, board, runtime, inspection and integration. | Shared verification of the exact checked candidate. Damaged records stay preserved, produce actionable errors and cannot yield a false pass or publication. | 3–6 |
| P0 | R2, independent of R1. CLI, plans and providers. | Exact consent and unambiguous JSON before execution. Reject ambiguous or stale plans without side effects. Preserve original fingerprints. | 1–3 |
| P0 | R3, after R1/R2. Worktrees, supervisor and integration. | Serialize active administration of shared Git metadata. Race real linked worktrees, test stop and supervisor loss, preserve failures and report uncertainty. | 3–6 |
| P1 | R4, stable supervision. Handoffs in planning, checkpoints and status. | Optional named report dependencies. A missing or wrong report cannot release a consumer. Legacy plans retain their behavior. | 2–4 |
| P1 | R5, after R1. Runtime, inspection and CLI. | Export observed outcomes, timing and control requests without report text. Distinguish unknown usage, unrecoverable observations and measured zeros. | 2–4 |
| P1 | R6, stable local features. Checkpoint and Git cost, packaging, documentation. | Profile long histories and full pages. Require behavior parity, both Python suites without skips, a clean wheel and both installed demo outcomes. | 2–5 |
| Stable release | R7, reviewed preview plus owner permissions and external evidence. | Complete [#11](https://github.com/DanyVX/Concord/issues/11), [#15](https://github.com/DanyVX/Concord/issues/15), [#18](https://github.com/DanyVX/Concord/issues/18), repository controls and [release requirements](RELEASE.md). | 10–24 plus external lead time |

Engineering scope ends at an independently reviewed local preview with clean setup, tested human controls and a reproducible review-only journey. Actual provider feasibility, independent human and security review, representative comparisons and owner approval remain conditions for a stable product. Study and permission preparation can proceed independently. Keep optional failure reassignment, tested handover, restart, feature-target queue and planner specialization in the separate #45 order. A GUI, cloud service and second scheduler have no demonstrated need here.
