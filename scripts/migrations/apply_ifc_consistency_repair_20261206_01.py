"""Apply the reviewed, hash-pinned IFC consistency repair request.

Run inside an IfcOpenShell-enabled Python environment. This script never reads
or writes Blender scene data. It edits only the authoritative IFC named by the
request, after checking the pinned SHA and every operation precondition.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.util.element


ROOT = Path(__file__).resolve().parents[2]
REQUEST_PATH = ROOT / "requests" / "ifc-consistency-repair-20261206-01.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def by_guid_or_none(model, global_id: str):
    try:
        return model.by_guid(global_id)
    except RuntimeError:
        return None


def apply() -> dict[str, object]:
    request = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
    source = (ROOT / request["source_ifc"]["path"]).resolve()
    expected_sha = request["source_ifc"]["sha256"]
    actual_sha = sha256(source)
    if actual_sha != expected_sha:
        raise RuntimeError(
            f"Stale request: expected IFC SHA {expected_sha}, got {actual_sha}"
        )

    model = ifcopenshell.open(str(source))
    original_guids = {e.GlobalId for e in model.by_type("IfcProduct") if e.GlobalId}
    removed_relationships: list[str] = []
    retired_routes: list[str] = []

    # Preflight every requested change before making any in-memory mutation.
    relation_ops = [op for op in request["operations"] if op["action"] == "remove"]
    retire_ops = [op for op in request["operations"] if op["action"] == "retire"]
    if len(relation_ops) != 10 or len(retire_ops) != 2:
        raise RuntimeError("Unexpected operation set in the reviewed request")

    for op in relation_ops:
        rel = model.by_guid(op["target"]["identity"]["global_id"])
        if rel is None or not rel.is_a("IfcRelConnectsElements"):
            raise RuntimeError(f"Relationship precondition failed: {op['operation_id']}")
        endpoints = (rel.RelatingElement, rel.RelatedElement)
        statements = []
        for endpoint in endpoints:
            psets = ifcopenshell.util.element.get_psets(endpoint)
            dep = psets.get("Bathroom_GeometryDependency", {})
            statements.append(str(dep.get("PhysicalConnectionStatus", "")).casefold())
        if not any("no physical ifc connection asserted" in value for value in statements):
            raise RuntimeError(f"No explicit non-physical evidence for {rel.GlobalId}")

    for op in retire_ops:
        route = model.by_guid(op["target"]["identity"]["global_id"])
        if route is None or not route.is_a("IfcCableSegment"):
            raise RuntimeError(f"Route precondition failed: {op['operation_id']}")
        psets = ifcopenshell.util.element.get_psets(route)
        route_pset = psets.get("Bathroom_CableRoute", {})
        revision = str(route_pset.get("RouteRevision", "")).casefold()
        if "superseded" not in revision or "exclude from takeoff" not in revision:
            raise RuntimeError(f"Route is not explicitly superseded: {route.GlobalId}")
        ports = [r for r in model.by_type("IfcRelConnectsPortToElement") if r.RelatedElement == route]
        assignments = [r for r in model.by_type("IfcRelAssignsToGroup") if route in r.RelatedObjects]
        if ports or assignments:
            raise RuntimeError(f"Route topology/system closure changed: {route.GlobalId}")

    # Remove only the false semantic links. Dependency properties remain intact.
    for op in relation_ops:
        rel = model.by_guid(op["target"]["identity"]["global_id"])
        removed_relationships.append(rel.GlobalId)
        model.remove(rel)

    # Retain stable IFC identities and lifecycle properties, but remove retired
    # route geometry so it cannot be mistaken for current route geometry.
    for op in retire_ops:
        route = model.by_guid(op["target"]["identity"]["global_id"])
        if route.Representation:
            for representation in list(route.Representation.Representations):
                ifcopenshell.api.geometry.unassign_representation(
                    model, product=route, representation=representation
                )
                ifcopenshell.api.geometry.remove_representation(
                    model, representation=representation
                )
        current = ifcopenshell.util.element.get_psets(route).get("Bathroom_CableRoute")
        pset_entity = model.by_id(current["id"])
        ifcopenshell.api.pset.edit_pset(
            model,
            pset=pset_entity,
            properties={
                "LifecycleState": "superseded",
                "IncludeInActiveTakeoff": False,
                "GeometryDisposition": "retired_geometry_removed_record_retained",
            },
        )
        retired_routes.append(route.GlobalId)

    # Write to a temporary IFC, reopen it independently, and only then replace.
    fd, temp_name = tempfile.mkstemp(
        prefix=source.stem + ".repair-", suffix=".ifc", dir=str(source.parent)
    )
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        model.write(str(temp_path))
        check = ifcopenshell.open(str(temp_path))
        check_guids = {e.GlobalId for e in check.by_type("IfcProduct") if e.GlobalId}
        if check_guids != original_guids:
            raise RuntimeError("Product identity set changed unexpectedly")
        if any(by_guid_or_none(check, gid) is not None for gid in removed_relationships):
            raise RuntimeError("A targeted relationship still exists after write")
        for gid in retired_routes:
            route = check.by_guid(gid)
            if route is None or route.Representation:
                raise RuntimeError(f"Retired route still has geometry: {gid}")
            props = ifcopenshell.util.element.get_psets(route)["Bathroom_CableRoute"]
            if props.get("LifecycleState") != "superseded":
                raise RuntimeError(f"Lifecycle state missing for {gid}")
            if props.get("IncludeInActiveTakeoff") is not False:
                raise RuntimeError(f"Takeoff exclusion missing for {gid}")
        os.replace(temp_path, source)
    finally:
        if temp_path.exists():
            temp_path.unlink()

    return {
        "ifc_path": str(source),
        "input_sha256": expected_sha,
        "output_sha256": sha256(source),
        "removed_relationships": removed_relationships,
        "retired_routes": retired_routes,
        "product_globalid_count": len(original_guids),
    }


print(json.dumps(apply(), ensure_ascii=False, sort_keys=True))
