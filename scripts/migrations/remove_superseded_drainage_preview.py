"""Explicit user deletion of 31 superseded DN40 preview objects and view copies.

Current DN32/DN50 objects and IFC are untouched. Two legacy sockets reuse the
GlobalIds of current DN32 outlet products, so those IFC products must survive.
No general orphan purge or unrelated asset removal is performed.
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
import json,hashlib,sys,importlib
import bpy


NAMES=(
 'Washer · tube Ø40','Washer · elbow','Washer · socket',
 'Washer · tube Ø40.001','Washer · elbow.001','Washer · socket.001',
 'Washer · tube Ø40.002','Washer · elbow.002','Washer · socket.002','Washer · tube Ø40.003',
 'Washbasin · tube Ø40','Washbasin · elbow','Washbasin · socket',
 'Washbasin · tube Ø40.001','Washbasin · elbow.001','Washbasin · socket.001',
 'Washbasin · tube Ø40.002','Washbasin · elbow.002','Washbasin · socket.002','Washbasin · tube Ø40.003',
 'Ø40 vertical collector','Ø40/40 · 45° wye branch','Ø40/40 · wye body','Ø40 branch socket',
 'washer Ø40 · open wall socket','washbasin Ø40 · open wall socket',
 'Ø50 floor riser · retained','Ø50 to Ø40 reducer · at floor riser',
 'Ø40 floor bend · fitting envelope pending','Ø40 floor run','Ø40 wall foot bend · fitting envelope pending')


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    digest=hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    col=bpy.data.collections['Countertop waste - concealed wall B']
    targets=[o for o in col.objects if o.name in NAMES]
    assert all('superseded_socket_assembly' in str(o.get('Status','')) for o in targets)
    names={o.name for o in targets}
    active=[o for name in ['Countertop waste - shared socket assembly','Shower waste connection - proposed'] for o in bpy.data.collections[name].objects]
    active_signature={o.name:(o.as_pointer(),o.data.as_pointer()) for o in active}
    doomed=set(targets)|{o for o in bpy.data.objects if o.get('SceneViewSource') in names}
    while True:
        children={o for o in bpy.data.objects if o.parent in doomed}
        extra=children-doomed
        if not extra:break
        assert all(o.get('SchematicContour') for o in extra)
        doomed.update(extra)
    data={o.data for o in doomed if o.type in ('MESH','CURVE','FONT')}
    assert not {o.data for o in active}&data,'A live object still uses the targeted legacy datablock'
    deleted_names=sorted(o.name for o in doomed)
    for o in doomed:bpy.data.objects.remove(o,do_unlink=True)
    deleted_data=[]
    for block in data:
        if block.users==0:
            deleted_data.append(block.name)
            if isinstance(block,bpy.types.Mesh):bpy.data.meshes.remove(block)
            else:bpy.data.curves.remove(block)
    assert all(name not in bpy.data.objects for name in names)
    assert all(bpy.data.objects[name].as_pointer()==ptr and bpy.data.objects[name].data.as_pointer()==dat for name,(ptr,dat) in active_signature.items())
    import house_scene_views
    importlib.reload(house_scene_views);house_scene_views.build(project)
    assert all(not o.get('SceneViewSource') in NAMES for o in bpy.data.objects)
    scene=bpy.data.scenes['01 House - schematic'];bpy.context.window.scene=scene;bpy.context.view_layer.update()
    for source in bpy.data.collections['Shower waste connection - proposed'].objects:
        cp=next(o for o in scene.objects if o.get('SceneViewSource')==source.name)
        assert cp.visible_get(view_layer=scene.view_layers[0]) and cp.display_type!='WIRE'
    assert digest==hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    assert len(bpy.data.scenes)==2
    report={'deleted_legacy_source_objects':sorted(names),'deleted_source_and_view_objects':deleted_names,
        'deleted_only_targeted_unused_datablocks':deleted_data,'active_countertop_components':len(bpy.data.collections['Countertop waste - shared socket assembly'].objects),
        'active_shower_components':len(bpy.data.collections['Shower waste connection - proposed'].objects),
        'IFC_sha256_unchanged':digest,'current_outlet_GlobalIds_retained':True,'scene_count':2}
    (project/'exports/removed_superseded_drainage_preview.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
