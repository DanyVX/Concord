# Concord revamp — sector gates

Baseline: [eae40775398316a9eb563b0d6fff3fe4f59f5b1b](https://github.com/DanyVX/Concord/commit/eae40775398316a9eb563b0d6fff3fe4f59f5b1b), alpha 0.1.0a1. This is a new quality-improvement program, not a claim that the original development phases failed or a reason to rewrite working code. See AUDIT.md for findings, DECISIONS.md for rationale, and AGENTS.md for the change protocol.

| Sector | Scope | Exit evidence |
|---|---|---|
| 00 | Repository baseline and governance | Complete file inventory, exact baseline, test evidence, prioritized findings, documented rules, documentation-only diff and regression CI. |
| 01 | Product strategy and prior art | Pinned primary sources and competitor versions; compare documented vs observed capabilities, limitations, licenses and maintenance; defensible scope and differentiation; no unsupported novelty claims. |
| 02 | Architecture and code quality | Current architecture and state/authority map match implementation; justify module boundaries and dependencies; regression tests for any refactor. |
| 03 | Security and Git integrity | Threat model, trust and permissions, credential and CI supply-chain review, reproducible tests for scoped risks; branch protection configured if authorized, otherwise explicit owner blocker. |
| 04 | Core and concurrency | Transaction and checkpoint invariants; lifecycle/recovery fault injection, contention and bounded backlog tests; no silent takeover or lost evidence. |
| 05 | Agent interoperability | Current reviewed candidate pins, protocol compatibility, provider preflight and checkpoint behavior; credential-free tests; live claims remain gated by #11. |
| 06 | Integration and correctness | Exact commit/tree, contract/check evidence and publication integrity; clean-merge behavioral failure, stale evidence and race tests; no unintended source mutation. |
| 07 | HCI and accessibility | CLI journeys, consistent errors, useful diagnostics, observed vs reported state, recovery and control; applicable heuristic traceability; human validation remains #15. |
| 08 | Efficiency | Repeatable baseline workloads and resource/overhead measures; optimize only demonstrated bottlenecks, preserve correctness, separate scripted from real-model results. |
| 09 | Testing and infrastructure | Traceability, negative tests, CI security and reproducibility, supported environment checks and clean installation; no test-count-only gate. |
| 10 | Documentation and developer experience | Current docs, onboarding, examples and contributor workflow; clean-install walkthrough and links verified; no unsupported feature claims. |
| 11 | Final audit and preview readiness | Compare complete diff and behavior against Sector 00; verify main, unresolved findings, release boundaries and external gates; stable release requires real evidence and owner licensing/distribution decision. |

## Procedure for every sector
Inspect exact base -> record findings and plan -> implement on branch -> inspect actual before/after diff -> challenge alternatives and edge cases -> run tests and inspect logs -> correct deficiencies -> verify exact head -> merge -> verify main -> record closure. Do not advance when the current sector's engineering gate is not satisfied. A cross-sector defect with immediate safety implications must be contained before progression; document the dependency. Deferred external validation is not passed validation.

Each change record contains ID, existing behavior, proposed behavior, file paths, alternatives, rationale, risks, tests, before/after evidence and acceptance decision. Use PR/issue as detailed change history; use AUDIT.md for durable findings and CHANGELOG.md for concise user-visible changes. No duplicate exhaustive narrative in multiple documents.

## Explicit non-goals
No API purchases, billing, external credentials, adversarial sandbox claim, automatic main merge by product workers, gratuitous GUI or expanded agent count. Preserve the tested CLI-first cooperative alpha until evidence supports scope changes. Do not call a sector the best possible version; accept it when measurable gates pass and known blockers are explicitly handled.
