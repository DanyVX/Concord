"""Linux cooperative process supervision. No automatic restart or takeover."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import time

from .board import Board, BoardError, scopes_for
from .workspaces import WorkspaceManager
from .checkpoint import Checkpoint
from .contracts import save_run
from .providers import preflight, provider_argv, provider_environment
from .planning import compile_handoffs, validate_plan, review_plan  # legacy validate_plan import remains supported

TERMINAL = {"scope_checked", "failed", "stopped", "timed_out", "recovery_required"}
ENV_KEYS = {"PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR"}


class RunState:
    """Separate durable control/status DB; one writer supervisor, many CLI clients."""
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.path = self.root / "runtime.sqlite3"

    @contextmanager
    def connect(self):
        if not self.path.is_file():
            if self.root.is_dir():
                self._incomplete()
            raise BoardError("RUN_MISSING", "Run state is missing. Inspect the run directory; do not reuse it.")
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _incomplete(self):
        if self.active():
            raise BoardError("RUN_INITIALIZING", "Run state is not ready. Retry status after initialization.")
        raise BoardError("RUN_INCOMPLETE", "Startup did not finish. Preserve this directory; inspect it and start a new reviewed run.")

    def _control_row(self, db):
        try:
            row = db.execute("SELECT * FROM control").fetchone()
        except sqlite3.OperationalError as exc:
            if "no such table: control" not in str(exc):
                raise
            self._incomplete()
        if row is None:
            self._incomplete()
        return row

    def initialize(self, workers, base):
        self.path.touch(mode=0o600, exist_ok=False)
        with self.connect() as db:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE control (id INTEGER PRIMARY KEY CHECK(id=1), intent TEXT,
                    state TEXT, base TEXT, updated REAL);
                CREATE TABLE worker (id TEXT PRIMARY KEY, state TEXT, step INTEGER,
                    total INTEGER, pid INTEGER, code TEXT, elapsed REAL, commit_sha TEXT, scopes TEXT, updated REAL, handoff_failure TEXT);
            """)
            db.execute("INSERT INTO control VALUES (1,'run','starting',?,?)", (base, time.time()))
            db.executemany("INSERT INTO worker VALUES (?,'pending',0,?,NULL,NULL,0,NULL,?,?,NULL)",
                           [(w["id"], len(w["steps"]), json.dumps(scopes_for(w["scopes"])),time.time()) for w in workers])

    def control(self, intent):
        if intent not in {"pause", "run", "stop"}:
            raise BoardError("INVALID_CONTROL", "Choose pause, resume or stop.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._control_row(db)
            if row["state"] in {"finished", "recovery_required"} or row["intent"] == "stop":
                raise BoardError("RUN_CLOSED", "Run is closed or stopping; inspect preserved work.")
            if not self.active():
                raise BoardError("SUPERVISOR_MISSING", "Supervisor is not active. Use recover; do not restart this run.")
            db.execute("UPDATE control SET intent=?,updated=? WHERE id=1", (intent, time.time()))

    def active(self):
        try:
            with (self.root / "supervisor.lock").open("rb") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                return False
        except FileNotFoundError:
            return False

    def snapshot(self):
        with self.connect() as db:
            db.execute("BEGIN")
            state = dict(self._control_row(db))
            rows = [dict(r) for r in db.execute("SELECT * FROM worker ORDER BY id")]
        active = self.active()
        if not active and state["state"] != "finished":
            state["state"] = "recovery_required"
            for row in rows:
                if row["state"] not in TERMINAL:
                    row["state"] = "unknown"
        if active and state["intent"] == "pause" and state["state"] == "running":
            state["state"] = "pause_requested" if any(r["state"] not in TERMINAL | {"paused"} for r in rows) else "paused"
        elif active and state["intent"] == "stop" and state["state"] != "finished":
            state["state"] = "stop_requested"
        for row in rows:
            row["workspace"] = str(self.root / "worktrees" / row["id"])
            row["scopes"] = json.loads(row["scopes"])
            handoff_failure = row.pop("handoff_failure", None)
            if handoff_failure is not None:
                row["handoff_failure"] = json.loads(handoff_failure)
            if row["state"] != "running":
                row["pid"] = None
            if row["state"] == "unknown":
                row["code"] = "SUPERVISOR_MISSING"
        return {"run": state, "supervisor_active": active, "workers": rows,
                "accepted": False, "recovery": "Worktrees and reservations retained. Never signal a recorded PID after supervisor loss."}

    def intent(self):
        with self.connect() as db:
            return db.execute("SELECT intent FROM control").fetchone()[0]

    def run_state(self, state):
        with self.connect() as db:
            db.execute("UPDATE control SET state=?,updated=? WHERE id=1", (state, time.time()))

    def worker(self, name, state, step, *, pid=None, code=None, elapsed=0, commit=None, handoff_failure=None):
        details = json.dumps(handoff_failure) if handoff_failure is not None else None
        values = (state, step, pid, code, elapsed, commit, details)
        with self.connect() as db:
            db.execute("UPDATE worker SET state=?,step=?,pid=?,code=?,elapsed=?,commit_sha=?,handoff_failure=?,updated=? WHERE id=? "
                       "AND (state IS NOT ? OR step IS NOT ? OR pid IS NOT ? OR code IS NOT ? OR elapsed IS NOT ? "
                       "OR commit_sha IS NOT ? OR handoff_failure IS NOT ?)",
                       (*values, time.time(), name, *values))


def _exited(p):
    # Keep the leader unreaped until group cleanup: avoids PID/PGID reuse.
    return os.waitid(os.P_PID, p.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def _group_members(pid):
    """Linux /proc observation; ignore zombies and processes already gone."""
    members = []
    for path in Path("/proc").iterdir():
        if not path.name.isdigit() or int(path.name) == pid:
            continue
        try:
            fields = (path / "stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[2]) == pid and fields[0] not in {"Z", "X"}:
                members.append(int(path.name))
        except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError, ValueError):
            continue
    return members


def _end_group(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 3
    while _group_members(p.pid) and time.monotonic() < deadline:
        time.sleep(.02)
    lingering = bool(_group_members(p.pid))
    p.wait(timeout=3)
    return not lingering


def supervise(plan, root, *, allow_provider=False, expect_plan=None):
    """Execute a trusted plan once. Stage exit is the only pause checkpoint."""
    validate_plan(plan)
    preflight(plan, allow_provider)
    preview = review_plan(plan)
    handoffs = compile_handoffs(plan)
    report_requirements = {binding for dependencies in handoffs.values()
                           for binding in dependencies if binding[2] is not None}
    committed_reports = {}
    if expect_plan is not None and expect_plan != preview['fingerprint']:
        raise BoardError('PLAN_CHANGED', 'The manifest or pinned base changed since review. Run plan again before approving.')
    root = Path(root).resolve()
    manager = WorkspaceManager(plan["repository"], root / "worktrees", plan["run_id"], base_sha=preview["base"])
    if root == manager.repository or root in manager.repository.parents or manager.repository in root.parents:
        raise BoardError("INVALID_ROOT", "Run directory must be separate from the source repository.")
    try:
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise BoardError("RUN_EXISTS", "Run directory exists. Inspect or recover it; never overwrite.") from exc
    state = RunState(root)
    with (root / "supervisor.lock").open("xb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        save_run(root, manager, plan, preview=preview)
        state.initialize(plan["workers"], manager.base_sha)
        board = Board(root / "board.sqlite3")
        live, index, totals, tokens, done, workspaces = {}, {}, {}, {}, set(), {}
        checkpoints, cursors = {}, {}
        last_updates = {}

        def update_worker(name, status, step, **details):
            # One supervisor owns worker transitions. Repeated polling of the
            # same pause/wait state need not acquire another SQLite write lock.
            current = (status, step, details)
            if last_updates.get(name) != current:
                state.worker(name, status, step, **details)
                last_updates[name] = current

        run_start = time.monotonic()
        try:
            for w in plan["workers"]:
                n = w["id"]
                board.register(n, w["scopes"])
                tokens[n] = [g["token"] for g in board.claim(n, w["scopes"])]
                workspaces[n] = manager.create(n)
                index[n], totals[n], cursors[n] = 0, 0.0, 0
            state.run_state("running")
            while len(done) < len(plan["workers"]):
                intent = state.intent()
                for w in plan["workers"]:
                    n = w["id"]
                    if n in done:
                        continue
                    i = index[n]
                    if n in live:
                        p, t0 = live[n]
                        expired = time.monotonic() - t0 >= w["steps"][i]["timeout"]
                        exited = _exited(p)
                        if not (intent == "stop" or expired or exited):
                            continue
                        extra = _group_members(p.pid) if exited else []
                        quiescent = _end_group(p)
                        del live[n]
                        totals[n] += time.monotonic() - t0
                        if not quiescent or extra:
                            result, code = "recovery_required", "LINGERING_PROCESS"
                        elif intent == "stop":
                            result, code = "stopped", "STOP_REQUESTED"
                        elif expired and not exited:
                            result, code = "timed_out", "STEP_TIMEOUT"
                        elif p.returncode:
                            result, code = "failed", "PROCESS_EXIT_" + str(p.returncode)
                        else:
                            snapshot, reports, reads = checkpoints[n].seal()
                            if plan.get("synchronize_checkpoints") and reads and snapshot["has_more"]:
                                update_worker(n, "failed", i, code="CHECKPOINT_UNREAD_PAGES", elapsed=totals[n])
                                done.add(n)
                                continue
                            board.commit_checkpoint(n, i, snapshot, reports, reads,
                                timing={"started": t0 - run_start, "ended": time.monotonic() - run_start},
                                provider=w["steps"][i].get("provider"))
                            # Only accepted by the board after this successful exit, never from a live outbox.
                            for report in reports:
                                key = (n, i + 1, report["request_id"])
                                if report["kind"] == "handoff" and key in report_requirements:
                                    committed_reports[key] = report["message"]
                            if reads:
                                cursors[n] = snapshot["cursor"]
                            index[n] += 1
                            update_worker(n, "checkpoint", index[n], elapsed=totals[n])
                            continue
                        checkpoints[n].discard()
                        update_worker(n, result, i, code=code, elapsed=totals[n])
                        done.add(n)
                        continue
                    dependencies = handoffs.get((n, i + 1), ())
                    pending = [(peer, step) for peer, step, _ in dependencies if index[peer] < step]
                    missing = next(((peer, step, report_id) for peer, step, report_id in dependencies
                                    if report_id is not None and index[peer] >= step
                                    and (peer, step, report_id) not in committed_reports), None)
                    if intent == "stop":
                        update_worker(n, "stopped", i, code="STOP_REQUESTED", elapsed=totals[n])
                        done.add(n)
                    elif intent == "pause":
                        update_worker(n, "paused", i, elapsed=totals[n])
                    elif missing:
                        peer, step, report_id = missing
                        update_worker(n, "failed", i, code="HANDOFF_REPORT_MISSING", elapsed=totals[n],
                                      handoff_failure={"worker": peer, "step": step, "report_id": report_id})
                        done.add(n)
                    elif pending:
                        if any(peer in done for peer, _ in pending):
                            update_worker(n, "failed", i, code="HANDOFF_FAILED", elapsed=totals[n])
                            done.add(n)
                        else:
                            update_worker(n, "waiting_for_peer", i, elapsed=totals[n])
                    elif plan.get("synchronize_checkpoints") and any(j < i for other, j in index.items() if other != n):
                        if any(other in done and j < i for other, j in index.items() if other != n):
                            update_worker(n, "failed", i, code="PEER_CHECKPOINT_FAILED", elapsed=totals[n])
                            done.add(n)
                        else:
                            update_worker(n, "waiting_for_peer", i, elapsed=totals[n])
                    elif i == len(w["steps"]):
                        try:
                            submission = manager.submit(board, n, tokens[n])
                            update_worker(n, "scope_checked", i, elapsed=totals[n], commit=submission.commit_sha)
                        except BoardError as exc:
                            update_worker(n, "failed", i, code=exc.code, elapsed=totals[n])
                        done.add(n)
                    else:
                        # Re-read control immediately before dispatch; an already
                        # dispatched command must finish before normal pause.
                        if state.intent() != "run":
                            continue
                        manager._verify_workspace(workspaces[n])
                        step = w["steps"][i]
                        env = {k: v for k, v in os.environ.items() if k in ENV_KEYS}
                        env["GIT_TERMINAL_PROMPT"] = "0"
                        snapshot = board.checkpoint_snapshot(n, cursors[n])
                        required = [
                            {"worker": peer, "step": number, "report_id": report_id,
                             "message": committed_reports[peer, number, report_id], "trust": "unverified_agent_report"}
                            for peer, number, report_id in dependencies if report_id is not None
                        ]
                        if required:
                            snapshot["required_handoffs"] = required
                        cp = Checkpoint.create(root / "checkpoints" / n / (str(i) + ".sqlite3"), snapshot)
                        checkpoints[n] = cp
                        env["CONCORD_CHECKPOINT"] = str(cp.path)
                        argv = step.get("argv")
                        if "provider" in step:
                            argv = provider_argv(step, cp.path)
                            env = provider_environment(step["provider"], env, root / "provider-home" / n / step["provider"])
                        try:
                            p = subprocess.Popen(argv, cwd=workspaces[n].path, env=env,
                                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                 stderr=subprocess.DEVNULL, start_new_session=True)
                        except OSError:
                            cp.discard()
                            update_worker(n, "failed", i, code="LAUNCH_FAILED", elapsed=totals[n])
                            done.add(n)
                            continue
                        live[n] = (p, time.monotonic())
                        update_worker(n, "running", i, pid=p.pid, elapsed=totals[n])
                time.sleep(.03)
            state.run_state("finished")
        except BaseException:
            for p, _ in live.values():
                try:
                    _end_group(p)
                except (OSError, subprocess.SubprocessError):
                    pass
            for cp in checkpoints.values():
                try:
                    cp.discard()
                except (OSError, sqlite3.Error, BoardError):
                    pass
            state.run_state("recovery_required")
            raise
    return state.snapshot()
