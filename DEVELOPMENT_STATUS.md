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


## Revamp — Sector 05
Sector 04 accepted at 464cd80d65ad3c3c216713be22ab6339f4d85f97 ([PR #29](https://github.com/DanyVX/Concord/pull/29), [CI 46235780824](https://github.com/DanyVX/Concord/actions/runs/46235780824)): 84 tests each and installed preview. Sector 05 issue #30: current-revision live trial, exact candidate evidence and credential-free preflight. Await exact-head CI and main verification. Live providers remain external #11; no API spending authorized. Next eligible task: Sector 06 acceptance-check and integration evidence integrity. #15/#18 unchanged.
