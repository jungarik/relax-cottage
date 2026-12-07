"""Read-only fidelity checks for meshes imported from authoritative IFC geometry."""

from __future__ import annotations

import json
import math

from scripts.validations.scene_pipeline_contracts import (
    float32_rounding_bound_m, project_world_to_target,
)


def validate_ifc_derived_sources(model, scenes, *, geometry_unit: str, frame_unit: str) -> dict:
    """Verify IFC-derived source meshes and unmodified view instances.

    Legacy authoring meshes without an IFC geometry stamp are reported as
    unverified; they are not silently treated as IFC-exact geometry.
    """
    import bpy
    from ifc_blender_geometry import ifc_world_mesh_payload

    checked = []
    unverified = []
    failures = []
    seen = set()
    for scene in scenes:
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            depsgraph = bpy.context.evaluated_depsgraph_get()
        for view in scene.objects:
            if not view.get("SceneViewStyle"):
                continue
            source_name = view.get("SceneViewSource")
            source = bpy.data.objects.get(source_name) if source_name else None
            gid = (source.get("IFC GlobalId") or source.get("IFC_GlobalId")) if source else None
            if not gid:
                continue
            if not source.get("IFCGeometrySourceHash"):
                unverified.append({"scene": scene.name, "global_id": gid, "source": source.name,
                                   "reason": "legacy Blender source has no IFC tessellation stamp"})
                continue
            key = (scene.name, view.name)
            if key in seen:
                continue
            seen.add(key)
            try:
                payload = ifc_world_mesh_payload(model, gid, geometry_unit=geometry_unit,
                                                 frame_unit=frame_unit)
                if payload["geometry_sha256"] != source.get("IFCGeometrySourceHash"):
                    raise ValueError("source geometry hash differs from current IFC tessellation")
                frame = json.loads(source["IFCGeometryTargetToProjectWorldM"])
                expected_local = project_world_to_target(payload["vertices_world_m"], frame)
                source_mesh = source.data
                if source.type != "MESH" or len(source_mesh.vertices) != len(expected_local):
                    raise ValueError("source mesh vertex count/type differs from IFC tessellation")
                if len(source_mesh.polygons) != len(payload["faces"]):
                    raise ValueError("source mesh face count differs from IFC tessellation")
                for index, (vertex, expected) in enumerate(zip(source_mesh.vertices, expected_local)):
                    actual = tuple(float(value) for value in vertex.co)
                    if max(abs(actual[axis] - expected[axis]) for axis in range(3)) > float32_rounding_bound_m(expected):
                        raise ValueError(f"source local vertex {index} differs from IFC/frame transform")
                for index, (polygon, expected_face) in enumerate(zip(source_mesh.polygons, payload["faces"])):
                    if tuple(polygon.vertices) != tuple(expected_face):
                        raise ValueError(f"source face {index} differs from IFC tessellation")

                presentation = next((view.get(tag) for tag in (
                    "XPSDisplayCutaway", "ViewportBooleanCache", "PresentationMaterialCopy",
                    "ToiletLightweightProxy") if view.get(tag)), None)
                if presentation:
                    view_status = "explicit_presentation_override"
                    deviation_m = None
                elif view.data is not source.data:
                    raise ValueError("view mesh differs from IFC-derived source without a declared override")
                else:
                    evaluated = view.evaluated_get(depsgraph)
                    deviation_m = 0.0
                    for index, expected_world in enumerate(payload["vertices_world_m"]):
                        actual_world = evaluated.matrix_world @ view.data.vertices[index].co
                        deviation_m = max(deviation_m,
                            *(abs(float(actual_world[axis]) - expected_world[axis]) for axis in range(3)))
                    tolerance = max(float32_rounding_bound_m(point) for point in payload["vertices_world_m"])
                    if deviation_m > tolerance:
                        raise ValueError(f"view placement differs from IFC world geometry by {deviation_m:.9g} m; numeric bound {tolerance:.9g} m")
                    view_status = "ifc_world_geometry_pass"
                checked.append({"scene": scene.name, "global_id": gid, "source": source.name,
                                "ifc_geometry_sha256": payload["geometry_sha256"],
                                "view_status": view_status, "max_world_deviation_m": deviation_m,
                                "numeric_bound_source": "float32 mesh-storage rounding"})
            except Exception as exc:
                failures.append({"scene": scene.name, "global_id": gid, "source": source.name,
                                 "view": view.name, "error": str(exc)})
    report = {"checked_ifc_derived_views": checked, "legacy_geometry_unverified": unverified,
              "failures": failures, "result": "FAIL" if failures else "PASS_WITH_LEGACY_UNVERIFIED" if unverified else "PASS"}
    if failures:
        raise RuntimeError("IFC-derived scene geometry validation failed: " + json.dumps(report, ensure_ascii=False))
    return report
