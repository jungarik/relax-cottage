"""Transactional entry point for refreshing the two approved Blender scenes.

Call from the live Blender Python environment with a clean, saved
models/house_preview.blend. The original file and reports are restored if any
preflight, build, geometry, save, or reopen check fails.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

import bpy


SCENE_NAMES = ("01 House - schematic", "02 House - furniture")
REPORT_NAMES = (
    "house_scene_views.json",
    "house_material_presentation.json",
    "house_viewport_performance.json",
    "two_scene_workspace.json",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_verifier(project: Path) -> dict:
    script = project / "scripts" / "validations" / "verify_saved_two_scenes.py"
    spec = importlib.util.spec_from_file_location("_scene_pipeline_saved_verifier", script)
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(module)
    return module.main()


def _reload_pipeline(project: Path) -> None:
    importlib.invalidate_caches()
    for path in (project, project / "scripts" / "views", project / "scripts" / "validations"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    for name in (
        "scene_pipeline_contracts", "scene_manifest_contract", "ifc_blender_geometry",
        "scene_geometry_contract", "two_scene_workspace", "house_scene_views",
        "house_material_presentation", "house_viewport_performance",
    ):
        module = sys.modules.get(name)
        if module:
            cached = getattr(getattr(module, "__spec__", None), "cached", None)
            if cached:
                Path(cached).unlink(missing_ok=True)
            importlib.reload(module)


def _preflight(project: Path, expected_ifc_sha256: str | None) -> tuple[str, dict, dict]:
    blend = project / "models" / "house_preview.blend"
    if Path(bpy.data.filepath).resolve() != blend.resolve():
        raise RuntimeError(f"Open Blender file must be the project preview: {blend}")
    if bpy.data.is_dirty:
        raise RuntimeError("Blender has unsaved changes; save or discard them before transactional refresh")
    scene_names = {scene.name for scene in bpy.data.scenes}
    if scene_names != set(SCENE_NAMES):
        raise RuntimeError(f"Expected exactly the two approved scenes, found: {sorted(scene_names)}")
    ifc = project / "models" / "house.ifc"
    ifc_hash = _sha256(ifc)
    if expected_ifc_sha256 and ifc_hash != expected_ifc_sha256:
        raise RuntimeError("IFC changed since the requested scene build was planned")
    import ifcopenshell
    model = ifcopenshell.open(str(ifc))
    product_ids = {product.GlobalId for product in model.by_type("IfcProduct")
                   if getattr(product, "GlobalId", None)}
    from scene_manifest_contract import load_manifest
    manifest, decisions = load_manifest(project, ifc_hash, product_ids)
    if manifest.get("state") != "ACTIVE":
        raise RuntimeError("Scene manifest is not active")
    return ifc_hash, model, decisions


def run(project, *, request_id: str, expected_ifc_sha256: str | None = None) -> dict:
    """Build, verify, and atomically promote a staged two-scene refresh."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", request_id):
        raise ValueError("request_id must be a safe filename component")
    project = Path(project).resolve()
    exports = project / "exports"
    blend_path = project / "models" / "house_preview.blend"
    _reload_pipeline(project)
    ifc_hash, model, decisions = _preflight(project, expected_ifc_sha256)
    from scene_geometry_contract import validate_ifc_derived_sources

    manifest_path = exports / "two_scene_manifest.json"
    manifest_hash = _sha256(manifest_path)
    from scripts.validations.atomic_file_transaction import restore_files, snapshot_files
    scratch = Path(tempfile.mkdtemp(prefix="scene-build-", dir=str(exports)))
    report_stage = scratch / "reports"
    report_stage.mkdir()
    stage_blend = scratch / "house_preview.staged.blend"
    promotion_blend = scratch / "house_preview.promote.blend"
    backup_blend = scratch / "house_preview.rollback.blend"
    output_paths = [exports / name for name in (*REPORT_NAMES, f"{request_id}.json")]
    report_snapshot = snapshot_files(output_paths)
    original_hash = _sha256(blend_path)
    shutil.copy2(blend_path, backup_blend)
    promoted = False
    try:
        for name in REPORT_NAMES:
            source = exports / name
            if source.exists():
                shutil.copy2(source, report_stage / name)
        _reload_pipeline(project)
        import house_scene_views
        build_result = house_scene_views.build(
            project, save=False,
            report_path=report_stage / "house_scene_views.json",
            workspace_report_path=report_stage / "two_scene_workspace.json")
        geometry_report = validate_ifc_derived_sources(
            model, [bpy.data.scenes[name] for name in SCENE_NAMES],
            geometry_unit="metre", frame_unit="metre")
        for scene_name in SCENE_NAMES:
            scene = bpy.data.scenes[scene_name]
            scene["SceneBuildIFCSHA256"] = ifc_hash
            scene["SceneBuildManifestSHA256"] = manifest_hash
            scene["SceneBuildRequestId"] = request_id

        build_report = {
            "request_id": request_id,
            "ifc_sha256": ifc_hash,
            "manifest_sha256": manifest_hash,
            "scene_names": list(SCENE_NAMES),
            "scene_coverage": build_result["scene_manifest_coverage"],
            "geometry_fidelity": geometry_report,
            "staged_blend_sha256_before_save": original_hash,
            "save_status": "pending",
            "independent_reopen_status": "pending",
        }
        (report_stage / f"{request_id}.json").write_text(
            json.dumps(build_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(stage_blend), check_existing=False)
        if not stage_blend.is_file():
            raise RuntimeError("Blender did not write the staged scene file")
        bpy.ops.wm.open_mainfile(filepath=str(stage_blend))
        staged_verify = _load_verifier(project)
        if staged_verify.get("result") != "PASS":
            raise RuntimeError("Staged scene did not pass the saved-file coverage verifier")
        if staged_verify.get("ifc_sha256") != ifc_hash:
            raise RuntimeError("IFC hash changed during staged scene build")
        reopened_geometry = staged_verify.get("geometry_fidelity", {})
        if reopened_geometry.get("failures"):
            raise RuntimeError("Staged saved-file geometry verification failed")

        build_report["save_status"] = "PASS"
        build_report["independent_reopen_status"] = "PASS"
        build_report["saved_blend_sha256"] = _sha256(stage_blend)
        (report_stage / f"{request_id}.json").write_text(
            json.dumps(build_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        shutil.copy2(stage_blend, promotion_blend)
        os.replace(promotion_blend, blend_path)
        promoted = True
        for name in (*REPORT_NAMES, f"{request_id}.json"):
            staged_report = report_stage / name
            if not staged_report.exists():
                continue
            staged_copy = scratch / (name + ".promote")
            shutil.copy2(staged_report, staged_copy)
            os.replace(staged_copy, exports / name)
        bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        final_verify = _load_verifier(project)
        if final_verify.get("result") != "PASS" or final_verify.get("ifc_sha256") != ifc_hash:
            raise RuntimeError("Promoted Blender file failed final read-only verification")
        return {"result": "PASS", "scene_coverage": final_verify["coverage"],
                "geometry_fidelity": final_verify.get("geometry_fidelity"),
                "saved_blend": str(blend_path), "ifc_sha256_unchanged": ifc_hash}
    except Exception:
        if promoted:
            restore = scratch / "house_preview.restore.blend"
            shutil.copy2(backup_blend, restore)
            os.replace(restore, blend_path)
        restore_files(report_snapshot)
        if blend_path.exists():
            bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        raise
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
