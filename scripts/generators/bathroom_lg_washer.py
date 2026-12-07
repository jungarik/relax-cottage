"""Replace the bathroom washer placeholder with the selected LG F0J5NN4W."""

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
from ifcopenshell.api import geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets
from mathutils import Vector
import numpy as np


PRODUCT_NAME = "LG F0J5NN4W washing machine"
PRODUCT_TAG = "BATHROOM-WASHER-LG-F0J5NN4W"
SPEC_PSET = "Bathroom_WasherSpecification"
LOCAL_MIN_M = np.array((-.070, 1.570, .120), dtype=float)
DIMENSIONS_M = np.array((.600, .450, .850), dtype=float)


def _box_mesh(dimensions):
    x, y, z = dimensions
    vertices = [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0),
                (0, 0, z), (x, 0, z), (x, y, z), (0, y, z)]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vertices, faces


def _remove_object(obj):
    data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if data and data.users == 0:
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)


def build(project):
    project = Path(project)
    import two_scene_workspace
    two_scene_workspace.restore_sources(project)

    model_path = project / "models/house.ifc"
    model = ifcopenshell.open(str(model_path))
    room = next(e for e in model.by_type("IfcSpace") if e.Name == "Bathroom")
    frame = get_psets(room).get("Bathroom_CoordinationFrame", {})
    project_offset = np.array((frame.get("LocalToProjectXMm", -4179),
                               frame.get("LocalToProjectYMm", -246),
                               frame.get("LocalToProjectZMm", -100)), dtype=float) / 1000
    context = next(c for c in model.by_type("IfcGeometricRepresentationSubContext")
                   if c.ContextIdentifier == "Body")

    appliances = [e for e in model.by_type("IfcElectricAppliance")
                  if e.Tag == PRODUCT_TAG or e.Name == PRODUCT_NAME]
    product = appliances[0] if appliances else root.create_entity(
        model, ifc_class="IfcElectricAppliance", predefined_type="USERDEFINED",
        name=PRODUCT_NAME)
    for duplicate in appliances[1:]:
        model.remove(duplicate)
    product.Name = PRODUCT_NAME
    product.Tag = PRODUCT_TAG
    product.ObjectType = "Washing machine"
    product.PredefinedType = "USERDEFINED"
    spatial.assign_container(model, products=[product], relating_structure=room)

    if product.Representation:
        for old_rep in list(product.Representation.Representations):
            geometry.unassign_representation(model, product=product, representation=old_rep)
            geometry.remove_representation(model, representation=old_rep)
    vertices, faces = _box_mesh(DIMENSIONS_M)
    representation = geometry.add_mesh_representation(
        model, context=context, vertices=[vertices], faces=[faces])
    geometry.assign_representation(model, product=product, representation=representation)
    placement = np.eye(4)
    placement[:3, 3] = project_offset + LOCAL_MIN_M
    geometry.edit_object_placement(model, product=product, matrix=placement, is_si=True)

    existing_pset = get_psets(product, should_inherit=False).get(SPEC_PSET)
    group = model.by_id(existing_pset["id"]) if existing_pset else pset.add_pset(
        model, product=product, name=SPEC_PSET)
    pset.edit_pset(model, pset=group, properties={
        "Manufacturer": "LG",
        "Model": "F0J5NN4W",
        "OverallWidthMm": 600,
        "OverallDepthMm": 450,
        "OverallHeightMm": 850,
        "InstallationClearanceLeftMm": 10,
        "InstallationClearanceRightMm": 10,
        "VerticalOverlapWithCountertopMm": 10,
        "PositionFitStatus": "Current exact-height envelope intersects modeled countertop slab by 10 mm",
        "GeometryStatus": "Exact overall envelope; internal product geometry illustrative",
    })

    scene = bpy.data.scenes["Bathroom - finish design"]
    body = (scene.objects.get("LG F0J5NN4W | washing machine")
            or scene.objects.get("LG F0J5NN4W washing machine")
            or scene.objects.get("Washer illustrative body"))
    if body is None:
        raise RuntimeError("Bathroom finish design has no washer source to replace")

    x0, y0, z0 = LOCAL_MIN_M
    dx, dy, dz = DIMENSIONS_M
    # Front details project 61 mm beyond the cabinet body, keeping the union
    # of body and display pieces within the exact 600 x 450 x 850 mm envelope.
    body_front = y0 + .061
    body_back = y0 + dy
    body_vertices, body_faces = _box_mesh((dx, body_back - body_front, dz))
    body_vertices = [(x + x0, y + body_front, z + z0)
                     for x, y, z in body_vertices]
    new_mesh = bpy.data.meshes.new(PRODUCT_NAME)
    new_mesh.from_pydata(body_vertices, [], body_faces)
    new_mesh.update()
    old_mesh = body.data
    material = next((m for m in old_mesh.materials if m), None) if old_mesh else None
    if material:
        new_mesh.materials.append(material)
    body.data = new_mesh
    body.name = "LG F0J5NN4W | washing machine"
    if old_mesh and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)

    detail_names = (
        "LG F0J5NN4W | control fascia", "LG F0J5NN4W | dial",
        "LG F0J5NN4W | display", "LG F0J5NN4W | door outer",
        "LG F0J5NN4W | door seal", "LG F0J5NN4W | door glass",
    )
    legacy_detail_names = (
        "Washer control fascia", "Washer dial", "Washer display",
        "Washer door outer", "Washer door seal", "Washer door glass",
    )
    for new_name, old_name in zip(detail_names, legacy_detail_names):
        detail = scene.objects.get(new_name) or scene.objects.get(old_name)
        if detail is None:
            continue
        detail.name = new_name
        target_min_y = {
            "LG F0J5NN4W | control fascia": 1.618,
            "LG F0J5NN4W | dial": 1.598,
            "LG F0J5NN4W | display": 1.606,
            "LG F0J5NN4W | door outer": 1.5935,
            "LG F0J5NN4W | door seal": 1.5795,
            "LG F0J5NN4W | door glass": 1.570,
        }[new_name]
        mesh_min_y = min(v[1] for v in detail.bound_box)
        detail.location.y = target_min_y - mesh_min_y

    # Delete the old dimension-only washer bay boxes from all authoring sources.
    for obj in list(bpy.data.objects):
        if obj.name in ("PREVIEW Bathroom washer bay",
                        "PREVIEW Bathroom washer bay.001",
                        "Washer bay · 600 nominal"):
            _remove_object(obj)

    product_gid = product.GlobalId
    product_objects = [body] + [scene.objects.get(name) for name in detail_names]
    product_objects = [obj for obj in product_objects if obj is not None]
    for obj in product_objects:
        obj["IFC GlobalId"] = product_gid
        obj["EngineeringRoom"] = "Bathroom"
        obj["EngineeringCategory"] = "Equipment"
        obj["Manufacturer"] = "LG"
        obj["Model"] = "F0J5NN4W"
        obj["OverallWidthMm"] = 600
        obj["OverallDepthMm"] = 450
        obj["OverallHeightMm"] = 850

    # The same authoritative washer components feed both bathroom source views.
    source_collection = bpy.data.collections.get("Bathroom | LG washer source")
    if source_collection is None:
        source_collection = bpy.data.collections.new("Bathroom | LG washer source")
    for scene_name in ("Bathroom - rough survey", "Bathroom - finish design"):
        source_scene = bpy.data.scenes[scene_name]
        if not source_scene.collection.children.get(source_collection.name):
            source_scene.collection.children.link(source_collection)
    for obj in product_objects:
        if not source_collection.objects.get(obj.name):
            source_collection.objects.link(obj)

    product_mesh_bounds = []
    for obj in product_objects:
        if obj is None:
            continue
        rotation = obj.rotation_euler.to_matrix()
        for corner in obj.bound_box:
            scaled = Vector((corner[0] * obj.scale.x,
                             corner[1] * obj.scale.y,
                             corner[2] * obj.scale.z))
            product_mesh_bounds.append(obj.location + rotation @ scaled)
    source_min = np.array([min(v[i] for v in product_mesh_bounds) for i in range(3)])
    source_max = np.array([max(v[i] for v in product_mesh_bounds) for i in range(3)])
    assert np.allclose(source_max - source_min, DIMENSIONS_M, atol=1e-6), (
        source_min, source_max, source_max - source_min)
    assert np.allclose(source_min, LOCAL_MIN_M, atol=1e-6), (source_min, LOCAL_MIN_M)

    model.write(str(model_path))
    result = {
        "GlobalId": product_gid,
        "name": PRODUCT_NAME,
        "manufacturer": "LG",
        "model": "F0J5NN4W",
        "dimensions_mm": {"width": 600, "depth": 450, "height": 850},
        "installation_clearance_mm": {"left": 10, "right": 10},
        "local_min_mm": (LOCAL_MIN_M * 1000).astype(int).tolist(),
        "project_min_mm": np.rint((project_offset + LOCAL_MIN_M) * 1000).astype(int).tolist(),
    }
    output = project / "exports/bathroom_lg_washer.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(__import__("json").dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    return result
