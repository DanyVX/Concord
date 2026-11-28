"""Run as python -m examples.coordination_demo from the repository root."""
import json
import tempfile
from pathlib import Path

from concord import Board, BoardError


def main():
    with tempfile.TemporaryDirectory() as tmp:
        board = Board(Path(tmp) / "board.sqlite3")
        board.register("backend", ["backend"])
        board.register("frontend", ["frontend", "backend"])
        grant = board.claim("backend", ["backend"])
        board.claim("frontend", ["frontend"])
        board.publish("backend", "decision_proposal", "Task API returns a JSON id.")
        try:
            board.claim("frontend", ["backend/api.py"])
        except BoardError as error:
            print(f"{error.code}: {error}")
        print(json.dumps(board.read_updates(), indent=2))
        board.release("backend", [grant[0]["token"]])
        print(json.dumps(board.status(), indent=2))


if __name__ == "__main__":
    main()
