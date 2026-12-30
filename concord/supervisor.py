"""Linux cooperative process supervision. No automatic restart or takeover."""
from contextlib import contextmanager
import fcntl
import json
import math
import re
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import time

from .board import Board, BoardError, scopes_for
from .workspaces import ENV_KEYS, GIT_CHILD_ENV, WorkspaceManager, SHA, IDENT, repository_lock
from .checkpoint import Checkpoint
from .contracts import descriptor_digest, reviewed_source, save_run
from .evidence import lock_file, resolved_path, strict_json
from .providers import preflight, provider_argv, provider_environment
from .planning import compile_handoffs, validate_plan, review_plan  # legacy validate_plan import remains supported

TERMINAL = {"scope_checked", "failed", "stopped", "timed_out", "recovery_required"}


def _runtime_write(cursor, expected=1):
    if cursor.rowcount != expected:
        raise BoardError("RUNTIME_WRITE_FAILED", "Run state was not saved. Inspect preserved work and active commands.")


class RunState:
    """Separate durable control/status DB; one writer supervisor, many CLI clients."""
    def __init__(self, root):
        self.root = resolved_path(root)
        self.path = self.root / "runtime.sqlite3"

    @contextmanager
    def connect(self, *, read_only=False):
        if self.path.is_symlink():
            raise BoardError("INVALID_EVIDENCE", "Runtime state was redirected. Preserve it for inspection.")
        if not self.path.is_file():
            if self.root.is_dir():
                self._incomplete()
            raise BoardError("RUN_MISSING", "Run state is missing. Inspect the run directory; do not reuse it.")
        mode = "ro" if read_only else "rw"
        db = sqlite3.connect(self.path.as_uri() + "?mode=" + mode, uri=True, timeout=5)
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

    def initialize(self, workers, base, *, descriptor=None):
        self.path.touch(mode=0o600, exist_ok=False)
        with self.connect() as db:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE control (id INTEGER PRIMARY KEY CHECK(id=1), intent TEXT,
                    state TEXT, base TEXT, updated REAL, descriptor_sha256 TEXT,
                    started REAL, duration REAL, request_count INTEGER, launches INTEGER, provider_launches INTEGER);
                CREATE TABLE control_request (seq INTEGER PRIMARY KEY,
                    action TEXT NOT NULL CHECK(action IN ('pause','resume','stop')), requested REAL NOT NULL);
                CREATE TABLE worker (id TEXT PRIMARY KEY, state TEXT, step INTEGER,
                    total INTEGER, pid INTEGER, code TEXT, elapsed REAL, commit_sha TEXT, scopes TEXT, updated REAL,
                    handoff_failure TEXT);
            """)
            binding = descriptor_digest(descriptor, workers) if descriptor is not None else None
            started = time.time()
            _runtime_write(db.execute("INSERT INTO control VALUES (1,'run','starting',?,?,?,?,NULL,0,0,0)",
                                      (base, started, binding, started)))
            entries = [(w["id"], len(w["steps"]), json.dumps(scopes_for(w["scopes"])), started) for w in workers]
            _runtime_write(db.executemany(
                "INSERT INTO worker VALUES (?,'pending',0,?,NULL,NULL,0,NULL,?,?,NULL)", entries
            ), len(entries))

    def _begin_control(self, db):
        db.execute("BEGIN IMMEDIATE")
        row = self._control_row(db)
        if row["state"] in {"finished", "recovery_required"} or row["intent"] == "stop":
            raise BoardError("RUN_CLOSED", "Run is closed or stopping. Inspect preserved work.")
        if not self.active():
            raise BoardError("SUPERVISOR_MISSING", "Supervisor is not active. Use recover. Do not restart this run.")
        return row

    def control(self, intent):
        if intent not in {"pause", "run", "stop"}:
            raise BoardError("INVALID_CONTROL", "Choose pause, resume or stop.")
        with self.connect() as db:
            row = self._begin_control(db)
            now = time.time()
            if "request_count" in row.keys():
                count = row["request_count"]
                try:
                    if type(count) is not int or not 0 <= count < 2**63 - 1:
                        raise sqlite3.IntegrityError("Invalid control history")
                    count += 1
                    action = "resume" if intent == "run" else intent
                    inserted = db.execute("INSERT INTO control_request VALUES (?,?,?)", (count, action, now))
                    if inserted.rowcount != 1:
                        raise sqlite3.IntegrityError("Control was not recorded")
                    if db.execute("UPDATE control SET request_count=? WHERE id=1", (count,)).rowcount != 1:
                        raise sqlite3.IntegrityError("Control was not counted")
                except sqlite3.DatabaseError as exc:
                    if intent != "stop":
                        raise BoardError("CONTROL_FAILED", "Control could not be recorded. Check status and preserve the run.") from exc
                    if not db.in_transaction:
                        # SQLite rolled back the whole request, releasing the
                        # lock. Recheck the live supervisor before writing.
                        self._begin_control(db)
                        now = time.time()
                    # The mismatched log, count or intent makes metrics unavailable.
                    # No further bookkeeping write should veto emergency stop.
            if db.execute("UPDATE control SET intent=?,updated=? WHERE id=1", (intent, now)).rowcount != 1:
                raise BoardError("CONTROL_FAILED", "Request not saved. Check status and confirm active commands.")

    def active(self):
        try:
            with lock_file(self.root / "supervisor.lock") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                return False
        except FileNotFoundError:
            return False

    def snapshot(self, *, include_metrics=False):
        with self.connect(read_only=True) as db:
            db.execute("BEGIN")
            state = dict(self._control_row(db))
            rows = [dict(r) for r in db.execute("SELECT * FROM worker ORDER BY id")]
            _validate_runtime(state, rows)
            extra = {}
            if include_metrics:
                from .metrics import measurements
                extra["measurements"] = measurements(db, state, rows)
            active = self.active()
        for key in ("started", "duration", "request_count", "launches", "provider_launches"):
            state.pop(key, None)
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
            if row["state"] != "running":
                row["pid"] = None
            if row["state"] == "unknown":
                row["code"] = "SUPERVISOR_MISSING"
        return {**extra, "run": state, "supervisor_active": active, "workers": rows,
                "accepted": False, "recovery": "Worktrees and reservations retained. Never signal a recorded PID after supervisor loss."}

    def intent(self):
        with self.connect() as db:
            return db.execute("SELECT intent FROM control").fetchone()[0]

    @contextmanager
    def dispatch(self):
        """Serialize the final launch decision with accepted control requests."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._control_row(db)
            yield db if row["intent"] == "run" and row["state"] == "running" else None

    @staticmethod
    def launched(db, provider):
        _runtime_write(db.execute(
            "UPDATE control SET launches=launches+1, provider_launches=provider_launches+? WHERE id=1",
            (int(provider is not None),),
        ))

    def run_state(self, state, *, duration=None):
        with self.connect() as db:
            _runtime_write(db.execute("UPDATE control SET state=?,updated=?,duration=? WHERE id=1",
                                      (state, time.time(), duration)))

    def worker(self, name, state, step, *, pid=None, code=None, elapsed=0, commit=None, handoff_failure=None):
        details = json.dumps(handoff_failure) if handoff_failure is not None else None
        values = (state, step, pid, code, elapsed, commit, details)
        with self.connect() as db:
            changed = db.execute(
                "UPDATE worker SET state=?,step=?,pid=?,code=?,elapsed=?,commit_sha=?,handoff_failure=?,updated=? "
                "WHERE id=? AND (state IS NOT ? OR step IS NOT ? OR pid IS NOT ? OR code IS NOT ? OR elapsed IS NOT ? "
                "OR commit_sha IS NOT ? OR handoff_failure IS NOT ?)", (*values, time.time(), name, *values)
            )
            if not changed.rowcount:
                saved = db.execute(
                    "SELECT state,step,pid,code,elapsed,commit_sha,handoff_failure FROM worker WHERE id=?", (name,)
                ).fetchone()
                if saved is not None and tuple(saved) == values:
                    return
            _runtime_write(changed)


def _validate_runtime(state, rows):
    """Reject incomplete lifecycle evidence before deriving user-visible state."""
    def timestamp(value):
        return type(value) in (int, float) and math.isfinite(value) and 0 <= value < 253402300799

    invalid = BoardError("RUN_MISMATCH", "Runtime evidence is inconsistent. Inspect preserved work before starting a new run.")
    binding = state.get("descriptor_sha256")
    if (state.get("id") != 1 or (binding is not None and (not isinstance(binding, str)
            or not re.fullmatch(r"[0-9a-f]{64}", binding)))
            or state.get("state") not in {"starting", "running", "finished", "recovery_required"}
            or state.get("intent") not in {"run", "pause", "stop"}
            or not timestamp(state.get("updated"))
            or not isinstance(state.get("base"), str) or not SHA.fullmatch(state["base"])):
        raise invalid
    for row in rows:
        status = row.get("state")
        if (not isinstance(row.get("id"), str) or not IDENT.fullmatch(row["id"])
                or status not in TERMINAL | {"pending", "running", "paused", "waiting_for_peer", "checkpoint"}
                or type(row.get("step")) is not int or type(row.get("total")) is not int
                or not 1 <= row["total"] <= 32 or not 0 <= row["step"] <= row["total"]
                or not timestamp(row.get("updated")) or not timestamp(row.get("elapsed"))
                or not {"pid", "code", "commit_sha", "scopes"} <= row.keys()
                or (row["pid"] is not None and (type(row["pid"]) is not int or row["pid"] <= 0))
                or (row["code"] is not None and (not isinstance(row["code"], str)
                    or not re.fullmatch(r"[A-Z0-9_-]{1,80}", row["code"])))):
            raise invalid
        if state["state"] == "finished" and status not in TERMINAL:
            raise invalid
        if (status == "running") != (row["pid"] is not None):
            raise invalid
        if status == "scope_checked":
            if (row["step"] != row["total"] or row["code"] is not None
                    or not isinstance(row["commit_sha"], str) or not SHA.fullmatch(row["commit_sha"])):
                raise invalid
        elif row["commit_sha"] is not None:
            raise invalid
        try:
            scopes = strict_json(row["scopes"])
            if scopes_for(scopes) != scopes:
                raise invalid
            row["scopes"] = scopes
            failure = row.pop("handoff_failure", None)
            if row["code"] == "HANDOFF_REPORT_MISSING":
                missing = strict_json(failure)
                if (status != "failed" or not isinstance(missing, dict)
                        or set(missing) != {"worker", "step", "report_id"}
                        or not isinstance(missing["worker"], str) or not IDENT.fullmatch(missing["worker"])
                        or missing["worker"] == row["id"] or type(missing["step"]) is not int
                        or not 1 <= missing["step"] <= 32
                        or not isinstance(missing["report_id"], str) or not IDENT.fullmatch(missing["report_id"])):
                    raise invalid
                row["handoff_failure"] = missing
            elif failure is not None:
                raise invalid
        except (TypeError, ValueError) as exc:
            raise invalid from exc


def _exited(p):
    # Keep the leader unreaped until group cleanup: avoids PID/PGID reuse.
    return os.waitid(os.P_PID, p.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def _group_members(pid):
    """Keep uncertain members until their absence or zombie state is known."""
    members = []
    for path in Path("/proc").iterdir():
        if not path.name.isdigit() or int(path.name) == pid:
            continue
        candidate = int(path.name)
        try:
            if os.getpgid(candidate) != pid:
                continue
            # comm may contain spaces, parentheses and non-UTF-8 bytes.
            fields = (path / "stat").read_bytes().rsplit(b")", 1)[1].split()
            if int(fields[2]) != pid or fields[0] in {b"Z", b"X"}:
                continue
        except (FileNotFoundError, ProcessLookupError):
            continue
        except (OSError, IndexError, ValueError):
            # Missing evidence of quiescence must never count as success.
            pass
        members.append(candidate)
    return members


def _end_group(p):
    if p.returncode is not None:
        return False
    try:
        _exited(p)  # The unreaped leader must still be our child.
    except ChildProcessError:
        return False
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 3
    try:
        while _group_members(p.pid):
            if time.monotonic() >= deadline:
                return False
            time.sleep(.02)
        return True
    finally:
        p.wait(timeout=3)


def supervise(plan, root, *, allow_provider=False, expect_plan=None):
    """Execute a trusted plan once. Stage exit is the only pause checkpoint."""
    preview = review_plan(plan)
    if preview["providers"] and allow_provider is True and expect_plan is None:
        raise BoardError("PLAN_APPROVAL_REQUIRED", "Use plan to review provider steps and supply its exact --expect-plan fingerprint.")
    if expect_plan is not None and expect_plan != preview['fingerprint']:
        raise BoardError('PLAN_CHANGED', 'The manifest or pinned base changed since review. Run plan again before approving.')
    preflight(plan, allow_provider)
    handoffs = compile_handoffs(plan)
    root = resolved_path(root, output=True)
    manager = WorkspaceManager(plan["repository"], root / "worktrees", plan["run_id"], base_sha=preview["base"])
    if root == manager.repository or root in manager.repository.parents or manager.repository in root.parents:
        raise BoardError("INVALID_ROOT", "Run directory must be separate from the source repository.")
    with repository_lock(manager.common):
        return _run(plan, root, manager, preview, handoffs)


def _run(plan, root, manager, preview, handoffs):
    reviewed_source(manager, preview)
    if not root.exists():
        manager.check_run_directory(root, [w["id"] for w in plan["workers"]])
    try:
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise BoardError("RUN_EXISTS", "Run directory exists. Inspect or recover it; never overwrite.") from exc
    state = RunState(root)
    with (root / "supervisor.lock").open("xb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        descriptor = save_run(root, manager, plan, preview=preview)
        run_start = time.monotonic()
        state.initialize(plan["workers"], manager.base_sha, descriptor=descriptor)
        board = Board(root / "board.sqlite3")
        live, index, totals, tokens, done, workspaces = {}, {}, {}, {}, set(), {}
        checkpoints, cursors = {}, {}
        report_requirements = {binding for dependencies in handoffs.values()
                               for binding in dependencies if binding[2] is not None}
        committed_reports = {}
        last_updates = {}

        def update_worker(name, status, step, **details):
            # One supervisor owns worker transitions. Repeated polling of the
            # same pause/wait state need not acquire another SQLite write lock.
            current = (status, step, details)
            if last_updates.get(name) != current:
                state.worker(name, status, step, **details)
                last_updates[name] = current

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
                        p, t0, last_alive = live[n]
                        sampled = time.monotonic()
                        exited = _exited(p)
                        observed = time.monotonic()
                        expired = observed - t0 >= w["steps"][i]["timeout"]
                        if not (intent == "stop" or expired or exited):
                            # Presence before waitid is conservative. Late observation
                            # of an exit cannot establish overlap with a peer.
                            live[n] = (p, t0, sampled)
                            continue
                        extra = _group_members(p.pid) if exited else []
                        quiescent = _end_group(p)
                        del live[n]
                        totals[n] += observed - t0
                        if not quiescent or extra:
                            result, code = "recovery_required", "LINGERING_PROCESS"
                        elif intent == "stop":
                            result, code = "stopped", "STOP_REQUESTED"
                        elif expired:
                            result, code = "timed_out", "STEP_TIMEOUT"
                        elif p.returncode:
                            result, code = "failed", "PROCESS_EXIT_" + str(p.returncode)
                        else:
                            snapshot, reports, reads = checkpoints[n].seal(include_events=False)
                            if plan.get("synchronize_checkpoints") and reads and snapshot["has_more"]:
                                update_worker(n, "failed", i, code="CHECKPOINT_UNREAD_PAGES", elapsed=totals[n])
                                done.add(n)
                                continue
                            board.commit_checkpoint(n, i, snapshot, reports, reads,
                                timing={"started": t0 - run_start, "last_alive": last_alive - run_start,
                                        "ended": observed - run_start},
                                provider=w["steps"][i].get("provider"))
                            # Only a successful board commit can release named consumers.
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
                        env.update(GIT_CHILD_ENV)
                        snapshot = board.checkpoint_snapshot(n, cursors[n])
                        required = [
                            {"worker": peer, "step": number, "report_id": report_id,
                             "message": committed_reports[peer, number, report_id], "trust": "unverified_agent_report"}
                            for peer, number, report_id in dependencies if report_id is not None
                        ]
                        if required:
                            snapshot["required_handoffs"] = required
                        # Capture the board outside the short control transaction.
                        # A pause/stop accepted during setup takes priority over launch.
                        with state.dispatch() as dispatch:
                            if dispatch is None:
                                continue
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
                                p = None
                            else:
                                started = time.monotonic()
                                live[n] = (p, started, started)
                                state.launched(dispatch, step.get("provider"))
                        if p is None:
                            cp.discard()
                            update_worker(n, "failed", i, code="LAUNCH_FAILED", elapsed=totals[n])
                            done.add(n)
                            continue
                        update_worker(n, "running", i, pid=p.pid, elapsed=totals[n])
                time.sleep(.03)
            state.run_state("finished", duration=time.monotonic() - run_start)
        except BaseException:
            for p, _, _ in live.values():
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
