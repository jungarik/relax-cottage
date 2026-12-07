"""Coordinate wall-C vanity column and the shortened WC boxing."""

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
from mathutils import Vector, Matrix
import re
import bpy
import ifcopenshell
import numpy as np
from ifcopenshell.api import root,geometry,material,pset,spatial,aggregate
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from shapely.geometry import box
from bathroom_undermount_revision import extrude
from bathroom_tile_layout import solid_mesh
from room_coordination import bathroom_offset

SHIFT=.092
PREFIXES=(
 'Bathroom countertop','Finished Bathroom countertop','PREVIEW Bathroom countertop',
 'Vessel basin 600','Bathroom mirror rectangle','Vanity 800','Vanity drawer','Vanity cabinet shadow',
 'Vanity recessed plinth','Washer illustrative','Washer control','Washer dial','Washer display','Washer door',
 'Socket plate','Socket inset','Socket contact','Bathroom mirror left light','Bathroom mirror right light',
 'Mirror left wire outlet','Mirror left wire chase','Mirror right wire outlet','Mirror right wire chase',
 'Bathroom WC gypsumboard face','Bathroom WC gypsumboard top','Bathroom WC gypsumboard shower return',
 'Bathroom wall-hung WC pan','Bathroom WC carrier frame','Bathroom concealed WC cistern','Bathroom WC flush plate',
 'WC shelf accessory','Cistern flush button','Finished Duravit','Brick support R','Mortar support bed',
 'Mortar support vertical','Bathroom tile | Countertop support','Bathroom tile | WC boxing',
 'Finish joint backing | WC boxing','Basin waste tailpiece ·','Schematic basin mixer')
TRIM=('Bathroom WC gypsumboard face','Bathroom WC gypsumboard top','Bathroom tile | WC boxing front',
      'Bathroom tile | WC boxing top','Finish joint backing | WC boxing')
NARROW=('Bathroom WC gypsumboard shower return',)

def restore_previous_layout(project):
    project=Path(project)
    path=project/'models/house.ifc'
    m=ifcopenshell.open(str(path))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    local=Vector(bathroom_offset(room))
    body=get_context(m,'Model','Body','MODEL_VIEW')
    existing=get_psets(room).get('Bathroom_VanityColumnCoordination')
    assert existing and existing['ShiftAwayFromWallCMm']==92
    objects=bpy.data.objects
    targets=[o for o in objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot') and o.name.startswith(PREFIXES)]
    pier_collection=bpy.data.collections['Bathroom countertop C-side front pier']
    targets=[o for o in targets if o.name not in pier_collection.objects]
    sources={o.name:o for o in targets}
    physical={}
    datasets={}
    matrices={o.name:o.matrix_world.copy() for o in targets}
    # Snapshot geometry before moving any parented parts.
    for o in targets:
        if o.type!='MESH':
            continue
        if o.name.startswith(NARROW):
            continue
        points=[o.matrix_world@v.co for v in o.data.vertices]
        if not points:
            continue
        in_room=(min(q.x for q in points)>-.5)
        x1=max(q.x for q in points)
        mode='shift'
        if o.name.startswith(TRIM):
            mode='trim'
        elif o.name in ('Bathroom countertop','Finished Bathroom countertop','Finished Bathroom countertop.001') or o.name.startswith('PREVIEW Bathroom countertop') and 'support' not in o.name:
            mode='extend'
        elif o.name.startswith('Bathroom countertop support | wall-side rail'):
            mode='extend'
        if mode!='shift' and not in_room:
            mode='shift'
        datasets[o.name]=(points,mode)
    def replace(e,world,faces):
        if not e.Representation:return
        place=np.linalg.inv(get_local_placement(e.ObjectPlacement));place[:3,3]/=1000
        pts=[tuple(float(v) for v in (place@np.array([*q,1]))[:3]) for q in world]
        for old in list(e.Representation.Representations):
            geometry.unassign_representation(m,product=e,representation=old)
            geometry.remove_representation(m,representation=old)
        rep=geometry.add_mesh_representation(m,context=body,vertices=[pts],faces=[faces])
        geometry.assign_representation(m,product=e,representation=rep)
    def rank(o):
        return (o.name not in ('Bathroom countertop','Bathroom WC gypsumboard face','Bathroom WC gypsumboard top'),
                not any(c.name.startswith('SOURCE | Bathroom - rough') for c in o.users_collection),o.name)
    for o in sorted(targets,key=rank):
        guid=o.get('IFC GlobalId') or o.get('IFC_GlobalId')
        if o.name.startswith(NARROW):continue
        old_world=matrices[o.name].copy()
        if o.name not in datasets:
            old_world.translation.x-=SHIFT
            o.matrix_world=old_world
        else:
            points,mode=datasets[o.name]
            if mode=='shift':
                old_world.translation.x-=SHIFT
                o.matrix_world=old_world
                if guid and guid not in physical:physical[guid]=None
            else:
                changed=[]
                for point in points:
                    point=point.copy()
                    if mode=='trim':
                        limit=2.618 if 'tile' in o.name else 2.619
                        point.x=point.x-SHIFT if point.x<limit-1e-6 else 2.619
                    elif point.x>-.070 and not ('wall-side rail' in o.name and point.x<-.070+1e-8):
                        point.x-=SHIFT
                    changed.append(point)
                inv=old_world.inverted()
                mesh=o.data.copy()
                for v,q in zip(mesh.vertices,changed):v.co=inv@q
                mesh.update();o.data=mesh
                if guid:
                    payload=([tuple(q+local) for q in changed],[list(f.vertices) for f in mesh.polygons])
                    if guid not in physical or physical[guid] is None:physical[guid]=payload
    # The former rectangular service outlet placement is outside this furniture migration.
    for guid in ('1uQJpaxojCIQLdFQCUhKP2',):
        physical[guid]=None
    for e in m.by_type('IfcProduct'):
        name=e.Name or ''
        if any(substr in name.lower() for substr in ('basin socket','basin cold wall','basin hot wall')):continue
        if name.startswith(('Bathroom washer electrical','Bathroom washer socket','Bathroom basin socket')):
            physical.setdefault(e.GlobalId,None)
    placements={}
    for gid,payload in physical.items():
        try:e=m.by_guid(gid)
        except RuntimeError:continue
        if not e.ObjectPlacement:continue
        placements[gid]=get_local_placement(e.ObjectPlacement)
    for gid,place in placements.items():
        e=m.by_guid(gid)
        payload=physical[gid]
        if payload is None:
            place[:3,3]/=1000;place[0,3]-=SHIFT
            geometry.edit_object_placement(m,product=e,matrix=place,is_si=True)
        else:replace(e,*payload)

    for cp in objects:
        src=sources.get(cp.get('SceneViewSource'))
        if src and cp.type=='MESH' and src.type=='MESH':cp.data=src.data
    for sc in bpy.data.scenes:
        for o in sc.objects:
            if o.get('SceneViewSource') in ('Bathroom washbasin waste outlet','Bathroom washer waste outlet'):
                if 'CoordinationNote' in o:del o['CoordinationNote']


    for o in objects:
        if not o.get('SceneViewSource') and o.name.startswith('Bathroom washer socket box '):
            o.location.x-=SHIFT
    doomed={o.name for o in pier_collection.objects}
    ids={o.get('IFC GlobalId') for o in pier_collection.objects if o.get('IFC GlobalId')}
    pier=next(e for e in m.by_type('IfcWall') if e.Name=='Bathroom countertop C-side front masonry pier')
    for gid in ids:
        root.remove_product(m,product=m.by_guid(gid))
    root.remove_product(m,product=pier)
    pset.remove_pset(m,product=room,pset=m.by_id(existing['id']))
    for o in list(objects):
        if o.name in doomed or o.get('SceneViewSource') in doomed or (o.get('SchematicContour') and o.parent and o.parent.get('SceneViewSource') in doomed):
            bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.collections.remove(pier_collection)
    tmp=path.with_suffix('.ifc.tmp')
    m.write(str(tmp));tmp.replace(path)
    print('Restored placements:',len(placements),'removed pier components:',len(ids))
