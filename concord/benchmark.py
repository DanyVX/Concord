"""Matched, scripted A/B/C smoke trials. Not a real-model performance benchmark."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time

from .board import BoardError
from .evidence import resolved_path
from .contracts import blob
from .integration import check_command, integrate
from .supervisor import ENV_KEYS, supervise
from .workspaces import WorkspaceManager, _git, _head, _line

SCENARIOS=("independent","coupled","negative")
CONDITIONS=("A","B","C")
PROVENANCE="scripted_smoke_not_model_benchmark"


def schedule(seed,repetitions):
    if type(seed) is not int or not 0<=seed<2**32 or type(repetitions) is not int or not 1<=repetitions<=5:
        raise BoardError("INVALID_BENCHMARK","Use seed 0–4294967295 and 1–5 repetitions.")
    rng=random.Random(seed)
    blocks=[]
    for n in range(repetitions):
        for task in SCENARIOS:
            value=rng.choice(("FORMAT_A","FORMAT_B")) if task=="coupled" else "FORMAT_A"
            arms=list(CONDITIONS)
            rng.shuffle(arms)
            blocks.append((n,task,value,tuple(arms)))
    rng.shuffle(blocks)
    return blocks


def configure(repo):
    for key,value in (("user.name","Concord Smoke"),("user.email","smoke@example.invalid"),("commit.gpgsign","false")):
        _git(repo,"config",key,value)


def fixture(root,scenario):
    root.mkdir()
    _git(root,"init","-b","main")
    configure(root)
    for scope in ("backend","frontend"):
        (root/scope).mkdir()
        (root/scope/"format.txt").write_text("PENDING\n")
    allowed=["FORMAT_A","FORMAT_B"] if scenario=="coupled" else ["FORMAT_A"]
    (root/"contract.json").write_text(json.dumps({"allowed":allowed})+"\n")
    (root/"acceptance.py").write_text(
        "import json\nfrom pathlib import Path\n"
        "allowed=json.loads(Path('contract.json').read_text())['allowed']\n"
        "a=Path('backend/format.txt').read_text().strip()\n"
        "b=Path('frontend/format.txt').read_text().strip()\n"
        "assert a in allowed and a==b\n")
    _git(root,"add",".")
    _git(root,"commit","-m","scripted fixture")
    return _head(root)


def workers(scenario,value):
    return [{"id":role,"scopes":[role],"steps":[{"argv":[sys.executable,"-I","-m",
             "concord.benchmark_worker",role,scenario,str(stage),value if role=="backend" else "NONE"],
             "timeout":15} for stage in (0,1)]} for role in ("backend","frontend")]


def execute_worker(workspace,worker):
    start=time.monotonic()
    env={k:v for k,v in os.environ.items() if k in ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"]="0"
    for step in worker["steps"]:
        try:
            completed=subprocess.run(step["argv"],cwd=workspace,env=env,stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                     timeout=step["timeout"],check=False)
        except subprocess.TimeoutExpired as exc:
            raise BoardError("WORKER_TIMEOUT","Scripted baseline worker timed out.") from exc
        if completed.returncode:
            raise BoardError("WORKER_FAILED","Scripted baseline worker failed.")
    return time.monotonic()-start


def baseline(repo,root,base,condition,plan_workers):
    manager=WorkspaceManager(repo,root/"worktrees","smoke",base_sha=base)
    if condition=="A":
        single=manager.create("single")
        for w in plan_workers:
            execute_worker(single.path,w)
        target=single.path
    else:
        spaces={w["id"]:manager.create(w["id"]) for w in plan_workers}
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending=[pool.submit(execute_worker,spaces[w["id"]].path,w) for w in plan_workers]
            for job in pending:
                job.result()
        target=root/"integration"
        _git(repo,"worktree","add","--detach",str(target),base)
        for w in plan_workers:
            _git(target,"-c","rerere.enabled=false","merge","--no-ff","--no-edit",_head(spaces[w["id"]].path))
    check=root/"pinned-check.py"
    check.write_bytes(blob(repo,base,"acceptance.py"))
    check_command(check,target,10)
    return _head(target)


def coordinated(repo,root,plan_workers):
    plan={"repository":str(repo),"run_id":"smoke","workers":plan_workers,
          "synchronize_checkpoints":True,"contracts":[{"path":"contract.json","version":"v1"}],
          "checks":[{"path":"acceptance.py","timeout":10}]}
    run=root/"run"
    state=supervise(plan,run)
    if any(w["state"]!="scope_checked" for w in state["workers"]):
        raise BoardError("WORKER_FAILED","Concord scripted worker did not pass scope checking.")
    return integrate(run)["commit"]


def trial(root,source,base,scenario,value,condition,repetition):
    root.mkdir()
    repo=root/"source"
    start=time.monotonic()
    success=False
    failure=None
    candidate=None
    try:
        _git(root,"clone","--no-hardlinks",str(source),str(repo))
        configure(repo)
        if _head(repo)!=base:
            raise BoardError("BASE_MISMATCH","Matched trial base changed during fixture cloning.")
        ws=workers(scenario,value)
        candidate=coordinated(repo,root,ws) if condition=="C" else baseline(repo,root,base,condition,ws)
        success=True
    except BoardError as exc:
        failure=exc.code
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        failure="INFRASTRUCTURE_"+type(exc).__name__.upper()
    elapsed=time.monotonic()-start
    try:
        unchanged=repo.is_dir() and _head(repo)==base and not _git(repo,"status","--porcelain=v1","-z","--untracked-files=all").stdout
    except (BoardError,OSError):
        unchanged=False
    expected=scenario=="independent" or (scenario=="coupled" and condition!="B")
    matched=unchanged and (success if expected else not success and failure=="CHECK_FAILED")
    return {"provenance":PROVENANCE,"scenario":scenario,"repetition":repetition,"condition":condition,
            "base_sha":base,"scripted_backend_decision":value,"candidate_sha":candidate,"verified_success":success,"error":failure,
            "expected_success":expected,"expectation_met":bool(matched),"source_unchanged":bool(unchanged),
            "elapsed_seconds":round(elapsed,6),"tokens":None,"cost_usd":None,"human_minutes":None,
            "repair_seconds":None,"provider_calls":0,"published":False}


def summarize(rows):
    groups=[]
    for scenario in SCENARIOS:
        for condition in CONDITIONS:
            selected=[r for r in rows if r["scenario"]==scenario and r["condition"]==condition]
            if not selected:
                continue
            groups.append({"scenario":scenario,"condition":condition,"attempts":len(selected),
                           "successes":sum(r["verified_success"] for r in selected),
                           "failures":sum(not r["verified_success"] for r in selected),
                           "median_all_elapsed_seconds":statistics.median(r["elapsed_seconds"] for r in selected)})
    return groups


def run_smoke(root,*,seed=2026,repetitions=1):
    blocks=schedule(seed,repetitions)
    root = resolved_path(root, output=True)
    try:
        root.mkdir(mode=0o700,parents=True,exist_ok=False)
    except FileExistsError as exc:
        raise BoardError("BENCHMARK_EXISTS","Choose a new output directory. Existing evidence was not overwritten.") from exc
    rows=[]
    with (root/"trials.jsonl").open("x",encoding="utf-8") as journal:
        for repetition,scenario,value,arms in blocks:
            block=root/f"{scenario}-{repetition}"
            block.mkdir()
            source=block/"fixture"
            base=fixture(source,scenario)
            for condition in arms:
                row=trial(block/condition,source,base,scenario,value,condition,repetition)
                rows.append(row)
                journal.write(json.dumps(row,sort_keys=True)+"\n")
                journal.flush()
                os.fsync(journal.fileno())
    summary={"schema_version":1,"provenance":PROVENANCE,"seed":seed,"repetitions":repetitions,
             "python":platform.python_version(),"platform":platform.system(),"git":_line(root,"--version"),
             "trial_count":len(rows),"expected_outcomes_met":all(r["expectation_met"] for r in rows),
             "provider_calls":0,"real_model_performance_claim":False,"groups":summarize(rows)}
    with (root/"summary.json").open("x",encoding="utf-8") as file:
        json.dump(summary,file,indent=2,sort_keys=True)
    return summary
