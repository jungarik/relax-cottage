"""Shared import-path setup for scripts executed by Blender or Python."""
from pathlib import Path
import sys

CATEGORIES = ("generators", "views", "migrations", "validations")

def configure_import_paths(project_root):
    root = Path(project_root).resolve()
    paths = [root / "scripts" / name for name in CATEGORIES]
    for path in reversed(paths):
        value = str(path)
        if path.is_dir() and value not in sys.path:
            sys.path.insert(0, value)
    value = str(root)
    if value not in sys.path:
        sys.path.insert(0, value)
    return root
