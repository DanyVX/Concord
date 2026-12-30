"""Strict local records. Publish each JSON file atomically and at most once."""
from contextlib import contextmanager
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


def resolved_path(value, *, output=False):
    """Reject redirected new outputs, while allowing existing directory aliases."""
    from .board import BoardError

    path = Path(value)
    try:
        if output and (path.is_symlink() or any(
                parent.is_symlink() and not parent.is_dir() for parent in path.parents)):
            raise BoardError("REDIRECTED_OUTPUT", "Choose a new directory without a link at the destination "
                             "or a broken link in its parents. No target was created.")
        return path.resolve()
    except (OSError, RuntimeError) as exc:
        # Python 3.11 and 3.12 use RuntimeError for symlink loops in resolve().
        raise BoardError("INVALID_PATH", "Check the path, directory permissions and symbolic links.") from exc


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


@contextmanager
def lock_file(path, *, create=False):
    """Open a regular run lock without following links or waiting on a FIFO."""
    from .board import BoardError

    flags = os.O_RDWR | os.O_CREAT if create else os.O_RDONLY
    try:
        fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise BoardError("INVALID_EVIDENCE", "Cannot open the run lock. Preserve it for inspection.") from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise BoardError("INVALID_EVIDENCE", "The run lock must be a regular file.")
        yield fd
    finally:
        os.close(fd)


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
