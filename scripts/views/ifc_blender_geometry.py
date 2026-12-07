"""Deterministic IFC Body tessellation into a Blender source mesh.

IfcOpenShell emits project-world coordinates in SI metres. The target frame is
an explicit row-major target-to-project-world matrix whose translation is also
in metres. IFC placement matrices in project units are never mixed with mesh
vertices by this adapter.
"""

from __future__ import annotations

import hashlib
import json
import struct
from typing import Sequence

from scripts.validations.scene_pipeline_contracts import (
    project_world_to_target, require_si_metre_units,
)


GEOMETRY_UNIT = "metre"
FRAME_UNIT = "metre"


def matrix_rows(matrix: Sequence[Sequence[float]]) -> tuple[tuple[float, ...], ...]:
    rows = tuple(tuple(float(matrix[r][c]) for c in range(4)) for r in range(4))
    if len(rows) != 4 or any(len(row) != 4 for row in rows):
        raise ValueError("Target frame must be a 4x4 matrix")
    return rows


def ifc_world_mesh_payload(model, global_id: str, *, geometry_unit: str,
                           frame_unit: str) -> dict:
    """Tessellate one IFC product; return coordinates, triangles, and source hash."""
    require_si_metre_units(geometry_unit, frame_unit)
    import ifcopenshell.geom
    try:
        product = model.by_guid(global_id)
    except RuntimeError as exc:
        raise KeyError(f"IFC GlobalId not found: {global_id}") from exc
    if not getattr(product, "Representation", None):
        raise ValueError(f"IFC product has no geometric representation: {global_id}")

    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    settings.set("convert-back-units", False)
    shape = ifcopenshell.geom.create_shape(settings, product)
    geometry = shape.geometry
    raw = geometry.verts
    if len(raw) % 3:
        raise ValueError(f"IFC tessellation has malformed vertices: {global_id}")
    vertices_world_m = [tuple(float(raw[i + axis]) for axis in range(3))
                        for i in range(0, len(raw), 3)]
    raw_faces = geometry.faces
    if len(raw_faces) % 3:
        raise ValueError(f"IFC tessellation has malformed triangles: {global_id}")
    faces = [tuple(int(raw_faces[i + j]) for j in range(3))
             for i in range(0, len(raw_faces), 3)]
    if not vertices_world_m or not faces:
        raise ValueError(f"IFC product tessellated to empty geometry: {global_id}")

    digest = hashlib.sha256()
    digest.update(b"IFC_PROJECT_WORLD|SI_METRE|TRIANGLES\0")
    for vertex in vertices_world_m:
        digest.update(struct.pack("!3d", *vertex))
    for face in faces:
        digest.update(struct.pack("!3I", *face))
    return {
        "global_id": global_id,
        "vertices_world_m": vertices_world_m,
        "faces": faces,
        "geometry_sha256": digest.hexdigest(),
        "ifc_class": product.is_a(),
        "ifc_name": product.Name or "",
    }


def create_or_update_source(model, global_id: str, *, name: str,
                            target_to_project_world_m: Sequence[Sequence[float]],
                            collection, geometry_unit: str, frame_unit: str,
                            engineering_category: str = "Structure", generated_only=False):
    """Create or refresh a stable-keyed source mesh in an explicit target frame."""
    import bpy
    from mathutils import Matrix
    frame = matrix_rows(target_to_project_world_m)
    payload = ifc_world_mesh_payload(model, global_id,
                                     geometry_unit=geometry_unit,
                                     frame_unit=frame_unit)
    vertices_target_m = project_world_to_target(payload["vertices_world_m"], frame)
    matches = [obj for obj in bpy.data.objects
               if (obj.get("IFC GlobalId") or obj.get("IFC_GlobalId")) == global_id
               and not obj.get("SceneViewSource") and not obj.get("SceneViewRoot")
               and (not generated_only or obj.get("GeneratedFromIFC"))]
    if len(matches) > 1:
        raise RuntimeError(f"Multiple Blender source objects already map to {global_id}: "
                           + ", ".join(obj.name for obj in matches))
    obj = matches[0] if matches else None
    if obj is not None and not obj.get("IFCGeometrySourceHash"):
        raise RuntimeError(f"Existing Blender source for {global_id} is not IFC-adapter-owned")

    mesh = bpy.data.meshes.new(name + " | IFC tessellation")
    mesh.from_pydata(vertices_target_m, [], payload["faces"])
    mesh.update()
    if obj is None:
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
    else:
        old_mesh = obj.data
        obj.data = mesh
        if old_mesh and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)
    obj.matrix_world = Matrix.Identity(4)
    obj["IFC GlobalId"] = global_id
    obj["SourceKey"] = "ifc:" + global_id
    obj["EngineeringCategory"] = engineering_category
    obj["IFCGeometrySourceHash"] = payload["geometry_sha256"]
    obj["IFCGeometrySourceClass"] = payload["ifc_class"]
    obj["IFCGeometryCoordinateFrame"] = "IFC_PROJECT_WORLD"
    obj["IFCGeometryLengthUnit"] = GEOMETRY_UNIT
    obj["IFCGeometryTargetFrameUnit"] = FRAME_UNIT
    obj["IFCGeometryTargetToProjectWorldM"] = json.dumps(frame, separators=(",", ":"))
    obj["IFCGeometryInputGlobalId"] = global_id
    return obj, payload
