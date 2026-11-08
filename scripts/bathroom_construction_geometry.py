"""Build a rough-screed survey preview in the existing Blender file."""

from pathlib import Path

import bpy
import ifcopenshell
from ifcopenshell.util.element import get_psets
from mathutils import Vector


def build(root):
    model = ifcopenshell.open(str(Path(root) / "models/house.ifc"))
    bathroom = next(space for space in model.by_type("IfcSpace") if space.Name == "Bathroom")
    props = get_psets(bathroom)
    survey = props["Bathroom_ConstructionSurvey"]
    reference = props["Bathroom_Survey"]
    width = reference["InteriorDepthMm"] / 1000
    depth = reference["LengthAlongSharedWallMm"] / 1000
    a_min, a_max, b_min, b_max = (
        survey[key] / 1000
        for key in ("WallAHeightMinMm", "WallAHeightMaxMm", "WallBHeightMinMm", "WallBHeightMaxMm")
    )
    if not (width > 0 and depth > 0 and 0 < a_min <= a_max and 0 < b_min <= b_max):
        raise ValueError("Invalid bathroom survey dimensions")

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
    surface("Rough screed - local Z0", [(0, 0, 0), (width, 0, 0), (width, depth, 0), (0, depth, 0)], concrete)
    surface("Wall B - cutaway surface", [(0, depth, 0), (width, depth, 0), (width, depth, b_min), (0, depth, b_min)], masonry)
    surface("Side wall - illustrative slope", [(0, 0, 0), (0, depth, 0), (0, depth, b_min), (0, 0, a_min)], masonry)
    for wall, y, low, high in (("A", 0, a_min, a_max), ("B", depth, b_min, b_max)):
        surface(f"Wall {wall} survey range {low*1000:.0f}-{high*1000:.0f} mm",
                [(0, y, low), (width, y, low), (width, y, high), (0, y, high)], orange)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene["Datum"] = "Local rough screed Z=0; elevation relative to kitchen unknown"
    scene["Footprint"] = "4000 x 2000 mm finished footprint used as schematic reference; rough plan unmeasured"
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
