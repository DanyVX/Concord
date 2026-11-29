# Alpha engineering preview

Package version: 0.1.0a2. Supported target: Linux, Git, Python 3.11/3.12. The core CLI has no mandatory third-party dependency; the experimental MCP adapter requires the optional `mcp` extra. GitHub Actions builds a wheel and exercises the installed command from outside the source checkout in a clean virtual environment. The tested wheel and scripted smoke evidence are available from the successful main-branch CI run's artifact, subject to artifact retention. No PyPI publication or stable release is implied.

## What the preview supports

Cooperative local workers; separate Git worktrees; transactional path reservations; checkpoint report exchange; experimental provider adapters; pinned contract and acceptance checks; reviewed exact-SHA publication to a new local review branch; human-visible status, activity and recovery; scripted A/B/C smoke tests.

The revamp adds frozen checkpoint pagination, stronger integration integrity, structured failure evidence, pinned CI dependency versions, measured idle-update reduction and [browser-only scripted walkthrough](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml). See [final audit](AUDIT.md) and [development status](../DEVELOPMENT_STATUS.md) for exact revision evidence.

## Release gates still open

- Owner-only branch protection remains unconfigured (A-001); the connector could not modify repository settings.
- Actual authenticated Codex and Claude Code interoperability: issue #11. No API keys or billable usage authorized.
- Independent security/HCI review and consenting formative usability study: issue #15. No accessibility conformance claim.
- Real comparative evaluation and release/licensing decision: see the external release issue. No real performance claim, approved open-source license or stable distribution claim.

The implementation is not a sandbox; process groups and Git worktrees do not enforce hostile-worker isolation. Use disposable trusted repositories and commands. Git and SQLite are not a distributed atomic transaction; administrative operations must remain serialized. Recovery does not automatically reassign ownership or kill recorded PIDs. No automatic push or merge into main.

Review `docs/QUICKSTART.md` for the complete credential-free walkthrough, `docs/BENCHMARK.md` for scripted evidence, and `DEVELOPMENT_STATUS.md` for verification links. Provider-specific functionality is experimental until the live gate passes; the manual trial workflow requires the exact reviewed main SHA before collecting release evidence. Do not commit secrets or untrusted transcripts.

## Distribution

This repository is a public engineering preview. The owner must approve licensing before describing it as open source or distributing it under an open-source license. This preview does not grant rights beyond existing applicable permissions. No stable release tag, public package upload or paid execution is performed by CI.
