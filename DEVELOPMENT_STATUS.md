# Development status

## Current target: Concord 0.1.0a2 engineering preview

The credential-free alpha and all revamp Sectors 00–11 are accepted within engineering scope. [Final acceptance in PR #43](https://github.com/DanyVX/Concord/pull/43#issuecomment-7252557998) records the merged revision and verification. Sector 12 is the active authenticated live-validation gate; it is blocked on owner-authorized credentials and billing consent.

## Handoff engineering candidates (H-001 and H-002)

H-001 addresses the measured lockstep delay. H-002 builds on draft PR #46 with opt-in exact report requirements and frozen report delivery. Neither advances or waives Sector 12. Base: `aa68334202e06400bb34b6fb188078e151c0fcc2`. Review [the handoff manifest and limits](docs/SUPERVISION.md#wait-only-for-declared-handoffs), then use the candidate PR's exact-head test evidence to decide acceptance. No live providers, billing, independent review or main merge are implied.

## Accepted Sector 11 engineering revision
`4ca015ad28cdcae13e3d47c57dd83265350304e2` — [core CI](https://github.com/DanyVX/Concord/actions/runs/46238535201), [browser demo](https://github.com/DanyVX/Concord/actions/runs/46238535224), [candidate provider preflight](https://github.com/DanyVX/Concord/actions/runs/46238407894). Final acceptance records 93 regression tests per Python 3.11 and 3.12, no skips, installed wheel and nine scripted outcomes, successful review-only publication and expected rejection. Core matrix, package and both browser jobs succeeded; preflight succeeded and paid job was skipped. No provider calls. This is an evidence anchor, not a permanent dispatch SHA; review actual current main before any live run.

## Revamp evidence

| Sector | Merged PR | Main verification |
|---|---|---|
| 00 Baseline | [#21](https://github.com/DanyVX/Concord/pull/21) | [CI](https://github.com/DanyVX/Concord/actions/runs/46234002748) |
| 01 Product strategy | [#23](https://github.com/DanyVX/Concord/pull/23) | [CI](https://github.com/DanyVX/Concord/actions/runs/46234651968) |
| 02 Architecture | [#25](https://github.com/DanyVX/Concord/pull/25) | [CI](https://github.com/DanyVX/Concord/actions/runs/46234987833) |
| 03 Security | [#27](https://github.com/DanyVX/Concord/pull/27) | [CI](https://github.com/DanyVX/Concord/actions/runs/46235282581) |
| 04 Core | [#29](https://github.com/DanyVX/Concord/pull/29) | [CI](https://github.com/DanyVX/Concord/actions/runs/46235780824) |
| 05 Agent interoperability | [#31](https://github.com/DanyVX/Concord/pull/31) | [CI](https://github.com/DanyVX/Concord/actions/runs/46236161421), [preflight](https://github.com/DanyVX/Concord/actions/runs/46236043463) |
| 06 Integration | [#33](https://github.com/DanyVX/Concord/pull/33) | [CI](https://github.com/DanyVX/Concord/actions/runs/46236485760) |
| 07 HCI | [#35](https://github.com/DanyVX/Concord/pull/35) | [CI](https://github.com/DanyVX/Concord/actions/runs/46236830524) |
| 08 Efficiency | [#37](https://github.com/DanyVX/Concord/pull/37) | [CI](https://github.com/DanyVX/Concord/actions/runs/46237394871), [probe](https://github.com/DanyVX/Concord/actions/runs/46237394886) |
| 09 Infrastructure | [#39](https://github.com/DanyVX/Concord/pull/39) | [CI](https://github.com/DanyVX/Concord/actions/runs/46237766892), [preflight](https://github.com/DanyVX/Concord/actions/runs/46237629668) |
| 10 Onboarding | [#41](https://github.com/DanyVX/Concord/pull/41) | [CI](https://github.com/DanyVX/Concord/actions/runs/46238158274), [browser](https://github.com/DanyVX/Concord/actions/runs/46238158267) |
| 11 Preview | [#43](https://github.com/DanyVX/Concord/pull/43) | [CI](https://github.com/DanyVX/Concord/actions/runs/46238535201), [browser](https://github.com/DanyVX/Concord/actions/runs/46238535224) |

Original baseline: [71-test CI](https://github.com/DanyVX/Concord/actions/runs/46232916677). Paired overhead probe: 38 redundant state updates per paused window before, zero after, three repetitions each, unchanged timestamps and successful resume. No real-model speedup inference. See [audit](docs/AUDIT.md), [decisions](docs/DECISIONS.md) and [changelog](CHANGELOG.md).

## Try Concord

[Browser demo](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml), [CLI quickstart](docs/QUICKSTART.md), [latest CI and wheel artifact](https://github.com/DanyVX/Concord/actions), [release boundaries](docs/RELEASE.md). Artifacts expire. No local installation or credentials needed to inspect the browser demo.

## External gates — open, not waived

- [#11](https://github.com/DanyVX/Concord/issues/11): actual authenticated providers; no keys or billing authorization.
- [#15](https://github.com/DanyVX/Concord/issues/15): independent HCI/security/accessibility review and human study.
- [#18](https://github.com/DanyVX/Concord/issues/18): real comparative evaluation, license and stable distribution approval.
- A-001: owner-only branch protection; main unprotected and connector lacks settings permission.

Trusted cooperative Linux processes only. No sandbox, production readiness, real-model performance or formal accessibility claim. Author-side implementation and review, not independent Codex execution or independent human review. No registry publication, license grant, automatic push, merge into main or takeover by Concord workers.

## Next action

Sector 12: follow [live trial instructions](docs/LIVE_TRIAL.md) and [issue #11](https://github.com/DanyVX/Concord/issues/11). Record the authorized attempt and evidence against the reviewed current revision. Missing credentials, declined consent, failed execution or missing evidence are not a pass. Do not retry automatically or close #11 without authenticated evidence. Independent HCI/security review (#15), real comparative evaluation (#18), licensing and release remain open. Product UI work requires actual usability findings and a reviewed scope decision.
