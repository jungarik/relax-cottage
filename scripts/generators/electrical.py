"""Electrical requirements in IFC; explicitly illustrative Blender controls."""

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

from pathlib import Path


def record_bathroom_controls(root):
    import ifcopenshell
    import ifcopenshell.api
    import ifcopenshell.util.element
    import ifcopenshell.validate
    root = Path(root)
    path = root / "models/house.ifc"
    model = ifcopenshell.open(str(path))
    assert model.schema == "IFC4"
    space = next(e for e in model.by_type("IfcSpace") if e.Name == "Bathroom")
    before = {e.GlobalId for e in model.by_type("IfcRoot")}
    props = {
        "LightingControlRequired": True,
        "VentilationControlRequired": True,
        "UnderfloorHeatingControlRequired": True,
        "EntranceReference": "Bathroom yard entrance",
        "Side": "left_when_inside_facing_yard_entrance",
        "MountingStatus": "height_confirmed_offset_dimensions_and_devices_pending",
        "MountingCenterHeightMm": 900,
        "HeightReference": "bathroom_finished_floor_to_control_center",
        "PreviewWall": "shared_kitchen_wall_C_bathroom_face",
        "PreviewWallStatus": "proposal_due_to_zero_entrance_corner_pier",
        "VentilationControlStatus": "fan_count_and_independent_channels_pending",
    }
    old = ifcopenshell.util.element.get_psets(space).get("Bathroom_EntranceControls")
    pset = model.by_id(old["id"]) if old else ifcopenshell.api.run("pset.add_pset", model, product=space, name="Bathroom_EntranceControls")
    ifcopenshell.api.run("pset.edit_pset", model, pset=pset, properties={k: v for k, v in props.items() if not old or k not in old})
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, logger)
    if logger.statements:
        raise ValueError(str(logger.statements))
    model.write(str(path))
    check = ifcopenshell.open(str(path))
    assert before <= {e.GlobalId for e in check.by_type("IfcRoot")}
    return space.GlobalId


def build_bathroom_controls():
    """Use current IFC-linked wall D schematic marks."""
    import importlib.util
    script = Path(__file__).resolve().with_name("bathroom_entrance_controls.py")
    spec = importlib.util.spec_from_file_location("bathroom_entrance_controls", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build(script.parents[1])


def build(data):
    """Build only the schematic entrance controls; other circuits are pending."""
    return build_bathroom_controls()
