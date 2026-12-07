"""Exactly two working scenes; preserve generator sources in excluded collections.

restore_sources() temporarily reconstructs the old authoring scenes in memory
for existing generators. remove_scenes() requires explicit approved names. No extra .blend file is
created; no source object, geometry, material, camera or light is discarded.
"""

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

KEEP=('01 House - schematic','02 House - furniture')
STORE='SOURCE | Authoring data (hidden)'
MANIFEST='House source scene manifest'
SOURCE_NAMES=('Bathroom - entrance views','Bathroom - finish design','Bathroom - rough survey',
    'Bathroom cutaway render','House - kitchen bathroom boiler room','Kitchen','Kitchen - rough survey',
    'Kitchen and Bathroom - IFC preview','Kitchen and Bathroom - survey preview','Scene')
ROOM_VIEWS=('03 Kitchen - schematic','04 Kitchen - furniture','05 Bathroom - schematic',
    '06 Bathroom - furniture','07 Boiler room - schematic','08 Boiler room - furniture')


def _read_manifest():
    text=bpy.data.texts.get(MANIFEST)
    return json.loads(text.as_string()) if text and text.as_string() else {}


def restore_sources(project=None):
    """Call before a legacy source generator; compact after refreshing views."""
    manifest=_read_manifest();restored=[]
    for name,entry in manifest.items():
        if name in bpy.data.scenes:continue
        col=bpy.data.collections.get(entry['collection'])
        if col is None:raise RuntimeError('Missing source collection '+name)
        scene=bpy.data.scenes.new(name)
        scene['TemporaryAuthoringSource']=True
        for cname in entry.get('root_collections',[]):
            child=bpy.data.collections.get(cname)
            if child:scene.collection.children.link(child)
        for oname in entry.get('root_objects',[]):
            obj=bpy.data.objects.get(oname)
            if obj:scene.collection.objects.link(obj)
        if not entry.get('root_collections') and not entry.get('root_objects'):scene.collection.children.link(col)
        world=bpy.data.worlds.get(entry.get('world',''))
        if world:scene.world=world
        camera=bpy.data.objects.get(entry.get('camera',''))
        if camera:scene.camera=camera
        scene.render.resolution_x=entry['resolution'][0];scene.render.resolution_y=entry['resolution'][1]
        try:scene.render.engine=entry['engine']
        except TypeError:pass
        scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
        for key,value in entry.get('properties',{}).items():
            try:scene[key]=value
            except (TypeError,ValueError):pass
        layer=scene.view_layers[0]
        for objname,state in entry.get('hidden',{}).items():
            obj=bpy.data.objects.get(objname)
            if obj and objname in layer.objects:obj.hide_set(state,view_layer=layer)
        restored.append(name)
    return restored


def remove_scenes(project,scene_names,*,save=True,workspace_report_path=None,scene_views_report_path=None):
    """Remove only explicitly listed known scenes. Never purge object/data IDs."""
    project=Path(project)
    scene_names=tuple(scene_names)
    assert set(scene_names)<=set(SOURCE_NAMES+ROOM_VIEWS),'Unknown scene name; explicit review required'
    assert not set(scene_names)&set(KEEP)
    before={'scenes':len(bpy.data.scenes),'objects':len(bpy.data.objects),'meshes':len(bpy.data.meshes),
            'curves':len(bpy.data.curves),'file_bytes':(project/'models/house_preview.blend').stat().st_size}
    original_objects={o.name:o.as_pointer() for o in bpy.data.objects}
    original_data={kind:{d.name:d.as_pointer() for d in getattr(bpy.data,kind)} for kind in ('meshes','curves','materials','cameras','lights')}
    ifc_hash=hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    assert all(name in bpy.data.scenes for name in KEEP)
    for w in bpy.context.window_manager.windows:
        if w.scene.name not in KEEP:w.scene=bpy.data.scenes[KEEP[0]]
    store=bpy.data.collections.get(STORE) or bpy.data.collections.new(STORE)
    manifest=_read_manifest();removed=[]
    # Keep original authoring objects and collections, not the six redundant views.
    for name in scene_names:
        scene=bpy.data.scenes.get(name)
        if scene is None:continue
        numbered_view=name in ROOM_VIEWS
        if not numbered_view:
            collection_name='SOURCE | '+name
            col=bpy.data.collections.get(collection_name) or bpy.data.collections.new(collection_name)
            if col.name not in store.children:store.children.link(col)
            # A restored scene already contains its source wrapper; avoid self-links.
            for child in list(scene.collection.children):
                if child!=col and child!=store and child.name not in col.children:col.children.link(child)
            for obj in scene.collection.objects:
                if obj.name not in col.objects:col.objects.link(obj)
            props={}
            for key,value in scene.items():
                if isinstance(value,(str,int,float,bool)):props[key]=value
            manifest[name]={'collection':col.name,'world':scene.world.name if scene.world else '',
                'root_collections':[c.name for c in scene.collection.children if c!=col and c!=store],
                'root_objects':[o.name for o in scene.collection.objects],
                'camera':scene.camera.name if scene.camera else '',
                'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y],
                'properties':props,'hidden':{o.name:o.hide_get(view_layer=scene.view_layers[0]) for o in scene.objects}}
            if scene.world:scene.world.use_fake_user=True
        removed.append(name);bpy.data.scenes.remove(scene)
    text=bpy.data.texts.get(MANIFEST) or bpy.data.texts.new(MANIFEST)
    text.clear();text.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    # Excluded sources are retained for constraints/authoring, not drawn twice.
    for name in KEEP:
        scene=bpy.data.scenes[name]
        if store.name not in scene.collection.children:scene.collection.children.link(store)
        scene.view_layers[0].layer_collection.children[store.name].exclude=True
    bpy.context.window.scene=bpy.data.scenes[KEEP[0]]
    bpy.context.view_layer.update()
    assert not any(name in bpy.data.scenes for name in scene_names)
    assert all(name in bpy.data.objects and bpy.data.objects[name].as_pointer()==ptr for name,ptr in original_objects.items())
    for kind,entries in original_data.items():
        assert all(name in getattr(bpy.data,kind) and getattr(bpy.data,kind)[name].as_pointer()==ptr for name,ptr in entries.items()),kind
    assert ifc_hash==hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    # Linked geometry or explicitly tagged derived display caches retain source identity.
    copies=[o for o in bpy.data.objects if o.get('SceneViewSource')]
    for obj in copies:
        assert obj['SceneViewSource'] in bpy.data.objects
        source=bpy.data.objects[obj['SceneViewSource']]
        if obj.data is not source.data:
            assert any(obj.get(tag) for tag in ('ViewportBooleanCache','ViewportCurveResolution','ToiletLightweightProxy','XPSDisplayCutaway','PresentationMaterialCopy')),obj.name
            assert any(c.type=='COPY_TRANSFORMS' and c.target==source for c in obj.constraints),obj.name
    critical=['Kitchen existing sewer outlet Ø50 at rough screed','Bathroom wall C existing junction box 1',
              'Bathroom wall C existing junction box 2','Bathroom wall C boiler-light switch backbox',
              'Bathroom wall C boiler-light chase to JB2','Bathroom washer waste outlet','Bathroom washbasin waste outlet']
    scene=bpy.data.scenes[KEEP[0]];dg=bpy.context.evaluated_depsgraph_get()
    for source in critical:
        obj=next(o for o in scene.objects if o.get('SceneViewSource')==source)
        assert obj.visible_get(view_layer=scene.view_layers[0]),source
        original=bpy.data.objects[source];expected=obj.parent.matrix_world@original.matrix_world
        actual=obj.evaluated_get(dg).matrix_world
        assert max(abs(expected[i][j]-actual[i][j]) for i in range(4) for j in range(4))<1e-5,source
    if save:
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    result={'scenes':list(KEEP),'removed_scenes':removed,'source_scenes_stored_as_collections':list(manifest),
        'IFC_sha256_unchanged':ifc_hash,'critical_nodes_visible_and_positioned':critical,
        'object_geometry_material_camera_light_data_deleted':False,'before':before,
        'after':{'scenes':len(bpy.data.scenes),'objects':len(bpy.data.objects),'meshes':len(bpy.data.meshes),
                 'curves':len(bpy.data.curves),'file_bytes':(project/'models/house_preview.blend').stat().st_size}}
    workspace_report_path=Path(workspace_report_path) if workspace_report_path else project/'exports/two_scene_workspace.json'
    workspace_report_path.parent.mkdir(parents=True,exist_ok=True)
    workspace_report_path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    f=Path(scene_views_report_path) if scene_views_report_path else project/'exports/house_scene_views.json'
    if f.exists():
        r=json.loads(f.read_text());r['scenes']=[x for x in r['scenes'] if x['scene'] in KEEP]
        r['source_storage']='Excluded SOURCE collection; authoring scenes reconstructed temporarily when needed'
        f.write_text(json.dumps(r,indent=2),encoding='utf-8')
    return result
