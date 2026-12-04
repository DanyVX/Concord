"""Supervisor-selected integration checks and explicit review-branch publication."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import subprocess
import stat
import sys
import time

from .board import Board, BoardError, MAX_WORKERS
from .contracts import blob, digest, verify_pins
from .evidence import write_evidence
from .workspaces import WorkspaceManager, Workspace, SHA, _git, _head, _line, _common


@contextmanager
def locked(root):
    root = Path(root).resolve()
    if not (root / "run.json").is_file():
        raise BoardError("RUN_MISSING", "Run descriptor missing. Start a new approved run.")
    with (root / "integration.lock").open("a+b") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BoardError("INTEGRATION_BUSY", "Another integration operation is active.") from exc
        yield root


def context(root):
    from .supervisor import RunState
    meta = json.loads((root / "run.json").read_text(encoding="utf-8"))
    state = RunState(root).snapshot()
    if state["supervisor_active"] or state["run"]["state"] != "finished":
        raise BoardError("RUN_NOT_FINISHED", "Wait for a finished, quiescent run. Recover interrupted workers manually.")
    if state["run"]["base"] != meta["base"]:
        raise BoardError("RUN_MISMATCH", "Run identity does not match the recorded base.")
    observed = sorted(row["id"] for row in state["workers"])
    # Pre-N-worker descriptors did not contain a roster. Only the original
    # two-worker shape is eligible for that compatibility path.
    expected = meta.get("workers", observed if len(observed) == 2 else None)
    if (not isinstance(expected, list) or not 2 <= len(expected) <= MAX_WORKERS
            or any(not isinstance(name, str) for name in expected)
            or len({name.casefold() for name in expected}) != len(expected)
            or sorted(expected) != observed):
        raise BoardError("RUN_MISMATCH", "Runtime worker roster differs from the reviewed run.")
    if not meta["contracts"] or not meta["checks"]:
        raise BoardError("PINS_REQUIRED", "Start an approved run with at least one contract and one acceptance check.")
    manager = WorkspaceManager(meta["repository"], root / "worktrees", meta["run_id"], base_sha=meta["base"])
    board = Board(root / "board.sqlite3")
    if board.status()["workers"] != observed:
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
        evidence = board.submission_evidence(row["id"], meta["base"], sha)
        if list(manager._changed_paths(ws, sha)) != evidence["changed_paths"]:
            raise BoardError("DIFF_MISMATCH", "Actual history differs from recorded scope-check evidence.")
        verify_pins(ws.path, sha, meta["contracts"] + meta["checks"])
        candidates.append({"worker": row["id"], "sha": sha, "event_id": evidence["event_id"]})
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
    flags = _git(target, "ls-files", "-v", "-z").stdout.split(b"\0")
    if any(row[:1] == b"S" or row[:1].islower() for row in flags if row):
        raise BoardError("HIDDEN_INDEX_STATE", "Integration index contains hidden paths. Preserve and inspect the candidate.")
    if _git(target, "ls-files", "--others", "--ignored", "--exclude-standard", "-z").stdout:
        raise BoardError("IGNORED_ARTIFACTS", "Ignored files remain in the integration checkout. Preserve and inspect; no automatic cleanup.")


def verify_check_copy(path, expected):
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 1024*1024 or digest(path.read_bytes()) != expected:
            raise ValueError("check differs")
    except (OSError, ValueError) as exc:
        raise BoardError("CHECK_COPY_CHANGED", "A copied acceptance script changed or disappeared. Nothing was published.") from exc


def check_command(path, cwd, timeout):
    from .supervisor import ENV_KEYS, _exited, _end_group, _group_members
    env = {k: v for k, v in os.environ.items() if k in ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"] = "0"
    p = subprocess.Popen([sys.executable, "-I", "-B", str(path)], cwd=cwd, env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + timeout
    try:
        while not _exited(p) and time.monotonic() < deadline:
            time.sleep(.03)
        exited = _exited(p)
        extra = _group_members(p.pid) if exited else []
        quiet = _end_group(p)
    except BaseException:
        if p.returncode is None:
            _end_group(p)
        raise
    if not quiet or extra:
        raise BoardError("CHECK_PROCESS_REMAINS", "Acceptance check left child processes; inspect preserved integration work.")
    if not exited:
        raise BoardError("CHECK_TIMEOUT", "Acceptance check timed out; nothing was published.")
    if p.returncode != 0:
        raise BoardError("CHECK_FAILED", f"Acceptance check exited {p.returncode}; inspect the candidate. Nothing was published.")


def integrate(run_dir):
    """Construct one deterministic-order candidate, run pinned checks, never publish."""
    with locked(run_dir) as root:
        meta, manager, candidates = context(root)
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
            verify_pins(target, sha, meta["contracts"] + meta["checks"])
            verify_integration_tree(target, manager, sha)
            protected.mkdir(mode=0o700)
            checks = []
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
                checks.append({"path": pin["path"], "sha256": pin["sha256"], "passed": True})
            stage, check_path = "revalidation", None
            _, _, current = context(root)
            if candidates != current:
                raise BoardError("SUBMISSION_CHANGED", "Submission evidence changed while checks ran.")
            source_current(meta, manager.repository)
            result = {"state": "awaiting_approval", "base": meta["base"], "commit": sha,
                      "candidates": candidates, "contracts": meta["contracts"], "checks": checks,
                      "accepted": False, "published": False}
            stage = "record_evidence"
            write_evidence(result_path, result)
            return result
        except (BoardError, OSError, ValueError, KeyboardInterrupt) as exc:
            code = exc.code if isinstance(exc, BoardError) else ("INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "OPERATION_FAILED")
            failure = {"base":meta["base"],"commit":sha,"stage":stage,"check":check_path,
                       "code":code,"accepted":False,"published":False}
            try:
                write_evidence(failure_path, failure)
            except OSError:
                # Preserve the original error if the disk cannot record evidence.
                pass
            raise


def publish(run_dir, approved_sha):
    """Explicit human approval of one exact checked SHA; create-only review ref."""
    with locked(run_dir) as root:
        meta, manager, candidates = context(root)
        source_current(meta, manager.repository)
        path = root / "integration-result.json"
        if not path.is_file():
            raise BoardError("CHECKS_REQUIRED", "No successful integration result. Run acceptance checks first.")
        result = json.loads(path.read_text(encoding="utf-8"))
        expected_checks = [{"path": p["path"], "sha256": p["sha256"], "passed": True} for p in meta["checks"]]
        if (not isinstance(approved_sha, str) or not SHA.fullmatch(approved_sha)
                or result["state"] != "awaiting_approval" or result["commit"] != approved_sha
                or result["base"] != meta["base"] or result["candidates"] != candidates
                or result["contracts"] != meta["contracts"] or result["checks"] != expected_checks):
            raise BoardError("APPROVAL_MISMATCH", "Approve the exact current candidate with its matching test evidence.")
        target = root / "integration"
        verify_integration_tree(target, manager, approved_sha)
        for number, pin in enumerate(meta["checks"]):
            verify_check_copy(root / "acceptance" / (str(number)+".py"), pin["sha256"])
        verify_pins(target, approved_sha, meta["contracts"] + meta["checks"])
        ref = "refs/heads/concord-review/" + manager.run_id
        # Git transaction verifies the original branch and creates a fresh ref together.
        # Never update main or any already existing review ref.
        commands = f"start\nverify {meta['source_ref']} {meta['base']}\ncreate {ref} {approved_sha}\nprepare\ncommit\n"
        _git(manager.repository, "update-ref", "--stdin", input_data=commands.encode())
        return {**result, "state": "published_for_review", "review_ref": ref,
                "published": True, "accepted": False}
