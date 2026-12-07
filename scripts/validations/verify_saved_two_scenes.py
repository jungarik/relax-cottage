"""Read-only validation of the saved two-scene Blender file and its manifest.

Run with Blender in background mode against models/house_preview.blend. The
script does not save or mutate either the IFC or the Blender project.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy


def project_root() -> Path:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args:
        return Path(args[0]).resolve()
    return Path(__file__).resolve().parents[2]


def main() -> dict:
    project = project_root()
    sys.path.insert(0, str(project))
    sys.path.insert(0, str(project / "scripts" / "views"))
    import ifcopenshell
    from scene_manifest_contract import SCENE_NAMES, load_manifest, validate_scene
    from scene_geometry_contract import validate_ifc_derived_sources

    ifc_path = project / "models" / "house.ifc"
    blend_path = project / "models" / "house_preview.blend"
    manifest_path = project / "exports" / "two_scene_manifest.json"
    ifc_hash = hashlib.sha256(ifc_path.read_bytes()).hexdigest()
    model = ifcopenshell.open(str(ifc_path))
    product_ids = {product.GlobalId for product in model.by_type("IfcProduct")}
    manifest, decisions = load_manifest(project, ifc_hash, product_ids)

    saved_scene_names = sorted(scene.name for scene in bpy.data.scenes)
    if set(saved_scene_names) != set(SCENE_NAMES):
        raise RuntimeError(f"Unexpected saved scene set: {saved_scene_names}")
    coverage = []
    for scene_name, style in zip(SCENE_NAMES, ("schematic", "furniture")):
        coverage.append(validate_scene(bpy.data.scenes[scene_name], style, decisions[scene_name]))
    geometry = validate_ifc_derived_sources(
        model, [bpy.data.scenes[name] for name in SCENE_NAMES],
        geometry_unit="metre", frame_unit="metre")

    view_objects = [obj for obj in bpy.data.objects
                    if any(collection.name.startswith("VIEW | ") for collection in obj.users_collection)]
    source_objects = [obj for obj in bpy.data.objects
                      if not obj.get("SceneViewSource") and not obj.get("SceneViewRoot")]
    no_view_keys = sorted(obj.name for obj in view_objects if not obj.get("SourceKey"))
    no_source_keys = sorted(obj.name for obj in source_objects if not obj.get("SourceKey"))
    if no_view_keys or no_source_keys:
        raise RuntimeError(json.dumps({"view_objects_without_keys": no_view_keys[:20],
                                       "source_objects_without_keys": no_source_keys[:20]}))

    return {
        "blend_file": str(blend_path),
        "manifest_state": manifest["state"],
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "ifc_sha256": ifc_hash,
        "ifc_product_count": len(product_ids),
        "saved_scene_names": saved_scene_names,
        "coverage": coverage,
        "geometry_fidelity": geometry,
        "source_objects_with_keys": len(source_objects),
        "view_objects_with_keys": len(view_objects),
        "result": "PASS",
    }


print(json.dumps(main(), ensure_ascii=False, sort_keys=True))
