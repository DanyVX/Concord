"""Create a new disposable example repository and human-reviewable plan."""
import json
import sys

from .board import BoardError
from .evidence import resolved_path
from .workspaces import _git, _head


def _handoff_step(scope, incompatible):
    """Keep the actual command visible in the reviewed manifest."""
    code = "from pathlib import Path\nimport subprocess\n"
    if scope in ("backend", "frontend"):
        code += (
            "import os\nfrom concord.checkpoint import Checkpoint\n"
            "cp = Checkpoint(os.environ['CONCORD_CHECKPOINT'])\n"
        )
    if scope == "frontend":
        code += (
            "[report] = cp.read()['required_handoffs']\n"
            "value = report['message']\n"
            "if (report['worker'], report['step'], report['report_id'], report['trust']) != "
            "('backend', 1, 'api-format', 'unverified_agent_report') or value not in ('v1', 'v2'):\n"
            "    raise ValueError('Unexpected format report')\n"
        )
        if incompatible:
            code += "value = 'wrong'  # deliberate rejection by the pinned check\n"
    else:
        code += "import json\nvalue = json.loads(Path('contract.json').read_text())['format']\n"
        if scope == "backend":
            code += "cp.report('handoff', value, 'api-format')\n"
    code += (
        f"path = Path('{scope}/format.txt')\n"
        "path.write_text(value + '\\n')\n"
        "subprocess.run(['git', 'add', '--', str(path)], check=True)\n"
        "subprocess.run(['git', 'commit', '-m', 'demo candidate'], check=True)\n"
    )
    return {"argv": [sys.executable, "-I", "-c", code], "timeout": 15}


def prepare_demo(root, *, incompatible=False, handoff=False):
    root = resolved_path(root, output=True)
    try:
        root.mkdir(mode=0o700,parents=True,exist_ok=False)
    except FileExistsError as exc:
        raise BoardError("DEMO_EXISTS","Choose a new demo directory. Existing files were not changed.") from exc
    repo=root/"source"
    repo.mkdir()
    _git(repo,"init","-b","main")
    for key,value in (("user.name","Concord Demo"),("user.email","demo@example.invalid"),("commit.gpgsign","false")):
        _git(repo,"config",key,value)
    scopes = ("backend", "frontend", "docs") if handoff else ("backend", "frontend")
    for scope in scopes:
        (repo/scope).mkdir()
        (repo/scope/"format.txt").write_text("pending\n",encoding="utf-8")
    (repo/"contract.json").write_text('{"format":"v1"}\n',encoding="utf-8")
    (repo/"acceptance.py").write_text(
        "import json\nfrom pathlib import Path\n"
        "expected=json.loads(Path('contract.json').read_text())['format']+'\\n'\n"
        + "".join(f"assert Path('{scope}/format.txt').read_text()==expected\n" for scope in scopes),
        encoding="utf-8")
    _git(repo,"add",".")
    _git(repo,"commit","-m","demo base")
    workers=[]
    for scope in scopes:
        if handoff:
            workers.append({"id": scope, "scopes": [scope], "steps": [_handoff_step(scope, incompatible)]})
            continue
        value="wrong" if incompatible and scope=="frontend" else "v1"
        code=("from pathlib import Path; import subprocess; "
              f"p=Path({(scope+'/format.txt')!r}); p.write_text({(value+chr(10))!r}); "
              "subprocess.run(['git','add','--',str(p)],check=True); "
              "subprocess.run(['git','commit','-m','demo candidate'],check=True)")
        workers.append({"id":scope,"scopes":[scope],"steps":[{"argv":[sys.executable,"-c",code],"timeout":15}]})
    plan={"repository":str(repo),"run_id":"demo","workers":workers,
          "contracts":[{"path":"contract.json","version":"v1"}],
          "checks":[{"path":"acceptance.py","timeout":10}]}
    if handoff:
        plan["handoffs"] = [{"from": {"worker": "backend", "step": 1},
                             "to": {"worker": "frontend", "step": 1}, "report_id": "api-format"}]
    manifest=root/"plan.json"
    manifest.write_text(json.dumps(plan,indent=2)+"\n",encoding="utf-8")
    return {"manifest":str(manifest),"run_dir":str(root/"run"),"source":str(repo),"base":_head(repo),
            "incompatible":incompatible,"provider_calls":0,"started":False}
