# Alpha engineering preview

This branch builds `concord-coordination 0.1.0a3.dev1` for Linux, Git and Python 3.11/3.12. The core CLI uses the standard library. The optional MCP extra pins SDK 2.4.1. Use the artifact for the reviewed branch and revision. Older main artifacts contain earlier preview code. [Installation and walkthrough](QUICKSTART.md)

## What the preview supports

Concord coordinates cooperative workers in separate worktrees with transactional reservations and named checkpoint handoffs. Operators can inspect status, activity and local run metrics, pause or stop work, recover files and review a detached integration. The supervisor verifies pinned contracts and acceptance checks before creating a local review branch for an explicitly approved commit.

The revamp adds frozen checkpoint pagination, stronger integration integrity, structured failure evidence, pinned CI dependency versions, measured idle-update reduction and [browser-only scripted walkthrough](https://github.com/DanyVX/Concord/actions/workflows/try-concord.yml). See [final audit](AUDIT.md) and [development status](../DEVELOPMENT_STATUS.md) for exact revision evidence.

## Build, verify and roll back

Use a clean Git checkout on Linux x86-64 with glibc 2.34+ and CPython 3.11 or 3.12. Set `REVIEWED_SHA` to the full commit ID you reviewed. Verify the builder and lockfiles before running them. The destination must be new. No files in the checkout are deleted.

```bash
set -eu
test "$(git rev-parse HEAD)" = "${REVIEWED_SHA:?Set the reviewed commit first}"
out=$(mktemp -d)
python -m venv "$out/build"
"$out/build/bin/python" -m pip install --only-binary=:all: --require-hashes -r requirements/build-linux.txt
"$out/build/bin/python" -I examples/verified_build.py --expect-source "$REVIEWED_SHA" --out "$out/package"
cat "$out/package/manifest.json"
sha256sum "$out/package"/*.whl
python -m venv "$out/venv"
source "$out/venv/bin/activate"
python -m pip install --no-index --no-deps "$out/package"/*.whl
python -m pip check
concord --version
```

The [builder](../examples/verified_build.py) checks tracked inputs against the commit, copies only the package sources, README and project metadata, and normalizes modes and timestamps. It compares two independent builds byte for byte. It rejects unexpected modules, altered metadata, entry points, permissions and invalid RECORD entries. It ignores stale local build directories. Discard partial output after a failure.

Match `source_revision`, `source_tree` and `sha256` against the reviewed commit, `git rev-parse HEAD^{tree}` and the **same revision's** Core checks → preview-package log before using a downloaded artifact. A PR's test merge and the final main merge can have different timestamps. Retain the manifest and wheel together. A digest packaged beside a wheel alone cannot authenticate it. Compression libraries and toolchain versions may affect reproducibility.

The [build lock](../requirements/build-linux.txt) and [SDK lock](../requirements/mcp-linux.txt) cover tested binary wheels. For updates, review the release and dependency changes, obtain the files for both Python versions in fresh environments, compare their SHA-256 values to PyPI's file records, and update the corresponding pins and hashes together. Recheck the [full suite](../CONTRIBUTING.md#development-loop), both clean installs and the [CLI preflight](LIVE_TRIAL.md#credential-free-checks). Other platforms need separate verification.

Run the [installed scenarios](QUICKSTART.md#check-failure-and-recovery) with this environment. Keep the previous environment, wheel, digest and run evidence while validating a replacement. Finish or stop active workers through their original supervisor and verify quiescence. For rollback, select the previous environment for new runs. Retain the matching binaries and SDK to inspect each existing run. Earlier versions cannot read every newer checkpoint format. Preserve each worktree and avoid editing live databases.

## Release gates still open

- Owner-only branch protection remains unconfigured (A-001); the connector could not modify repository settings.
- Actual authenticated Codex and Claude Code interoperability: issue #11. No API keys or billable usage authorized.
- Independent security/HCI review and consenting formative usability study: issue #15. No accessibility conformance claim.
- Real comparative evaluation and release/licensing decision: see the external release issue. No real performance claim, approved open-source license or stable distribution claim.

The implementation is not a sandbox; process groups and Git worktrees do not enforce hostile-worker isolation. Use disposable trusted repositories and commands. Git and SQLite are not a distributed atomic transaction; administrative operations must remain serialized. Recovery does not automatically reassign ownership or kill recorded PIDs. No automatic push or merge into main.

Review `docs/QUICKSTART.md` for the complete credential-free walkthrough, `docs/BENCHMARK.md` for scripted evidence, and `DEVELOPMENT_STATUS.md` for verification links. Provider-specific functionality is experimental until the live gate passes; the manual trial workflow requires the exact reviewed main SHA before collecting release evidence. Do not commit secrets or untrusted transcripts.

## Distribution

This repository is a public engineering preview. The owner must approve licensing before describing it as open source or distributing it under an open-source license. This preview does not grant rights beyond existing applicable permissions. No stable release tag, public package upload or paid execution is performed by CI.
