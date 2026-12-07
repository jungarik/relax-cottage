"""Lightweight toilet presentation; keep manufacturer source mesh and IFC intact."""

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


def apply():
    result=[]
    for scene in bpy.data.scenes:
        if scene.name not in ('01 House - schematic','02 House - furniture'):continue
        bpy.context.window.scene=scene
        bpy.context.view_layer.update()
        for obj in list(scene.objects):
            name=obj.get('SceneViewSource','')
            if 'Duravit factory IFC bowl and seat' not in name or obj.get('ToiletLightweightProxy'):continue
            source=bpy.data.objects[name]
            low=Vector(tuple(min(v.co[i] for v in source.data.vertices) for i in range(3)))
            high=Vector(tuple(max(v.co[i] for v in source.data.vertices) for i in range(3)))
            for mod in list(obj.modifiers):
                if mod.type=='DECIMATE':obj.modifiers.remove(mod)
            mod=obj.modifiers.new('Toilet presentation reduction','DECIMATE');mod.ratio=.06
            bpy.context.view_layer.update()
            mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            mesh.name='Toilet lightweight scene silhouette'
            reduced_low=Vector(tuple(min(v.co[i] for v in mesh.vertices) for i in range(3)))
            reduced_high=Vector(tuple(max(v.co[i] for v in mesh.vertices) for i in range(3)))
            for vertex in mesh.vertices:
                vertex.co=Vector(tuple(low[i]+(vertex.co[i]-reduced_low[i])*(high[i]-low[i])/(reduced_high[i]-reduced_low[i]) for i in range(3)))
            for face in mesh.polygons:face.use_smooth=False
            obj.modifiers.remove(mod);obj.data=mesh
            obj['ToiletLightweightProxy']=True
            obj['RepresentationNote']='simplified_scene_silhouette; source_manufacturer_mesh_and_IFC_retained; bounding_extents_preserved'
            assert len(mesh.polygons)<650
            result.append({'scene':scene.name,'source_faces':len(source.data.polygons),'scene_faces':len(mesh.polygons)})
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    return result
