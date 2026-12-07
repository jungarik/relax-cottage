"""Relocate derived shower drain preview and repair only its illustrative finish opening."""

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

import bpy
from mathutils import Vector
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets

def ensure_axis(model,target_y=2.079):
    collection=bpy.data.collections["FALA Olimp 900 - shower drain"]
    plate=bpy.data.objects["FALA · Olimp grille - pattern illustrative"]
    coords=[v.co.y for v in plate.data.vertices]
    old=(min(coords)+max(coords))/2
    shift=target_y-old
    if abs(shift)>1e-7:
        x0=2.939+.0212;x1=3.879-.0212
        old_front=old-.0338;new_front=target_y-.0338
        faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        def box(name,lo,hi):
            x,y,z=lo;a,b,c=hi
            mesh=bpy.data.meshes.new(name);mesh.from_pydata([(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)],[],faces);mesh.update()
            return bpy.data.objects.new(name,mesh)
        # Refill the narrow old strip revealed ahead of the moved drain in each finish proposal.
        floors=[o for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("Floor tile 600 nominal")]
        for obj in floors:
            pts=[obj.matrix_world@Vector(v) for v in obj.bound_box]
            if max(p.y for p in pts)<old_front or min(p.y for p in pts)>new_front:continue
            xa=max(x0,min(p.x for p in pts));xb=min(x1,max(p.x for p in pts))
            if xb<=xa:continue
            patch=box("Finish floor repair after drain relocation",(xa,old_front,.119),(xb,new_front,.120))
            for col in obj.users_collection:col.objects.link(patch)
            for mat in obj.data.materials:patch.data.materials.append(mat)
            patch["Status"]="illustrative_finish_repair; no_structural_floor_cut"
        for obj in collection.objects:
            if obj.type=="MESH":
                for vertex in obj.data.vertices:vertex.co.y+=shift
                obj.data.update()
        # Extend the illustrative finish opening to the new rear edge.
        cutter=box("temporary relocated drain opening",(x0,target_y-.0338,.09),(x1,target_y+.0338,.13))
        original=bpy.context.window.scene
        for obj in list(bpy.data.objects):
            if obj.type!="MESH" or not obj.name.startswith(("Floor tile 600 nominal","Floor grout bed")):continue
            pts=[obj.matrix_world@Vector(v) for v in obj.bound_box]
            if max(p.x for p in pts)<=x0 or min(p.x for p in pts)>=x1 or max(p.y for p in pts)<=target_y-.0338:continue
            scene=next((sc for sc in bpy.data.scenes if obj.name in sc.objects),None)
            if scene is None:continue
            bpy.context.window.scene=scene
            # Link the temporary cutter to the same scene.
            if cutter.name not in scene.objects:scene.collection.objects.link(cutter)
            mod=obj.modifiers.new("Relocated drain opening","BOOLEAN");mod.operation="DIFFERENCE";mod.object=cutter
            bpy.context.view_layer.objects.active=obj
            if obj.data.users>1:obj.data=obj.data.copy()
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter,do_unlink=True);bpy.context.window.scene=original
    terminal=next(o for o in model.by_type("IfcWasteTerminal") if o.Name=="Bathroom shower linear drain - FALA Olimp 900")
    group=get_psets(terminal)["FALA_Olimp_ProductAndPlacement"]
    pset.edit_pset(model,pset=model.by_id(group["id"]),properties={
        "PreviewAxisFromRoughWallBMm":round((2.139-target_y)*1000,1),
        "PreviewFinishedWallToChannelRearMm":round((2.119-target_y-.035)*1000,1),
        "PreviewFlangeUnderProposedWallFinishMm":round((target_y+.055-2.119)*1000,1),
        "PlacementStatus":"proposal_shifted15mm_towardB_to_fit_long_eccentric_reducer",
        "WaterproofingDetail":"flange_under_wall_finish_pending_selected_installation"})
    return shift
