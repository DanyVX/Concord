"""Build the Linux engineering preview twice from the same reviewed Git blobs."""
import argparse
import base64
from hashlib import sha256
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILDER = "examples/verified_build.py"
LOCKS = {
    "requirements/build-linux.txt", "requirements/mcp-linux.txt", "requirements/ci-constraints.txt",
    "requirements/provider-cli/package.json", "requirements/provider-cli/package-lock.json",
}
SCRIPTS = {
    "concord": "concord.__main__:main",
    "concord-checkpoint": "concord.checkpoint:main",
    "concord-mcp": "concord.mcp_server:main",
}


class BuildError(Exception):
    """A preview gate failed. Do not publish this output."""


def git(root, *args):
    env = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C", "GIT_TERMINAL_PROMPT": "0",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
                           "-C", str(root), *args], stdin=subprocess.DEVNULL, env=env,
                          capture_output=True, timeout=30, check=True).stdout


def check_revision(root, expected):
    if (not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", expected)
            or git(root, "rev-parse", "HEAD").strip().decode() != expected
            or git(root, "status", "--porcelain", "--untracked-files=all")):
        raise BuildError("Use a clean checkout of the full reviewed commit.")


def read_inputs(root, expected):
    """Include only the package, project metadata and README in the build directories."""
    check_revision(root, expected)
    required = {"README.md", "pyproject.toml", BUILDER, *LOCKS, "concord/__init__.py",
                "concord/__main__.py", "concord/checkpoint.py", "concord/mcp_server.py"}
    listing = git(root, "ls-tree", "-rz", expected, "--", "concord", "README.md",
                  "pyproject.toml", BUILDER, *sorted(LOCKS))
    files = {}
    for entry in listing.rstrip(b"\0").split(b"\0"):
        header, name = entry.decode().split("\t", 1)
        mode, kind, oid = header.split()
        if (mode != "100644" or kind != "blob"
                or not (name in required or re.fullmatch(r"concord/[A-Za-z_]\w*\.py", name))):
            raise BuildError("Unexpected package path or mode. Review the build inputs.")
        data = git(root, "cat-file", "blob", oid)
        path = root / name
        if path.resolve() != path or not path.is_file() or path.read_bytes() != data:
            raise BuildError("A build input differs from the reviewed commit. Use a fresh checkout.")
        files[name] = data
    if not required <= files.keys():
        raise BuildError("Missing package or lock files. Check out the complete reviewed revision.")
    return {name: data for name, data in files.items() if name != BUILDER and name not in LOCKS}


def package(source):
    config = tomllib.loads(source["pyproject.toml"].decode())
    project = config["project"]
    backend = metadata.version("setuptools")
    if config["build-system"] != {"requires": ["setuptools==" + backend], "build-backend": "setuptools.build_meta"}:
        raise BuildError("Install the exact build backend from requirements/build-linux.txt.")
    if (project["name"] != "concord-coordination" or project["scripts"] != SCRIPTS
            or project["dependencies"] or project["requires-python"] != ">=3.11"
            or not re.fullmatch(r"[0-9][0-9a-z.]*", project["version"])):
        raise BuildError("Review the project identity, core dependencies and console commands.")
    return project, backend


def expected_members(source):
    """Encode the reviewed packaging contract, independent of the backend's output."""
    project, backend = package(source)
    version = project["version"]
    prefix = f"concord_coordination-{version}"
    directory = prefix + ".dist-info/"
    sdk, = project["optional-dependencies"]["mcp"]
    headers = [
        "Metadata-Version: 2.4", "Name: concord-coordination", "Version: " + version,
        "Summary: " + project["description"],
        *[f"Project-URL: {key}, {url}" for key, url in project["urls"].items()],
        *["Classifier: " + classifier for classifier in project["classifiers"]],
        "Requires-Python: >=3.11", "Description-Content-Type: text/markdown", "Provides-Extra: mcp",
        f'Requires-Dist: {sdk}; extra == "mcp"',
    ]
    files = {name: data for name, data in source.items() if name.startswith("concord/")}
    files[directory + "METADATA"] = ("\n".join(headers) + "\n\n").encode() + source["README.md"]
    files[directory + "WHEEL"] = (f"Wheel-Version: 1.0\nGenerator: setuptools ({backend})\n"
                                  "Root-Is-Purelib: true\nTag: py3-none-any\n\n").encode()
    files[directory + "entry_points.txt"] = ("[console_scripts]\n" + "".join(
        f"{key} = {value}\n" for key, value in SCRIPTS.items())).encode()
    files[directory + "top_level.txt"] = b"concord\n"
    return prefix + "-py3-none-any.whl", directory + "RECORD", files


def verify_wheel(path, source, epoch):
    name, record, expected = expected_members(source)
    if path.name != name or path.is_symlink() or not path.is_file():
        raise BuildError("The backend did not create the expected preview wheel.")
    stamp = time.gmtime(epoch - epoch % 2)[:6]  # ZIP timestamps have two-second resolution.
    with zipfile.ZipFile(path) as archive:
        members = archive.namelist()
        if set(members) != {*expected, record} or len(members) != len(expected) + 1:
            raise BuildError("Missing, extra or duplicate wheel member. Inspect the reviewed package list.")
        rows = []
        for item in archive.infolist():
            # The pinned backend writes RECORD directly using its own fixed mode.
            mode = 0o100664 if item.filename == record else 0o100644
            if item.date_time != stamp or item.external_attr >> 16 != mode:
                raise BuildError("Unexpected wheel timestamp or permissions. Check the build environment.")
            if item.filename == record:
                continue
            data = expected[item.filename]
            if item.file_size != len(data) or archive.read(item) != data:
                raise BuildError("Packaged source, metadata or console commands differ from the reviewed inputs.")
            digest = base64.urlsafe_b64encode(sha256(data).digest()).rstrip(b"=").decode()
            rows.append(f"{item.filename},sha256={digest},{len(data)}\n")
        # All allowed names are simple paths, with no CSV quoting required.
        rows.append(record + ",,\n")
        if archive.read(record) != "".join(rows).encode():
            raise BuildError("Invalid wheel RECORD. Rebuild from the exact source and locked backend.")


def build_once(source, epoch):
    with TemporaryDirectory(prefix="concord-build-") as tmp:
        base = Path(tmp)
        root, output = base / "src", base / "wheel"
        output.mkdir()
        for name, data in source.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(0o644)
        env = {"LANG": "C.UTF-8", "HOME": str(base), "PATH": os.defpath, "TZ": "UTC",
               "SOURCE_DATE_EPOCH": str(epoch)}
        subprocess.run([sys.executable, "-I", "-B", "-c",
                        "import sys; from setuptools.build_meta import build_wheel; build_wheel(sys.argv[1])",
                        str(output)], cwd=root, env=env, umask=0o022, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=90, check=True)
        wheel, = output.iterdir()
        verify_wheel(wheel, source, epoch)
        return wheel.read_bytes()


def build(root, expected, output):
    if output.exists() or output.is_symlink():
        raise BuildError("Choose a new output directory. Existing files are preserved.")
    source = read_inputs(root, expected)
    tree, timestamp = git(root, "show", "-s", "--format=%T %ct", expected).decode().split()
    epoch = int(timestamp)
    project, backend = package(source)
    first = build_once(source, epoch)
    if first != build_once(source, epoch):
        raise BuildError("The two builds differ. Inspect the toolchain before distributing a preview.")
    check_revision(root, expected)
    name = expected_members(source)[0]
    manifest = {"source_revision": expected, "source_tree": tree, "source_date_epoch": epoch,
                "python": platform.python_version(), "setuptools": backend, "version": project["version"],
                "wheel": name, "sha256": sha256(first).hexdigest()}
    output.mkdir(mode=0o700)
    with (output / name).open("xb") as stream:
        stream.write(first)
    with (output / "manifest.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--expect-source", required=True, action="append", help="Full reviewed checkout SHA")
    parser.add_argument("--out", type=Path, required=True, action="append", help="New directory for the wheel and manifest")
    args = parser.parse_args()
    if len(args.expect_source) != 1 or len(args.out) != 1:
        parser.error("Supply each option exactly once.")
    try:
        print(json.dumps(build(ROOT, args.expect_source[0], args.out[0]), sort_keys=True))
        return 0
    except BuildError as exc:
        print(str(exc), file=sys.stderr)
    except metadata.PackageNotFoundError:
        print("Install requirements/build-linux.txt in a fresh virtual environment.", file=sys.stderr)
    except (KeyError, ValueError, TypeError, OSError, subprocess.SubprocessError, zipfile.BadZipFile):
        print("Build failed. Check Git, locked tools and the output parent. Discard incomplete output.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
