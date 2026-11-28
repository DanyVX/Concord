# Development status

## Current phase
Phase 4 — provider adapters and MCP. [Issue #7](https://github.com/DanyVX/Concord/issues/7) and [draft PR #8](https://github.com/DanyVX/Concord/pull/8). Credential-free implementation and tests passed; live provider gate is blocked on authorized credentials and execution. Product code remains unmerged.

## Last verified product main
Phase 3: da655078965721bc9ba3c2cec355b7c0116aec58, [post-merge CI](https://github.com/DanyVX/Concord/actions/runs/46177228809), 39 tests on Python 3.11 and 3.12 and both previous demos. [PR #6](https://github.com/DanyVX/Concord/pull/6) merged, issue #5 closed. Phases 1–3 complete.

## Verified Phase 4 candidate
8f7366ac535d213d23ced1b3cb2146c0d4bf8c23 — [CI run 46177957464](https://github.com/DanyVX/Concord/actions/runs/46177957464), 49 tests on Python 3.11 and 3.12, both demos. Tests include real official SDK stdio, two supervised MCP subprocess clients exchanging decisions at synchronized checkpoints, credential preflight and failed-stage report preservation. This is not authenticated Codex/Claude interoperability. Earlier CI failures were corrected (explicit stdio transport, model-visible JSON text, generated script newline escaping).

## Manual live-trial infrastructure
[Issue #9](https://github.com/DanyVX/Concord/issues/9) tracks the separate runner, pinned to the exact candidate. It is not a Phase 4 product merge. Review the runner CI and its merge status before dispatch. See [live trial instructions](docs/LIVE_TRIAL.md) and [candidate implementation notes](https://github.com/DanyVX/Concord/blob/8f7366ac535d213d23ced1b3cb2146c0d4bf8c23/docs/AGENT_MCP.md).

## Known defects and limits
No confirmed real agent interoperability, no hardened sandbox, no automated recovery after supervisor loss, no formal HCI usability/accessibility evaluation, no benchmarks. Cooperative trusted tasks only. Provider command syntax has offline tests; actual model behavior and sandbox compatibility still require evidence. Live calls can incur API charges. Do not send keys in chat or store them in Git.

## Exact next task
Complete credential-free runner verification. Owner configures restricted provider keys in protected GitHub environment and explicitly dispatches one trial. Inspect minimal live evidence, fix any failures in PR #8, and update the runner's pinned revision only after new offline verification. Do not merge PR #8 or start Phase 5 until the authenticated trial gate passes. Resolve any status-document merge conflict by retaining the newest verified evidence. Phases 5–7 remain gated.
