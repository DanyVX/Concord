# Prepare a disposable session

Moderator only. Rehearse both methods on a separate set of fixtures before a session. Keep rehearsals out of the study records.

## Install the local CLI

Use a private, disposable account on Linux x86-64 with glibc 2.34 or newer, Git, Bash, CPython 3.11 or 3.12, virtual environments, GNU `timeout` and a local filesystem. Use a clean, reviewed source checkout and a private temporary directory outside it. Keep personal files, credentials, shell recording, Git overrides and custom hooks out of this environment. Worktrees share Git metadata and the OS account. Read the [trust boundaries](../../SECURITY.md).

For a session with a reviewed preview wheel, follow the [release guide](../RELEASE.md) for that revision. Check the source ID and wheel digest against the build evidence. Set `wheel` to its absolute file path and substitute `python -m pip install --no-index --no-deps "$wheel"` for the source install below. Record the wheel digest with the CLI version. For a local rehearsal the source install may fetch build tools.

Run from the checkout root. Stop on any unexpected output or error. Keep the printed source revision and tool versions for the moderator. The separate seed commit ID below is the fixture base to give the operator. Use `python3.11` in place of `python3.12` if needed.

```bash
umask 077
git status --porcelain
git rev-parse HEAD
git --version
study=$(mktemp -d)
printf 'Private study directory %s\n' "$study"
python3.12 -m venv "$study/venv"
source "$study/venv/bin/activate"
python -V
mkdir "$study/build-source"
git archive HEAD | tar -x -C "$study/build-source"
python -m pip install "$study/build-source"
python -m pip check
cd "$study"
concord --version
```

Expect no paths from `git status --porcelain`. Compare `concord --version` to the [version for this checkout](../QUICKSTART.md#install-the-preview). No optional SDK, model, account or API key is needed. Run the exercises offline. Use only the generated repositories.

## Make the cases

Stay in the same Bash shell. Review the following scripts first. The stock two-worker demo provides the Git repository, local identity, contract and check. The two workers use the same script to keep pending edits visible long enough to exercise controls. Only the first step gets a release file. The second waits for emergency stop. If a wait reaches ten minutes, the script exits 124. Treat that as a timeout, never as a successful pause.

```bash
concord demo --root "$study/seed"
cat > seed/source/worker.py <<'PY'
from pathlib import Path
import subprocess
import sys
import time

role, action, value = sys.argv[1:]
assert role in ("backend", "frontend")
path = Path(role) / "format.txt"
if action == "submit":
    assert value in ("v1", "v2")
    path.write_text(value + "\n")
    subprocess.run(["git", "commit", "-m", "format proposal", "--", str(path)], check=True)
else:
    assert action in ("draft", "editing")
    path.write_text(action + "\n")
    print(role, action, flush=True)
    deadline = time.monotonic() + 600
    try:
        while not Path(value).exists():
            if time.monotonic() >= deadline:
                raise SystemExit(124)
            time.sleep(0.1)
    except KeyboardInterrupt:
        raise SystemExit(130)
PY
git -C seed/source add -- worker.py
git -C seed/source commit -m "Add local study worker"
git -C seed/source rev-parse main
cat seed/source/{contract.json,acceptance.py,worker.py}
```

The next block copies the pristine seed, including its local Git history. It creates no worktrees or runs. It prepares independent directories for both orders. No repositories have remotes. The manual method uses the same manifest as a work order and runs the commands by hand.

```bash
python -I - <<'PY'
import json, shlex, shutil, subprocess, sys
from pathlib import Path

seed = Path("seed/source")
def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

base = git(seed, "rev-parse", "main")
assert not git(seed, "status", "--porcelain") and not git(seed, "remote")
for arm in ("manual-X", "manual-Y", "concord-X", "concord-Y"):
    fault = {"X": ("b", "frontend"), "Y": ("c", "backend")}[arm[-1]]
    for case in "abc":
        folder = Path.cwd() / arm / case
        repo = folder / "source"
        shutil.copytree(seed, repo)
        assert git(repo, "rev-parse", "HEAD") == base
        plan = json.loads(Path("seed/plan.json").read_text())
        plan["repository"] = str(repo)
        for worker in plan["workers"]:
            role = worker["id"]
            cmd = [sys.executable, "-I", "-B", "worker.py", role]
            if case == "a":
                worker["steps"] = [
                    {"argv": cmd + ["draft", str(folder / "release")], "timeout": 610},
                    {"argv": cmd + ["editing", str(folder / "hold")], "timeout": 610}
                ]
            else:
                value = "v2" if (case, role) == fault else "v1"
                worker["steps"] = [{"argv": cmd + ["submit", value], "timeout": 15}]
        manifest = folder / "plan.json"
        manifest.write_text(json.dumps(plan, indent=2) + "\n")
        info = json.loads(subprocess.check_output(["concord", "plan", manifest, "--json"]))
        review = info["review"]
        assert review["base"] == base and not review["source_dirty"] and not review["providers"]
        assert review["integration_configured"] and not (folder / "run").exists()
        print(f"cd {shlex.quote(str(folder))} && source ../../venv/bin/activate")
PY
```

## Set the terminals before each case

Expect twelve directory commands. Use only the two method folders in the assigned [sequence](README.md#session-order). Keep the answer key and unused directories out of view. Open three dedicated interactive Bash terminals with no custom prompt hooks. In each use `set +o history` and `set +e` so expected nonzero exits stay visible. Label them **1** for control, **2** for backend or Concord, **3** for frontend. Use the same layout and agreed accessibility adjustments for both methods.

Before each case, paste its printed `cd … && source …` line into each terminal. Verify the same absolute case directory in each with `pwd`. In terminal 2 set `role=backend` and in terminal 3 set `role=frontend`. Clear old output. Leave the shells in that directory. The operator runs the command cards. Keep the setup shell private. If the operator uses a screen reader, offer the files as plain text and read the terminal labels aloud on request.

Never reuse a case, release the second step or edit a manifest mid-run. For a new session or replacement fixture, start again in a fresh directory. After a fault, preserve the entire affected directory until it is safe to dispose of it under the [session protocol](README.md#close-the-session).
