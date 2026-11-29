"""Create-only atomic JSON evidence; never overwrite a previous attempt."""
import json
import os
from pathlib import Path
import tempfile


def write_evidence(path, data):
    path=Path(path)
    fd, temporary=tempfile.mkstemp(prefix=".evidence-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as file:
            json.dump(data,file,sort_keys=True)
            file.flush()
            os.fsync(file.fileno())
        os.link(temporary,path)
    finally:
        Path(temporary).unlink(missing_ok=True)
