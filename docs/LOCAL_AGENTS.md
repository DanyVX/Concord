# Two local coding agents

## Scope and verification

**R10 · Local cooperation.** The [release queue](../plan.md#work-queue) starts from [main `eea1025`](https://github.com/DanyVX/Concord/commit/eea1025672ab73bc0d554f0a837226f823b9bf37). The existing [scripted handoff](../concord/demo.py) tests orchestration. The [authenticated trial](LIVE_TRIAL.md) requires separate permission and protected credentials. This example uses two real local coding models to solve a bounded problem without either hosted client. It leaves [#11](https://github.com/DanyVX/Concord/issues/11), [#15](https://github.com/DanyVX/Concord/issues/15) and [#18](https://github.com/DanyVX/Concord/issues/18) open.

A sales agent and a door agent work in separate Git worktrees. One knows the number of seats per row and the other knows where ticket numbering starts. Each reads a local brief, reports its value through Concord's MCP server, receives the other value through a named handoff and writes a Python function. Sales issues a ticket from a one-based row and seat. The door locates the seat from the ticket. The local adapter handles transport, tests, file writes and commits. The models supply the decisions and expressions.

Keep the runner, fixed fixture, validation and tests in `examples/` and `tests/`, with instructions here and one link in [the README](../README.md). Use installed Concord, explicit command and check approvals, reviewed local model files and no new mandatory dependencies. Reject missing reports, invalid values, unsafe expressions, changed weights and inconsistent receipts. Avoid an unrestricted shell or executing generated text. Verify two distinct scoped commits, observed process overlap, four sealed MCP exchanges, a passing detached integration, negative cases and unchanged source. Retain failures for inspection. Never publish or accept automatically.

## Set up once

Use a clean, reviewed checkout including [the runner](../examples/local_pair.py) and [the worker and check](../examples/seats.py). Use a disposable Linux environment with Git, CPython 3.12, a C++ compiler and adequate storage for the build and 5.8 GB of model weights. The example uses two CPU threads per worker. Use only trusted code, native libraries and model files. Worktrees and checksums cannot contain hostile programs.

Follow [Build, verify and roll back](RELEASE.md#build-verify-and-roll-back) through `concord --version`. Keep that shell, working directory and fresh virtual environment for this example. The following optional setup uses the public package index and model downloads. Check the dependency releases and model terms before installation. These third-party build tools and weights are separate from Concord's core wheel.

```bash
set -eu
python -m pip install --only-binary=:all: --require-hashes -r requirements/mcp-linux.txt
CC=gcc CXX=g++ CMAKE_BUILD_PARALLEL_LEVEL=3 \
  CMAKE_ARGS="-DGGML_NATIVE=ON -DGGML_CUDA=OFF" \
  python -m pip install --no-binary=llama-cpp-python \
  'llama-cpp-python @ https://files.pythonhosted.org/packages/d7/0f/b26ceec20294f5d592ac137ccc2f10e91fa1f35bb8555906b5718a625ac1/llama_cpp_python-0.3.19.tar.gz#sha256=6816e4a0a74ae9a356e7a0546e13147543f01f695c86a28d940e4b86519acf13'
python -m pip check
python -I -c 'import concord, mcp, llama_cpp; print(llama_cpp.__version__)'
```

The two Qwen2.5-Coder-Instruct models below use Q4_K_M quantization. They share a model family and use different weights. Keep the model directory outside Git. If you already have the matching files, set `models` to their directory and skip the downloads. Check both hashes before preparing the plan.

```bash
models=$(mktemp -d)
sales="$models/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
doors="$models/qwen2.5-coder-7b-instruct-q4_k_m.gguf"
curl -fL --retry 3 -o "$sales" 'https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/f86cb2c1fa58255f8052cc32aeede1b7482d4361/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf'
curl -fL --retry 3 -o "$doors" 'https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/13fb94bfda8c8cf22497dc57b78f391a9acb426a/qwen2.5-coder-7b-instruct-q4_k_m.gguf'
printf '%s  %s\n' 'cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046' "$sales" | sha256sum -c -
printf '%s  %s\n' '509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c' "$doors" | sha256sum -c -
```

## Run offline

Disconnect networking after setup. Use a shell with no provider credentials. The local workers use llama.cpp and MCP over stdio. There is no API server or provider step. A plan with arbitrary commands can still access the network or incur charges. Always read the full arguments.

```bash
pair=$(mktemp -d)/tickets
python -m examples.local_pair prepare "$pair" --sales-model "$sales" --doors-model "$doors"
concord plan "$pair/plan.json"
git -C "$pair/source" show HEAD:seats.py
cat "$pair/source"/{venue.json,sales/brief.txt,doors/brief.txt}
```

Review the clean source, contract, pinned check and two reciprocal `brief` dependencies. Check for exactly two roles, two 600-second steps per role and no providers. Each command must use the selected Python interpreter with `-I -B seats.py`, its own role, stage, reviewed model path and SHA-256. Copy the reviewed fingerprint into `approved` when ready. Never approve a changed plan.

```bash
read -r -p 'Reviewed plan fingerprint: ' approved
concord run "$pair/plan.json" --run-dir "$pair/run" --expect-plan "$approved" --approve
concord status "$pair/run"
git -C "$pair/source" worktree list
```

Require two `scope_checked` workers. Review both proposed diffs and the pinned check before approving integration.

```bash
git -C "$pair/source" diff main concord/tickets/sales
git -C "$pair/source" diff main concord/tickets/doors
```

After review, run the protected check and compare the candidate ID with `checked_commit`.

```bash
concord integrate "$pair/run" --approve-checks
python -m examples.local_pair verify "$pair"
git -C "$pair/run/integration" rev-parse HEAD
git -C "$pair/run/integration" diff main HEAD
git -C "$pair/source" status --short --branch
```

## Inspect the outcome

Keep the run, model identifiers and reviewed checkout together. Verification uses the same interpreter path, fixture and original plan. Look for all of the following.

- Both roles sent their own value, received the other and committed only their own `tickets.py`. Four sealed checkpoints match the original board events and the two named messages. Both first commands were observed alive together. This measures process overlap. It cannot measure simultaneous token generation.
- The two generated expressions match their recorded digests and the detached candidate. The independent check enumerates all 12 rows, testing both directions at every seat. The verifier requires the exact passed check, no publication, no provider launches and a clean original `main` at the approved base. `accepted` remains false.
- Inference durations, token counts, runtime and model identifiers come from the local adapter. These are worker reports. An MCP receipt establishes delivery. A worker can still report an incorrect result. Process counts cannot prove the absence of network activity in arbitrary commands.

Each inference gets at most 96 new tokens. The adapter supplies the signature and `return`, parses one short expression and interprets integer arithmetic without importing or executing generated text. A failed expression can receive up to two rounds of local test feedback. No canned answer is substituted. Only bounded integers from the agents enter the second prompts. This example exercises one small coding task with cooperative local processes. It cannot establish general coding ability, provider compatibility or a speedup.

To vary the problem, use a fresh path with `--width 9 --first 415` during preparation. Both functions must change. Follow progress with `concord status "$pair/run"`. After a failure, inspect `concord recover "$pair/run" --json`. A missing report blocks its dependent step. A stopped or failed run, changed checkout or altered receipt cannot pass verification. Preserve the run and review a fresh plan before retrying. See [supervision and recovery](SUPERVISION.md) for the controls.
