# Concord — as-built architecture (alpha)

The original architectural proposal is historical. This map describes the implementation and deliberately excludes generalized task graphs, lease expiry, automatic takeover and generalized orchestration.

```text
Human / CLI
  |-- planning (manifest, Git base, pins, fingerprint)
  |-- supervisor (2–8 cooperative subprocesses)
  |     |-- Board / SQLite (scopes, tokens, events)
  |     |-- RunState / SQLite (lifecycle, intent, control history)
  |     |-- WorkspaceManager / Git (per-worker branches/worktrees)
  |     |-- provider launchers (experimental)
  |     +-- frozen checkpoint inbox/outbox / SQLite
  |           +-- worker CLI or MCP (read snapshot, buffer report)
  |-- inspection + diagnostics (read-only status and explanations)
  |-- metrics (selected observations, no external collection)
  |-- integration (quiescent histories + current reservations + pins)
  |     +-- detached integration worktree -> trusted checks
  |          -> exact commit approval -> create-only local review ref
  +-- demo / scripted benchmark (disposable fixtures)
       +-- installed CLI (compatible, incompatible, handoff, failed worker)
```

## Boundaries and authority

| Store or module | Owns | Does not prove |
|---|---|---|
| planning.py | Pure manifest validation; read-only review of base and pins; fingerprint | Execution permission, successful run |
| board.py / board.sqlite3 | Allowed scopes, atomic reservations and tokens, ordered event evidence | Filesystem isolation or semantic correctness |
| supervisor.py / runtime.sqlite3 | Observed worker lifecycle, human intent, process groups and descriptor binding | Heartbeat after supervisor loss |
| checkpoint.py / per-step SQLite | Frozen indexed pages, bounded buffered reports and a sealed delivery cursor | Truth of agent claims or model compliance |
| workspaces.py / Git | Worktree identity, immutable commits, audited paths across linear history | Correct behavior or security isolation |
| contracts.py / run.json | Base, source ref, plan fingerprint, worker roster and pinned contract/check hashes | Semantic compatibility |
| integration.py / integration-result.json | Recorded pinned check outcomes for candidate commit | Human acceptance, stable product correctness |
| evidence.py / integration-failure.json | Strict JSON reads and atomic create-only records | Raw output, acceptance or hostile-user integrity |
| Git review ref | Actual publication of review candidate | Main merge or acceptance |
| inspection.py | Read-only projection and next action | Freshness beyond recorded evidence |
| metrics.py | [Per-run observations](SUPERVISION.md#measure-a-run) from inspection and a runtime read transaction | API usage, cost, human effort or acceptance |
| benchmark.py | Scripted outcomes and elapsed time | Model performance or usability |

Git and SQLite are separate authorities, not a distributed atomic transaction. Run metadata and checkpoint stores are accessible to the same OS user. Supervision, integration and publication each take the [repository lock](WORKSPACES.md#shared-repository-administration). Control requests and final launch decisions take the runtime database write lock. Workers must be quiescent before integration. No automatic ownership takeover.

## Reconciling durable evidence

A versioned descriptor carries the reviewed fingerprint. Runtime stores a digest covering the descriptor, worker scopes and step counts. Older unversioned runs have no independent binding. They retain the roster, scope, history and pin checks. The read path never creates missing stores. See [reading old and interrupted runs](INTEGRATION.md#reading-old-and-interrupted-runs).

After all workers finish, status checks the observed submissions against Git, the runtime rows and the existing board before advising integration. Both status and publication compare the recorded result to the ordered merge parents, current source, detached checkout and copied check bytes before treating an unpublished candidate as ready for review. These are observations of local state. A digest cannot protect the stores from their owner.

## Lifecycle and interfaces

A reviewed plan contains 2–8 workers with mutually disjoint writable scopes and bounded command steps; legacy synchronized mode requires equal step counts. An opt-in handoff list can gate individual steps on committed peer checkpoints, even with unequal counts. An optional [named report](SUPERVISION.md#require-a-named-report) binds a required handoff to the exact producer, step and request ID. The supervisor retains only declared reports from successful board commits and attaches them to the required frozen inbox. Runtime states include pending, running, checkpoint, waiting_for_peer, paused, scope_checked, failed, stopped, timed_out and recovery_required. Run intent is separate from observed state; pause is cooperative at command exit, stop interrupts writes. A completed dependency checkpoint confirms successful command completion, not a test-passing Git commit. A scope-checked submission is not integrated or accepted. Integration checks every worker against the reviewed roster, runtime and board; legacy two-worker descriptors without a roster remain readable. Integration records awaiting_approval; publication creates a local review branch for the exact checked SHA. Main is not automatically changed.

The worker MCP exposes only get_checkpoint and publish_report; CLI fallback has equivalent read/report functions. No ownership, approval, execution or admin tool is exposed. Provider adapters use explicit opt-in and credential preflight; authenticated compatibility is unverified (#11). Checkpoints do not inject unsolicited mid-command context; bounded frozen inbox paging is described in AGENT_MCP.md.

## Requirement traceability

| Requirement | Current implementation and tests | Limit |
|---|---|---|
| FR-01 | workspaces.py; test_workspaces | Git separation, not sandbox |
| FR-02 | planning.py, supervisor.py; test_planning, test_supervisor | Manual split, lockstep or acyclic peer checkpoints with optional named reports |
| FR-03 | board.py; test_board | Advisory scope ownership |
| FR-04 | checkpoint.py, board.py, mcp_server.py; test_agent_mcp | Bounded frozen pages; no live push |
| FR-05 | contracts.py; test_integration | New plan for revisions; hashes not semantics |
| FR-06 | supervisor.py, inspection.py, CLI; test_supervisor, test_human_interface | Cooperative processes; inspection-only recovery |
| FR-07 | workspaces.py, integration.py; test_workspaces, test_integration | Revalidate quiescent history and pristine detached state; cooperative threat model |
| FR-08 | integration.py; test_integration | Explicit local review publication only |
| FR-09 | metrics.py, supervisor.py and benchmark.py, covered by test_metrics, test_benchmark and test_preview | Request counts and local timings. No real usage or human effort telemetry |

## Sector 02 design decision

Extract validate_plan and review_plan to planning.py to remove the supervisor-to-inspection dependency and keep standalone planning importable without process supervision. Preserve legacy function imports and fingerprints. Keep module boundaries otherwise: a broad rewrite, new database, framework or plugin registry is unjustified. Standard-library core, Git/Linux process facilities and optional pinned MCP SDK. No new dependencies.

## Threat model and deferred work

See SECURITY.md and AUDIT.md. Cooperative local trusted workers only. No OS-level hostile-worker isolation, automatic leases, distributed execution, generalized dependency scheduler, full GUI or real performance claim. Independent security/HCI review, actual providers and scored comparative trials remain external gates. Current known gaps have dedicated sectors; static architecture review does not establish absence of defects.
