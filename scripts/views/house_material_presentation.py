"""Engineering view: matte material colours, service colours and thin component outlines."""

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
import bpy,json,hashlib


def apply(project,*,report_path=None):
    project=Path(project);before=hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    scene=bpy.data.scenes['01 House - schematic'];layer=scene.view_layers[0]
    wire=services=coloured=0
    for o in scene.objects:
        if not o.get('SceneViewSource') or o.type!='MESH':continue
        category=next((c.name.split(' | ')[-1] for c in o.users_collection if c.name.startswith('VIEW | ')), '')
        n=o['SceneViewSource'].lower()
        engineering=category=='Services' and not n.endswith('proposed recess')
        source=bpy.data.objects[o['SceneViewSource']]
        coloured_material=n.startswith(('aac ','brick support','mortar support')) or 'xps' in n or source.get('IFC GlobalId')=='1AdK5o3Mf6cQFjYvSnS_Fz'
        concrete='concrete ring beam' in n
        kitchen_aac=o.get('SceneViewRoom')=='Kitchen' and n in ('c','d')
        plywood_frame=n.startswith('bathroom countertop support | ')
        faces=engineering or coloured_material or concrete or kitchen_aac or plywood_frame or source.get("SchematicFinishFace")
        o.display_type='TEXTURED' if faces and not source.get('VentilationContour') else 'WIRE'
        o.show_in_front=False
        colour=None
        if concrete:colour=(.43,.44,.44,1)
        elif kitchen_aac or n.startswith('aac '):colour=(.78,.76,.70,1)
        elif n.startswith('brick support'):colour=(.56,.28,.17,1)
        elif n.startswith('mortar support'):colour=(.57,.55,.50,1)
        elif coloured_material and 'xps' not in n:colour=(.55,.56,.55,1)
        if colour is not None or coloured_material:
            if len(o.material_slots)==0:
                o.data=o.data.copy()
                o['PresentationMaterialCopy']=True
                o.data.materials.append(None)
            for i,slot in enumerate(o.material_slots):
                native=source.data.materials[i] if i<len(source.data.materials) else None
                if colour is None and native:
                    mat=native
                else:
                    rgba=colour or tuple(source.color)
                    key='Schematic matte | '+str(tuple(round(v,2) for v in rgba))
                    mat=bpy.data.materials.get(key) or bpy.data.materials.new(key)
                    mat.diffuse_color=rgba
                    mat.roughness=1
                slot.link='OBJECT'
                slot.material=mat
        if engineering:services+=1
        elif faces:coloured+=1
        else:wire+=1
    for o in scene.objects:
        if not o.get('SchematicContour') or not o.parent:continue
        show=not o.parent.hide_render and not o.parent.hide_viewport
        o.data.bevel_depth=.0005;o.data.bevel_resolution=0
        o.hide_render=not show
        if o.name in layer.objects:o.hide_set(not show or o.parent.hide_get(view_layer=layer),view_layer=layer)
    for room in ('Kitchen','Bathroom','Boiler'):
        key='VIEW | schematic | '+room;lc=layer.layer_collection.children.get(key)
        if lc:
            c=lc.children.get(key+' | Services')
            if c:c.exclude=False
    scene['Presentation']='Matte material colours and function-coloured services with thin outlines'
    bpy.context.window.scene=scene
    scene.display.shading.type='SOLID'
    scene.display.shading.color_type='MATERIAL'
    for screen in (bpy.context.screen,) if bpy.context.screen else ():
        for a in screen.areas:
            if a.type!='VIEW_3D':continue
            sp=a.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
            sp.shading.show_shadows=False;sp.shading.show_cavity=False;sp.shading.show_specular_highlight=False;sp.shading.show_xray=False
            sp.overlay.show_overlays=False
    import xps_service_display
    cutaway=xps_service_display.apply(scene)
    assert before==hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    result={'XPS_local_display_windows':cutaway,'style':'matte_materials_and_function_coloured_services','matte_material_meshes':coloured,'wire_context_meshes':wire,'shaded_service_meshes':services,'IFC_unchanged':True,'scene_count':len(bpy.data.scenes)}
    report_path=Path(report_path) if report_path else project/'exports/house_material_presentation.json'
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(result,indent=2),encoding='utf8')
    return result
