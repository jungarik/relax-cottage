"""Load and verify the active two-scene IFC presentation contract."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from scripts.validations.scene_pipeline_contracts import (
    audit_scene_representations, validate_manifest_identity,
)


SCENE_NAMES = ("01 House - schematic", "02 House - furniture")


def product_global_id(obj):
    return obj.get("IFC GlobalId") or obj.get("IFC_GlobalId")


def load_manifest(project, ifc_hash, ifc_product_ids):
    path = Path(project) / "exports" / "two_scene_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    if manifest.get("state") != "ACTIVE":
        raise RuntimeError("Scene manifest is not ACTIVE: " + str(manifest.get("state")))
    if manifest.get("schema_version") != 2:
        raise RuntimeError("Unsupported scene manifest schema")
    if manifest.get("scene_set") != list(SCENE_NAMES):
        raise RuntimeError("Manifest scene set differs from the authorized two-scene set")
    try:
        validate_manifest_identity(manifest, ifc_hash, ifc_product_ids)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc

    result = {}
    for scene_row in manifest.get("scenes", []):
        name = scene_row.get("scene")
        if name not in SCENE_NAMES or name in result:
            raise RuntimeError("Invalid or duplicate manifest scene row: " + str(name))
        decisions = {}
        for row in scene_row.get("scene_product_dispositions", []):
            gid = row.get("ifc_global_id")
            if not gid or gid in decisions:
                raise RuntimeError(f"Missing or duplicate GlobalId in {name}: {gid}")
            if row.get("disposition") not in {"include", "proxy", "exclude"} or not row.get("reason"):
                raise RuntimeError(f"Unclassified manifest row in {name}: {gid}")
            if row.get("review_required"):
                raise RuntimeError(f"Unresolved manifest row in {name}: {gid}")
            decisions[gid] = row
        if set(decisions) != set(ifc_product_ids):
            missing = sorted(set(ifc_product_ids) - set(decisions))
            extra = sorted(set(decisions) - set(ifc_product_ids))
            raise RuntimeError(f"Manifest product set mismatch in {name}; missing={missing[:5]}, extra={extra[:5]}")
        result[name] = decisions
    if set(result) != set(SCENE_NAMES):
        raise RuntimeError("Manifest must contain exactly both authorized scenes")
    return manifest, result


def ensure_source_key(obj):
    """Persist a key once; later source renames do not change the key."""
    key = obj.get("SourceKey")
    if key:
        return str(key)
    gid = product_global_id(obj)
    if gid:
        bpy = __import__("bpy")
        peers = [candidate for candidate in bpy.data.objects
                 if candidate is not obj and not candidate.get("SceneViewSource")
                 and product_global_id(candidate) == gid]
        if peers:
            owners = sorted(c.name for c in obj.users_collection if not c.name.startswith("VIEW | "))
            seed = "|".join(("ifc-part", gid, *owners, obj.name))
            key = f"ifc:{gid}:part:" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]
        else:
            key = f"ifc:{gid}"
    elif obj.get("GeneratorKey"):
        key = f"generator:{obj['GeneratorKey']}"
    else:
        owners = sorted(c.name for c in obj.users_collection if not c.name.startswith("VIEW | "))
        seed = "|".join(("authoring", *owners, obj.name))
        key = "source:" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]
    obj["SourceKey"] = key
    return key


def room_for_product(product):
    # The IFC Kitchen level is a storey that also contains products from the
    # bathroom and boiler room. Prefer explicit room prefixes in product names
    # before consulting any spatial containment.
    product_name = (product.Name or "").casefold()
    if product_name.startswith("boiler room"):
        return "Boiler"
    if product_name.startswith("bathroom"):
        return "Bathroom"
    if product_name.startswith("kitchen"):
        return "Kitchen"
    for relation in getattr(product, "ContainedInStructure", []) or []:
        structure = getattr(relation, "RelatingStructure", None)
        structure_name = getattr(structure, "Name", "")
        if structure_name in {"Kitchen level", "Kitchen"}:
            return "Kitchen"
        if structure_name.startswith("Boiler"):
            return "Boiler"
        if structure_name == "Bathroom":
            return "Bathroom"
    if product_name.startswith("kitchen") or " kitchen " in f" {product_name} ":
        return "Kitchen"
    if product_name.startswith("boiler") or "boiler room" in product_name:
        return "Boiler"
    return "Bathroom"


def validate_scene(scene, style, decisions):
    import hashlib
    import struct
    bpy = __import__("bpy")
    records = []
    layer = scene.view_layers[0]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if obj.get("SceneViewStyle") != style:
            continue
        gid = product_global_id(obj) or obj.get("ProxyForIfcGlobalId")
        if not gid:
            continue
        source_name = obj.get("SceneViewSource")
        source = bpy.data.objects.get(source_name) if source_name else None
        geometry_key = None
        if obj.type == "MESH" and obj.data:
            digest = hashlib.sha256()
            for vertex in obj.data.vertices:
                digest.update(struct.pack("!3f", *vertex.co))
            for polygon in obj.data.polygons:
                digest.update(struct.pack("!I", len(polygon.vertices)))
                digest.update(struct.pack("!" + "I" * len(polygon.vertices), *polygon.vertices))
            evaluated = obj.evaluated_get(depsgraph)
            for row in evaluated.matrix_world:
                digest.update(struct.pack("!4d", *row))
            geometry_key = digest.hexdigest()
        status = " ".join(str(obj.get(key, "")) for key in ("Status", "LifecycleStatus")).casefold()
        records.append({
            "product_id": gid,
            "source_key": obj.get("SceneViewSourceKey") or obj.get("SourceKey"),
            "geometry_transform_key": geometry_key,
            "visible": bool(obj.visible_get(view_layer=layer)),
            "retired": any(word in status for word in ("superseded", "retired", "obsolete", "disconnected_reference")),
            "intentional_duplicate_reason": obj.get("IntentionalDuplicateReason"),
            "name": obj.name,
            "source_link_valid": (source is not None) if source_name else None,
        })
        if obj.get("SceneViewSource"):
            if source is None:
                pass
            else:
                key = source.get("SourceKey")
                if not key or obj.get("SceneViewSourceKey") != key or obj.get("SourceKey") != key:
                    records[-1]["source_link_valid"] = False
    report = audit_scene_representations(decisions, records)
    services_enabled = True
    for room in ("Kitchen", "Bathroom", "Boiler"):
        services_collection = next((c for c in scene.view_layers[0].layer_collection.children
                                    if c.name == f"VIEW | {style} | {room}"), None)
        child = next((c for c in services_collection.children
                      if c.name.endswith("| Services")), None) if services_collection else None
        services_enabled = services_enabled and child is not None and not child.exclude
    result = {
        "scene": scene.name,
        **report,
        "services_enabled": services_enabled,
    }
    if report["errors"] or not services_enabled:
        raise RuntimeError("Scene manifest validation failed: " + json.dumps(result, ensure_ascii=False))
    return result
