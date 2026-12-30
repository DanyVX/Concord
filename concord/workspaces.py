"""Trusted-supervisor Git workspace operations. Not a security sandbox."""
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import re
import subprocess

from .board import BoardError, normalize
from .evidence import resolved_path

SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
IDENT = re.compile(r"[A-Za-z0-9_-]{1,64}")
DIFF_BATCH = 32
DIFF_RECORD = re.compile(
    rb":([0-7]{6}) ([0-7]{6}) (?:[a-f0-9]{40}|[a-f0-9]{64}) (?:[a-f0-9]{40}|[a-f0-9]{64}) [ADMT]"
)


def _identifier(value):
    if not isinstance(value, str) or not IDENT.fullmatch(value):
        raise BoardError("INVALID_ID", "Use a short alphanumeric run or worker identifier.")
    return value


# Avoid maintenance detaching from a supervised Git command. Scope the
# override to each child process, never the user's repository configuration.
ENV_KEYS = frozenset({"PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR"})
GIT_CHILD_ENV = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_CONFIG_COUNT": "2",
    "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false",
    "GIT_CONFIG_KEY_1": "gc.auto", "GIT_CONFIG_VALUE_1": "0",
}


@contextmanager
def repository_lock(common):
    """Cooperating worktrees share the same Linux directory inode."""
    fd = os.open(common, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BoardError("REPOSITORY_BUSY", "Another Concord operation is using this repository. "
                             "Check existing runs and wait for it to finish.") from exc
        yield
    finally:
        os.close(fd)


def _git(cwd, *args, allowed=(0,), input_data=None):
    # Inherit only local command settings. Keep provider keys, repository
    # overrides and unrelated tokens out of Git and its children.
    env = {k: v for k, v in os.environ.items() if k in ENV_KEYS}
    env.update(GIT_CHILD_ENV, GIT_NO_REPLACE_OBJECTS="1",
               GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    try:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
             "-C", str(cwd), *args],
            env=env, input=input_data, capture_output=True, timeout=30, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BoardError("GIT_UNAVAILABLE", "Git did not complete. Inspect the repository and retry; no cleanup was attempted.") from exc
    if result.returncode not in allowed:
        raise BoardError("GIT_FAILED", f"Git {args[0]} exited with code {result.returncode}. Inspect preserved work.")
    return result


def _line(cwd, *args):
    return _git(cwd, *args).stdout.decode("utf-8", "strict").rstrip("\n")


def _diff_paths(cwd, commits):
    """Read one raw diff per verified single-parent commit, including empty commits."""
    requested = [commit.encode("ascii") for commit in commits]
    raw = _git(cwd, "diff-tree", "--stdin", "-r", "--always", "--raw", "-z", "--no-abbrev",
               "--no-renames", "--no-ext-diff", "--ignore-submodules=none", "--",
               input_data=b"\n".join(requested) + b"\n").stdout
    invalid = BoardError("INVALID_DIFF", "Git returned an incomplete or unexpected diff. Preserve the history for review.")
    if not raw.endswith(b"\0"):
        raise invalid
    fields = iter(raw.split(b"\0"))
    seen = 0
    for field in fields:
        if not field:  # Only the final NUL may leave an empty field.
            if next(fields, None) is not None:
                raise invalid
            break
        if not field.startswith(b":"):
            if seen == len(requested) or field != requested[seen]:
                raise invalid
            seen += 1
            continue
        record = DIFF_RECORD.fullmatch(field)
        if not seen or not record:
            raise invalid
        if any(mode not in (b"000000", b"100644", b"100755") for mode in record.groups()):
            raise BoardError("UNSUPPORTED_DIFF", "Symlink and submodule changes require manual review.")
        name = next(fields, None)
        if not name:
            raise invalid
        try:
            path = name.decode("utf-8", "strict")
        except UnicodeDecodeError as exc:
            raise BoardError("INVALID_SCOPE", "A changed path is not valid UTF-8. Manual review required.") from exc
        normalize(path)
        yield path
    if seen != len(requested):
        raise invalid


def _head(cwd):
    return _line(cwd, "rev-parse", "--verify", "HEAD^{commit}")


def _common(cwd):
    return Path(_line(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()


@dataclass(frozen=True)
class Workspace:
    worker: str
    path: Path
    branch: str
    base_sha: str


@dataclass(frozen=True)
class Submission:
    worker: str
    base_sha: str
    commit_sha: str
    changed_paths: tuple[str, ...]
    event_id: int
    accepted: bool = False


class WorkspaceManager:
    """One run, one immutable base; caller must stop worker writes before inspection."""

    def __init__(self, repository, root, run_id, *, base_sha=None):
        self.repository = Path(repository).resolve()
        self.root = Path(root).resolve()
        self.run_id = _identifier(run_id)
        if (self.repository == self.root or self.repository in self.root.parents
                or self.root in self.repository.parents):
            raise BoardError("INVALID_ROOT", "Choose a workspace root separate from the source repository.")
        if Path(_line(self.repository, "rev-parse", "--show-toplevel")).resolve() != self.repository:
            raise BoardError("INVALID_REPOSITORY", "Choose the root of a non-bare Git repository.")
        self.common = _common(self.repository)
        if (self.root == self.common or self.common in self.root.parents
                or self.root in self.common.parents):
            raise BoardError("INVALID_ROOT", "Choose a workspace root separate from Git metadata, including linked worktrees.")
        if base_sha is None:
            base_sha = _head(self.repository)
        if not isinstance(base_sha, str) or not SHA.fullmatch(base_sha):
            raise BoardError("INVALID_COMMIT", "Use a full immutable base commit ID.")
        if _line(self.repository, "rev-parse", "--verify", base_sha + "^{commit}") != base_sha:
            raise BoardError("INVALID_COMMIT", "The base must identify a commit, not a tag or another object.")
        self.base_sha = base_sha

    def check_run_directory(self, root, workers=()):
        """Check every destination under the repository lock before creating run state."""
        planned = [("refs/heads/" + self.workspace(w).branch).encode("ascii") for w in workers]
        planned.append(("refs/heads/concord-review/" + self.run_id).encode("ascii"))
        # Git includes packed refs. An unborn branch can also be held by another worktree.
        occupied = set(_git(self.repository, "for-each-ref", "--format=%(refname)",
                            "refs/heads/concord", "refs/heads/concord-review").stdout.splitlines())
        listing = _git(self.repository, "worktree", "list", "--porcelain", "-z").stdout
        for field in listing.split(b"\0"):
            if field.startswith(b"worktree "):
                checkout = resolved_path(os.fsdecode(field[len(b"worktree "):]))
                if checkout == root or checkout in root.parents or root in checkout.parents:
                    raise BoardError("INVALID_ROOT", "Choose a run directory outside every checkout of this repository.")
            elif field.startswith(b"branch "):
                occupied.add(field[len(b"branch "):])
        for ref in planned:
            if any(other == ref or other.startswith(ref + b"/") or ref.startswith(other + b"/")
                   for other in occupied):
                raise BoardError("BRANCH_EXISTS", "A worker or review branch conflicts with an existing branch. "
                                 "Inspect the previous run or choose another run ID.")

    def workspace(self, worker):
        worker = _identifier(worker)
        return Workspace(worker, self.root / worker, f"concord/{self.run_id}/{worker}", self.base_sha)

    def create(self, worker):
        """Never overwrite an existing path or branch; preserve partial failures."""
        ws = self.workspace(worker)
        if ws.path.exists() or ws.path.is_symlink():
            raise BoardError("WORKSPACE_EXISTS", "Workspace already exists. Inspect or recover it; no files were removed.")
        if _git(self.repository, "show-ref", "--verify", "--quiet",
                "refs/heads/" + ws.branch, allowed=(0, 1)).returncode == 0:
            raise BoardError("BRANCH_EXISTS", "Worker branch already exists. Recover it or choose a new run ID.")
        self.root.mkdir(parents=True, exist_ok=True)
        _git(self.repository, "worktree", "add", "-b", ws.branch, str(ws.path), self.base_sha)
        self._verify_workspace(ws)
        if _head(ws.path) != self.base_sha:
            raise BoardError("BASE_MISMATCH", "New worktree did not start at the recorded base. Inspect it before use.")
        return ws

    def _verify_workspace(self, ws):
        if not ws.path.is_dir() or ws.path.is_symlink() or ws.path.resolve() != ws.path:
            raise BoardError("WORKSPACE_MISSING", "Expected workspace is missing or redirected. Inspect it without deleting work.")
        if Path(_line(ws.path, "rev-parse", "--show-toplevel")).resolve() != ws.path or _common(ws.path) != self.common:
            raise BoardError("WRONG_REPOSITORY", "Workspace does not belong to this repository.")
        branch = _git(ws.path, "symbolic-ref", "--quiet", "HEAD", allowed=(0, 1))
        if branch.returncode or branch.stdout.decode("utf-8").strip() != "refs/heads/" + ws.branch:
            raise BoardError("WRONG_BRANCH", "Workspace is detached or on another branch. Preserve work and restore the assigned branch.")

    @staticmethod
    def _clean(ws):
        if _git(ws.path, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                "--ignore-submodules=none").stdout:
            raise BoardError("DIRTY_WORKSPACE", "Uncommitted changes remain. Review and commit intended work before submission; nothing was deleted.")

        flags = _git(ws.path, "ls-files", "-v", "-z").stdout.split(b"\0")
        if any(row[:1] == b"S" or row[:1].islower() for row in flags if row):
            raise BoardError("HIDDEN_INDEX_STATE", "Index flags can hide changes. Preserve and inspect the workspace.")

    def _changed_paths(self, ws, head):
        if head == self.base_sha:
            raise BoardError("EMPTY_SUBMISSION", "No new commits exist. Submit only after committing intended changes.")
        if _git(ws.path, "merge-base", "--is-ancestor", self.base_sha, head,
                allowed=(0, 1)).returncode:
            raise BoardError("BASE_MISMATCH", "Candidate does not descend from the recorded base.")
        history = _line(ws.path, "rev-list", "--max-count=1001", "--reverse", "--parents",
                        self.base_sha + ".." + head).splitlines()
        if len(history) > 1000:
            raise BoardError("DIFF_LIMIT", "Submission exceeds 1000 commits. Ask the supervisor to review a smaller task.")
        parent = self.base_sha
        commits = []
        for row in history:
            fields = row.split()
            if len(fields) != 2 or fields[1] != parent or not SHA.fullmatch(fields[0]):
                raise BoardError("NONLINEAR_HISTORY", "Only linear worker histories are supported. Preserve this branch for review.")
            parent = fields[0]
            commits.append(parent)
        if parent != head:
            raise BoardError("INVALID_DIFF", "Git history ended before the submitted commit. Inspect the branch.")
        paths = set()
        for start in range(0, len(commits), DIFF_BATCH):
            for path in _diff_paths(ws.path, commits[start:start + DIFF_BATCH]):
                paths.add(path)
                if len(paths) > 4096:
                    raise BoardError("DIFF_LIMIT", "Submission exceeds 4096 distinct changed paths.")
        if not paths:
            raise BoardError("EMPTY_SUBMISSION", "No auditable changed paths were found.")
        return tuple(sorted(paths))

    def submit(self, board, worker, tokens):
        """Inspect actual history then record a scope audit, never merge or accept."""
        ws = self.workspace(worker)
        self._verify_workspace(ws)
        self._clean(ws)
        head = _head(ws.path)
        paths = self._changed_paths(ws, head)
        self._verify_workspace(ws)
        self._clean(ws)
        if _head(ws.path) != head:
            raise BoardError("WORKSPACE_CHANGED", "Candidate changed during inspection. Stop worker writes and retry.")
        event = board.record_submission(worker, tokens, self.base_sha, head, list(paths))
        return Submission(worker, self.base_sha, head, paths, event)
