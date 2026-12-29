"""Stable, nonsecret explanations for observed worker and integration failures."""
import re

MESSAGES = {
    "RUN_STOPPED": ("Stop closed this run.", "Inspect preserved work. Use a new reviewed plan for any further execution."),
    "REPOSITORY_BUSY": ("Another Concord operation holds the repository.", "Check active runs in all linked worktrees and wait."),
    "INVALID_EVIDENCE": ("The saved evidence is incomplete or inconsistent.", "Preserve the run and inspect its records. Do not publish."),
    "BOARD_WRITE_FAILED": ("The board did not save an operation.", "Preserve the run. Verify the last recorded handoff."),
    "RUNTIME_WRITE_FAILED": ("Run state was not saved.", "Inspect active commands and preserved work before any new run."),
    "CONTROL_FAILED": ("The control request was not confirmed.", "Check status and verify which commands are running."),
    "INVALID_CHECKPOINT": ("The checkpoint is inconsistent.", "Keep the original run and inspect its frozen input."),
    "CHECKPOINT_MISSING": ("A checkpoint is missing.", "Keep the remaining evidence and review a new plan."),
    "BOARD_MISSING": ("The coordination board is missing or redirected.", "Keep the remaining files. Never reconstruct ownership from worker reports."),
    "RUN_MISMATCH": ("The recorded run identities disagree.", "Preserve the records and review a new plan."),
    "SOURCE_MOVED": ("The source branch changed after planning.", "Review a new plan from the current source commit."),
    "WORKSPACE_CHANGED": ("A worker branch changed after submission.", "Inspect the preserved history before starting a new run."),
    "LAUNCH_FAILED": ("Worker command could not start.", "Review the command path and runner configuration; start a new reviewed run."),
    "STEP_TIMEOUT": ("Command completion was not observed by its deadline.", "Inspect preserved work and adjust the reviewed task or timeout if justified."),
    "STOP_REQUESTED": ("Emergency stop interrupted or prevented execution.", "Inspect preserved files before starting a new run."),
    "LINGERING_PROCESS": ("A command left active child processes.", "Confirm termination manually before touching preserved work."),
    "PEER_CHECKPOINT_FAILED": ("A synchronized peer failed an earlier checkpoint.", "Inspect the peer's failure; do not retry only this worker."),
    "HANDOFF_FAILED": ("A required peer checkpoint did not complete; this step did not start.", "Inspect the peer's failure and preserved work before starting a new reviewed run."),
    "HANDOFF_REPORT_MISSING": ("The peer completed the checkpoint without the required handoff report; this step did not start.", "Check the source step and report ID, then review a new run."),
    "CHECKPOINT_UNREAD_PAGES": ("A synchronized checkpoint ended before all frozen pages were read.", "Use returned cursors to read every page in a new reviewed run."),
    "SCOPE_VIOLATION": ("Committed changes exceeded the assigned scope.", "Review the actual diff and revise the task or scope in a new plan."),
    "DIRTY_WORKSPACE": ("Uncommitted changes remain.", "Inspect preserved files; do not discard them automatically."),
    "EMPTY_SUBMISSION": ("No auditable new commits were submitted.", "Review the worker's task and committed changes."),
    "SUPERVISOR_MISSING": ("The supervisor is no longer active.", "Confirm termination manually; never signal a recorded PID."),
    "CHECK_FAILED": ("A pinned acceptance check returned failure.", "Inspect the failed check and preserved candidate; do not publish."),
    "CHECK_TIMEOUT": ("Check completion was not observed by its deadline.", "Inspect the check and candidate; revise the reviewed timeout if justified."),
    "CHECK_PROCESS_REMAINS": ("A check left active child processes.", "Confirm termination and inspect preserved evidence before retry."),
    "CHECK_COPY_CHANGED": ("Copied acceptance script bytes changed or disappeared.", "Inspect the original pin and preserved check copy; do not publish."),
    "IGNORED_ARTIFACTS": ("Ignored output remains in the integration checkout.", "Inspect preserved output; use separately managed temporary files in a new run."),
    "HIDDEN_INDEX_STATE": ("Git index flags can hide changes.", "Inspect index flags and candidate identity; do not publish."),
    "CANDIDATE_CHANGED": ("The integration checkout differs from the tested detached commit.", "Review the preserved candidate; no automatic reset."),
    "GIT_FAILED": ("A Git operation failed.", "Inspect the preserved Git state and resolve the cause in a new reviewed run."),
    "OPERATION_FAILED": ("An operation did not finish.", "Inspect the run directory and configuration; preserve evidence."),
}


def explain(code):
    if not code:
        return None
    if isinstance(code,str) and re.fullmatch(r"PROCESS_EXIT_-?\d+",code):
        reason="Worker command exited unsuccessfully (code "+code.removeprefix("PROCESS_EXIT_")+")."
        action="Inspect its command and preserved work; start a new reviewed run after correcting the cause."
    else:
        reason,action=MESSAGES.get(code,("Operation was not verified.","Inspect the stable error code and preserved evidence."))
    return {"reason":reason,"next_action":action,"raw_output_retained":False}
