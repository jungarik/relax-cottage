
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
import os
import tempfile
from pathlib import Path

import ifcopenshell as ifc
from ifcopenshell.api import aggregate, feature, geometry, pset, root, spatial
from ifcopenshell.util import shape
import ifcopenshell.geom
import ifcopenshell.validate
import numpy as np

ROOT = _KITCHEN_PROJECT_ROOT
TARGET = ROOT / "models" / "house.ifc"


def bounds(model, product):
    settings = ifc.geom.settings()
    settings.set("use-world-coords", True)
    result = ifc.geom.create_shape(settings, product)
    return shape.get_bbox(shape.get_vertices(result.geometry) * 1000)


def add_bathroom(data):
    model = ifc.open(str(TARGET))
    if model.schema != "IFC4" or any(s.Name == "Bathroom" for s in model.by_type("IfcSpace")):
        raise ValueError("Expected IFC4 without an existing Bathroom space")
    r, a, e = (data[k] for k in ("room", "adjacency", "entrance"))
    if (data["units"], r["dimension_reference"], a["kitchen_wall"],
            e["wall"], e["offset_reference"], e["access_from"]) != (
            "mm", "interior_clear", "C", "A", "right_inside_corner_next_to_kitchen", "outdoor_yard"):
        raise ValueError("Unexpected survey convention")
    length, depth, h, z, t = (r[k] for k in (
        "length_along_kitchen_wall_C", "depth_away_from_kitchen_wall_C",
        "height_from_finished_floor", "finished_floor_offset_from_kitchen", "exterior_wall_thickness"))
    y = a["offset_from_kitchen_corner_A_C_along_positive_Y"]
    offset, width, door_height = (e[k] for k in ("offset", "width", "height"))
    if not all(type(v) in (int, float) and math.isfinite(v)
               for v in (length, depth, h, z, t, y, offset, width, door_height)):
        raise ValueError("Bathroom measurements are incomplete or invalid")
    if min(length, depth, h, t, width, door_height) <= 0 or offset < 0 or offset + width > depth or door_height > h:
        raise ValueError("Invalid bathroom or entrance dimensions")
    shared = next(w for w in model.by_type("IfcWall") if w.Name == "C")
    low, high = bounds(model, shared)
    x1 = round(float(low[0]), 6)
    x0 = x1 - depth
    # Check both the interior overlap and the full thickness of the end walls.
    if y-t < low[1]-1e-5 or y+length+t > high[1]+1e-5 or z < low[2]-1e-5 or z+h > high[2]+1e-5:
        raise ValueError("Bathroom envelope extends beyond the shared wall")
    storey, = model.by_type("IfcBuildingStorey")
    body, = [c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body"]

    def product(kind, name):
        return root.create_entity(model, ifc_class=kind, name=name)

    def place(item, origin):
        matrix = np.eye(4)
        matrix[:3, 3] = np.array(origin)/1000
        geometry.edit_object_placement(model, product=item, matrix=matrix, is_si=True)

    def box(item, origin, size):
        dx, dy, dz = (v/1000 for v in size)
        rep = geometry.add_wall_representation(model, context=body, length=dx, thickness=dy, height=dz)
        geometry.assign_representation(model, product=item, representation=rep)
        place(item, origin)

    def props(item, name, values):
        group = pset.add_pset(model, product=item, name=name)
        pset.edit_pset(model, pset=group, properties=values)

    room = product("IfcSpace", "Bathroom")
    aggregate.assign_object(model, products=[room], relating_object=storey)
    box(room, (x0,y,z), (depth,length,h))
    props(room, "Bathroom_Survey", {
        "InteriorDepthMm": depth, "LengthAlongSharedWallMm": length, "ClearHeightMm": h,
        "FinishedFloorOffsetMm": z, "SharedWallGlobalId": shared.GlobalId,
        "OffsetAlongKitchenWallMm": y, "ExteriorWallThicknessMm": t})
    walls = {}
    for label, origin, size in (
        ("A", (x0,y-t,z), (depth,t,h)),
        ("B", (x0,y+length,z), (depth,t,h)),
        ("Exterior side", (x0-t,y-t,z), (t,length+2*t,h)),
    ):
        wall = walls[label] = product("IfcWall", "Bathroom Wall " + label)
        spatial.assign_container(model, products=[wall], relating_structure=storey)
        box(wall, origin, size)
    door_x = x1 - offset - width
    opening = product("IfcOpeningElement", "Bathroom entrance opening")
    box(opening, (door_x,y-t-1,z), (width,t+2,door_height))
    feature.add_feature(model, feature=opening, element=walls["A"])
    door = product("IfcDoor", "Bathroom yard entrance")
    spatial.assign_container(model, products=[door], relating_structure=storey)
    feature.add_filling(model, opening=opening, element=door)
    place(door, (door_x,y,z))
    props(opening, "Bathroom_EntranceSurvey", {
        "WidthMm": width, "HeightMm": door_height, "OffsetMm": offset,
        "OffsetReference": e["offset_reference"], "AccessFrom": e["access_from"]})
    if e.get("swing") is not None:
        props(door, "Bathroom_DoorSurvey", {"Swing": e["swing"]})

    with tempfile.TemporaryDirectory(dir=TARGET.parent) as folder:
        candidate = Path(folder)/TARGET.name
        model.write(str(candidate))
        log = ifc.validate.json_logger()
        ifc.validate.validate(str(candidate), log, express_rules=True)
        if log.statements:
            raise ValueError(log.statements[:4])
        reloaded = ifc.open(str(candidate))
        for item, expected in (
            (room, [(x0,y,z),(x1,y+length,z+h)]),
            (opening, [(door_x,y-t-1,z),(door_x+width,y+1,z+door_height)]),
        ):
            if not np.allclose(bounds(reloaded,reloaded.by_guid(item.GlobalId)), expected, atol=1e-5, rtol=0):
                raise ValueError(f"Incorrect dimensions after IFC reload: {item.Name}")
        wall = reloaded.by_guid(walls["A"].GlobalId)
        settings = ifc.geom.settings()
        net = ifc.geom.create_shape(settings, wall)
        expected = (depth*h-width*door_height)*t/1e9
        if not math.isclose(shape.get_volume(net.geometry), expected, abs_tol=1e-6):
            raise ValueError("Bathroom wall opening did not cut correctly")
        os.replace(candidate, TARGET)
    print(f"Verified IFC4 bathroom; door X={door_x:g}..{door_x+width:g}, Z={z:g}..{z+door_height:g} mm.")


if __name__ == "__main__":
    add_bathroom(json.loads((ROOT/"bathroom_data.json").read_text(encoding="utf-8-sig")))
