"""Electrical requirements in IFC; explicitly illustrative Blender controls."""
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
    ifcopenshell.api.run("pset.edit_pset", model, pset=pset, properties=props)
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, logger)
    if logger.statements:
        raise ValueError(str(logger.statements))
    model.write(str(path))
    check = ifcopenshell.open(str(path))
    assert before <= {e.GlobalId for e in check.by_type("IfcRoot")}
    return space.GlobalId


def build_bathroom_controls():
    import bpy
    import math
    name = "Bathroom entrance controls - illustrative"
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    def material(name, color):
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color = (*color, 1)
        mat.use_nodes = True
        node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        node.inputs["Base Color"].default_value = (*color, 1)
        node.inputs["Roughness"].default_value = 0.45
        return mat
    white = material("Controls preview ivory", (0.8, 0.82, 0.8))
    dark = material("Controls preview display", (0.035, 0.09, 0.1))
    def link(obj):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)
        obj["Status"] = "ILLUSTRATIVE ONLY - not mounting specifications"
        return obj
    def box(name, loc, size, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        obj = link(bpy.context.object)
        obj.name = name
        obj.dimensions = size
        obj.data.materials.append(mat)
        return obj
    # Read confirmed height and floor datum from IFC; sizes and offsets remain illustrative.
    import ifcopenshell
    import ifcopenshell.util.element
    model = ifcopenshell.open(str(Path(__file__).resolve().parents[1] / "models/house.ifc"))
    space = next(e for e in model.by_type("IfcSpace") if e.Name == "Bathroom")
    props = ifcopenshell.util.element.get_psets(space)
    center_z = (props["Bathroom_Survey"]["FinishedFloorOffsetMm"] + props["Bathroom_EntranceControls"]["MountingCenterHeightMm"]) / 1000
    for i, label in enumerate(("LIGHT", "FAN", "FLOOR")):
        y = 0.25 + i * 0.095
        box("PREVIEW entrance control " + label, (-0.312, y, center_z), (0.024, 0.085, 0.085), white)
        if label == "FLOOR":
            box("PREVIEW thermostat screen", (-0.325, y, center_z + 0.01), (0.003, 0.057, 0.035), dark)
        else:
            box("PREVIEW rocker " + label, (-0.325, y, center_z), (0.004, 0.06, 0.06), white)
        curve = bpy.data.curves.new("Control label", "FONT")
        curve.body = label
        curve.size = 0.016
        curve.align_x = "CENTER"
        obj = bpy.data.objects.new("PREVIEW label " + label, curve)
        collection.objects.link(obj)
        obj.location = (-0.328, y, center_z - 0.07)
        obj.rotation_euler = (math.pi/2, 0, -math.pi/2)
        obj.data.materials.append(dark)
        obj["Status"] = "ILLUSTRATIVE ONLY"
    return collection


def build(data):
    """Build only the schematic entrance controls; other circuits are pending."""
    return build_bathroom_controls()
