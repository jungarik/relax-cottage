"""Create the initial IFC4 model from the historical kitchen JSON.

Run with Python + IfcOpenShell, or runpy.run_path(..., run_name="__main__")
inside Blender with Bonsai. Existing IFC files are never overwritten.
"""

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

import json
import math
import tempfile
import uuid
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.util.shape
import ifcopenshell.validate
import numpy as np

ROOT = _KITCHEN_PROJECT_ROOT
SOURCE = ROOT / "kitchen_data.json"
TARGET = ROOT / "models" / "house.ifc"


def dimension(value, name, minimum=1):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise ValueError(f"Invalid dimension: {name}={value!r}")
    return value


def validate_source(data):
    if data["units"] != "mm" or data["room"]["dimension_reference"] != "interior_clear":
        raise ValueError("Expected clear interior dimensions in mm")
    room = data["room"]
    w, d, h, t = (dimension(room[k], k) for k in ("width", "depth", "height", "wall_thickness"))
    if [o["id"] for o in data["openings"]] != ["window_left", "door", "window_right"]:
        raise ValueError("Unexpected opening order")
    end = 0
    for o in data["openings"]:
        x = dimension(o["offset_from_left"], "opening X", 0)
        z = dimension(o.get("sill_height", 0), "opening Z", 0)
        width = dimension(o["width"], "opening width")
        height = dimension(o["height"], "opening height")
        expected_type = "door" if o["id"] == "door" else "window"
        if o["type"] != expected_type or o["wall"] != "A" or x < end or x + width > w or z + height > h:
            raise ValueError(f"Invalid opening: {o['id']}")
        end = x + width
    p = next(item for item in data["furniture"] if item["id"] == "peninsula")
    length = dimension(p["length"], "peninsula length")
    width = dimension(p["width"], "peninsula width")
    dimension(p["height"], "countertop height")
    if (length != p["attachment"]["projection_from_wall"]
            or width != p["attachment"]["attached_edge_length"]
            or p["attachment"]["wall"] != "B"
            or d - length != p["clearance_to_wall_A"]):
        raise ValueError("Inconsistent peninsula dimensions")
    cursor = 0
    for module in p["working_modules"]:
        if module["offset_from_wall_B"] != cursor:
            raise ValueError("Non-contiguous peninsula module")
        cursor += dimension(module["length_along_peninsula"], module["id"])
    if cursor != length:
        raise ValueError("Peninsula modules do not fill its length")
    return w, d, h, t


def flatten(value, prefix="Data"):
    """Retain individual agreed values and list order in typed IFC properties."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, f"{prefix}.{key}" if prefix else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from flatten(item, f"{prefix}.{index + 1}")
    elif value is not None:
        yield prefix, value


def build(data):
    w, d, h, t = validate_source(data)
    model = ifcopenshell.api.project.create_file(version="IFC4")

    def entity(kind, key):
        product = ifcopenshell.api.root.create_entity(model, ifc_class=kind, name=key)
        product.GlobalId = ifcopenshell.guid.compress(uuid.uuid5(
            uuid.NAMESPACE_URL, f"urn:kitchen-bootstrap:{kind}:{key}").hex)
        return product

    def properties(product, name, values):
        pset = ifcopenshell.api.pset.add_pset(model, product=product, name=name)
        ifcopenshell.api.pset.edit_pset(model, pset=pset, properties=dict(flatten(values)))

    project = entity("IfcProject", "House BIM")
    unit = ifcopenshell.api.unit.add_si_unit(model, unit_type="LENGTHUNIT", prefix="MILLI")
    ifcopenshell.api.unit.assign_unit(model, units=[unit])
    site = entity("IfcSite", "Site")
    building = entity("IfcBuilding", "Detached summer kitchen")
    storey = entity("IfcBuildingStorey", "Kitchen level")
    space = entity("IfcSpace", "Kitchen")
    for parent, child in zip((project, site, building, storey), (site, building, storey, space)):
        ifcopenshell.api.aggregate.assign_object(model, products=[child], relating_object=parent)
    model_context = ifcopenshell.api.context.add_context(model, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        model, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model_context)

    def place(product, x, y, z):
        matrix = np.eye(4)
        matrix[:3, 3] = np.array([x, y, z]) / 1000
        ifcopenshell.api.geometry.edit_object_placement(model, product=product, matrix=matrix, is_si=True)

    def box(product, origin, size):
        length, depth, height = (value / 1000 for value in size)
        rep = ifcopenshell.api.geometry.add_wall_representation(
            model, context=body, length=length, thickness=depth, height=height)
        ifcopenshell.api.geometry.assign_representation(model, product=product, representation=rep)
        place(product, *origin)

    def contain(product, container=storey):
        ifcopenshell.api.spatial.assign_container(model, products=[product], relating_structure=container)

    box(space, (0, 0, 0), (w, d, h))
    properties(space, "Kitchen_Survey", {
        "Units": "mm", "Room": data["room"], "Axes": data["coordinate_system"], "Use": data["project"],
        "FloorReferenceZ": 0, "CeilingReferenceZ": h})
    walls = {}
    for key, origin, size in (
        ("A", (0, -t, 0), (w, t, h)),
        ("B", (0, d, 0), (w, t, h)),
        ("C", (-t, -t, 0), (t, d + 2*t, h)),
        ("D", (w, -t, 0), (t, d + 2*t, h)),
    ):
        wall = walls[key] = entity("IfcWall", key)
        contain(wall)
        box(wall, origin, size)
        properties(wall, "Kitchen_WallReference", data["walls"][key])
    for o in data["openings"]:
        opening = entity("IfcOpeningElement", o["id"] + "_opening")
        # Extend the void through both faces by 1 mm for robust subtraction.
        box(opening, (o["offset_from_left"], -t - 1, o.get("sill_height", 0)),
            (o["width"], t + 2, o["height"]))
        ifcopenshell.api.feature.add_feature(model, feature=opening, element=walls["A"])
        filling = entity("IfcDoor" if o["type"] == "door" else "IfcWindow", o["id"])
        contain(filling)
        ifcopenshell.api.feature.add_filling(model, opening=opening, element=filling)
        place(filling, o["offset_from_left"], 0, o.get("sill_height", 0))
        properties(opening, "Kitchen_OpeningSurvey", o)

    for item in data["furniture"]:
        element = entity("IfcFurniture", item["id"])
        contain(element, space)
        properties(element, "Kitchen_FurnitureRequirements", {
            k: v for k, v in item.items() if k != "placement_rule"})
    # Appliances are requirements until actual sizes and mounting coordinates are selected.
    properties(space, "Kitchen_ApplianceRequirements", {
        "Items": {item["id"]: item for item in data["appliances"]}})
    return model


def verify(path, data):
    model = ifcopenshell.open(str(path))
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(path), logger, express_rules=True)
    if logger.statements:
        raise ValueError(f"IFC validation errors: {logger.statements[:5]}")
    if model.schema != "IFC4":
        raise ValueError("Expected IFC4")
    w, d, h, t = validate_source(data)
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    room = model.by_type("IfcSpace")[0]
    wall = next(item for item in model.by_type("IfcWall") if item.Name == "A")
    volume = ifcopenshell.util.shape.get_volume(ifcopenshell.geom.create_shape(settings, wall).geometry)
    expected = (w*h - sum(o["width"]*o["height"] for o in data["openings"])) * t / 1e9
    if not math.isclose(volume, expected, abs_tol=1e-6):
        raise ValueError(f"Wall A net volume mismatch: {volume} != {expected}")
    room_geometry = ifcopenshell.geom.create_shape(settings, room)
    room_min, room_max = ifcopenshell.util.shape.get_bbox(ifcopenshell.util.shape.get_vertices(room_geometry.geometry))
    if not np.allclose(room_min, [0, 0, 0]) or not np.allclose(room_max, np.array([w,d,h])/1000):
        raise ValueError("Room bounding box mismatch")
    for source in data["openings"]:
        opening = next(item for item in model.by_type("IfcOpeningElement") if item.Name == source["id"] + "_opening")
        if opening.VoidsElements[0].RelatingBuildingElement != wall or opening.HasFillings[0].RelatedBuildingElement.Name != source["id"]:
            raise ValueError("Broken opening or filling relationship")
        shape = ifcopenshell.geom.create_shape(settings, opening)
        low, high = ifcopenshell.util.shape.get_bbox(ifcopenshell.util.shape.get_vertices(shape.geometry))
        x, z = source["offset_from_left"], source.get("sill_height", 0)
        if not np.allclose(low, np.array([x,-t-1,z])/1000) or not np.allclose(high, np.array([x+source["width"],1,z+source["height"]])/1000):
            raise ValueError(f"Opening bounding box mismatch: {source['id']}")
    from ifcopenshell.util.element import get_pset
    for item in data["furniture"]:
        product = next(e for e in model.by_type("IfcFurniture") if e.Name == item["id"])
        props = get_pset(product, "Kitchen_FurnitureRequirements")
        if product.Representation or any(props.get(k) != v for k,v in flatten(item) if k != "Data.placement_rule"):
            raise ValueError(f"Furniture requirements mismatch: {item['id']}")
    props = get_pset(room, "Kitchen_ApplianceRequirements")
    requirements = {"Items": {item["id"]: item for item in data["appliances"]}}
    if any(props.get(k) != v for k,v in flatten(requirements)):
        raise ValueError("Appliance requirements mismatch")
    print(f"Verified IFC4 schema and EXPRESS rules, {len(model.by_type('IfcWall'))} walls, "
          f"{len(model.by_type('IfcOpeningElement'))} openings, room bounds and furniture/appliance properties")


def main():
    if TARGET.exists():
        raise FileExistsError(f"Preserving existing IFC: {TARGET}")
    data = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    model = build(data)
    with tempfile.TemporaryDirectory(dir=TARGET.parent) as directory:
        candidate = Path(directory) / TARGET.name
        model.write(str(candidate))
        verify(candidate, data)
        # A hard link publishes the verified file without overwriting a concurrent edit.
        TARGET.hardlink_to(candidate)
    print(f"Published verified IFC: {TARGET}")


if __name__ == "__main__":
    main()
