# Phase 3 — supervised workers and CLI

The Linux/POSIX supervisor executes 2–8 trusted, cooperative worker plans in separate Git worktrees. Every step is an argv array, executed without a shell by Concord; only use commands you trust. A successful command exit is a checkpoint, not an AI completion or correctness claim. The supervisor checks the final candidate against current ownership before marking it scope_checked. Nothing is merged or accepted.

## Commands

- python -m concord plan plan.json — validate manifest shape and review commands and scopes.
- python -m concord run plan.json --run-dir /absolute/separate/new-run --expect-plan FINGERPRINT --approve — replace FINGERPRINT with the value you reviewed and start a foreground run.
- python -m concord status /absolute/separate/new-run — observe run and worker states.
- python -m concord metrics /absolute/separate/new-run --json — export observations without raw worker text.
- python -m concord pause /absolute/separate/new-run — request a pause after active commands finish.
- python -m concord resume /absolute/separate/new-run — permit new steps.
- python -m concord stop /absolute/separate/new-run — emergency stop; kills supervised process groups, may interrupt writes.
- python -m concord recover /absolute/separate/new-run — inspect preserved work, never signal stale PIDs or relaunch.
- Add --json for machine-readable output, including operational errors. Exit 0 means command success, not acceptance; run returns 1 if a worker failed/stopped, 2 for operational error, 130 for interrupt.

Use full options once each. The JSON reader rejects duplicate keys, non-finite numbers and invalid Unicode. The reviewed fingerprint covers the plan, resolved repository, base commit, source ref and protected file pins. Uncommitted files in the source are excluded from worker checkouts. Provider steps additionally require explicit `--allow-provider` and spending authorization. See [provider scope](AGENT_MCP.md#provider-adapters).

Manifest example (replace the repository path and commands with trusted local commands; this example does not produce a commit):
```json
{"repository":"/tmp/disposable-repo","run_id":"trial1","workers":[{"id":"backend","scopes":["backend"],"steps":[{"argv":["python","-c","print('checkpoint')"],"timeout":10}]},{"id":"frontend","scopes":["frontend"],"steps":[{"argv":["python","-c","print('checkpoint')"],"timeout":10}]}]}
```

## Measure a run

Use `concord metrics /absolute/separate/new-run` for a summary, or add `--json` to save a versioned observation. Exit 0 means the observation was readable. Inspect `outcome` for worker failure, interruption, a failed check or progress through review. A verified candidate can be `ready_for_review` or `published_for_review`. Neither is human acceptance. Use `status` for the recovery action and named workers.

| JSON field in schema 1 | How to interpret it |
| --- | --- |
| `timing.started_at`, `timing.supervision_seconds` | UTC runtime initialization and a monotonic interval from initialization through supervision, including workspace setup, waits, pauses and scope audits. Excludes earlier planning and later integration and review. The interval is null until recorded at completion. |
| `workers`, `timing.observed_worker_seconds` | Workers ordered by ID and identified only by position. Elapsed time runs from launch through observed termination or cutoff, excluding ongoing commands and cleanup. Parallel intervals can overlap. |
| `controls` | Successful pause, resume and stop **requests**, including repeats. Totals neither count people nor prove the supervisor reached a pause. Zero requires a recorded history. Older runs report `legacy`. Inconsistent histories report `unavailable`. Both use null counts. |
| `processes.worker`, `processes.provider` | Recorded launches and the subset for provider steps. A failed launch adds zero. An exit after launch counts even when it fails. Interrupted supervision may leave no reliable count. |
| `base_commit`, `candidate_commit`, `integration` | Candidate identity and passed check count appear only with verified evidence. Storage and Git can change between observations. |
| `usage`, `accepted` | API calls, tokens, charges, human time and repair time remain null. No human acceptance is recorded. |

The export omits paths, names, prompts, arguments, raw reports and process IDs. Commit IDs and timestamps can still identify a project. Review the output before sharing. Keep the underlying run directory private. New runs record control history in the runtime database alongside the intent change. If that history cannot be written, pause and resume fail. Emergency stop still takes priority when the live intent can safely be updated. Always confirm the resulting state.

## Wait only for declared handoffs

For workers with uneven task lengths, put the cross-worker dependencies in a top-level `handoffs` array. For example, a frontend can finish its independent first step, then wait for the backend's first checkpoint before running its second step:

```json
{
  "handoffs": [
    {
      "from": {"worker": "backend", "step": 1},
      "to": {"worker": "frontend", "step": 2}
    }
  ]
}
```

These are one-based manifest step numbers. Keep every referenced worker in the plan. Use `concord plan` to review the edges before approval; they are included in the plan fingerprint. The planner rejects unknown steps, duplicate edges and cycles (including cycles involving local step order). A nonempty handoff list cannot be combined with `synchronize_checkpoints: true`. Existing plans keep their current behavior.

The destination waits for **all** named source checkpoints to complete and commit to the board. No unrelated step waits for those checkpoints. `concord status` names the incomplete prerequisite(s); an unmet prerequisite whose worker has terminated fails the waiting worker with `HANDOFF_FAILED` without launching the dependent command. Earlier completed work is preserved. A later failure does not undo a previously completed checkpoint, and final integration still requires every worker's scope-checked submission.

### Require a named report

If a step needs content, include `report_id` on its handoff edge. This example makes the frontend's second step depend on a report called `api-format` from the backend's first step.

```json
{
  "from": {"worker": "backend", "step": 1},
  "to": {"worker": "frontend", "step": 2},
  "report_id": "api-format"
}
```

The source publishes during its assigned command.

```sh
concord-checkpoint report handoff 'Wire format v3 uses a JSON object' --request-id api-format
```

The report ID uses 1–64 ASCII letters, digits, hyphens or underscores. Each pair of endpoints can have one edge. After the producer command succeeds and the board commits its reports, the destination receives the named message in `required_handoffs` on every frozen page via CLI or MCP. This remains available if an earlier step already read the ordinary event. The cursor never rewinds. A consumer with several source edges receives them in worker and step order. The field is omitted if there are no required reports.

A failed prerequisite blocks the consumer with `HANDOFF_FAILED`. A completed prerequisite without the exact handoff type, worker, step and request ID fails the consumer with `HANDOFF_REPORT_MISSING`. Neither case starts that consumer step. Status identifies the missing input without printing the message. Revise the producing command or dependency and review a fresh plan. Edges without `report_id` continue to require checkpoint completion alone.

The recipient must still inspect the data and decide whether it is usable. A handoff is an `unverified_agent_report`. It grants no permissions, shares no uncommitted files and supplies no test-passing commit guarantee. The producer can fail a later step. Integration still requires every submission.

## Concurrent operations and deadlines

Only one foreground run, integration or publication can hold the [repository lock](WORKSPACES.md#shared-repository-administration). Use `status` on known runs when another checkout reports `REPOSITORY_BUSY`. Status and controls do not need that lock. A crash releases the lock, but workers can outlive their supervisor. Confirm termination and inspect every worktree before attempting another run.

The final dispatch decision and accepted control requests use the same SQLite write lock. A pause or stop that commits first prevents the next launch. A dispatch already in progress can finish starting before a control is acknowledged. An accepted stop also vetoes integration if every submission happened to pass during that request.

A worker or check needs a successful exit observed before its monotonic deadline. Polling delays can produce a conservative timeout. Concord never accepts an exit it first observes too late. Timeouts and emergency stop are best-effort, with scheduling and cleanup latency. If another process in the group is still present or its state is uncertain, preserve the run and confirm quiescence manually. A collected leader is never signaled.

## Safety and HCI

- Read-only status distinguishes pause_requested, paused, running, stop_requested, finished and recovery_required. Checkpoints count completed commands, not percent completion.
- Stop is irreversible for this run. Resume applies only to a live supervisor and a non-stopping run. A failed or lost supervisor is not automatically restarted. No reservation is automatically released, including after success.
- Worker elapsed values represent completed subprocess time, not wall-clock completion estimates. Output is intentionally discarded in Phase 3 to avoid leaking credentials in diagnostics; use preserved workspace files and structured exit codes for recovery.
- Run directories are private by default. Environment variables are allowlisted, but HOME and OS account access remain shared. Do not treat this as filesystem, network or credential isolation. No provider credentials are passed by Phase 3.
- Stop acts on owned process groups; descendants that create a new session or deliberately evade supervision are outside the guarantee. On supervisor SIGKILL, descendants may remain alive; inspect manually and confirm termination before reusing work. No automatic process signaling based on saved PIDs.
- Pause is cooperative at command boundaries; an already-dispatched command is not interrupted. Stop is processed by the foreground supervisor, not an external PID killer. Paused runs retain ownership and require explicit resume or stop.
- The runtime DB and board DB are distinct; status and submission records may differ after a crash. Preserve both and audit rather than assuming acceptance.
- CLI text uses labels without color and includes help, review/approval, workspace paths, scopes, observed state and recovery advice. This is an author-side heuristic review, not a formal HCI or accessibility certification.

## Verification

Run python -m unittest discover -s tests -v. Tests execute the CLI in separate processes against real disposable Git repositories. A two-worker rendezvous proves overlapping execution; tests also cover pause/resume, stop, timeout, worker crash, supervisor loss, scope rejection, approval and environment filtering. CI requires Linux and Git and no model credentials.

## Startup and checkpoint recovery (Sector 04)
The run descriptor is written atomically without overwrite; runtime schema and initial rows commit together. If state is missing/incomplete while a supervisor lock is active, RUN_INITIALIZING asks the user to retry. If initialization did not finish and the supervisor is gone, RUN_INCOMPLETE directs the user to preserve the directory and start a newly reviewed run. Initialized state with lost supervisor remains recovery_required. No recorded PID is signaled, no directory removed, no automatic resume or takeover. Frozen checkpoint reads are pageable; synchronized partial reads are failed with CHECKPOINT_UNREAD_PAGES and sealed private reports. See AGENT_MCP.md.

## When an acknowledgment is missing

A saved control request and an observed worker state are different facts. For `CONTROL_FAILED`, inspect `status` and check running processes. A failed stop request does **not** confirm termination. If only the request history fails, the supervisor still attempts to save stop and reports unavailable counts. If recording a launch or worker transition fails, dispatch aborts, the supervisor attempts to stop remaining process groups and the run needs recovery. A command may already have started. Never use a stored PID as authority to signal a process.

`BOARD_WRITE_FAILED` means an operation was incomplete. Board operations are transactional. A dependent worker requires a committed report. Preserve the original databases and worktrees and inspect the [checkpoint evidence](INTEGRATION.md#checkpoint-evidence-before-review) before planning any new run.
