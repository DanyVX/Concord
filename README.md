# Concord

**Human-centered coordination for AI coding agents.**

Multiple workers. One project. You remain in control.

Concord is an experimental, local-first coordination framework for independent coding workers sharing a Git repository. It is designed to study when coordination improves correctness, elapsed time and human supervision rather than assume more agents are better.

**Alpha preview (0.1.0a2).** Credential-free scripted workers are the verified engineering target. Codex and Claude Code adapters are experimental pending authenticated testing. This is not a security sandbox or a validated production release.

## Try Concord in your browser

Open [Try Concord — scripted demo](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml). View the latest successful run, or if you have repository write access select **Run workflow** on `main`. Two disposable fixtures show successful exact-commit review publication and deliberate check rejection. The summary and downloadable JSON identify the observed outcome and unchanged fixture main. No local setup or API keys. Scripted approvals apply only to generated fixtures; this is not live AI-agent validation or a hosted agent service.

## Quick start (local CLI)

Linux, Git and Python 3.11/3.12 are the tested target. In a virtual environment, from the repository:

```sh
python -m pip install .
concord --version
concord demo --root /tmp/concord-demo-new
concord plan /tmp/concord-demo-new/plan.json
```

Review the displayed commands, scopes, pins and fingerprint before running. Follow [the full walkthrough](docs/QUICKSTART.md) to execute, inspect, integrate and explicitly approve a review branch. The demo requires no API keys and creates only a disposable repository.

```sh
concord benchmark --root /tmp/concord-smoke-new --seed 2026 --json
```

This runs nine scripted A/B/C smoke trials using real Git repositories and pinned checks. Expected negative cases are retained, not treated as successful candidates. It is not a real-model benchmark. See [benchmark documentation](docs/BENCHMARK.md).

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
- [Contracts and integration](docs/INTEGRATION.md)
- [Benchmark harness](docs/BENCHMARK.md)
- [Alpha preview and release gates](docs/RELEASE.md)
- [Contributor guide](CONTRIBUTING.md)

## Boundaries

Use only trusted cooperative workers, repositories and check scripts. Worktree and process-group isolation are not adversarial security boundaries. No automatic push, merge into main or ownership takeover. No credentials in plans or logs. A successful Git merge or scope check is not correctness or acceptance. Licensing and stable-release approval remain outstanding.
