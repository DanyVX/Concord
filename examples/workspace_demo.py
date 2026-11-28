"""Credential-free real Git worktree demonstration."""
from pathlib import Path
import subprocess
import tempfile

from concord import Board, BoardError
from concord.workspaces import WorkspaceManager


def git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], check=True,
                          capture_output=True, text=True, timeout=20).stdout.strip()


def main():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        repo = root / "source"
        repo.mkdir()
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Concord Demo")
        git(repo, "config", "user.email", "demo@example.invalid")
        git(repo, "config", "commit.gpgsign", "false")
        for name in ("backend", "frontend"):
            (repo / name).mkdir()
            (repo / name / "app.py").write_text("original\n")
        git(repo, "add", ".")
        git(repo, "commit", "-m", "base")
        manager = WorkspaceManager(repo, root / "workers", "demo")
        board = Board(root / "board.sqlite3")
        for worker in ("backend", "frontend"):
            board.register(worker, [worker])
            tokens = [g["token"] for g in board.claim(worker, [worker])]
            ws = manager.create(worker)
            (ws.path / worker / "app.py").write_text("changed\n")
            git(ws.path, "add", ".")
            git(ws.path, "commit", "-m", "candidate")
            result = manager.submit(board, worker, tokens)
            assert not result.accepted
            print(f"{worker}: scope checked {result.commit_sha[:12]}; not integrated or accepted")
            if worker == "frontend":
                (ws.path / "backend" / "app.py").write_text("outside scope\n")
                git(ws.path, "add", ".")
                git(ws.path, "commit", "-m", "outside scope")
                try:
                    manager.submit(board, worker, tokens)
                except BoardError as exc:
                    assert exc.code == "SCOPE_VIOLATION"
                    print(f"Expected rejection: {exc.code}; candidate preserved")
                else:
                    raise AssertionError("Out-of-scope change was not rejected")
        assert git(repo, "rev-parse", "HEAD") == manager.base_sha
        assert git(repo, "status", "--porcelain") == ""
        print("Source repository unchanged.")


if __name__ == "__main__":
    main()
