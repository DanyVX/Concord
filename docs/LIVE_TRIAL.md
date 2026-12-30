# Run the Phase 4 live trial in GitHub

This workflow is separate test infrastructure. It does not claim real interoperability. Phase 4A engineering may advance independently, while 4B remains a release gate.

## Before dispatch
1. Review the current main commit and workflow, confirm its CI passed, and copy its full SHA.
2. In repository Settings → Environments, create `concord-live-trial`. Restrict deployments to protected main and require reviewer approval. If suitable protections are unavailable, keep the trial blocked. Use short-lived, restricted API keys with provider-side spending limits. Add environment secrets named `CODEX_API_KEY` and `ANTHROPIC_API_KEY`. Never add values to files, chat or repository variables. API usage is billed separately from chat subscriptions.
3. Open Actions → Concord Phase 4 live provider trial → Run workflow. Select main, enter the full reviewed main SHA in reviewed_sha and explicitly check the billing consent input. If main has moved, dispatch fails before checkout or installation. Approve the protected environment if prompted.

The manual job uses a GitHub-hosted Linux runner and a read-only GitHub token, checks out exactly the dispatch revision and verifies it against the reviewed SHA, installs the pinned official CLI packages (Codex 0.172.0 and Claude Code 2.1.326) and MCP SDK, checks documented flags, then executes one disposable trial. No paid call is made in pull-request CI. The only step referencing secrets is the explicitly authorized trial step. No raw transcripts, provider caches or workspace artifacts are uploaded. The run's minimal summary is public on a public repository; do not use sensitive code or data.

The trial launches four potentially billable model commands (two stages per provider), with 180 seconds per command and no automatic retry. Timeouts do not cap token cost; provider spend limits and explicit approval are necessary. Worktree/process-group isolation is not a security boundary; both clients execute under one OS account, so environment filtering is not protection against malicious code. Use only disposable, restricted keys; rotate/revoke after use. Never weaken a client sandbox to force a successful test.

## Credential-free checks

Both workflow jobs use the reviewed [npm lockfile](../requirements/provider-cli/package-lock.json) for Linux x86-64 and check CLI versions and supported flags. To reproduce the install locally with Node and npm in a trusted shell, use a fresh directory. This step downloads the binaries and runs no setup scripts. Select the native Claude executable first because the wrapper's setup script is disabled.

```bash
tools=$(mktemp -d)
cp requirements/provider-cli/package{,-lock}.json "$tools/"
npm ci --prefix "$tools" --ignore-scripts --no-audit --no-fund
native="$tools/node_modules/@anthropic-ai/claude-code-linux-x64"
test -x "$native/claude"
test -x "$tools/node_modules/.bin/codex"
export PATH="$native:$tools/node_modules/.bin:$PATH"
```

Follow the [local setup check](AGENT_MCP.md#verify-setup-without-credentials) to verify the source revision, installed Python modules used by isolated workers, SDK versions, server initialization and pinned CLI versions without any provider secret. The check requires Linux and the reviewed toolchain. `SOURCE_REVISION_MISMATCH` requires a fresh reviewed checkout. For `TRIAL_INSTALL_MISMATCH`, install that checkout and the MCP extra in a new environment. For `PROVIDER_VERSION_UNAVAILABLE`, verify Node, PATH and the client installation. An unrecognized version string is rejected without echoing it.

The billable job requires a first attempt on protected main in the canonical repository. The approved revision must match the dispatch event and the remote main head checked again after environment approval. A rerun cannot reuse approval. A skipped job supplies no live evidence. A new attempt requires fresh review and explicit authorization. No workflow can guarantee that a branch will stay fixed after the last check.

## Evidence
Success requires actual overlapping Codex and Claude command intervals, observed MCP reads, exact bidirectional peer acknowledgements and verified scoped file content, two scope-checked commits and unchanged source main. The log reports minimal summary, exact Concord source revision, independent committed peer-byte verification and provider versions. Any error is a failed or blocked live gate, not permission to claim verified provider support. Preserve only non-sensitive diagnostic evidence in GitHub.

The workflow checks CLI flags without credentials on PRs changing the workflow, its dependencies, the launcher, CLI parser, provider and checkpoint adapters or related tests. This verifies installation and flag presence, not runtime authentication or model behavior. The PR preflight checks the exact event revision; the paid job only runs on explicitly reviewed main. CLI versions remain pinned and must be updated through reviewed PRs.


## Sector 12 — live evidence record

Use issue [#11](https://github.com/DanyVX/Concord/issues/11) for the gate. The accepted engineering anchor is [Sector 11](https://github.com/DanyVX/Concord/pull/43#issuecomment-7252557998), not a permanently valid dispatch SHA.

Before running, confirm all of the following:

- [ ] Review actual current main, workflow and provider code. Record the full SHA and successful CI links. Confirm branch and environment protection; if a required protection is unavailable, keep the run blocked pending owner review.
- [ ] Owner has authorized the one four-command trial and provider charges, with restricted short-lived credentials, provider-side spend controls, and a disposable non-sensitive fixture. Consent to development is not billing consent.
- [ ] Keys exist only in the protected environment, and never in the issue, manifest, command line or public logs. Both keys are required; a chat subscription alone is not evidence of API entitlement.
- [ ] The dispatch revision equals the reviewed main SHA. Do not dispatch this draft branch, bypass approvals or retry a failed run automatically.

Record the following non-sensitive fields in the issue after an authorized attempt. A field marked unknown is not a pass for a required gate; model IDs and usage may be unavailable and must not be guessed.

| Field | Required evidence |
|---|---|
| Attempt and outcome | Workflow run URL, UTC date, reviewed and observed source revisions, pass / failed / blocked |
| Provider identity | Actual Codex and Claude CLI versions; model selection if known (default/unknown otherwise) |
| Overlap | Positive overlap of confirmed first-stage process lifetimes recorded as provider_overlap_seconds |
| Checkpoint exchange | `peer_exchange_verified=true` and `mcp_exchanges_verified=4`. Each sealed inbox must match its ordered board slice, with a complete adapter read before the exact tool report. |
| Candidate evidence | scope_checked_candidates=2, committed_peer_bytes_verified=true; gate checks distinct immutable commits and assigned content |
| Source preservation | source_unchanged=true refers to the generated fixture repository's main and clean source checkout |
| Limits | accepted=false, benchmark_claim=false; actual usage/cost if available, otherwise unknown; no real-task integration or performance claim |
| Review | Reviewer, discrepancies, non-sensitive failure code if any, disposition and next action |

Pass only when the authorized live job succeeds, its minimal JSON satisfies the required checks, and the reviewer confirms exact revision and no contradictory evidence. A skipped job, missing credentials, declined consent, revision mismatch, or unavailable prerequisite is blocked; a started trial that fails or lacks required evidence is failed/inconclusive, not verified support. Keep #11 open in all non-pass cases. Revoke/rotate trial credentials according to owner policy. No raw logs, prompts, provider caches, or private workspace artifacts should be pasted into GitHub. A pass establishes a narrow interoperability feasibility result only; it does not establish independent security, HCI or benchmark validity.

## What the timing proves

The trial intersects the first-stage intervals from launch to the last poll that confirmed each leader was alive. The later observation of exit may include scheduler delay. A short process may supply too little evidence and fail the gate even if the commands overlapped. The two first-stage exits must precede both second-stage launches. The verifier also checks the observed read cursor, the exact adjacent report, request ID, trust fields and immutable committed bytes. Legacy start/end pairs are insufficient for a new trial.

A passing local fixture exercises these recording and validation paths only. Process overlap cannot establish simultaneous model inference, API cost, tool use by an authenticated client or an advantage over a sequential solution.
