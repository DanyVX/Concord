# Phase 3 — supervised workers and CLI

The Linux/POSIX supervisor executes exactly two trusted, cooperative worker plans in separate Git worktrees. Every step is an argv array, executed without a shell by Concord; only use commands you trust. A successful command exit is a checkpoint, not an AI completion or correctness claim. The supervisor checks the final candidate against current ownership before marking it scope_checked. Nothing is merged or accepted.

## Commands

- python -m concord plan plan.json — validate manifest shape and review commands and scopes.
- python -m concord run plan.json --run-dir /absolute/separate/new-run --approve — start a foreground run.
- python -m concord status /absolute/separate/new-run — observe run and worker states.
- python -m concord pause /absolute/separate/new-run — request a pause after active commands finish.
- python -m concord resume /absolute/separate/new-run — permit new steps.
- python -m concord stop /absolute/separate/new-run — emergency stop; kills supervised process groups, may interrupt writes.
- python -m concord recover /absolute/separate/new-run — inspect preserved work, never signal stale PIDs or relaunch.
- Add --json for machine-readable output, including operational errors. Exit 0 means command success, not acceptance; run returns 1 if a worker failed/stopped, 2 for operational error, 130 for interrupt.

Manifest example (replace the repository path and commands with trusted local commands; this example does not produce a commit):
```json
{"repository":"/tmp/disposable-repo","run_id":"trial1","workers":[{"id":"backend","scopes":["backend"],"steps":[{"argv":["python","-c","print('checkpoint')"],"timeout":10}]},{"id":"frontend","scopes":["frontend"],"steps":[{"argv":["python","-c","print('checkpoint')"],"timeout":10}]}]}
```

## Wait only for declared handoffs

For two workers with uneven task lengths, put the cross-worker dependencies in a top-level `handoffs` array. For example, a frontend can finish its independent first step, then wait for the backend's first checkpoint before running its second step:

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

These are one-based manifest step numbers. Keep both workers in the plan. Use `concord plan` to review the edges before approval; they are included in the plan fingerprint. The planner rejects unknown steps, duplicate edges and cycles (including cycles involving local step order). A nonempty handoff list cannot be combined with `synchronize_checkpoints: true`. Existing plans keep their current behavior.

The destination waits for **all** named source checkpoints to complete and commit to the board. No unrelated step waits for those checkpoints. `concord status` names the incomplete prerequisite(s); an unmet prerequisite whose worker has terminated fails the waiting worker with `HANDOFF_FAILED` without launching the dependent command. Earlier completed work is preserved. A later failure does not undo a previously completed checkpoint, and final integration still requires both scope-checked submissions.

### Require an actual report

For a content-dependent step, set `"report_id": "api-format"` on the edge alongside `from` and `to`. The source step must publish an unverified `handoff` with that request ID before its checkpoint commits:

```sh
concord-checkpoint report handoff 'Wire format v3 uses a JSON object' --request-id api-format
```

The destination can read the report from `required_handoffs` in its frozen checkpoint (CLI `concord-checkpoint read` or MCP `get_checkpoint`). That list is available even if an earlier step already consumed the event from the regular inbox; the regular cursor is never rewound. It carries the source worker, one-based step, report ID, message and `unverified_agent_report` trust label.

A successful checkpoint without the exact report fails the destination with `HANDOFF_REPORT_MISSING`; status identifies the source and ID without printing the report message. A matching ID at a different checkpoint or with a different report kind does not count. Edges without a report ID still wait only for checkpoint completion. These gates do not verify the message's truth, guarantee the worker read it, or share uncommitted files. There is no live context injection or automatic dependency inference.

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
