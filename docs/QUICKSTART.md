# Run Concord locally

Use Linux, Git and Python 3.11 or 3.12 with virtual environment support. This walkthrough uses local Python workers in a disposable Git repository. It needs no model account or API key. Run the commands in the same Bash session. Only approve commands and check scripts you trust. Workers share your OS account.

## Install the preview

From the root of this checkout or an extracted source archive, create a fresh virtual environment. Substitute `python3.11` if needed.

```bash
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
source "$work/venv/bin/activate"
python -m pip install .
python -m pip check
concord --version
```

The version should read `Concord 0.1.0a3.dev1`. For an offline core install, replace `python -m pip install .` with `python -m pip install --no-index /path/to/concord_coordination-0.1.0a3.dev1-py3-none-any.whl`. The optional SDK has [separate setup instructions](AGENT_MCP.md#offline-verification). To leave the environment, run `deactivate`.

## Prepare and review a handoff

```bash
demo="$work/handoff"
run="$demo/run"
concord demo --root "$demo" --handoff
concord plan "$demo/plan.json"
```

Review the base commit, worker commands, scopes, dependencies, pinned files and timeouts. The backend will report the format under request ID `api-format`. The frontend waits for that exact handoff, checks the reported value against its allowlist and writes its file. The docs worker can proceed independently. The plan's timeout total adds the limits for every command. Concurrent execution can finish earlier.

The demo has only prepared a repository and a manifest so far. Copy the full fingerprint from the reviewed plan. If you approve, paste it at the prompt.

```bash
read -r -p "Reviewed plan fingerprint: " fingerprint
concord run "$demo/plan.json" --run-dir "$run" --expect-plan "$fingerprint" --approve
concord status "$run"
concord activity "$run"
concord metrics "$run"
```

All three workers should show `scope_checked`. Activity should contain a backend `handoff`. Metrics should show three worker processes and zero provider processes. The activity cursor orders events. Use `--details` only in a private setting because messages can contain sensitive content. Peer messages have no approval authority.

## Test the combined result

Review the check script. If you approve running it, create a detached integration worktree and inspect the tested commit.

```bash
cat "$demo/source/acceptance.py"
```

```bash
concord integrate "$run" --approve-checks
git -C "$run/integration" diff main HEAD
git -C "$run/integration" rev-parse HEAD
concord metrics "$run" --json
```

Expect `ready_for_review`. Inspect the three changes from `pending` to `v1`. Compare the checked commit with the worktree's `HEAD` and the metrics field `candidate_commit`. If you approve that exact commit for local review, paste its full ID at the next prompt.

```bash
read -r -p "Checked commit ID: " candidate
concord publish "$run" --commit "$candidate" --approve
concord status "$run"
concord metrics "$run" --json
git -C "$demo/source" rev-parse concord-review/demo main
```

The first Git ID should match the checked candidate. The second should match the original base. The outcome is `published_for_review` and `accepted` stays false. Publication creates a local review branch. A human decides whether to merge later. See [metric definitions](SUPERVISION.md#measure-a-run) for timing, control counts and unavailable measurements.

## Check failure and recovery

Before upgrading or moving a run, follow the [stopped-run backup and restore procedure](RELEASE.md#back-up-and-restore-a-stopped-run).

The following optional script runs all four fixed cases outside your own project. It approves **only the generated fixtures**. Run it from this source directory with the virtual environment active. Each case needs a fresh directory.

```bash
cases=$(mktemp -d)
for scenario in compatible incompatible handoff failed-worker
do
  python -I examples/browser_demo.py --scenario "$scenario" \
    --root "$cases/$scenario" --evidence "$cases/$scenario.json" || break
done
concord recover "$cases/failed-worker/run"
concord metrics "$cases/failed-worker/run"
```

| Scenario | Expected outcome | What to check |
| --- | --- | --- |
| `compatible` | `published_for_review` | Two workers pass, a wrong SHA is refused and the checked SHA is published locally. |
| `incompatible` | `integration_failed` | Both scope checks pass. The protected check rejects the mismatch with `CHECK_FAILED`. |
| `handoff` | `published_for_review` | Three workers finish. Exactly one handoff reaches the board. |
| `failed-worker` | `worker_failed` | The backend exits with code 7 and retains its unfinished file. The frontend reports `HANDOFF_FAILED`. The docs worker finishes. Two processes start. |

To review the rejected integration manually, prepare a fresh `concord demo --root "$work/rejected" --incompatible` and repeat the plan, run and integrate steps with the new directory. Inspect `integration-failure.json` and the preserved worktree. Each integration attempt keeps its own evidence. Use a new reviewed run for another attempt.

## Operating guidance

- For long runs, use `status`, `pause`, `resume`, `stop` and `recover` with the run directory from another terminal. Pause takes effect at command boundaries. Emergency stop can interrupt writes and closes the run. Recovery displays preserved work. After supervisor loss, verify process termination manually and never signal a recorded PID. [Supervision](SUPERVISION.md)
- Use full option names once and unique keys in a UTF-8 manifest. `PLAN_CHANGED` calls for a fresh review of the branch, committed base and manifest. A worker sees committed files from the reviewed base. Provider steps also require separate billing authorization. [Approval rules](AGENT_MCP.md#provider-adapters)
- Keep the run directory and any raw activity private. Last-change timestamps record transitions. Run `status` to see current evidence, reasons and suggested actions. `--json` is available for automation.
- To view the installed fixtures without setting up a local environment, inspect a completed [Try Concord workflow](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml) for the revision you want. Earlier runs may contain only the original two cases. Artifacts expire after 14 days.
