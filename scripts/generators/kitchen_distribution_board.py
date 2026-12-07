"""Coordinate an illustrative 36-module board above the kitchen refrigerator."""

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

import bpy
import ifcopenshell
import ifcopenshell.geom
import numpy as np
from ifcopenshell.api import aggregate, geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets

BOARD_TAG = "K-DB-01"


def build(project):
    project = Path(project)
    path = project / "models/house.ifc"
    model = ifcopenshell.open(str(path))
    room = next(e for e in model.by_type("IfcSpace") if e.Name == "Kitchen")
    survey = get_psets(room)["Kitchen_ConstructionSurvey"]
    wall = model.by_guid(survey["SharedWallCGlobalId"])
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    shape = ifcopenshell.geom.create_shape(settings, wall)
    wall_x = round(max(shape.geometry.verts[::3]), 6)
    ceiling = round(max(shape.geometry.verts[2::3]), 6)
    from room_coordination import kitchen_y, kitchen_z
    floor = kitchen_z(room) + get_psets(room)["Kitchen_FloorBuildUp"]["FinishedFloorAboveRoughScreedMm"] / 1000
    fridge_width, fridge_height, fridge_depth = .596, 2.040, .630
    near = kitchen_y(room) + .002
    far = near + fridge_width
    fridge_top = round(floor + fridge_height, 6)
    width, height, depth = .300, .470, .099
    origin = (wall_x, round((near + far - width) / 2, 6), fridge_top + .050)
    assert origin[2] + height < ceiling
    assert near < origin[1] < origin[1] + width < far

    context = next(c for c in model.by_type("IfcGeometricRepresentationSubContext")
                   if c.ContextIdentifier == "Body")
    collection = bpy.data.collections["SOURCE | House - kitchen bathroom boiler room"]
    import two_scene_workspace
    two_scene_workspace.restore_sources(project)
    overview = bpy.data.scenes["House - kitchen bathroom boiler room"]
    existing = {e.Tag: e for e in model.by_type("IfcDistributionElement") if e.Tag}

    def part(tag, name, ifc_class, predefined, position, boxes, colour, category="Services"):
        product = existing.get(tag)
        if product is None:
            product = root.create_entity(model, ifc_class=ifc_class,
                                         predefined_type=predefined, name=name)
            product.Tag = tag
        vertices, faces = [], []
        for x, y, z, dx, dy, dz in boxes:
            start = len(vertices)
            vertices.extend([(x,y,z), (x+dx,y,z), (x+dx,y+dy,z), (x,y+dy,z),
                             (x,y,z+dz), (x+dx,y,z+dz), (x+dx,y+dy,z+dz), (x,y+dy,z+dz)])
            faces.extend(tuple(start+i for i in face) for face in
                         [(3,2,1,0), (4,5,6,7), (0,1,5,4),
                          (1,2,6,5), (2,3,7,6), (3,0,4,7)])
        if product.Representation:
            for old in list(product.Representation.Representations):
                geometry.unassign_representation(model, product=product, representation=old)
                geometry.remove_representation(model, representation=old)
        rep = geometry.add_mesh_representation(model, context=context,
                                               vertices=[vertices], faces=[faces])
        geometry.assign_representation(model, product=product, representation=rep)
        placement = np.eye(4)
        placement[:3, 3] = position
        geometry.edit_object_placement(model, product=product, matrix=placement, is_si=True)

        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        material = bpy.data.materials.get(ifc_class) or bpy.data.materials.new(ifc_class)
        material.diffuse_color = (*colour, 1)
        mesh.materials.append(material)
        obj = bpy.data.objects.get(name)
        if obj is None:
            obj = bpy.data.objects.new(name, mesh)
            collection.objects.link(obj)
        else:
            old_mesh = obj.data
            obj.data = mesh
            if not old_mesh.users:
                bpy.data.meshes.remove(old_mesh)
        if obj.name not in overview.objects:
            overview.collection.objects.link(obj)
        obj.location = position
        obj["IFC GlobalId"] = product.GlobalId
        obj["EngineeringRoom"] = "Kitchen"
        obj["EngineeringCategory"] = category
        if category == "Services":
            obj["ElectricalBoardTag"] = BOARD_TAG
            obj["ElectricalPartTag"] = tag
        return product

    def properties(product, values):
        key = "Kitchen_DistributionBoardLayout"
        current = get_psets(product, should_inherit=False).get(key)
        group = model.by_id(current["id"]) if current else pset.add_pset(model, product=product, name=key)
        pset.edit_pset(model, pset=group, properties=values)

    refrigerator = part(
        "K-FR-01", "V01 freestanding two-compartment refrigerator",
        "IfcElectricAppliance", "REFRIGERATOR", (wall_x + .100, near, floor),
        [(0,0,0,fridge_depth-.040,fridge_width,fridge_height),
         (fridge_depth-.040,0,0,.040,fridge_width,.699),
         (fridge_depth-.040,0,.704,.040,fridge_width,fridge_height-.704)],
        (.65,.69,.72), category="Equipment")
    spatial.assign_container(model, products=[refrigerator], relating_structure=room)
    requirements = model.by_id(get_psets(room)["Kitchen_ApplianceRequirements"]["id"])
    pset.edit_pset(model, pset=requirements, properties={
        "Data.Items.refrigerator.installation": "freestanding",
        "Data.Items.refrigerator.location": "wall_C_near_wall_A",
        "Data.Items.refrigerator.CompartmentCount": 2,
        "Data.Items.refrigerator.HeightMm": 2040,
        "Data.Items.refrigerator.IllustrativeWidthMm": 596,
        "Data.Items.refrigerator.IllustrativeDepthMm": 630,
    })
    legacy = ("V01 built-in refrigerator", "PREVIEW_C_fridge",
              "PREVIEW_front_fridge_freezer", "PREVIEW_front_fridge_fridge",
              "PREVIEW_OPENING_ENVELOPE_fridge")
    for name in legacy:
        obj = bpy.data.objects.get(name)
        if obj is not None:
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh and not mesh.users:
                bpy.data.meshes.remove(mesh)

    rim = .008
    box = [(0,0,0,.008,width,height),
           (.008,0,0,depth-.008,rim,height),
           (.008,width-rim,0,depth-.008,rim,height),
           (.008,rim,0,depth-.008,width-2*rim,rim),
           (.008,rim,height-rim,depth-.008,width-2*rim,rim)]
    pitch = .018
    first_slot = (width - 12*pitch) / 2
    rows = (.363, .235, .107)
    box.extend((.008, first_slot, z-.008, .015, 12*pitch, .016) for z in rows)
    board = part(BOARD_TAG, "Kitchen distribution board K-DB-01",
                 "IfcElectricDistributionBoard", "DISTRIBUTIONBOARD",
                 origin, box, (.40,.48,.55))
    spatial.assign_container(model, products=[board], relating_structure=room)
    properties(board, {"Rows": 3, "ModulesPerRow": 12, "TotalModules": 36,
                       "IllustrativeBreakers": 18, "SpareModules": 18,
                       "MountingWallGlobalId": wall.GlobalId,
                       "Mounting": "proposed surface-mounted envelope",
                       "ConnectionStatus": "Open; incoming supply and all outgoing connections unassigned",
                       "HeightMm": 470, "WidthMm": 300, "DepthMm": 99,
                       "ModelStatus": "User envelope; manufacturer, cover, ratings and final access pending"})
    breakers = []
    for row, z in enumerate(rows, 1):
        for slot in range(1, 7):
            tag = f"{BOARD_TAG}-R{row}-{slot:02d}"
            position = (origin[0]+.023, origin[1]+first_slot+(slot-1)*pitch+.001,
                        origin[2]+z-.023)
            breaker = part(tag, f"Kitchen breaker {tag}", "IfcProtectiveDevice", "CIRCUITBREAKER",
                           position, [(0,0,0,.049,.016,.046), (.049,.003,.018,.010,.010,.010)],
                           (.86,.90,.93))
            properties(breaker, {"Row": row, "Module": slot, "ModuleWidth": 1,
                                 "ConnectionStatus": "Open; circuit, terminals and rating unassigned"})
            breakers.append(breaker)
    aggregate.assign_object(model, products=breakers, relating_object=board)
    temporary = path.with_name("house.kitchen-board.tmp.ifc")
    model.write(str(temporary))
    temporary.replace(path)
    return board.GlobalId
