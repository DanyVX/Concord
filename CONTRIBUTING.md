# Contributing to Concord

Concord is an engineering alpha for trusted cooperative workers. Read [AGENTS.md](AGENTS.md), the [sector gates](docs/REVAMP.md) and [security boundaries](SECURITY.md) before modifying it. An open-source license and stable distribution approval are still pending; do not assume a license grant.

## Development loop

Use Linux, Git and Python 3.11 or 3.12 in a virtual environment. From a checkout:

```sh
python -m pip install -c requirements/ci-constraints.txt '.[mcp]'
python -m pip check
python -m examples.ci_tests
python -m examples.coordination_demo
python -m examples.workspace_demo
```

Use the [browser demo](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml) or [CLI walkthrough](docs/QUICKSTART.md) to inspect success and rejection. CI pins action refs, build backend and observed optional dependency versions; this is not a hash-verified lock or security attestation.

Record the base revision and acceptance checks in an issue, make a scoped branch, add regression coverage, inspect the actual diff and open a draft PR. Never weaken tests to pass, introduce paid calls, commit secrets, or make unsupported performance, security or accessibility claims. Keep external validation gates open until actual evidence exists. See [development status](DEVELOPMENT_STATUS.md) for the current verified revision.
