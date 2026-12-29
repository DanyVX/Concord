"""Immutable contract and check pins selected by a trusted supervisor."""
import hashlib
import json
import re
from pathlib import Path

from .board import BoardError, MAX_WORKERS, normalize, overlaps, scopes_for
from .workspaces import SHA, _git, _head, _identifier
from .evidence import read_evidence, write_evidence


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
    raw = _git(repo, "ls-tree", "-l", "-z", commit, "--", path).stdout
    entries = raw.rstrip(b"\0").split(b"\0")
    if len(entries) != 1 or b"\t" not in entries[0]:
        raise BoardError("PIN_MISSING", f"Protected file {path!r} is missing from the commit.")
    meta, name = entries[0].split(b"\t", 1)
    fields = meta.split()
    if (name != path.encode() or len(fields) != 4 or fields[0] not in (b"100644", b"100755")
            or fields[1] != b"blob" or not fields[3].isdigit() or len(fields[3]) > 20
            or not re.fullmatch(rb"[a-f0-9]{40}|[a-f0-9]{64}", fields[2])):
        raise BoardError("INVALID_PIN", f"Protected path {path!r} must be an exact regular file.")
    size = int(fields[3])
    if size > 1024 * 1024:
        raise BoardError("PIN_LIMIT", "Protected files must be at most 1 MiB.")
    data = _git(repo, "cat-file", "blob", fields[2].decode("ascii")).stdout
    if len(data) != size:
        raise BoardError("INVALID_PIN", "Protected file length differs from the recorded Git object size.")
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pins(repo, base, specs):
    return [{**item, "sha256": digest(blob(repo, base, item["path"]))} for item in specs]


def verify_pins(repo, commit, entries):
    for entry in entries:
        if digest(blob(repo, commit, entry["path"])) != entry["sha256"]:
            raise BoardError("PIN_CHANGED", f"Protected file {entry['path']!r} changed. Review a new plan; no automatic contract revision.")


def reviewed_source(manager, preview):
    ref = _git(manager.repository, "symbolic-ref", "--quiet", "HEAD", allowed=(0, 1))
    source_ref = ref.stdout.decode("utf-8").strip() if ref.returncode == 0 else None
    if preview is not None and (
            preview["repository"] != str(manager.repository) or preview["base"] != manager.base_sha
            or preview["source_ref"] != source_ref or _head(manager.repository) != preview["base"]):
        raise BoardError("PLAN_CHANGED", "The source changed after review. Review a new plan before starting workers.")
    return source_ref


def save_run(root, manager, plan, *, preview=None):
    """No worker command, prompt or credential is persisted in this descriptor."""
    source_ref = reviewed_source(manager, preview)
    data = {"repository": str(manager.repository), "run_id": manager.run_id, "source_ref": source_ref,
            "base": manager.base_sha, "contracts": pins(manager.repository, manager.base_sha, plan.get("contracts", [])),
            "checks": pins(manager.repository, manager.base_sha, plan.get("checks", []))}
    data["workers"] = sorted(w["id"] for w in plan["workers"])
    if plan.get("handoffs"):
        data["handoffs"] = plan["handoffs"]
    if preview is not None:
        if preview["contracts"] != data["contracts"] or preview["checks"] != data["checks"]:
            raise BoardError("PLAN_CHANGED", "Source reference or protected inputs changed after review; no workers were started.")
        data["schema_version"] = 1
        data["plan_fingerprint"] = preview["fingerprint"]
    path = Path(root) / "run.json"
    write_evidence(path, data)
    return data


def descriptor_digest(data, workers):
    """Bind the reviewed plan projection to the independent runtime record."""
    # A historical two-worker descriptor omits the explicit roster.
    roster = {
        w["id"]: {"scopes": scopes_for(w["scopes"]),
                  "total": len(w["steps"]) if "steps" in w else w["total"]}
        for w in workers
    }
    canonical = {**data, "workers": data.get("workers", sorted(roster))}
    return digest(json.dumps([canonical, roster], sort_keys=True, separators=(",", ":")).encode())


def load_run(root, state):
    """Validate records before using a stored path, identifier or check."""
    data = read_evidence(Path(root) / "run.json")
    rows = state["workers"]
    observed = sorted(w["id"] for w in rows)
    required = {"repository", "run_id", "source_ref", "base", "contracts", "checks"}
    optional = {"workers", "handoffs", "schema_version", "plan_fingerprint"}
    bad = BoardError("RUN_MISMATCH", "Run records are incomplete or inconsistent. Preserve this run and review a new plan.")
    if not required <= data.keys() <= required | optional:
        raise bad
    repo, ref = data["repository"], data["source_ref"]
    if (not isinstance(repo, str) or not Path(repo).is_absolute() or "\0" in repo
            or (ref is not None and (not isinstance(ref, str) or not ref.startswith("refs/heads/")
                                     or any(ord(char) < 33 or ord(char) == 127 for char in ref)))
            or not isinstance(data["base"], str) or not SHA.fullmatch(data["base"])
            or data["base"] != state["run"]["base"]):
        raise bad
    _identifier(data["run_id"])
    expected = data.get("workers", observed if len(observed) == 2 else None)
    if (not isinstance(expected, list) or not 2 <= len(expected) <= MAX_WORKERS
            or not all(isinstance(name, str) for name in expected)
            or sorted(expected) != observed or len({w.casefold() for w in observed}) != len(observed)):
        raise bad
    if "descriptor_sha256" in state["run"] or "schema_version" in data or "plan_fingerprint" in data:
        if (type(data.get("schema_version")) is not int or data["schema_version"] != 1
                or not isinstance(data.get("plan_fingerprint"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", data["plan_fingerprint"])
                or state["run"].get("descriptor_sha256") != descriptor_digest(data, rows)):
            raise bad
    specs = []
    for kind in ("contracts", "checks"):
        if not isinstance(data[kind], list):
            raise bad
        plain = []
        for pin in data[kind]:
            if (not isinstance(pin, dict) or not isinstance(pin.get("sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])):
                raise bad
            plain.append({k: v for k, v in pin.items() if k != "sha256"})
        specs.append(plain)
    validate_specs(*specs, [scope for row in rows for scope in row["scopes"]])
    if "handoffs" in data or any("handoff_failure" in row for row in rows):
        from .planning import compile_handoffs
        edges = compile_handoffs({
            "workers": [{"id": row["id"], "steps": range(row["total"])} for row in rows],
            "handoffs": data.get("handoffs", []),
        })
        completed = {row["id"]: row["step"] for row in rows}
        for row in rows:
            if missing := row.get("handoff_failure"):
                source = (missing["worker"], missing["step"], missing["report_id"])
                target = (row["id"], row["step"] + 1)
                if source not in edges.get(target, ()) or completed[source[0]] < source[1]:
                    raise bad
    return data
