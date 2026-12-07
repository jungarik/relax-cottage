"""Pure contracts shared by the Blender scene builder and fixture checks.

All geometry coordinates passed to this module are SI metres. These helpers do
not import bpy or IfcOpenShell and do not mutate project state.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import math
from typing import Iterable, Mapping, Sequence


def validate_manifest_identity(manifest: Mapping, ifc_hash: str,
                               ifc_product_ids: Iterable[str]) -> None:
    ids = set(ifc_product_ids)
    inputs = manifest.get("inputs", {})
    if inputs.get("ifc_sha256") != ifc_hash:
        raise ValueError("Scene manifest IFC hash is stale")
    if manifest.get("ifc_product_count") != len(ids):
        raise ValueError("Scene manifest IFC product count is stale")
    seen_by_scene = {}
    for scene_row in manifest.get("scenes", []):
        scene = scene_row.get("scene")
        rows = scene_row.get("scene_product_dispositions", [])
        gids = [row.get("ifc_global_id") for row in rows]
        duplicate_rows = sorted(gid for gid, count in Counter(gids).items()
                                if gid is not None and count > 1)
        if duplicate_rows:
            raise ValueError(f"Manifest has duplicate product rows in {scene}: {duplicate_rows[:10]}")
        row_ids = set(gids)
        if row_ids != ids:
            missing = sorted(ids - row_ids)
            extra = sorted(row_ids - ids)
            raise ValueError(f"Manifest product set mismatch in {scene}; missing={missing[:5]}, extra={extra[:5]}")
        seen_by_scene[scene] = row_ids
    if not seen_by_scene or len({frozenset(v) for v in seen_by_scene.values()}) != 1:
        raise ValueError("Manifest scenes do not describe the same IFC product set")


def audit_scene_representations(expected_decisions: Mapping[str, Mapping],
                                records: Iterable[Mapping]) -> dict:
    """Check view membership, retired objects, links, and exact duplicate copies.

    One IFC GlobalId may legitimately have multiple differently keyed parts.
    Exact repeat of a SourceKey or identical geometry at an identical transform
    is treated as a duplicate unless a hidden copy carries an explicit reason.
    """
    records = list(records)
    expected = {gid for gid, row in expected_decisions.items()
                if row.get("disposition") in {"include", "proxy"}}
    actual_by_gid = defaultdict(list)
    errors = []
    retired = []
    broken_links = []
    missing_keys = []
    for row in records:
        gid = row.get("product_id")
        if not gid:
            continue
        if gid not in expected_decisions:
            errors.append({"kind": "stale_or_unclassified_product", "global_id": gid,
                           "object": row.get("name")})
        if row.get("retired"):
            retired.append(row.get("name"))
            errors.append({"kind": "retired_product_in_view", "global_id": gid,
                           "object": row.get("name")})
        if not row.get("source_key"):
            missing_keys.append(row.get("name"))
            errors.append({"kind": "missing_source_key", "global_id": gid,
                           "object": row.get("name")})
        if row.get("source_link_valid") is False:
            broken_links.append(row.get("name"))
            errors.append({"kind": "broken_source_link", "global_id": gid,
                           "object": row.get("name")})
        actual_by_gid[gid].append(row)

    actual = set(actual_by_gid)
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    for gid in unexpected:
        if gid in expected_decisions:
            errors.append({"kind": "excluded_product_in_view", "global_id": gid})
    hidden = sorted(gid for gid in expected
                    if gid in actual_by_gid and not any(r.get("visible", False)
                                                        for r in actual_by_gid[gid]))
    for gid in missing:
        errors.append({"kind": "missing_product", "global_id": gid})
    for gid in hidden:
        errors.append({"kind": "all_representations_hidden", "global_id": gid})

    duplicates = []
    for gid, group in actual_by_gid.items():
        groups = defaultdict(list)
        for row in group:
            source_key = row.get("source_key")
            geometry_key = row.get("geometry_transform_key")
            if source_key:
                groups[("source_key", source_key)].append(row)
            if geometry_key:
                groups[("geometry_transform", geometry_key)].append(row)
        for (kind, key), entries in groups.items():
            if len(entries) < 2:
                continue
            duplicate = {"global_id": gid, "kind": kind, "key": key,
                         "objects": [row.get("name") for row in entries]}
            duplicates.append(duplicate)
            visible = [row for row in entries if row.get("visible", False)]
            allowed_hidden = (len(visible) <= 1 and all(
                row.get("visible", False) or row.get("intentional_duplicate_reason")
                for row in entries))
            if not allowed_hidden:
                errors.append({"kind": "duplicate_representation", **duplicate})

    return {
        "expected_product_ids": len(expected),
        "actual_product_ids": len(actual),
        "missing_global_ids": missing,
        "unexpected_global_ids": unexpected,
        "hidden_expected_global_ids": hidden,
        "retired_objects": sorted(x for x in retired if x),
        "duplicate_representations": duplicates,
        "broken_source_links": sorted(x for x in broken_links if x),
        "missing_source_keys": sorted(x for x in missing_keys if x),
        "errors": errors,
    }


def invert_matrix4(matrix: Sequence[Sequence[float]]) -> tuple[tuple[float, ...], ...]:
    """Invert a row-major affine 4x4 matrix using Gauss-Jordan elimination."""
    if len(matrix) != 4 or any(len(row) != 4 for row in matrix):
        raise ValueError("Expected a 4x4 matrix")
    work = [[float(matrix[r][c]) for c in range(4)] +
            [1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]
    for col in range(4):
        pivot = max(range(col, 4), key=lambda r: abs(work[r][col]))
        if abs(work[pivot][col]) < 1e-15:
            raise ValueError("Coordinate frame matrix is singular")
        work[col], work[pivot] = work[pivot], work[col]
        scale = work[col][col]
        work[col] = [v / scale for v in work[col]]
        for row in range(4):
            if row == col:
                continue
            factor = work[row][col]
            work[row] = [work[row][i] - factor * work[col][i] for i in range(8)]
    return tuple(tuple(work[r][c] for c in range(4, 8)) for r in range(4))


def transform_point(matrix: Sequence[Sequence[float]], point: Sequence[float]) -> tuple[float, float, float]:
    if len(point) != 3:
        raise ValueError("Expected a three-dimensional point")
    q = [sum(float(matrix[r][c]) * (float(point[c]) if c < 3 else 1.0)
              for c in range(4)) for r in range(4)]
    if abs(q[3]) < 1e-15:
        raise ValueError("Point transformed to invalid homogeneous coordinate")
    return (q[0] / q[3], q[1] / q[3], q[2] / q[3])


def project_world_to_target(points_m: Iterable[Sequence[float]],
                            target_to_project_world_m: Sequence[Sequence[float]]) -> list[tuple[float, float, float]]:
    """Map project-world SI-metre points into an explicitly declared target frame."""
    inverse = invert_matrix4(target_to_project_world_m)
    return [transform_point(inverse, point) for point in points_m]


def float32_rounding_bound_m(values: Iterable[float]) -> float:
    """Numerical-only bound for Blender's float32 mesh vertex storage, in metres."""
    bound = 0.0
    for value in values:
        value = abs(float(value))
        if value == 0.0:
            continue
        _mantissa, exponent = math.frexp(value)
        bound = max(bound, 2.0 ** (exponent - 24))
    return 2.0 * bound


def require_si_metre_units(geometry_unit: str, frame_unit: str) -> None:
    if geometry_unit != "metre" or frame_unit != "metre":
        raise ValueError("Geometry coordinates and frame translations must both be SI metres")


def plan_source_availability(decisions: Mapping[str, Mapping],
                             available_source_ids: Iterable[str],
                             proxy_ids: Iterable[str],
                             ifc_geometry_ids: Iterable[str]) -> dict:
    """Classify included products as present, IFC-importable, or blocked."""
    available = set(available_source_ids)
    proxies = set(proxy_ids)
    geometric = set(ifc_geometry_ids)
    auto_import = []
    missing = []
    for gid, row in decisions.items():
        disposition = row.get("disposition")
        if disposition == "exclude" or gid in available or gid in proxies:
            continue
        if disposition == "include" and gid in geometric:
            auto_import.append(gid)
        else:
            missing.append(gid)
    return {"auto_import_global_ids": sorted(auto_import),
            "missing_source_global_ids": sorted(missing)}
