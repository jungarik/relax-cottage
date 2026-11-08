"""Build a rough-screed survey preview in the existing Blender file."""

import json
from pathlib import Path

import bpy
import ifcopenshell
from ifcopenshell.util.element import get_psets
from mathutils import Vector


def build(root):
    model = ifcopenshell.open(str(Path(root) / "models/house.ifc"))
    bathroom = next(space for space in model.by_type("IfcSpace") if space.Name == "Bathroom")
    props = get_psets(bathroom)
    survey = json.loads((Path(root) / "bathroom_data.json").read_text(encoding="utf-8-sig"))["construction_survey"]
    reference = props["Bathroom_Survey"]
    width = reference["InteriorDepthMm"] / 1000
    plan = survey["wall_A_to_wall_B_plan"]
    depth = plan["from_projection_to_boiler_room"]["clear_distance_mm"] / 1000
    near = plan["near_yard_door_projection"]
    step = depth - near["clear_distance_mm"] / 1000
    run = near["length_along_wall_A_mm"] / 1000
    entrance = survey["wall_A_yard_entrance"]
    opening = entrance["rough_opening_width_mm"] / 1000
    head = entrance["opening_head_height_from_rough_screed_mm"] / 1000
    frame_y = depth - entrance["door_frame_to_wall_B_mm"] / 1000
    a_min, a_max, b_min, b_max = (
        survey[f"wall_{wall}_height"][f"{bound}_mm"] / 1000
        for wall in ("A", "B") for bound in ("min", "max")
    )
    if not (0 < opening < opening + run < width and 0 < step < depth
            and 0 < head < a_min <= a_max and 0 < b_min <= b_max):
        raise ValueError("Invalid bathroom survey dimensions")
    # Use the existing corner placement as a reference. The measured station of
    # the projection is unknown, so show it next to the opening toward the boiler room.
    jamb = width - opening
    shoulder = jamb - run

    name = "Bathroom - rough survey"
    scene = bpy.data.scenes.get(name) or bpy.data.scenes.new(name)
    collection = next((c for c in scene.collection.children if c.get("RoughSurvey")), None)
    if collection is None:
        collection = bpy.data.collections.new("Bathroom rough survey geometry")
        collection["RoughSurvey"] = True
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    def surface(label, points, color):
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(points, [], [tuple(range(len(points)))])
        mesh.update()
        obj = bpy.data.objects.new(label, mesh)
        obj.color = (*color, 1)
        collection.objects.link(obj)

    concrete = (0.45, 0.43, 0.39)
    masonry = (0.64, 0.57, 0.48)
    orange = (0.92, 0.40, 0.13)
    surface("Rough screed - local Z0", [(0, 0, 0), (shoulder, 0, 0), (shoulder, step, 0), (jamb, step, 0),
                                                   (jamb, 0, 0), (width, 0, 0), (width, depth, 0), (0, depth, 0)], concrete)
    surface("Wall B - cutaway surface", [(0, depth, 0), (width, depth, 0), (width, depth, b_min), (0, depth, b_min)], masonry)
    surface("Side wall - illustrative slope", [(0, 0, 0), (0, depth, 0), (0, depth, b_min), (0, 0, a_min)], masonry)
    for wall, y, low, high in (("A", 0, a_min, a_max), ("B", depth, b_min, b_max)):
        surface(f"Wall {wall} survey range {low*1000:.0f}-{high*1000:.0f} mm",
                [(0, y, low), (width, y, low), (width, y, high), (0, y, high)], orange)
    def outline(label, points):
        curve = bpy.data.curves.new(label, "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.005
        spline = curve.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for point, xyz in zip(spline.points, points):
            point.co = (*xyz, 1)
        obj = bpy.data.objects.new(label, curve)
        obj.color = (*orange, 1)
        collection.objects.link(obj)

    outline("A projection: 285 mm long, A-B 2093 mm",
            [(shoulder, 0, 0), (shoulder, step, 0), (jamb, step, 0), (jamb, 0, 0)])
    outline("Rough doorway: 966 mm wide, head 2167 mm",
            [(jamb, 0, 0), (jamb, 0, head), (width, 0, head), (width, 0, 0)])
    outline("Door frame datum: 2253 mm to wall B", [(jamb, frame_y, 0), (width, frame_y, 0)])
    scene["DoorFrameReference"] = "2253 mm from measured frame datum to B; line only, frame profile unknown"
    scene["ProjectionPlacement"] = "Schematic station beside yard opening toward boiler room"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene["Datum"] = "Local rough screed Z=0; elevation relative to kitchen unknown"
    scene["Footprint"] = "2139 mm A-B, locally 2093 mm. 4000 mm along A is the finished-model reference pending rough measurement."
    scene["Ceiling"] = "Orange strips show measured ranges. Side slope is schematic; sample positions unknown."
    bpy.context.window.scene = scene
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.type = "SOLID"
            space.shading.color_type = "OBJECT"
            space.region_3d.view_location = (width / 2, depth / 2, 1.15)
            space.region_3d.view_distance = 6.4
            space.region_3d.view_rotation = Vector((3, -6, 3)).to_track_quat("Z", "Y")
            space.region_3d.view_perspective = "ORTHO"
    return scene
