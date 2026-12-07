"""Author the bathroom's 50 mm XPS layer directly in the pinned IFC.

Inputs are the reviewed JSON change request, current wall/floor geometry and
the exact IFC drainage products which intersect the insulation elevation.
This script never reads or writes Blender scene data.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
import numpy as np
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import triangulate, unary_union


ROOT = Path(__file__).resolve().parents[2]
REQUEST = ROOT / "requests" / "ifc-bathroom-xps-coverage-20261206-01.json"
ROOM_ID = ""
SOURCE_KEY = ""
XPS_NAME = ""
ROOM_POLYGON: list[tuple[float, float]] = []
ROOM_LOCAL_INVERSE = np.eye(4)
XPS_BOTTOM_Z_MM = 0.0
XPS_TOP_Z_MM = 0.0
BOUNDARY_SOURCE_IDS: list[str] = []
PARTITION_ID = ""
FIXTURE_IDS: list[str] = []
ROOF_START_Y_MM = 0.0
ROOF_END_Y_MM = 0.0
ROOF_Z_AT_START_MM = 0.0
ROOF_Z_AT_END_MM = 0.0
FLOOR_TOP_Z_MM = 0.0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def product(model, guid: str):
    try:
        return model.by_guid(guid)
    except RuntimeError as exc:
        raise RuntimeError(f"Required IFC input is missing: {guid}") from exc


def world_vertices(settings, element):
    shape = ifcopenshell.geom.create_shape(settings, element).geometry
    verts = shape.verts
    return shape, [tuple(verts[i + axis] * 1000.0 for axis in range(3)) for i in range(0, len(verts), 3)]


def clip_triangle_z(points, zmin: float, zmax: float):
    polygon = list(points)
    for axis, limit, sign in ((2, zmin, 1.0), (2, zmax, -1.0)):
        if not polygon:
            break
        result = []
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            ain = sign * (a[axis] - limit) >= -1e-7
            bin_ = sign * (b[axis] - limit) >= -1e-7
            if ain:
                result.append(a)
            if ain != bin_:
                t = (limit - a[axis]) / (b[axis] - a[axis])
                result.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(3)))
        polygon = result
    return polygon


def projected_solid_footprint(settings, element):
    shape, verts = world_vertices(settings, element)
    points = []
    faces = shape.faces
    for i in range(0, len(faces), 3):
        triangle = [verts[faces[i + j]] for j in range(3)]
        points.extend(clip_triangle_z(triangle, XPS_BOTTOM_Z_MM, XPS_TOP_Z_MM))
    if not points:
        return Polygon()
    return MultiPoint([(p[0], p[1]) for p in points]).convex_hull


def room_local(point):
    local = ROOM_LOCAL_INVERSE @ np.array((point[0], point[1], point[2], 1.0))
    return tuple(local[:3])


def mesh_faces_for_prism(polygons, bottom_z, top_z, to_local):
    coords: list[tuple[float, float, float]] = []
    coord_ids: dict[tuple[float, float, float], int] = {}
    faces: list[tuple[int, int, int]] = []

    def vertex(x, y, z):
        q = to_local((float(x), float(y), float(z)))
        key = tuple(round(v, 5) for v in q)
        if key not in coord_ids:
            coord_ids[key] = len(coords) + 1  # IFC indices are one-based
            coords.append(key)
        return coord_ids[key]

    for polygon in polygons:
        if polygon.is_empty or polygon.area < 0.01:
            continue
        top_tris = [t for t in triangulate(polygon) if polygon.covers(t)]
        for tri in top_tris:
            xy = list(tri.exterior.coords)[:3]
            top = [vertex(x, y, top_z) for x, y in xy]
            bottom = [vertex(x, y, bottom_z) for x, y in xy]
            faces.append((top[0], top[1], top[2]))
            faces.append((bottom[2], bottom[1], bottom[0]))
        for ring in [polygon.exterior, *polygon.interiors]:
            points = list(ring.coords)
            for a, b in zip(points, points[1:]):
                ba = vertex(a[0], a[1], bottom_z)
                bb = vertex(b[0], b[1], bottom_z)
                ta = vertex(a[0], a[1], top_z)
                tb = vertex(b[0], b[1], top_z)
                faces.extend(((ba, bb, tb), (ba, tb, ta)))
    return coords, faces


def mesh_faces_for_room(polygon: Polygon, to_local):
    coords: list[tuple[float, float, float]] = []
    coord_ids: dict[tuple[float, float, float], int] = {}
    faces: list[tuple[int, int, int]] = []

    def vertex(x, y, z):
        q = to_local((float(x), float(y), float(z)))
        key = tuple(round(v, 5) for v in q)
        if key not in coord_ids:
            coord_ids[key] = len(coords) + 1
            coords.append(key)
        return coord_ids[key]

    floor_z = FLOOR_TOP_Z_MM
    a_y, b_y = ROOF_START_Y_MM, ROOF_END_Y_MM

    def roof_z(y):
        if y <= a_y:
            return ROOF_Z_AT_START_MM
        return ROOF_Z_AT_START_MM + (ROOF_Z_AT_END_MM - ROOF_Z_AT_START_MM) * (y - a_y) / (b_y - a_y)

    ring = list(polygon.exterior.coords)[:-1]
    top_triangles = [t for t in triangulate(polygon) if polygon.covers(t)]
    for tri in top_triangles:
        xy = list(tri.exterior.coords)[:3]
        top = [vertex(x, y, roof_z(y)) for x, y in xy]
        bottom = [vertex(x, y, floor_z) for x, y in xy]
        faces.append((top[0], top[1], top[2]))
        faces.append((bottom[2], bottom[1], bottom[0]))
    for a, b in zip(ring, ring[1:] + ring[:1]):
        ba = vertex(a[0], a[1], floor_z)
        bb = vertex(b[0], b[1], floor_z)
        ta = vertex(a[0], a[1], roof_z(a[1]))
        tb = vertex(b[0], b[1], roof_z(b[1]))
        faces.extend(((ba, bb, tb), (ba, tb, ta)))
    return coords, faces


def ifc_tessellation(model, coords, faces):
    coord_list = model.create_entity("IfcCartesianPointList3D", CoordList=tuple(coords))
    return model.create_entity(
        "IfcTriangulatedFaceSet", Coordinates=coord_list, Normals=None,
        Closed=True, CoordIndex=tuple(faces), PnIndex=None,
    )


def replace_body(model, element, body, item, name):
    old = element.Representation
    if old:
        for rep in list(old.Representations):
            model.remove(rep)
        model.remove(old)
    shape_rep = model.create_entity(
        "IfcShapeRepresentation", ContextOfItems=body,
        RepresentationIdentifier="Body", RepresentationType="Tessellation",
        Items=[item],
    )
    element.Representation = model.create_entity(
        "IfcProductDefinitionShape", Name=name, Description=None,
        Representations=[shape_rep],
    )


def update_pset(model, element, name, properties):
    psets = ifcopenshell.util.element.get_psets(element)
    if name not in psets:
        raise RuntimeError(f"Required property set missing: {name}")
    pset = model.by_id(psets[name]["id"])
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties=properties)


def apply() -> dict[str, object]:
    request = json.loads(REQUEST.read_text(encoding="utf-8-sig"))
    room_op, xps_op = request["operations"]
    global ROOM_ID, SOURCE_KEY, XPS_NAME, ROOM_POLYGON, ROOM_LOCAL_INVERSE
    global XPS_BOTTOM_Z_MM, XPS_TOP_Z_MM, BOUNDARY_SOURCE_IDS, PARTITION_ID, FIXTURE_IDS
    global ROOF_START_Y_MM, ROOF_END_Y_MM, ROOF_Z_AT_START_MM, ROOF_Z_AT_END_MM, FLOOR_TOP_Z_MM
    ROOM_ID = request["scope"]["rooms"][0]["global_id"]
    SOURCE_KEY = xps_op["target"]["identity"]["source_key"]
    XPS_NAME = xps_op["target"]["name"]
    room_parameters = {p["key"]: p["value"] for p in room_op["parameters"]}
    xps_parameters = {p["key"]: p["value"] for p in xps_op["parameters"]}
    ROOM_POLYGON = [tuple(float(v) for v in pair.split(","))
                    for pair in room_parameters["IfcSpace.FloorBoundaryGlobalXYMm"].split(";")]
    BOUNDARY_SOURCE_IDS = room_parameters["Bathroom_FloorBoundary.SourceGlobalIds"].split(";")
    PARTITION_ID = xps_parameters["PermanentPartitionGlobalId"]
    FIXTURE_IDS = xps_parameters["DrainageCutoutGlobalIds"].split(";")
    ROOF_START_Y_MM = float(xps_parameters["CeilingSlopeStartYmm"])
    if len(ROOM_POLYGON) < 4 or len(BOUNDARY_SOURCE_IDS) < 4 or not FIXTURE_IDS:
        raise RuntimeError("The JSON request is missing XPS geometry inputs")
    source = (ROOT / request["source_ifc"]["path"]).resolve()
    expected = request["source_ifc"]["sha256"]
    if sha256(source) != expected:
        raise RuntimeError("Stale XPS request: IFC hash does not match")
    model = ifcopenshell.open(str(source))
    room = product(model, ROOM_ID)
    if not room.is_a("IfcSpace") or room.Name != "Bathroom":
        raise RuntimeError("Bathroom room precondition failed")
    if any("xps" in (p.Name or "").casefold() and "bathroom" in (p.Name or "").casefold()
           for p in model.by_type("IfcProduct")):
        raise RuntimeError("A bathroom XPS product already exists; refusing to duplicate")

    # Confirm current wall, opening and partition inputs before using the pinned outline.
    boundary_inputs = [product(model, guid) for guid in BOUNDARY_SOURCE_IDS]
    partition = product(model, PARTITION_ID)
    if any(not e.Representation for e in boundary_inputs + [partition]):
        raise RuntimeError("A requested wall/opening/partition geometry input is missing")
    geom_settings = ifcopenshell.geom.settings()
    geom_settings.set("use-world-coords", True)
    for element in boundary_inputs:
        world_vertices(geom_settings, element)

    boundary = Polygon(ROOM_POLYGON)
    if not boundary.is_valid or boundary.area <= 0:
        raise RuntimeError("Derived bathroom floor boundary is invalid")
    _, partition_vertices = world_vertices(geom_settings, partition)
    partition_footprint = MultiPoint([(v[0], v[1]) for v in partition_vertices]).convex_hull
    coverage = boundary.difference(partition_footprint)

    fixture_footprints = {}
    for guid in FIXTURE_IDS:
        fixture = product(model, guid)
        if not fixture.Representation:
            raise RuntimeError(f"Drainage geometry precondition failed for {guid}")
        footprint = projected_solid_footprint(geom_settings, fixture)
        if not footprint.is_empty:
            fixture_footprints[guid] = footprint
    if not fixture_footprints:
        raise RuntimeError("No exact IFC drainage footprints intersect the XPS layer")
    coverage = coverage.difference(unary_union(list(fixture_footprints.values())))
    if coverage.is_empty or coverage.area < 7_000_000:
        raise RuntimeError(f"Unexpectedly small remaining XPS area: {coverage.area} mm2")

    body = next((c for c in model.by_type("IfcGeometricRepresentationSubContext")
                 if c.ContextIdentifier == "Body"), None)
    if body is None:
        raise RuntimeError("IFC Body representation context is missing")
    room_matrix = ifcopenshell.util.placement.get_local_placement(room.ObjectPlacement)
    ROOM_LOCAL_INVERSE = np.linalg.inv(room_matrix)
    room_psets = ifcopenshell.util.element.get_psets(room)
    frame = room_psets["Bathroom_CoordinationFrame"]
    rough_z = float(frame["LocalToProjectZMm"])
    floor_params = room_psets["Bathroom_RoughFloorXPSRequirements"]
    xps_bottom_offset = float(xps_parameters["BottomAboveRoughScreedMm"])
    thickness = float(xps_parameters["ThicknessMm"])
    XPS_BOTTOM_Z_MM = rough_z + xps_bottom_offset
    XPS_TOP_Z_MM = XPS_BOTTOM_Z_MM + thickness
    FLOOR_TOP_Z_MM = rough_z + float(floor_params["FinishedTileTopAboveRoughScreedMm"])
    survey = room_psets["Bathroom_Survey"]
    ROOF_END_Y_MM = max(y for _, y in ROOM_POLYGON)
    ROOF_Z_AT_START_MM = FLOOR_TOP_Z_MM + float(survey["CeilingHeightAtWallAMm"])
    ROOF_Z_AT_END_MM = FLOOR_TOP_Z_MM + float(survey["CeilingHeightAtWallBMm"])
    original_guids = {p.GlobalId for p in model.by_type("IfcProduct") if p.GlobalId}

    # Correct the legacy space envelope to the wall-derived clear floor boundary,
    # retaining the existing surveyed roof slope and room placement.
    room_shape = Polygon(ROOM_POLYGON)
    room_coords, room_faces = mesh_faces_for_room(room_shape, room_local)
    replace_body(model, room, body, ifc_tessellation(model, room_coords, room_faces),
                 "Bathroom clear interior volume from current wall faces")

    xps = ifcopenshell.api.root.create_entity(
        model, ifc_class="IfcCovering", predefined_type="INSULATION", name=XPS_NAME
    )
    # Place the covering at the same room origin; its mesh coordinates are room-local.
    xps.ObjectPlacement = model.create_entity(
        "IfcLocalPlacement", PlacementRelTo=room.ObjectPlacement,
        RelativePlacement=model.create_entity(
            "IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
        ),
    )
    xps_coords, xps_faces = mesh_faces_for_prism(
        list(coverage.geoms) if hasattr(coverage, "geoms") else [coverage],
        XPS_BOTTOM_Z_MM, XPS_TOP_Z_MM, room_local,
    )
    replace_body(model, xps, body, ifc_tessellation(model, xps_coords, xps_faces),
                 "50 mm continuous XPS coverage with exact partition and drain penetrations")
    ifcopenshell.api.spatial.assign_container(model, products=[xps], relating_structure=room)

    area_m2 = coverage.area / 1_000_000.0
    xps_pset = ifcopenshell.api.pset.add_pset(model, product=xps, name="Bathroom_XPSFloorLayer")
    ifcopenshell.api.pset.edit_pset(model, pset=xps_pset, properties={
        "SourceKey": SOURCE_KEY,
        "Material": "XPS",
        "ThicknessMm": thickness,
        "BottomAboveRoughScreedMm": xps_bottom_offset,
        "CoverageAreaM2": area_m2,
        "CoverageStatus": "IFC wall-bounded floor; includes former curb and countertop-support footprints",
        "ObstructionPolicy": "Exact fixed partition and IFC drainage-solid projections only; zero added clearance",
        "BoardLayoutStatus": "Layer coverage modeled; individual stock-board cuts remain provisional",
        "SupportBearingCapacityStatus": "Unverified; planned support bears above the XPS layer",
        "GeometrySource": "Current IFC wall faces, entrance opening, partition and drainage product geometry",
    })

    update_pset(model, room, "Bathroom_RoughFloorXPSRequirements", {
        "CountertopBrickSupportExclusionMm": "none; user confirmed continuous XPS beneath planned support",
        "CoverageStatus": "50 mm IFC layer modeled over the wall-bounded floor with partition and service penetrations",
    })
    update_pset(model, room, "Bathroom_FixtureRequirements", {
        "SupportBaseAboveRoughScreedMm": 50.0,
        "SupportBearingCapacityStatus": "XPS beneath support confirmed by user; bearing capacity verification pending",
    })
    update_pset(model, room, "Bathroom_ConcreteCountertop", {
        "SupportBaseAboveRoughScreedMm": 50.0,
        "SupportBearingCapacityStatus": "XPS beneath support confirmed by user; bearing capacity verification pending",
    })
    floor_pset = ifcopenshell.api.pset.add_pset(model, product=room, name="Bathroom_FloorBoundary")
    ifcopenshell.api.pset.edit_pset(model, pset=floor_pset, properties={
        "BoundaryGlobalXYMm": ";".join(f"{x:g},{y:g}" for x, y in ROOM_POLYGON),
        "DerivedFromWallGlobalIds": ";".join(BOUNDARY_SOURCE_IDS),
        "BoundaryStatus": "reconciled_to_current_IFC_wall_geometry",
    })

    fd, temp_name = tempfile.mkstemp(prefix="house-bathroom-xps-", suffix=".ifc", dir=source.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        model.write(str(temp))
        check = ifcopenshell.open(str(temp))
        guids = [p.GlobalId for p in check.by_type("IfcProduct") if p.GlobalId]
        if len(guids) != len(set(guids)):
            raise RuntimeError("Duplicate GlobalIds after XPS authoring")
        if len(guids) != len(original_guids) + 1:
            raise RuntimeError("Unexpected product identity delta after XPS authoring")
        xps_check = check.by_guid(xps.GlobalId)
        if xps_check.is_a() != "IfcCovering" or not xps_check.Representation:
            raise RuntimeError("XPS covering geometry did not persist")
        if not any(r.RelatingStructure == check.by_guid(ROOM_ID)
                   for r in xps_check.ContainedInStructure):
            raise RuntimeError("XPS is not spatially contained in Bathroom")
        check_shape = ifcopenshell.geom.create_shape(geom_settings, xps_check).geometry
        vv = check_shape.verts
        world = [(vv[i] * 1000.0, vv[i + 1] * 1000.0, vv[i + 2] * 1000.0)
                 for i in range(0, len(vv), 3)]
        z_bounds = (min(p[2] for p in world), max(p[2] for p in world))
        if abs(z_bounds[0] - XPS_BOTTOM_Z_MM) > 0.5 or abs(z_bounds[1] - XPS_TOP_Z_MM) > 0.5:
            raise RuntimeError(f"XPS elevation does not match rough screed datum: {z_bounds}")
        room_check = check.by_guid(ROOM_ID)
        if room_check.Representation is None:
            raise RuntimeError("Bathroom space lost its representation")
        os.replace(temp, source)
    finally:
        if temp.exists():
            temp.unlink()

    return {
        "request_id": request["request_id"],
        "input_sha256": expected,
        "output_sha256": sha256(source),
        "xps_global_id": xps.GlobalId,
        "coverage_area_m2": round(area_m2, 4),
        "fixed_partition_cutout_area_m2": round(partition_footprint.area / 1_000_000.0, 4),
        "drainage_cutout_count": len(fixture_footprints),
        "product_count_after": len(original_guids) + 1,
    }


print(json.dumps(apply(), ensure_ascii=False, sort_keys=True))
