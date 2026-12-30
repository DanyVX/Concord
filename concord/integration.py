"""Supervisor-selected integration checks and explicit review-branch publication."""
from contextlib import contextmanager
import fcntl
import json
import sqlite3
import os
from pathlib import Path
import subprocess
import stat
import sys
import time

from .board import Board, BoardError
from .checkpoint import Checkpoint
from .planning import compile_handoffs
from .contracts import blob, digest, load_run, verify_pins
from .evidence import lock_file, read_evidence, resolved_path, write_evidence
from .workspaces import (GIT_CHILD_ENV, WorkspaceManager, Workspace, SHA, _git,
                         _head, _line, _common, repository_lock)


@contextmanager
def locked(root):
    root = resolved_path(root)
    if not (root / "run.json").is_file():
        raise BoardError("RUN_MISSING", "Run descriptor missing. Start a new approved run.")
    from .supervisor import RunState
    with lock_file(root / "integration.lock", create=True) as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BoardError("INTEGRATION_BUSY", "Another integration operation is active.") from exc
        # Resolve the shared repository without mutating any run state.
        # Re-read the full context inside its lock before any Git writes.
        meta = load_run(root, RunState(root).snapshot())
        common = _common(meta["repository"])
        with repository_lock(common):
            current, manager, candidates = context(root)
            if manager.common != common or meta != current:
                raise BoardError("RUN_MISMATCH", "The selected repository changed during validation.")
            yield root, current, manager, candidates


def context(root, *, state=None):
    from .supervisor import RunState
    if state is None:
        state = RunState(root).snapshot()
    if state["supervisor_active"] or state["run"]["state"] != "finished":
        raise BoardError("RUN_NOT_FINISHED", "Wait for a finished, quiescent run. Recover interrupted workers manually.")
    if state["run"]["intent"] == "stop":
        raise BoardError("RUN_STOPPED", "Stop was requested. Preserve this run and review a new plan.")
    if (root / "worktrees").is_symlink():
        raise BoardError("WORKSPACE_CHANGED", "Worker directory redirected. Preserve this run for inspection.")
    meta = load_run(root, state)
    observed = sorted(row["id"] for row in state["workers"])
    if not meta["contracts"] or not meta["checks"]:
        raise BoardError("PINS_REQUIRED", "Start an approved run with at least one contract and one acceptance check.")
    manager = WorkspaceManager(meta["repository"], root / "worktrees", meta["run_id"], base_sha=meta["base"])
    board = Board(root / "board.sqlite3", read_only=True)
    try:
        ownership = board.status()
    except sqlite3.DatabaseError as exc:
        raise BoardError("INVALID_EVIDENCE", "The saved board is unavailable. Preserve it for inspection.") from exc
    if ownership["workers"] != observed:
        raise BoardError("RUN_MISMATCH", "Board worker roster differs from the reviewed run.")
    verify_pins(manager.repository, meta["base"], meta["contracts"] + meta["checks"])
    candidates = []
    for row in sorted(state["workers"], key=lambda r: r["id"]):
        sha = row["commit_sha"]
        if row["state"] != "scope_checked" or not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise BoardError("SUBMISSION_MISSING", "Every worker needs a scope-checked commit.")
        ws = manager.workspace(row["id"])
        manager._verify_workspace(ws)
        manager._clean(ws)
        if _head(ws.path) != sha:
            raise BoardError("WORKSPACE_CHANGED", "Worker branch moved after submission. Preserve and inspect it.")
        try:
            evidence = board.submission_evidence(row["id"], meta["base"], sha)
        except sqlite3.DatabaseError as exc:
            raise BoardError("INVALID_EVIDENCE", "The submission record could not be verified.") from exc
        scopes = sorted(r["scope"] for r in ownership["reservations"] if r["worker"] == row["id"])
        if scopes != row["scopes"]:
            raise BoardError("RUN_MISMATCH", "Worker scopes differ from the active board reservations.")
        if list(manager._changed_paths(ws, sha)) != evidence["changed_paths"]:
            raise BoardError("DIFF_MISMATCH", "Actual history differs from recorded scope-check evidence.")
        verify_pins(ws.path, sha, meta["contracts"] + meta["checks"])
        candidates.append({"worker": row["id"], "sha": sha, "event_id": evidence["event_id"]})
    dependencies = compile_handoffs({
        "workers": [{"id": row["id"], "steps": range(row["total"])} for row in state["workers"]],
        "handoffs": meta.get("handoffs", []),
    })
    try:
        for worker, number, receipt, required in board.delivery_evidence(state["workers"], dependencies):
            Checkpoint(root / "checkpoints" / worker / f"{number}.sqlite3").verify_delivery(worker, receipt, required)
    except (sqlite3.DatabaseError, OSError, IndexError, KeyError) as exc:
        raise BoardError("INVALID_EVIDENCE", "Cannot verify checkpoint records. Preserve the run for inspection.") from exc
    return meta, manager, candidates


def source_current(meta, repo):
    if not meta["source_ref"] or not meta["source_ref"].startswith("refs/heads/"):
        raise BoardError("SOURCE_DETACHED", "Publication requires a source branch, not detached HEAD.")
    if _line(repo, "symbolic-ref", "HEAD") != meta["source_ref"] or _head(repo) != meta["base"]:
        raise BoardError("SOURCE_MOVED", "Source branch changed since planning. Review a new run.")


def verify_integration_tree(target, manager, sha):
    """Reject state that can make checked-out bytes differ from the candidate."""
    if (target.is_symlink() or not target.is_dir() or _common(target) != manager.common
            or Path(_line(target, "rev-parse", "--show-toplevel")).resolve() != target
            or _head(target) != sha
            or _git(target, "symbolic-ref", "--quiet", "HEAD", allowed=(0,1)).returncode == 0):
        raise BoardError("CANDIDATE_CHANGED", "Integration checkout no longer matches the detached tested commit.")
    manager._clean(Workspace("integration", target, "", manager.base_sha))
    if _git(target, "ls-files", "--others", "--ignored", "--exclude-standard", "-z").stdout:
        raise BoardError("IGNORED_ARTIFACTS", "Ignored files remain in the integration checkout. Preserve and inspect; no automatic cleanup.")


def verify_check_copy(path, expected):
    try:
        info = path.lstat()
        if (path.parent.is_symlink() or not stat.S_ISREG(info.st_mode)
                or info.st_size > 1024 * 1024 or digest(path.read_bytes()) != expected):
            raise ValueError("check differs")
    except (OSError, ValueError) as exc:
        raise BoardError("CHECK_COPY_CHANGED", "A copied acceptance script changed or disappeared. Nothing was published.") from exc


def check_command(path, cwd, timeout):
    from .supervisor import ENV_KEYS, _exited, _end_group, _group_members
    env = {k: v for k, v in os.environ.items() if k in ENV_KEYS}
    env.update(GIT_CHILD_ENV)
    p = subprocess.Popen([sys.executable, "-I", "-B", str(path)], cwd=cwd, env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + timeout
    try:
        while True:
            exited = _exited(p)
            expired = time.monotonic() >= deadline
            if exited or expired:
                break
            time.sleep(.03)
        extra = _group_members(p.pid) if exited else []
        quiet = _end_group(p)
    except BaseException:
        if p.returncode is None:
            _end_group(p)
        raise
    if not quiet or extra:
        raise BoardError("CHECK_PROCESS_REMAINS", "Acceptance check left child processes; inspect preserved integration work.")
    if expired:
        raise BoardError("CHECK_TIMEOUT", "Check completion was not observed by its deadline. Nothing was published.")
    if p.returncode != 0:
        raise BoardError("CHECK_FAILED", f"Acceptance check exited {p.returncode}; inspect the candidate. Nothing was published.")


def integrate(run_dir):
    """Construct one deterministic-order candidate, run pinned checks, never publish."""
    with locked(run_dir) as (root, meta, manager, candidates):
        source_current(meta, manager.repository)
        target = root / "integration"
        protected = root / "acceptance"
        result_path = root / "integration-result.json"
        failure_path = root / "integration-failure.json"
        if any(p.exists() or p.is_symlink() for p in (target, protected, result_path, failure_path)):
            raise BoardError("INTEGRATION_EXISTS", "Integration attempt already exists. Preserve it; use a new run.")
        stage, check_path, sha = "prepare_worktree", None, None
        try:
            _git(manager.repository, "worktree", "add", "--detach", str(target), meta["base"])
            stage = "merge"
            for item in candidates:
                _git(target, "-c", "user.name=Concord Integration",
                     "-c", "user.email=integration@example.invalid", "-c", "commit.gpgsign=false",
                     "-c", "rerere.enabled=false", "merge", "--no-ff", "--no-edit", item["sha"])
            sha = _head(target)
            stage = "candidate_validation"
            verify_merge_history(target, meta["base"], sha, candidates)
            verify_pins(target, sha, meta["contracts"] + meta["checks"])
            verify_integration_tree(target, manager, sha)
            protected.mkdir(mode=0o700)
            copies = []
            for number, pin in enumerate(meta["checks"]):
                stage, check_path = "acceptance_check", pin["path"]
                data = blob(manager.repository, meta["base"], pin["path"])
                if digest(data) != pin["sha256"]:
                    raise BoardError("PIN_CHANGED", "Acceptance check bytes differ from the approved base.")
                script = protected / (str(number) + ".py")
                script.write_bytes(data)
                script.chmod(0o400)
                copies.append((script, pin["sha256"]))
                verify_check_copy(script, pin["sha256"])
                check_command(script, target, pin["timeout"])
                for copied, expected in copies:
                    verify_check_copy(copied, expected)
                verify_integration_tree(target, manager, sha)
            stage, check_path = "revalidation", None
            current_meta, _, current = context(root)
            if meta != current_meta or candidates != current:
                raise BoardError("SUBMISSION_CHANGED", "Submission evidence changed while checks ran.")
            source_current(meta, manager.repository)
            result = _passing_result(meta, candidates, sha)
            stage = "record_evidence"
            write_evidence(result_path, result)
            return result
        except (BoardError, OSError, ValueError, sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt) as exc:
            code = exc.code if isinstance(exc, BoardError) else ("INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "OPERATION_FAILED")
            failure = {"base":meta["base"],"commit":sha,"stage":stage,"check":check_path,
                       "code":code,"accepted":False,"published":False}
            try:
                write_evidence(failure_path, failure)
            except OSError:
                # Preserve the original error if the disk cannot record evidence.
                pass
            raise


def verify_merge_history(repo, base, sha, candidates):
    """Each --no-ff merge must have the recorded worker as its second parent."""
    history = _line(repo, "rev-list", "--first-parent", "--parents",
                    "--max-count=" + str(len(candidates)), sha).splitlines()
    current = sha
    for line, candidate in zip(history, reversed(candidates)):
        parts = line.split()
        if len(parts) != 3 or parts[0] != current or parts[2] != candidate["sha"]:
            raise BoardError("CANDIDATE_CHANGED", "Merge parents differ from the reviewed submissions.")
        current = parts[1]
    if len(history) != len(candidates) or current != base:
        raise BoardError("CANDIDATE_CHANGED", "Integration history no longer starts at the approved base.")


def _passing_result(meta, candidates, sha):
    """The complete result of a successful pass over every pinned check."""
    checks = [{"path": p["path"], "sha256": p["sha256"], "passed": True} for p in meta["checks"]]
    return {"state": "awaiting_approval", "base": meta["base"], "commit": sha,
            "candidates": candidates, "contracts": meta["contracts"], "checks": checks,
            "accepted": False, "published": False}


def checked_result(root, meta, manager, candidates):
    """Read-only proof shared by operator views and final publication."""
    path = root / "integration-result.json"
    if not path.is_file():
        raise BoardError("CHECKS_REQUIRED", "No successful integration result. Run acceptance checks first.")
    failure = root / "integration-failure.json"
    if failure.exists() or failure.is_symlink():
        raise BoardError("INVALID_EVIDENCE", "Conflicting integration records. Preserve the run for inspection.")
    result = read_evidence(path)
    sha = result.get("commit")
    expected = _passing_result(meta, candidates, sha)
    # Python treats 1, 1.0 and True as equal. Preserve JSON types in this comparison.
    if (not isinstance(sha, str) or not SHA.fullmatch(sha)
            or json.dumps(result, sort_keys=True) != json.dumps(expected, sort_keys=True)):
        raise BoardError("INVALID_EVIDENCE", "Check results do not match the submitted work and approved pins.")
    verify_merge_history(manager.repository, meta["base"], sha, candidates)
    return result


def verify_review_tree(root, meta, manager, sha):
    target = root / "integration"
    verify_integration_tree(target, manager, sha)
    for number, pin in enumerate(meta["checks"]):
        verify_check_copy(root / "acceptance" / (str(number) + ".py"), pin["sha256"])
    verify_pins(target, sha, meta["contracts"] + meta["checks"])


def publish(run_dir, approved_sha):
    """Explicit human approval of one exact checked SHA; create-only review ref."""
    with locked(run_dir) as (root, meta, manager, candidates):
        source_current(meta, manager.repository)
        result = checked_result(root, meta, manager, candidates)
        if not isinstance(approved_sha, str) or result["commit"] != approved_sha:
            raise BoardError("APPROVAL_MISMATCH", "Approve the exact current candidate with its matching test evidence.")
        verify_review_tree(root, meta, manager, approved_sha)
        ref = "refs/heads/concord-review/" + manager.run_id
        # Git transaction verifies the original branch and creates a fresh ref together.
        # Never update main or any already existing review ref.
        commands = f"start\nverify {meta['source_ref']} {meta['base']}\ncreate {ref} {approved_sha}\nprepare\ncommit\n"
        _git(manager.repository, "update-ref", "--stdin", input_data=commands.encode())
        return {**result, "state": "published_for_review", "review_ref": ref,
                "published": True, "accepted": False}
