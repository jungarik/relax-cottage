"""Show kitchen, bathroom and boiler room together in the working Blender file."""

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
import bpy
from mathutils import Vector


def build(project):
    project=Path(project)
    source=bpy.data.scenes['Kitchen and Bathroom - IFC preview']
    name='House - kitchen bathroom boiler room'
    scene=bpy.data.scenes.get(name)
    if scene is None:
        scene=source.copy();scene.name=name
    else:
        for obj in source.objects:
            if obj.name not in scene.objects:scene.collection.objects.link(obj)
    scene.world=source.world
    scene['Contents']='Kitchen + bathroom + boiler room together; shared walls retained'
    scene['GeometrySource']='Existing coordinated IFC preview; latest kitchen shell included'
    scene['LevelReference']='Existing room transforms retained; cross-room rough-floor levelling is unmeasured'
    # Keep shared source objects: subsequent geometry refreshes update this view too.
    collection_name='House coordinated room labels'
    col=bpy.data.collections.get(collection_name) or bpy.data.collections.new(collection_name)
    if collection_name not in scene.collection.children:scene.collection.children.link(col)
    for obj in list(col.objects):bpy.data.objects.remove(obj,do_unlink=True)
    material=bpy.data.materials.get('House room labels') or bpy.data.materials.new('House room labels')
    material.diffuse_color=(.95,.60,.12,1)
    for text,location in [('КУХНЯ',(4.05,1.50,.035)),('САНВУЗОЛ',(-2.20,1.,.055)),('КОТЕЛЬНЯ',(-6.60,1.,.055))]:
        data=bpy.data.curves.new(text,'FONT');data.body=text;data.size=.23;data.align_x='CENTER';data.align_y='CENTER'
        obj=bpy.data.objects.new('Room label '+text,data);col.objects.link(obj);obj.location=location;data.materials.append(material)
    bpy.context.window.scene=scene
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.shading.type='SOLID';space.shading.color_type='MATERIAL';space.shading.show_xray=False
            space.region_3d.view_location=(-.20,1.45,1.10)
            space.region_3d.view_distance=34
            space.region_3d.view_rotation=Vector((0,-4,9)).to_track_quat('Z','Y')
            space.region_3d.view_perspective='ORTHO'
            space.overlay.show_overlays=False
            space.clip_end=200
    assert all(name in scene.objects for name in ['A','B','C','D','Bathroom Wall A','Bathroom Wall B',
        'Bathroom Wall Exterior side','Boiler room wall A','Boiler room wall B','Boiler room wall C',
        'Kitchen floor reference','Bathroom floor reference','Boiler room floor reference'])
    names=['A','B','C','D','Bathroom Wall A','Bathroom Wall B','Bathroom Wall Exterior side',
           'Boiler room wall A','Boiler room wall B','Boiler room wall C']
    for obj in bpy.context.view_layer.objects:obj.select_set(False)
    for name in names:
        obj=scene.objects[name];obj.hide_set(False);obj.select_set(True)
    for area in bpy.context.window.screen.areas:
        if area.type=='VIEW_3D':
            region=next(r for r in area.regions if r.type=='WINDOW')
            with bpy.context.temp_override(area=area,region=region):
                bpy.ops.view3d.view_axis(type='TOP',align_active=False)
                bpy.ops.view3d.view_selected(use_all_regions=False)
    for obj in bpy.context.view_layer.objects:obj.select_set(False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return {'scene':scene.name,'objects':len(scene.objects),'rooms':['Kitchen','Bathroom','Boiler room'],'source_objects_linked':True}
