"""Rebase the bathroom local X datum onto surveyed wall C, preserving project geometry."""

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

from pathlib import Path
import json, os
import bpy, ifcopenshell, ifcopenshell.validate
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets
from mathutils import Vector

MAIN_SCENES=("01 House - schematic","02 House - furniture","03 House - electrical")

def _bath_view_signature():
    result={}
    for sn in MAIN_SCENES:
        scene=bpy.data.scenes[sn]
        bpy.context.window.scene=scene; bpy.context.view_layer.update()
        for o in scene.objects:
            if o.get("SceneViewRoom")!="Bathroom" or o.type not in {"MESH","CURVE"}: continue
            if o.type=="MESH":
                pts=[o.matrix_world@Vector(c) for c in o.bound_box]
            else:
                pts=[o.matrix_world@v.co for v in o.data.splines[0].points] if len(o.data.splines) else [o.matrix_world.translation]
            result[(sn,o.name)]=tuple(round(x*1000,4) for x in (
                min(p.x for p in pts),max(p.x for p in pts),min(p.y for p in pts),max(p.y for p in pts),min(p.z for p in pts),max(p.z for p in pts)))
    return result

def build(project):
    project=Path(project)
    import two_scene_workspace
    two_scene_workspace.restore_sources(project)
    model_path=project/"models/house.ifc"
    model=ifcopenshell.open(str(model_path))
    room=next(e for e in model.by_type("IfcSpace") if e.Name=="Bathroom")
    wall=next(e for e in model.by_type("IfcWall") if e.Name=="Bathroom Wall Exterior side")
    ps=get_psets(room); frame=ps["Bathroom_CoordinationFrame"]
    old=int(frame["LocalToProjectXMm"]); target=-4177
    survey=get_psets(wall).get("Bathroom_WallSurveyRevision",{})
    assert survey.get("InsideXAtAMm")==target, survey
    if old==target:
        assert "Bathroom_FrameRebase" in ps, "Frame aligned without rebase record"
        return {"status":"already_aligned"}
    assert old==-4179, f"Unexpected source frame {old}; refusing to shift"
    before_views=_bath_view_signature()
    scenes=[bpy.data.scenes["Bathroom - rough survey"],bpy.data.scenes["Bathroom - finish design"]]
    objects={o.as_pointer():o for scene in scenes for o in scene.objects}
    unique=list(objects.values())
    roots=[o for o in unique if o.parent is None or o.parent.as_pointer() not in objects]
    local_ids=set(objects)
    # IFC-backed tile products are already stored as project-coordinate source objects
    # in the two saved views, not in the room-local authoring scenes.
    project_sources={}
    for scene_name in MAIN_SCENES[:2]:
        for view in bpy.data.scenes[scene_name].objects:
            if view.get("SceneViewRoom")=="Bathroom" and view.get("SceneViewSource"):
                src=bpy.data.objects.get(view["SceneViewSource"])
                if src and src.as_pointer() not in local_ids:
                    project_sources[src.as_pointer()]=src
    project_roots=[o for o in project_sources.values()
                   if o.parent is None or o.parent.as_pointer() not in project_sources]
    old_locations={o.as_pointer():o.location.copy() for o in roots+project_roots}
    delta=(old-target)/1000.0
    for obj in roots+project_roots: obj.location.x += delta
    try:
        for obj in roots+project_roots:
            assert abs((obj.location-old_locations[obj.as_pointer()]).x-delta)<1e-6, obj.name
        propset=next(v for k,v in ps.items() if k=="Bathroom_CoordinationFrame")
        pset.edit_pset(model,pset=model.by_id(propset["id"]),properties={"LocalToProjectXMm":target})
        marker=ps.get("Bathroom_FrameRebase",{})
        mps=model.by_id(marker["id"]) if marker else pset.add_pset(model,product=room,name="Bathroom_FrameRebase")
        pset.edit_pset(model,pset=mps,properties={"FromMm":old,"ToMm":target,
            "SourceObjectsShiftedLocalMm":round(delta*1000,3),
            "ProjectCoordinateSourceObjectsShiftedMm":round(delta*1000,3),
            "ProjectCoordinateSourceObjectCount":len(project_sources),
            "WorldGeometryPreserved":True,
            "Reference":"surveyed Bathroom wall C inside face"})
        log=ifcopenshell.validate.json_logger(); ifcopenshell.validate.validate(model,log)
        assert not log.statements,log.statements[:3]
        tmp=model_path.with_suffix(".ifc.tmp")
        model.write(str(tmp)); os.replace(tmp,model_path)
    except Exception:
        for obj in roots+project_roots: obj.location=old_locations[obj.as_pointer()]
        raise
    import house_scene_views
    build_result=house_scene_views.build(project)
    assert set(s.name for s in bpy.data.scenes)==set(MAIN_SCENES)
    after_views=_bath_view_signature()
    assert before_views.keys()==after_views.keys(), (len(before_views),len(after_views))
    changed={key:(before_views[key],after_views[key]) for key in before_views
             if any(abs(a-b)>0.02 for a,b in zip(before_views[key],after_views[key]))}
    assert not changed, list(changed.items())[:5]
    saved=ifcopenshell.open(str(model_path))
    saved_room=next(e for e in saved.by_type("IfcSpace") if e.Name=="Bathroom")
    assert get_psets(saved_room)["Bathroom_CoordinationFrame"]["LocalToProjectXMm"]==target
    report={"status":"rebased","frame_x_mm":target,"wall_c_inside_x_mm":target,
        "source_objects_rebased":len(unique),"source_roots_shifted":len(roots),
        "project_coordinate_sources_rebased":len(project_sources),
        "project_coordinate_roots_shifted":len(project_roots),
        "world_geometry_preserved":True,"view_bounds_unchanged":len(changed)==0,
        "view_instances_checked":len(before_views),"view_build":build_result}
    (project/"exports/bathroom_frame_rebase.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    return report
