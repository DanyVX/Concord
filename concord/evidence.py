"""Strict local records. Publish each JSON file atomically and at most once."""
import json
import os
from pathlib import Path
import stat
import tempfile


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Repeated object key")
        result[key] = value
    return result


def strict_json(text):
    """Reject repeated keys, non-finite numbers and unpaired Unicode surrogates."""
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
        json.dumps(value, allow_nan=False, ensure_ascii=False).encode("utf-8")
        return value
    except RecursionError as exc:
        raise ValueError("Excessive nesting") from exc


def read_evidence(path):
    """Run descriptors and outcomes are small regular JSON objects, never links."""
    from .board import BoardError

    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 1024 * 1024:
            raise ValueError("Invalid evidence file")
        value = strict_json(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Invalid evidence type")
        return value
    except (OSError, ValueError) as exc:
        raise BoardError("INVALID_EVIDENCE", "Cannot verify the recorded evidence. Preserve the run for inspection.") from exc


def write_evidence(path, data):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=".evidence-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, sort_keys=True, allow_nan=False)
            file.flush()
            os.fsync(file.fileno())
        os.link(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
