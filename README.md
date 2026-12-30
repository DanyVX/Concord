# Concord

**Human-centered coordination for AI coding agents.**

Multiple workers. One project. You remain in control.

Concord is an experimental, local-first coordination framework for independent coding workers sharing a Git repository. It is designed to study when coordination improves correctness, elapsed time and human supervision rather than assume more agents are better.

**Local engineering preview · 0.1.0a3.dev1.** Concord coordinates 2–8 trusted workers on Linux with Git and Python 3.11 or 3.12. Local examples use Python scripts and need no API keys. Codex and Claude Code support awaits authenticated trials. Worktrees share Git metadata and your operating system account.

## Try a three-worker handoff

From this source directory, create an isolated environment and prepare a disposable example.

```bash
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
source "$work/venv/bin/activate"
python -m pip install .
concord --version
demo="$work/handoff"
run="$demo/run"
concord demo --root "$demo" --handoff
concord plan "$demo/plan.json"
```

The backend proposes a format, the frontend waits for the exact report and a docs worker proceeds independently. Inspect the displayed commands, scopes, pins and fingerprint. Continue with the [local walkthrough](docs/QUICKSTART.md#prepare-and-review-a-handoff) to start workers, inspect metrics, run protected checks and approve a local review branch.

To explore failures, the [four installed scenarios](docs/QUICKSTART.md#check-failure-and-recovery) include a rejected integration and recovery after a worker exits. You can also inspect a completed [Try Concord workflow](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml) for the selected revision.

For nine scripted A/B/C trials, run `concord benchmark --root "$work/smoke" --seed 2026 --json`. The harness retains expected negative outcomes. [Benchmark method](docs/BENCHMARK.md)

## Architecture

- Reviewed plans with 2–8 cooperative workers, separate Git worktrees and transactional scope reservations.
- Ordered reports with unverified-agent trust labels and optional [named handoff requirements](docs/SUPERVISION.md#require-a-named-report).
- Supervised worker processes with pause, resume, emergency stop and recovery inspection.
- Immutable contract/check pins and exact-commit approval before creating a review branch.
- Plain-text and JSON CLI, observed status, read-only activity and [per-run metrics](docs/SUPERVISION.md#measure-a-run).
- Optional MCP adapter (`python -m pip install '.[mcp]'`); provider calls require separate authorization.

## Verification and release

GitHub Actions tests Python 3.11 and 3.12, exercises Git and MCP, and builds and tests the preview wheel in a clean virtual environment. Check the [Actions runs](https://github.com/DanyVX/Concord/actions) and [development status](DEVELOPMENT_STATUS.md) for evidence, the preview artifact and external gates. No real-agent performance or formal accessibility claims are made.

## Design documents

- [Quick start](docs/QUICKSTART.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Milestone 2 design and tracker](docs/MILESTONE_2.md)
- [HCI](docs/HCI.md)
- [Prior-art comparison](docs/RESEARCH.md)
- [Evaluation protocol](docs/EVALUATION.md)
- [Roadmap](docs/ROADMAP.md)
- [Workspace integrity](docs/WORKSPACES.md)
- [Process supervision](docs/SUPERVISION.md)
- [Experimental agent and MCP adapters](docs/AGENT_MCP.md)
- [Run two local coding models together without API keys](docs/LOCAL_AGENTS.md)
- [Contracts and integration](docs/INTEGRATION.md)
- [Benchmark harness](docs/BENCHMARK.md)
- [Alpha preview and release gates](docs/RELEASE.md)
- [Contributor guide](CONTRIBUTING.md)

## Boundaries

Use only trusted cooperative workers, repositories and check scripts. Worktree and process-group isolation are not adversarial security boundaries. No automatic push, merge into main or ownership takeover. No credentials in plans or logs. A successful Git merge or scope check is not correctness or acceptance. Licensing and stable-release approval remain outstanding.
