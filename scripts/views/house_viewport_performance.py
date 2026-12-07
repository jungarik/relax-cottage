"""Navigation-only display optimisation. Source assets and IFC remain authoritative."""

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
import json,hashlib
import bpy


def apply(project,*,report_path=None):
    project=Path(project)
    digest=hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    sources={o.name:(o.data.as_pointer() if o.data else None,tuple(v for r in o.matrix_world for v in r))
             for o in bpy.data.objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot')}
    lights=[]
    for o in bpy.data.objects:
        if o.type=='LIGHT' and not o.get('BathroomDesignLight'):
            o.hide_viewport=True;o.hide_render=True;lights.append(o.name)
    frozen=0;lod=0;curve_copies=0
    for sn in ('01 House - schematic','02 House - furniture'):
        scene=bpy.data.scenes[sn];bpy.context.window.scene=scene
        # Only interactive subdivision is limited; render subdivision is retained.
        scene.render.use_simplify=True;scene.render.simplify_subdivision=0
        bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
        for obj in list(scene.objects):
            if not obj.get('SceneViewSource'):continue
            if obj.type=='MESH' and not obj.get('LiveBasinBore') and not obj.get('ViewportBooleanCache') and any(m.type=='BOOLEAN' and m.show_viewport for m in obj.modifiers):
                # Freeze the exact evaluated cutaway result on this generated VIEW only.
                # Authoring meshes and all source Boolean cutters/modifiers stay intact.
                evaluated=obj.evaluated_get(dg)
                cache=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=dg)
                cache.name='VIEW CACHE | '+obj.name
                obj.data=cache
                for mod in list(obj.modifiers):
                    if mod.type!='NODES':obj.modifiers.remove(mod)
                for face in cache.polygons:face.use_smooth=False
                obj['ViewportBooleanCache']=True
                obj['CachePolicy']='exact_evaluated_display_mesh; rebuilt_by_house_scene_views; source_BIM_untouched'
                frozen+=1
            if obj.type=='MESH' and len(obj.data.polygons)>7000:
                existing=next((m for m in obj.modifiers if m.name=='Viewport only - lightweight fittings'),None)
                if existing is None:
                    mod=obj.modifiers.new('Viewport only - lightweight fittings','DECIMATE')
                    mod.ratio=.35;mod.show_viewport=True;mod.show_render=False
                    obj['ViewportLOD']='35_percent_display_faces_only; full_mesh_for_render_and_IFC'
                    lod+=1
            if obj.type=='CURVE' and not obj.get('ViewportCurveResolution') and obj.data.resolution_u>4 and any(s.type=='BEZIER' for s in obj.data.splines):
                data=obj.data.copy();data.name='VIEW CURVE | '+obj.name
                data.render_resolution_u=data.render_resolution_u or data.resolution_u
                data.resolution_u=4;obj.data=data;obj['ViewportCurveResolution']=True;curve_copies+=1
        scene['ViewportPerformance']='SOLID studio; shadows/cavity/specular disabled; exact cutaway caches; viewport-only fitting LOD'
    import toilet_scene_proxy
    toilet_proxy=toilet_scene_proxy.apply()
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
            space.shading.light='STUDIO';space.shading.show_shadows=False
            space.shading.show_cavity=False;space.shading.show_specular_highlight=False
            space.shading.show_xray=False;space.overlay.show_overlays=False
    bpy.context.view_layer.update()
    for name,(data,matrix) in sources.items():
        obj=bpy.data.objects[name]
        assert (obj.data.as_pointer() if obj.data else None)==data,name
        assert tuple(v for r in obj.matrix_world for v in r)==matrix,name
    assert digest==hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    result={'toilet_proxy':toilet_proxy,'shadows':False,'cavity':False,'scene_lights_disabled':lights,
        'view_boolean_caches_created':frozen,'viewport_only_lod_added':lod,
        'view_curve_resolution_copies':curve_copies,'source_meshes_and_transforms_preserved':True,
        'IFC_unchanged':True,'saved_scenes':len(bpy.data.scenes),
        'navigation_fps':'not_measured; no_speedup_percentage_claimed'}
    report_path=Path(report_path) if report_path else project/'exports/house_viewport_performance.json'
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(result,indent=2),encoding='utf8')
    return result
