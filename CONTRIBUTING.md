# Contributing to Concord

Concord is an engineering alpha for trusted cooperative workers. Read [AGENTS.md](AGENTS.md), the [sector gates](docs/REVAMP.md) and [security boundaries](SECURITY.md) before modifying it. An open-source license and stable distribution approval are still pending; do not assume a license grant.

## Development loop

Use a fresh virtual environment on Linux x86-64 with glibc 2.34+, Git and CPython 3.11 or 3.12. Run these commands from a clean checkout.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements/build-linux.txt -r requirements/mcp-linux.txt
python -m pip install --no-index --no-deps --no-build-isolation .
python -m pip check
python -m examples.ci_tests
python -m examples.coordination_demo
python -m examples.workspace_demo
```

Use the [browser demo](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml) or [CLI walkthrough](docs/QUICKSTART.md) to inspect success and rejection. CI pins action commits and checks wheel hashes for the build backend and optional SDK dependency tree. See [how to verify a preview and maintain its locks](docs/RELEASE.md#build-verify-and-roll-back).

Record the base revision and acceptance checks in an issue, make a scoped branch, add regression coverage, inspect the actual diff and open a draft PR. Never weaken tests to pass, introduce paid calls, commit secrets, or make unsupported performance, security or accessibility claims. Keep external validation gates open until actual evidence exists. See [development status](DEVELOPMENT_STATUS.md) for the current verified revision.
