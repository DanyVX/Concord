# Architecture — proposed

Human / CLI -> coordinator -> SQLite
                         -> agent adapters -> two private Git worktrees
                         -> integration worktree -> checks -> human approval

The coordinator owns state; Git owns code; acceptance checks supply evidence. MCP is an adapter, not the security boundary.

## State
Runs, agents, tasks, dependencies, reservations, contracts, events, submissions and check results. Mutations and append-only events share one short SQLite transaction. Use WAL, busy timeout, version checks and idempotency keys. Normalize paths and check ancestor/descendant overlaps.

## Lifecycle
Pending -> reserved -> running -> submitted -> validating -> awaiting approval -> accepted. Blocked, failed, rejected and recovery states are explicit. An expired reservation becomes suspect; reassignment requires confirmed termination or voluntary release. Fencing generations reject stale submissions.

## Proposed agent operations
get_status; claim_scope; renew_claims; release_claims; read_updates; publish_event; report_blocker; submit_work. Identity is provisioned by the supervisor. Administrative actions are separate.

## Integration
Validate actual diff paths and immutable commit IDs. Check contract versions, combine in disposable worktree, execute acceptance tests, preserve failures. Publish only after human approval and target-head verification. Never silently repair or force-push.

## Threat model
Cooperative local workers; accidental interference and untrusted peer text. Same-user unrestricted shell access defeats filesystem and database boundaries. Use disposable repositories, limited credentials and existing client sandbox controls. Strong OS isolation is deferred; do not claim adversarial security.

## Open decisions
Native Windows versus WSL2, client checkpoint capabilities, process termination semantics, runtime isolation, and available cost telemetry require hands-on validation.
