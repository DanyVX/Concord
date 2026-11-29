"""Credential-free repeated probe of redundant state transactions.

Run with the same script against installed baseline and candidate packages.
No real-model performance claim.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import statistics
import sys
import tempfile
import threading
import time
from unittest.mock import patch

from concord.demo import prepare_demo
from concord.supervisor import RunState, supervise
from concord.benchmark import run_smoke


def wait_for(predicate,seconds=12):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if predicate():
            return
        time.sleep(.02)
    raise RuntimeError("probe did not reach expected state")


def probe():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        demo=prepare_demo(root/"demo")
        run=Path(demo["run_dir"])
        plan=json.loads(Path(demo["manifest"]).read_text())
        release=root/"release"
        markers=[]
        for worker in plan["workers"]:
            marker=root/worker["id"]
            markers.append(marker)
            script=("from pathlib import Path; import time; "
                    f"Path({str(marker)!r}).touch(); gate=Path({str(release)!r}); "
                    "\nwhile not gate.exists(): time.sleep(.02)")
            worker["steps"].insert(0,{"argv":[sys.executable,"-c",script],"timeout":20})
        calls=0
        lock=threading.Lock()
        original=RunState.worker
        def counted(self,*args,**kwargs):
            nonlocal calls
            with lock:
                calls+=1
            return original(self,*args,**kwargs)
        state=RunState(run)
        with patch.object(RunState,"worker",counted), ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(supervise,plan,run)
            try:
                wait_for(lambda: all(p.exists() for p in markers))
                state.control("pause")
                release.touch()
                wait_for(lambda: state.snapshot()["run"]["state"]=="paused")
                before=state.snapshot()
                with lock:
                    start_calls=calls
                start=time.monotonic()
                time.sleep(.6)
                elapsed=time.monotonic()-start
                with lock:
                    idle_calls=calls-start_calls
                after=state.snapshot()
                assert [w["updated"] for w in before["workers"]]==[w["updated"] for w in after["workers"]]
                state.control("run")
                result=future.result(timeout=20)
                assert all(w["state"]=="scope_checked" for w in result["workers"])
                return {"paused_worker_update_calls":idle_calls,"paused_seconds":round(elapsed,6),
                        "scope_checked":True,"state_timestamps_unchanged":True}
            finally:
                release.touch(exist_ok=True)
                if not future.done():
                    try: state.control("stop")
                    except Exception: pass


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--label",required=True)
    p.add_argument("--assert-idle",action="store_true")
    args=p.parse_args()
    rows=[probe() for _ in range(3)]
    with tempfile.TemporaryDirectory() as tmp:
        smoke=run_smoke(Path(tmp)/"smoke",seed=2026,repetitions=3)
    result={"label":args.label,"provenance":"scripted_engineering_probe",
            "paused_trials":rows,"median_paused_update_calls":statistics.median(r["paused_worker_update_calls"] for r in rows),
            "smoke":smoke,"real_model_performance_claim":False}
    print(json.dumps(result,sort_keys=True))
    if not smoke["expected_outcomes_met"]:
        return 1
    if args.assert_idle and any(r["paused_worker_update_calls"]!=0 for r in rows):
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
