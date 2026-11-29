"""Immutable contract and check pins selected by a trusted supervisor."""
import hashlib
import json
import os
import tempfile
import re
from pathlib import Path

from .board import BoardError, normalize, overlaps
from .workspaces import _git


def validate_specs(contracts, checks, scopes):
    if not isinstance(contracts, list) or not isinstance(checks, list) or len(contracts)>16 or len(checks)>16:
        raise BoardError("INVALID_PLAN", "Use lists of up to 16 contract and check pins.")
    seen = set()
    for items, kind in ((contracts, "contract"), (checks, "check")):
        for item in items:
            keys = {"path", "version"} if kind == "contract" else {"path", "timeout"}
            if not isinstance(item, dict) or set(item) != keys:
                raise BoardError("INVALID_PIN", "Each contract needs path/version; each check needs path/timeout.")
            path = normalize(item["path"])
            if path in seen or any(overlaps(path, scope) for scope in scopes):
                raise BoardError("PROTECTED_PATH", "Contract/check paths must be distinct and outside worker scopes.")
            seen.add(path)
            if kind == "contract":
                if not isinstance(item["version"], str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", item["version"]):
                    raise BoardError("INVALID_PIN", "Choose an explicit contract version.")
            elif not path.endswith(".py") or type(item["timeout"]) is not int or not 1 <= item["timeout"] <= 300:
                raise BoardError("INVALID_PIN", "Use a trusted Python check with timeout 1–300 seconds.")


def blob(repo, commit, path):
    """Read only an exact regular-file tree entry from the named commit."""
    normalize(path)
    raw = _git(repo, "ls-tree", "-z", commit, "--", path).stdout
    entries = raw.rstrip(b"\0").split(b"\0")
    if len(entries) != 1 or b"\t" not in entries[0]:
        raise BoardError("PIN_MISSING", f"Protected file {path!r} is missing from the commit.")
    meta, name = entries[0].split(b"\t", 1)
    fields = meta.split()
    if name != path.encode() or len(fields) != 3 or fields[0] not in (b"100644", b"100755") or fields[1] != b"blob":
        raise BoardError("INVALID_PIN", f"Protected path {path!r} must be an exact regular file.")
    data = _git(repo, "cat-file", "blob", fields[2].decode("ascii")).stdout
    if len(data) > 1024 * 1024:
        raise BoardError("PIN_LIMIT", "Protected files must be at most 1 MiB.")
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pins(repo, base, specs):
    return [{**item, "sha256": digest(blob(repo, base, item["path"]))} for item in specs]


def verify_pins(repo, commit, entries):
    for entry in entries:
        if digest(blob(repo, commit, entry["path"])) != entry["sha256"]:
            raise BoardError("PIN_CHANGED", f"Protected file {entry['path']!r} changed. Review a new plan; no automatic contract revision.")


def save_run(root, manager, plan, *, preview=None):
    """No worker command, prompt or credential is persisted in this descriptor."""
    ref = _git(manager.repository, "symbolic-ref", "--quiet", "HEAD", allowed=(0, 1))
    source_ref = ref.stdout.decode("utf-8").strip() if ref.returncode == 0 else None
    data = {"repository": str(manager.repository), "run_id": manager.run_id, "source_ref": source_ref,
            "base": manager.base_sha, "contracts": pins(manager.repository, manager.base_sha, plan.get("contracts", [])),
            "checks": pins(manager.repository, manager.base_sha, plan.get("checks", []))}
    if preview is not None:
        if preview["base"] != data["base"] or preview["source_ref"] != data["source_ref"] or preview["contracts"] != data["contracts"] or preview["checks"] != data["checks"]:
            raise BoardError("PLAN_CHANGED", "Source reference or protected inputs changed after review; no workers were started.")
    path = Path(root) / "run.json"
    fd, temporary = tempfile.mkstemp(prefix=".run-descriptor-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, sort_keys=True)
            file.flush()
            os.fsync(file.fileno())
        os.link(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return data
