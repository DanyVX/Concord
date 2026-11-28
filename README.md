# Concord

**Human-centered coordination for AI coding agents.**

Multiple agents. One project. You remain in control.

Concord is an experimental, local-first coordination framework for independent coding agents working on a shared Git repository. Its goal is to determine when parallel development improves correctness, elapsed time, cost, and human supervision—not to assume that more agents are better.

## Status

Experimental Python core with Git worktrees and a supervised CLI under development. See [development status](DEVELOPMENT_STATUS.md) for verified milestones. No validated real-agent integrations, benchmark results, or accessibility conformance claims yet.

## Planned first release

- Two supervised coding-agent sessions, initially targeting Codex and Claude Code.
- Isolated Git worktrees and explicit file/directory reservations.
- Versioned coordination updates at safe checkpoints.
- Human-controlled pause, stop, recovery, and acceptance.
- Independent integration checks and reproducible measurements.

## Design documents

- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Human-computer interaction](docs/HCI.md)
- [Research and prior art](docs/RESEARCH.md)
- [Evaluation protocol](docs/EVALUATION.md)
- [Roadmap and release gates](docs/ROADMAP.md)
- [Workspace integrity](docs/WORKSPACES.md)
- [CLI and process supervision](docs/SUPERVISION.md)
- [Experimental agent and MCP adapters](docs/AGENT_MCP.md)
- [Contracts and integration](docs/INTEGRATION.md)

## Boundaries

Worktree isolation is not a security sandbox. The initial prototype targets cooperative local agents in disposable repositories; it will not claim protection against unrestricted or compromised workers. Semantic correctness cannot be guaranteed by a clean Git merge.

## Development

The first milestone is a feasibility experiment, not a production release. See the design documents for go/no-go criteria. No performance improvements are claimed before measurement.
