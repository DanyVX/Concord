"""Create a new disposable example repository and human-reviewable plan."""
import json
from pathlib import Path
import sys

from .board import BoardError
from .workspaces import _git, _head


def prepare_demo(root, *, incompatible=False):
    root=Path(root).resolve()
    try:
        root.mkdir(mode=0o700,parents=True,exist_ok=False)
    except FileExistsError as exc:
        raise BoardError("DEMO_EXISTS","Choose a new demo directory. Existing files were not changed.") from exc
    repo=root/"source"
    repo.mkdir()
    _git(repo,"init","-b","main")
    for key,value in (("user.name","Concord Demo"),("user.email","demo@example.invalid"),("commit.gpgsign","false")):
        _git(repo,"config",key,value)
    for scope in ("backend","frontend"):
        (repo/scope).mkdir()
        (repo/scope/"format.txt").write_text("pending\n",encoding="utf-8")
    (repo/"contract.json").write_text('{"format":"v1"}\n',encoding="utf-8")
    (repo/"acceptance.py").write_text(
        "import json\nfrom pathlib import Path\n"
        "expected=json.loads(Path('contract.json').read_text())['format']+'\\n'\n"
        "assert Path('backend/format.txt').read_text()==expected\n"
        "assert Path('frontend/format.txt').read_text()==expected\n",encoding="utf-8")
    _git(repo,"add",".")
    _git(repo,"commit","-m","demo base")
    workers=[]
    for name,scope in (("backend","backend"),("frontend","frontend")):
        value="wrong" if incompatible and name=="frontend" else "v1"
        code=("from pathlib import Path; import subprocess; "
              f"p=Path({(scope+'/format.txt')!r}); p.write_text({(value+chr(10))!r}); "
              "subprocess.run(['git','add','--',str(p)],check=True); "
              "subprocess.run(['git','commit','-m','demo candidate'],check=True)")
        workers.append({"id":name,"scopes":[scope],"steps":[{"argv":[sys.executable,"-c",code],"timeout":15}]})
    plan={"repository":str(repo),"run_id":"demo","workers":workers,
          "contracts":[{"path":"contract.json","version":"v1"}],
          "checks":[{"path":"acceptance.py","timeout":10}]}
    manifest=root/"plan.json"
    manifest.write_text(json.dumps(plan,indent=2)+"\n",encoding="utf-8")
    return {"manifest":str(manifest),"run_dir":str(root/"run"),"source":str(repo),"base":_head(repo),
            "incompatible":incompatible,"provider_calls":0,"started":False}
