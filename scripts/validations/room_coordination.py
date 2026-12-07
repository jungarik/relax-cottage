"""Saved room-to-project transforms; survey dimensions stay in their local frames."""

# Resolve the project root and expose the four script packages to local imports.
from pathlib import Path as _KitchenPath
import sys as _KitchenSys
_KITCHEN_FILE = globals().get("__file__")
_KITCHEN_SEARCH = _KitchenPath(_KITCHEN_FILE).resolve().parents if _KITCHEN_FILE else (_KitchenPath.cwd(), *_KitchenPath.cwd().parents)
_KITCHEN_PROJECT_ROOT = next(p for p in _KITCHEN_SEARCH if (p / "models").is_dir() and (p / "scripts").is_dir())
if str(_KITCHEN_PROJECT_ROOT) not in _KitchenSys.path:
    _KitchenSys.path.insert(0, str(_KITCHEN_PROJECT_ROOT))
from scripts._bootstrap import configure_import_paths as _configure_kitchen_imports
_configure_kitchen_imports(_KITCHEN_PROJECT_ROOT)

import numpy as np
from ifcopenshell.util.element import get_psets

def bathroom_offset(room):
    p=get_psets(room).get('Bathroom_CoordinationFrame',{})
    return np.array([p.get('LocalToProjectXMm',-4179),p.get('LocalToProjectYMm',-139),p.get('LocalToProjectZMm',-100)],float)/1000

def bathroom_target_to_project_matrix_m(room):
    """Return the room-local to project-world transform; translation is SI metres."""
    matrix=np.eye(4,dtype=float)
    matrix[:3,3]=bathroom_offset(room)
    return matrix

def kitchen_y(room):
    return get_psets(room).get('Kitchen_CoordinationFrame',{}).get('InsideWallAProjectYMm',0)/1000

def kitchen_z(room):
    """Project Z of kitchen local rough screed; local height measurements stay unchanged."""
    return get_psets(room).get('Kitchen_CoordinationFrame',{}).get('RoughScreedProjectZMm',0)/1000
