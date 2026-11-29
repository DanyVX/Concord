# Development status

## Engineering preview complete
Concord 0.1.0a1 (alpha). Phases 1–3, 4A, 5, 6A and 7A are implemented, merged, and verified. External validation is deliberately deferred; this is not a stable product or validated AI-agent release.

## Verified engineering revision
`585e1a65c9bd78aabdcf79981a603bc874115f2a` — [merged PR #19](https://github.com/DanyVX/Concord/pull/19), [post-merge CI](https://github.com/DanyVX/Concord/actions/runs/46232799234). All 71 regression tests passed on Python 3.11 and 3.12. The clean wheel installation, CLI workflow, two existing demos and nine scripted smoke trials passed their expected-outcome checks. [Preview artifact](https://github.com/DanyVX/Concord/actions/runs/46232799234/artifacts/15298297517) (subject to retention). Issue #17 closed.

## Verification history
- [Phase 4A](https://github.com/DanyVX/Concord/actions/runs/46178944123): 49 tests; actual MCP protocol and cooperative subprocesses, not authenticated provider trials.
- [Phase 5](https://github.com/DanyVX/Concord/actions/runs/46179338829): 60 tests; contracts, behavioral checks, exact SHA approval and guarded review branch.
- [Phase 6A](https://github.com/DanyVX/Concord/actions/runs/46232173027): 69 tests; reviewed-plan fingerprint, CLI journey, recovery, evidence view and author-side HCI review.
- Phase 7A: 71 tests; nine scripted trials, five candidate passes and four expected check failures; provider calls zero. A baseline worker's unchanged file initially prevented the intended acceptance check; corrected explicit unresolved candidate, then reran CI.

## Try the preview
See [quickstart](docs/QUICKSTART.md), [benchmark harness](docs/BENCHMARK.md) and [release boundaries](docs/RELEASE.md). No credentials required for the scripted walkthrough. No public package upload or stable release tag.

## External gates — open, not waived
- [#11](https://github.com/DanyVX/Concord/issues/11): real authenticated providers; no keys or billing authorized. Review the exact main SHA and explicitly authorize live workflow before collecting evidence.
- [#15](https://github.com/DanyVX/Concord/issues/15): independent security and HCI review, consenting usability participants and applicable accessibility validation.
- [#18](https://github.com/DanyVX/Concord/issues/18): actual comparative model trials, frozen protocol, license and stable distribution approval. Static prior-art triage is recorded in docs/RESEARCH.md; independent execution and literature review remain outstanding, not a novelty claim.

Trusted cooperative Linux processes only. Worktrees and process groups are not a security sandbox. No real-agent performance, production readiness, formal accessibility conformance or open-source licensing claim. No automatic push, merge into main or ownership takeover.

## Next action
When external resources are available, complete the open gates, record evidence, fix and retest findings, then review release and licensing. Do not substitute scripted results for live evidence.


## Revamp — Sector 07
Sector 06 accepted at 0c4145ee0dc3836be17ecde063a96da638675ab7 ([PR #33](https://github.com/DanyVX/Concord/pull/33), [CI 46236485760](https://github.com/DanyVX/Concord/actions/runs/46236485760)): 91 tests each and installed preview. Sector 07 issue #34: structured diagnostics, safe failure evidence and HCI journey regressions. Await exact-head and main CI. Next eligible task: Sector 08 repeated overhead measurement and evidence-driven optimization. A-001/#11/#15/#18 external requirements remain.

## Revamp — Sector 08
Sector 07 accepted at 45f621341f59afbdc615cce05cef6f8f35be0dbb ([PR #35](https://github.com/DanyVX/Concord/pull/35), [CI](https://github.com/DanyVX/Concord/actions/runs/46236830524)): 93 tests each, installed preview. Sector 08 issue #36: suppress redundant state writes and measure paired overhead. Await exact-head and post-merge CI. Next eligible task: Sector 09 dependency and test infrastructure. External gates unchanged.

## Revamp — Sector 09
Sector 08 accepted at 06d1be27ef6b22c7a24572f35d48ef331a6ec42b ([PR #37](https://github.com/DanyVX/Concord/pull/37), [core CI](https://github.com/DanyVX/Concord/actions/runs/46237394871), [paired probe](https://github.com/DanyVX/Concord/actions/runs/46237394886)): 93 tests each; baseline paused calls [38,38,38], candidate [0,0,0]; resume and scripted outcomes passed. Sector 09 issue #38: tested dependency constraints, pinned backend and strict regression gates. Await exact-head and post-merge CI. Next eligible: Sector 10 onboarding and documentation. External gates unchanged.

## Revamp — Sector 10
Sector 09 accepted at 1cb833330bd54fb241705e66eae5851383d0c2dd ([PR #39](https://github.com/DanyVX/Concord/pull/39), [main CI](https://github.com/DanyVX/Concord/actions/runs/46237766892)): 93 tests each, dependency check and installed preview; credential-free PR preflight 46237629668 passed. Sector 10 issue #40: browser-only fixed-case demonstration and developer onboarding. Await exact-head and post-merge CI. Next eligible: Sector 11 final audit and preview readiness. External gates unchanged.
