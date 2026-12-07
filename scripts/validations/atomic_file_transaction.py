"""Small filesystem primitives for rolling back a staged scene promotion."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
from typing import Iterable


def snapshot_files(paths: Iterable[Path]) -> dict[Path, bytes | None]:
    snapshot = {}
    for raw_path in paths:
        path = Path(raw_path)
        snapshot[path] = path.read_bytes() if path.is_file() else None
    return snapshot


def restore_files(snapshot: dict[Path, bytes | None]) -> None:
    """Restore an exact file set; absent-before files are removed on rollback."""
    for path, content in snapshot.items():
        if content is None:
            if path.exists():
                path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(prefix=path.name + ".rollback-", dir=str(path.parent))
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
