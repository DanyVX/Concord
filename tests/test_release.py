"""Build only disposable local sources. No registry, provider or user configuration."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import warnings
import zipfile

from test_workspaces import git, init_repo

ROOT = Path(__file__).resolve().parents[1]
BUILDER = "examples/verified_build.py"


class PreviewBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.repo = cls.root / "package root"
        init_repo(cls.repo)
        paths = [".gitignore", "README.md", "pyproject.toml", BUILDER]
        paths += [str(p.relative_to(ROOT)) for p in (ROOT / "concord").glob("*.py")]
        for name in paths:
            (cls.repo / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / name, cls.repo / name)
        shutil.copytree(ROOT / "requirements", cls.repo / "requirements")
        git(cls.repo, "add", ".")
        git(cls.repo, "commit", "-m", "preview fixture")
        cls.head = git(cls.repo, "rev-parse", "HEAD")
        cls.stale = cls.repo / "build/lib/concord/obsolete.py"
        cls.stale.parent.mkdir(parents=True)
        cls.stale.write_bytes(b"preserve this ignored file\n")
        cls.output = cls.root / "preview"
        run = cls.invoke(cls.output, cls.head, 0o077)
        if run.returncode:
            raise AssertionError(run.stderr)
        cls.manifest = json.loads(run.stdout)
        cls.wheel = cls.output / cls.manifest["wheel"]

    @classmethod
    def invoke(cls, output, sha, mask=0o022):
        return subprocess.run([sys.executable, "-I", BUILDER, "--expect-source", sha, "--out", output],
                              cwd=cls.repo, text=True, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=60, umask=mask, env={"PATH": os.environ["PATH"], "HOME": str(cls.root),
                              "GIT_DIR": "wrong repository", "SOURCE_DATE_EPOCH": "42"})

    def test_stale_ignored_file_never_ships_and_umask_does_not_change_bytes(self):
        second = self.root / "second"
        run = self.invoke(second, self.head)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.manifest, json.loads(run.stdout))
        self.assertEqual(self.manifest, json.loads((second / "manifest.json").read_text()))
        self.assertEqual(self.manifest["source_revision"], self.head)
        self.assertEqual(self.manifest["source_tree"], git(self.repo, "rev-parse", "HEAD^{tree}"))
        self.assertEqual(self.manifest["source_date_epoch"], int(git(self.repo, "show", "-s", "--format=%ct")))
        self.assertEqual(self.manifest["sha256"], sha256(self.wheel.read_bytes()).hexdigest())
        self.assertEqual(self.wheel.read_bytes(), (second / self.wheel.name).read_bytes())
        self.assertEqual(self.stale.read_bytes(), b"preserve this ignored file\n")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        with zipfile.ZipFile(self.wheel) as archive:
            files = {n: archive.read(n) for n in archive.namelist() if n.startswith("concord/")}
        self.assertEqual(files, {"concord/" + f.name: f.read_bytes() for f in (self.repo / "concord").glob("*.py")})

    def test_wrong_source_hidden_edit_and_output_reuse_are_refused(self):
        new = self.root / "must not exist"
        before = self.wheel.read_bytes()
        for sha, output in (("0" * 40, new), (self.head[:9], new), (self.head, self.output)):
            run = self.invoke(output, sha)
            self.assertNotEqual(run.returncode, 0)
            self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(self.wheel.read_bytes(), before)
        hidden = self.repo / "concord/checkpoint.py"
        original = hidden.read_bytes()
        git(self.repo, "update-index", "--assume-unchanged", "concord/checkpoint.py")
        try:
            hidden.write_bytes(b"# wrong source\n")
            self.assertEqual(git(self.repo, "status", "--porcelain"), "")
            self.assertNotEqual(self.invoke(new, self.head).returncode, 0)
        finally:
            hidden.write_bytes(original)
            git(self.repo, "update-index", "--no-assume-unchanged", "concord/checkpoint.py")
        self.assertFalse(new.exists())

    def test_verifier_rejects_changed_members_even_with_recomputed_record(self):
        from examples import verified_build as build
        source = {str(p.relative_to(self.repo)): p.read_bytes()
                  for p in [*self.repo.glob("concord/*.py"), self.repo / "pyproject.toml", self.repo / "README.md"]}
        epoch = self.manifest["source_date_epoch"]
        build.verify_wheel(self.wheel, source, epoch)
        with zipfile.ZipFile(self.wheel) as archive:
            rows = [(f, archive.read(f)) for f in archive.infolist()]
        record, _ = rows.pop()
        self.assertTrue(record.filename.endswith("/RECORD"))
        for change in ("extra", "missing", "duplicate", "module", "entry_points.txt", "METADATA", "WHEEL", "bad-record"):
            with self.subTest(change=change):
                output = self.root / change / self.wheel.name
                output.parent.mkdir()
                entries = rows.copy()
                if change == "extra":
                    extra = zipfile.ZipInfo("concord/obsolete.py", rows[0][0].date_time)
                    extra.external_attr = rows[0][0].external_attr
                    entries.append((extra, b"stale\n"))
                elif change == "missing":
                    entries.pop(0)
                elif change == "duplicate":
                    entries.append(entries[0])
                elif change != "bad-record":
                    suffix = "concord/board.py" if change == "module" else "/" + change
                    index = next(i for i, (entry, _) in enumerate(entries) if entry.filename.endswith(suffix))
                    entries[index] = (entries[index][0], b"changed\n")
                with warnings.catch_warnings(), zipfile.ZipFile(output, "w") as archive:
                    warnings.filterwarnings("ignore", message="Duplicate name:")
                    hashes = []
                    for item, data in entries:
                        archive.writestr(item, data)
                        digest = base64.urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
                        hashes.append(f"{item.filename},sha256={digest},{len(data)}\n")
                    if change == "bad-record":
                        hashes[0] = hashes[0].replace("sha256=", "sha256=wrong")
                    archive.writestr(record, "".join(hashes) + record.filename + ",,\n")
                with self.assertRaises(build.BuildError):
                    build.verify_wheel(output, source, epoch)

    def test_different_builds_cannot_be_published(self):
        from examples import verified_build as build
        output = self.root / "mismatch"
        with patch.object(build, "build_once", side_effect=[b"first", b"second"]):
            with self.assertRaises(build.BuildError):
                build.build(self.repo, self.head, output)
        self.assertFalse(output.exists())


class DependencyLockTests(unittest.TestCase):
    def test_binary_locks_match_all_reviewed_versions(self):
        requirements = ROOT / "requirements"
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())
        constraints = [s for s in (requirements / "ci-constraints.txt").read_text().splitlines()
                       if s and not s.startswith("#")]
        for lock, pins in (("build", project["build-system"]["requires"]), ("mcp", constraints)):
            lines = (requirements / (lock + "-linux.txt")).read_text().replace("\\\n", "").splitlines()
            actual = []
            for line in lines:
                if not line or line.startswith("#"):
                    continue
                pin, *hashes = line.split()
                actual.append(pin)
                self.assertTrue(hashes)
                for digest in hashes:
                    self.assertRegex(digest, r"^--hash=sha256:[0-9a-f]{64}$")
            self.assertCountEqual(actual, pins)
            self.assertEqual(len(actual), len(set(actual)))
        sdk, = project["project"]["optional-dependencies"]["mcp"]
        self.assertIn(sdk, constraints)
        self.assertIn(sdk.replace("mcp==", "mcp-types=="), constraints)
        self.assertEqual(project["project"]["dependencies"], [])

    def test_provider_lock_covers_official_native_clients_and_integrity(self):
        from examples.live_provider_trial import VERSIONS
        tools = ROOT / "requirements/provider-cli"
        manifest = json.loads((tools / "package.json").read_text())
        lock = json.loads((tools / "package-lock.json").read_text())["packages"]
        clients = {"@anthropic-ai/claude-code": VERSIONS["claude"].split()[0],
                   "@openai/codex": VERSIONS["codex"].split()[1]}
        self.assertIs(manifest["private"], True)
        self.assertEqual(manifest["dependencies"], clients)
        self.assertEqual(lock[""]["dependencies"], clients)
        for name, version in clients.items():
            prefix = "node_modules/" + name
            self.assertEqual(lock[prefix]["version"], version)
            self.assertEqual(lock[prefix + "-linux-x64"]["version"],
                             version + ("-linux-x64" if name == "@openai/codex" else ""))
        for name, package in lock.items():
            if name:
                self.assertRegex(package["resolved"], r"^https://registry\.npmjs\.org/@(anthropic-ai|openai)/")
                self.assertRegex(package["integrity"], r"^sha512-[a-zA-Z0-9+/]{86}==$")
