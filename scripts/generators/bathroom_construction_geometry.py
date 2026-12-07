"""Build a rough-screed survey preview in the existing Blender file."""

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


from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector


def build(root, snapshot=None):
    if snapshot is None:
        import ifcopenshell
        from ifcopenshell.util.element import get_psets

        model = ifcopenshell.open(str(Path(root) / "models/house.ifc"))
        bathroom = next(space for space in model.by_type("IfcSpace") if space.Name == "Bathroom")
        guid, props = bathroom.GlobalId, get_psets(bathroom)
    else:
        guid, props = snapshot
    survey = props["Bathroom_ConstructionSurvey"]
    width = props.get('Bathroom_SurveySceneFrame',{}).get('FixedWallDSceneXMm',survey['WallCToDAtAMm']) / 1000
    front_left = width-survey['WallCToDAtAMm']/1000
    rear_width = survey["WallCToDAtBMm"] / 1000
    rear_left = width - rear_width  # Align both widths to the kitchen-side wall in the preview.
    depth = survey["WallAToBFromProjectionToBoilerRoomMm"] / 1000
    step = depth - survey["WallAToBAtDoorProjectionMm"] / 1000
    run = survey["WallAProjectionLengthAlongWallMm"] / 1000
    opening = survey["WallAYardEntranceRoughOpeningWidthMm"] / 1000
    head = survey["WallAYardEntranceHeadAboveRoughScreedMm"] / 1000
    opening_bottom=survey.get("WallAYardEntranceBottomAboveRoughScreedMm",0)/1000
    frame_y = depth - survey["WallAYardEntranceFrameToWallBMm"] / 1000
    a_min, a_max, b_min, b_max = (
        survey[f"Wall{wall}Height{bound}Mm"] / 1000
        for wall in ("A", "B") for bound in ("Min", "Max")
    )
    if not (0 < opening < opening + run < width and 0 < step < depth
            and 0 < head < a_min <= a_max and 0 < b_min <= b_max):
        raise ValueError("Invalid bathroom survey dimensions")
    kitchen_jamb = width - survey["WallALengthFromKitchenSideRoughJambTowardKitchenMm"] / 1000
    jamb = kitchen_jamb - opening
    shoulder = jamb - run
    design = props.get("Bathroom_YardDoorOpeningDesign", {})
    head = design.get("DesignHeadAboveRoughScreedMm", head * 1000) / 1000
    if not 0 < head < a_min:
        raise ValueError("Invalid designed yard opening head")
    jamb -= design.get("BoilerSideJambExpansionMm", 0) / 1000
    kitchen_jamb += design.get("KitchenSideJambExpansionMm", 0) / 1000
    if abs(kitchen_jamb-width) < 1e-9:
        kitchen_jamb = width
    opening = kitchen_jamb - jamb
    run = jamb - shoulder
    if not (0 < shoulder < jamb < kitchen_jamb <= width):
        raise ValueError("Door and wall step exceed provisional wall length")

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
    surface("Rough screed - local Z0", [(front_left, 0, 0), (shoulder, 0, 0), (shoulder, step, 0), (width, step, 0), (width, depth, 0), (rear_left, depth, 0)], concrete)
    beam_height = survey.get("WallBRingBeamHeightMm", 0) / 1000
    if not 0 <= beam_height < b_min:
        raise ValueError("Ring beam height exceeds wall B height")
    beam_bottom = b_min - beam_height
    surface("Wall B - cutaway surface", [(rear_left, depth, 0), (width, depth, 0), (width, depth, beam_bottom), (rear_left, depth, beam_bottom)], masonry)
    if beam_height:
        surface("Wall B concrete ring beam",
                [(rear_left,depth,beam_bottom), (width,depth,beam_bottom), (width,depth,b_min), (rear_left,depth,b_min)],
                (0.36, 0.49, 0.58))
    door_a = survey["BoilerDoorRoughJambFromWallAMm"] / 1000
    door_b = depth - survey["BoilerDoorRoughJambFromWallBMm"] / 1000
    boiler_head = survey["BoilerDoorRoughHeadAboveScreedMm"] / 1000

    def side_point(y, z):
        return (front_left+(rear_left-front_left) * y / depth, y, z)

    def side_top(y):
        return a_min + (b_min - a_min) * y / depth

    if not (0 < door_a < door_b < depth and 0 < boiler_head < side_top(door_b)):
        raise ValueError("Invalid rough boiler-room opening")
    for name, y0, y1, bottom in (
        ("Wall D from A to boiler doorway", 0, door_a, 0),
        ("Wall D over boiler doorway", door_a, door_b, boiler_head),
        ("Wall D from boiler doorway to B", door_b, depth, 0),
    ):
        surface(name, [side_point(y0,bottom), side_point(y1,bottom),
                       side_point(y1,side_top(y1)), side_point(y0,side_top(y0))], masonry)
    for wall, segments, low, high in (
        ("A", ((0,shoulder,0), (shoulder,width,step)), a_min, a_max),
        ("B", ((rear_left,width,depth),), b_min, b_max),
    ):
        for x0, x1, y in segments:
            surface(f"Wall {wall} survey range {low*1000:.0f}-{high*1000:.0f} mm",
                    [(x0,y,low), (x1,y,low), (x1,y,high), (x0,y,high)], orange)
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

    outline(f"A continuation: {round(run*1000)} mm from boiler-side jamb",
            [(shoulder, 0, 0), (shoulder, step, 0), (jamb, step, 0)])
    outline("Yard rough doorway - design outline",
            [(jamb, step, opening_bottom), (jamb, step, head), (kitchen_jamb, step, head), (kitchen_jamb, step, opening_bottom)])
    outline("Door frame datum: 2253 mm to wall B", [(jamb, frame_y, 0), (kitchen_jamb, frame_y, 0)])
    # Use the lower surveyed ceiling level for the wall face; the upper strip shows the measured range.
    cut = a_min
    surface("Wall A - full height", [(front_left,0,0), (shoulder,0,0), (shoulder,0,cut), (front_left,0,cut)], masonry)
    surface("Wall A continuation face", [(shoulder,step,0), (jamb,step,0), (jamb,step,cut), (shoulder,step,cut)], orange)
    surface("Wall A above yard doorway",
            [(jamb,step,head), (kitchen_jamb,step,head),
             (kitchen_jamb,step,a_min), (jamb,step,a_min)], masonry)
    surface("Single wall A step toward boiler room",
            [(shoulder,0,0), (shoulder,step,0), (shoulder,step,cut), (shoulder,0,cut)], orange)
    if kitchen_jamb < width:
        surface("Wall A kitchen-side jamb segment",
                [(kitchen_jamb,step,0), (width,step,0), (width,step,head), (kitchen_jamb,step,head)], orange)
    view_rotation = Vector((3, -6, 6)).to_track_quat("Z", "Y")

    def label(text, location, size=0.095):
        font = bpy.data.curves.new(text, "FONT")
        font.body = text
        font.size = size
        font.align_x = "CENTER"
        obj = bpy.data.objects.new(text, font)
        collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = view_rotation.to_euler()
        obj.color = (0.95, 0.98, 1.0, 1)

    mm = lambda metres: round(metres * 1000)
    label(f"B: {mm(b_min)}–{mm(b_max)} mm", (1.5, depth, b_max + 0.11))
    if beam_height:
        label(f"Concrete ring beam: {mm(beam_height)} mm", (1.8, depth-0.04, beam_bottom+0.045), 0.078)
        scene["WallBRingBeamPreview"] = "Band drawn at lower measured ceiling level; actual endpoint positions unknown"

    label(f"A: {mm(a_min)}–{mm(a_max)} mm", (1.15, 0, a_max + 0.12))
    label(f"Opening: {mm(opening)} mm / head {mm(head)} mm", (width-opening/2, 0, head + 0.14), 0.082)
    label(f"Wall run {mm(run)} mm / step {mm(step)} mm", ((shoulder+jamb)/2, -0.12, cut + 0.06), 0.08)
    label(f"A–B: {mm(depth)} mm / {mm(depth-step)} mm by doorway", (1.8, 0.75, 0.12), 0.086)
    label(f"Frame–B: {mm(depth-frame_y)} mm", (width-opening/2, frame_y-0.10, 0.02), 0.08)
    label(f"C–D: {mm(width-front_left)} mm at A / {mm(rear_width)} mm at B", (1.4, -0.26, 0.02), 0.083)
    if kitchen_jamb < width:
        pier_center = (kitchen_jamb + width) / 2
        outline("Kitchen-side jamb dimension leader",
                [(pier_center, step, head * 0.65), (width + 0.26, step, head * 0.65)])
        label(f"{mm(width-kitchen_jamb)} mm toward kitchen",
              (width + 0.53, step, head * 0.65), 0.09)
        for key in ("WallALengthProvisionalMm", "WallBLengthProvisionalMm"):
            if key in scene:
                del scene[key]
    outline("Boiler-room rough opening",
            [side_point(door_a,0), side_point(door_a,boiler_head),
             side_point(door_b,boiler_head), side_point(door_b,0)])
    label(f"Boiler door: {mm(door_b-door_a)} mm derived / head {mm(boiler_head)} mm",
          (0.35, (door_a+door_b)/2, boiler_head+0.17), 0.08)
    label(f"A: {mm(door_a)} mm / B: {mm(depth-door_b)} mm to jambs",
          (0.55, (door_a+door_b)/2, 0.32), 0.08)
    outlet_radius = survey["WasteOutletDiameterMm"] / 2000
    outlet_y = depth - survey["WasteOutletAxisFromWallBMm"] / 1000
    outlet_x = side_point(outlet_y, 0)[0] + survey["WasteOutletAxisFromBathroomWallCMm"] / 1000
    marker_z = props["Bathroom_WasteOutletDesign"]["OutletTopAboveRoughScreedMm"] / 1000
    if not 0 < marker_z < min(a_min, b_min):
        raise ValueError("Invalid design height for waste outlets")
    if not (0 < outlet_y < depth and side_point(outlet_y, 0)[0] < outlet_x < width):
        raise ValueError("Waste outlet falls outside the survey footprint")
    outline("Waste outlet Ø50 - design outlet",
            [(outlet_x + outlet_radius * cos(k*pi/24),
              outlet_y + outlet_radius * sin(k*pi/24), marker_z)
             for k in range(49)])
    outline("Waste outlet annotation leader",
            [(outlet_x, outlet_y, marker_z), (outlet_x+0.35, outlet_y-0.5, 0.25)])
    label("Washer + basin Ø50: 490 mm from C / 120 mm from B",
          (outlet_x+0.83, outlet_y-0.53, 0.27), 0.08)
    toilet_radius = survey["ToiletWasteOutletDiameterMm"] / 2000
    toilet_y = depth - survey["ToiletWasteOutletAxisFromWallBMm"] / 1000
    toilet_x = width - survey["ToiletWasteOutletAxisFromBathroomWallDMm"] / 1000
    if not (toilet_radius < toilet_y < depth - toilet_radius
            and side_point(toilet_y, 0)[0] + toilet_radius < toilet_x < width - toilet_radius):
        raise ValueError("Toilet waste outlet falls outside the survey footprint")
    outline("Waste outlet Ø110 - design outlet",
            [(toilet_x + toilet_radius*cos(k*pi/24),
              toilet_y + toilet_radius*sin(k*pi/24), marker_z)
             for k in range(49)])
    outline("Toilet waste annotation leader",
            [(toilet_x, toilet_y, marker_z), (toilet_x+0.32, toilet_y-0.33, 0.38)])
    label("Toilet Ø110: 1700 mm from D / 80 mm from B",
          (toilet_x+0.76, toilet_y-0.35, 0.40), 0.08)
    kitchen_radius = survey["KitchenSideWasteOutletDiameterMm"] / 2000
    kitchen_y = depth - survey["KitchenSideWasteOutletAxisFromWallBMm"] / 1000
    kitchen_x = width - survey["KitchenSideWasteOutletAxisFromWallDMm"] / 1000
    if not (kitchen_radius < kitchen_y < depth-kitchen_radius
            and side_point(kitchen_y, 0)[0]+kitchen_radius < kitchen_x < width-kitchen_radius):
        raise ValueError("Kitchen-side waste outlet falls outside the survey footprint")
    outline("Waste outlet Ø50 near D - design outlet",
            [(kitchen_x + kitchen_radius*cos(k*pi/24),
              kitchen_y + kitchen_radius*sin(k*pi/24), marker_z)
             for k in range(49)])
    outline("Kitchen-side waste annotation leader",
            [(kitchen_x,kitchen_y,marker_z), (kitchen_x,kitchen_y-0.57,0.63)])
    label("Shower drain Ø50: 580 mm from D / 315 mm from B",
          (kitchen_x,kitchen_y-0.63,0.65), 0.08)
    for name, x, y in (
        ("Ø50 near C", outlet_x, outlet_y),
        ("Ø110", toilet_x, toilet_y),
        ("Ø50 near D", kitchen_x, kitchen_y),
    ):
        outline(f"{name} schematic riser", [(x,y,0), (x,y,marker_z)])
    label(f"Waste outlet tops: +{mm(marker_z)} mm from rough screed",
          (1.7, depth-0.55, 0.96), 0.085)
    scene["WasteOutletTopAboveRoughScreedMm"] = mm(marker_z)
    corner_radius = survey["BoilerSideWallAWasteOutletDiameterMm"] / 2000
    corner_y = survey["BoilerSideWallAWasteOutletAxisFromWallAMm"] / 1000
    side_x = side_point(corner_y, 0)[0]
    corner_x = side_x + survey["BoilerSideWallAWasteOutletAxisFromWallCMm"] / 1000
    if not (corner_radius < corner_y < depth-corner_radius
            and side_x+corner_radius < corner_x < shoulder-corner_radius):
        raise ValueError("Boiler-side waste outlet falls outside the survey footprint")
    outline("Waste outlet Ø50 near A and C - design outlet",
            [(corner_x + corner_radius*cos(k*pi/24),
              corner_y + corner_radius*sin(k*pi/24), marker_z)
             for k in range(49)])
    outline("Ø50 near A and C schematic riser", [(corner_x,corner_y,0), (corner_x,corner_y,marker_z)])
    outline("Boiler-side waste annotation leader",
            [(corner_x,corner_y,marker_z), (corner_x+0.25,corner_y+0.42,0.55)])
    label(f"Spare Ø{mm(corner_radius*2)}: {mm(corner_y)} mm from A / {mm(corner_x-side_x)} mm from C",
          (corner_x+0.85,corner_y+0.44,0.57), 0.08)
    if "RevealInsulationThicknessMm" in design:
        lining = design["RevealInsulationThicknessMm"] / 1000
        reveal_depth = design["RevealInsulationDepthMm"] / 1000
        if not (0 < 2*lining < opening and lining < head and reveal_depth > 0):
            raise ValueError("Invalid yard doorway insulation")
        for label_name, x0, x1, z0, z1 in (
            ("boiler-side jamb", jamb, jamb+lining, 0, head-lining),
            ("kitchen-side jamb", kitchen_jamb-lining, kitchen_jamb, 0, head-lining),
            ("head", jamb, kitchen_jamb, head-lining, head),
        ):
            name = f"Yard door XPS - {label_name}"
            y0, y1 = step-reveal_depth, step
            vertices = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
                        (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
            faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vertices, [], faces)
            mesh.update()
            obj = bpy.data.objects.new(name, mesh)
            collection.objects.link(obj)
            obj.color = (0.20, 0.55, 0.69, 1)
        label(f"XPS {mm(lining)} mm / depth {mm(reveal_depth)} mm toward yard",
              ((jamb+kitchen_jamb)/2, step-reveal_depth, head-0.15), 0.075)
        scene["YardInsulatedOpeningWidthMm"] = mm(opening-2*lining)
        scene["YardInsulatedOpeningHeadMm"] = mm(head-lining)
    if "WellWaterSleeveDiameterMm" in survey:
        sleeve_radius = survey["WellWaterSleeveDiameterMm"] / 2000
        sleeve_x = width - survey["WellWaterSleeveAxisFromKitchenSideWallDMm"] / 1000
        sleeve_y = step + survey["WellWaterSleeveAxisFromShortWallAFaceMm"] / 1000
        sleeve_z = survey["WellWaterSleeveTopAboveRoughScreedMm"] / 1000
        if not (shoulder+sleeve_radius < sleeve_x < width-sleeve_radius
                and step+sleeve_radius < sleeve_y < depth-sleeve_radius
                and 0 < sleeve_z < b_min):
            raise ValueError("Well water sleeve does not fit the short wall A section")
        outline("Well water sleeve Ø110 - opening",
                [(sleeve_x+sleeve_radius*cos(k*pi/24),
                  sleeve_y+sleeve_radius*sin(k*pi/24), sleeve_z)
                 for k in range(49)])
        outline("Well water sleeve - riser", [(sleeve_x,sleeve_y,0), (sleeve_x,sleeve_y,sleeve_z)])
        outline("Well water sleeve - label leader",
                [(sleeve_x,sleeve_y,sleeve_z), (sleeve_x-0.25,sleeve_y+0.32,0.60)])
        label(f"Well sleeve Ø{mm(2*sleeve_radius)}: {mm(sleeve_y-step)} from short A / {mm(width-sleeve_x)} from D",
              (sleeve_x-0.42,sleeve_y+0.34,0.62), 0.075)
    shower = props.get("Bathroom_RoughShowerDesign")
    if shower:
        face = width - shower["ShowerFaceFromKitchenSideWallDMm"] / 1000
        free_end = depth - shower["PartitionProjectionFromWallBMm"] / 1000
        partition_thickness = shower["PartitionThicknessMm"] / 1000
        curb_height = shower["CurbHeightMm"] / 1000
        curb_depth = shower["CurbThicknessMm"] / 1000
        if not (0 < face-partition_thickness < face < width
                and 0 < free_end < free_end+curb_depth < depth
                and 0 < curb_height < b_min):
            raise ValueError("Invalid rough shower dimensions")

        def solid(name, x0, x1, y0, y1, z0, z1, color):
            vertices = [(x0,y0,0),(x1,y0,0),(x1,y1,0),(x0,y1,0),
                        (x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)]
            faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vertices, [], faces)
            mesh.update()
            obj = bpy.data.objects.new(name, mesh)
            collection.objects.link(obj)
            obj.color = color

        solid("Rough shower partition", face-partition_thickness, face,
              free_end, depth, side_top(free_end), b_min, (0.63,0.69,0.72,1))
        if not props.get("Bathroom_ShowerCurbRepresentation",{}).get("UseAACBlocksOnly",False):
            solid("Rough shower curb", face, width, free_end, free_end+curb_depth,
                  curb_height, curb_height, (0.34,0.53,0.56,1))
        label(f"Shower: {mm(width-face)} mm from D / {mm(depth-free_end)} mm from B",
              ((face+width)/2,free_end+0.20,0.44), 0.075)
        label(f"Curb: {mm(curb_height)} mm high / {mm(curb_depth)} mm thick",
              ((face+width)/2,free_end-0.18,0.24), 0.075)
        for key, value in shower.items():
            if key.endswith("Mm"):
                scene[key] = value
        floor_xps = bpy.data.collections.get("Bathroom XPS 50 mm - cut plan")
        if floor_xps is not None:
            floor_xps.hide_viewport = True
            floor_xps.hide_render = True
    pex = props.get("Bathroom_ShowerPEXDesign")
    if pex:
        entry_offset = pex["ProvisionalEntryAxisFromWallBMm"] / 1000
        entry_y = depth - entry_offset
        if not door_b < entry_y < depth:
            raise ValueError("PEX entry falls outside the wall segment beside the boiler doorway")
        x, y, _ = side_point(entry_y, 0)
        # Graphic leader only; the wall penetration elevation is unmeasured.
        outline("PEX entry - plan reference", [(x,y,0), (x+0.35,y-0.22,0.18)])
        label(f"PEX entry: {mm(entry_offset)} mm from B (provisional)",
              (x+0.85,y-0.27,0.20), 0.078)
    scene["IFC_SourceGlobalId"] = guid
    scene["YardOpeningShownWidthMm"] = mm(opening)
    scene["YardOpeningShownHeadMm"] = mm(head)
    for key, value in survey.items():
        if key.endswith("Mm"):
            scene[key] = value
    scene["DoorFrameReference"] = "2253 mm from measured frame datum to B; line only, frame profile unknown"
    scene["ProjectionPlacement"] = "Wall A continues from boiler-side jamb, then one 46 mm step toward boiler room"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene["Datum"] = "Local rough screed Z=0; elevation relative to kitchen unknown"
    scene["Footprint"] = "2139 mm A-B, locally 2093 mm. C–D measured 3879 mm at A and 3949 mm at B; preview aligns both to the kitchen-side wall."
    scene["Ceiling"] = "Orange strips show measured ranges. Side slope is schematic; sample positions unknown."
    window = bpy.context.window
    if window is None:
        return scene
    window.scene = scene
    for area in window.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.type = "SOLID"
            space.shading.color_type = "OBJECT"
            space.region_3d.view_location = (width / 2, depth / 2, 1.15)
            space.region_3d.view_distance = 6.4
            space.region_3d.view_rotation = view_rotation
            space.region_3d.view_perspective = "ORTHO"
    return scene
