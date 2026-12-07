"""Model proposed wall outlets and record the pending underfloor connection."""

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

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.validate
import numpy as np
from ifcopenshell.api import geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.shape import get_vertices


def add_countertop_waste(model):
    room = next(o for o in model.by_type("IfcSpace") if o.Name == "Bathroom")
    top = next(o for o in model.by_type("IfcFurniture") if o.Name == "Bathroom countertop")
    x, y, _ = get_local_placement(top.ObjectPlacement)[:3, 3]
    floor = get_local_placement(room.ObjectPlacement)[2, 3]
    context = top.Representation.Representations[0].ContextOfItems
    survey = get_psets(room)["Bathroom_ConstructionSurvey"]
    target = survey["WasteOutletAxisFromBathroomWallCMm"]
    setback = survey["WasteOutletAxisFromWallBMm"]
    assert survey["WasteOutletDiameterMm"] == 50
    assert survey["WasteOutletPurpose"] == "washing_machine_and_washbasin"
    group = pset.add_pset(model, product=room, name="Bathroom_CountertopWasteDesign")
    pset.edit_pset(model, pset=group, properties={
        "Status": "proposed_pending_field_measurement",
        "ConnectionReference": "surveyed_floor_waste_for_washer_and_washbasin",
        "FloorWasteAxisFromBoilerWallMm": target,
        "FloorWasteAxisFromWallBMm": setback,
        "FloorWasteDiameterMm": 50,
        "ProposedGravitySlopePerMille": 30,
        "FloorTieInInvertStatus": "unmeasured",
        "ModuleOrderFromBoilerRoom": "washer_600_then_vanity_1000",
    })
    fixtures = get_psets(room)["Bathroom_FixtureRequirements"]
    pset.edit_pset(model, pset=model.by_id(fixtures["id"]),
                  properties={"UnderCounterOrder": "vanity_1000_then_washer_600_from_toilet"})
    outlets = []
    for use, offset, height in (("Washbasin", 1100, 720), ("Washer", 300, 650)):
        name = f"Bathroom {use.lower()} waste outlet"
        pipe = root.create_entity(model, ifc_class="IfcPipeSegment", name=name)
        spatial.assign_container(model, products=[pipe], relating_structure=room)
        # The short stub marks the wall outlet. Concealed construction is pending.
        profile = model.create_entity("IfcCircleHollowProfileDef", ProfileType="AREA", Radius=27.0, WallThickness=7.0)
        solid = model.create_entity(
            "IfcExtrudedAreaSolid", SweptArea=profile,
            ExtrudedDirection=model.create_entity("IfcDirection", (0., 0., 1.)), Depth=34.)
        rep = model.create_entity(
            "IfcShapeRepresentation", ContextOfItems=context,
            RepresentationIdentifier="Body", RepresentationType="SweptSolid", Items=[solid])
        geometry.assign_representation(model, product=pipe, representation=rep)
        matrix = np.eye(4)
        matrix[:3, :3] = ((1, 0, 0), (0, 0, -1), (0, 1, 0))
        matrix[:3, 3] = np.array([x + offset, y + 634, floor + height]) / 1000
        geometry.edit_object_placement(model, product=pipe, matrix=matrix, is_si=True)
        details = pset.add_pset(model, product=pipe, name="Bathroom_WallWasteOutletDesign")
        pset.edit_pset(model, pset=details, properties={
            "DiameterMm": 40, "AxisAboveFinishedFloorMm": height,
            "AxisFromBoilerWallMm": offset, "Wall": "B",
            "TrapRequired": True, "ConnectionReference": "Bathroom_CountertopWasteDesign",
        })
        settings = ifcopenshell.geom.settings()
        settings.set("use-world-coords", True)
        points = get_vertices(ifcopenshell.geom.create_shape(settings, pipe).geometry)
        assert np.allclose(points.min(0), matrix[:3, 3] - [.027, .034, .027], atol=.0005)
        assert np.allclose(points.max(0), matrix[:3, 3] + [.027, 0, .027], atol=.0005)
        outlets.append((pipe, offset, height))
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, log)
    assert not log.statements, log.statements[:3]
    return outlets, target, setback
