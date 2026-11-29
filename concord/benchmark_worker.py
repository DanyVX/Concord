"""Deterministic worker used only by the credential-free benchmark smoke harness."""
import os
from pathlib import Path
import sys

from .checkpoint import Checkpoint
from .workspaces import _git


def main():
    role, scenario, stage, value = sys.argv[1:]
    if role not in {"backend", "frontend"} or scenario not in {"independent","coupled","negative"} or stage not in {"0","1"}:
        raise ValueError("invalid scripted worker arguments")
    location = os.environ.get("CONCORD_CHECKPOINT")
    cp = Checkpoint(location) if location else None
    view = cp.read() if cp else None
    path = Path(role) / "format.txt"
    if stage == "0":
        if role == "backend":
            path.write_text(value+"\n", encoding="utf-8")
            if cp:
                cp.report("decision_proposal",value,"format")
        return
    if role == "frontend":
        if scenario=="independent":
            value="FORMAT_A"
        elif scenario=="negative":
            value="FORMAT_WRONG"
        elif view is not None:
            peer=[e["payload"]["message"] for e in view["events"]
                  if e["worker"]=="backend" and e["kind"]=="decision_proposal"]
            value=peer[-1] if peer else "UNRESOLVED"
            cp.report("handoff",value,"ack")
        else:
            value=Path("backend/format.txt").read_text(encoding="utf-8").strip()
            if value=="PENDING":
                value="UNRESOLVED"
        path.write_text(value+"\n",encoding="utf-8")
    _git(Path.cwd(),"add","--",str(path))
    _git(Path.cwd(),"commit","-m","scripted "+role)


if __name__=="__main__":
    main()
