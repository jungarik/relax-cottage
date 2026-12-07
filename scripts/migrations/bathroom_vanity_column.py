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

def build(project):
    project=Path(project)
    path=project/'models/house.ifc'
    m=ifcopenshell.open(str(path))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    local=Vector(bathroom_offset(room))
    body=get_context(m,'Model','Body','MODEL_VIEW')
    existing=get_psets(room).get('Bathroom_VanityColumnCoordination')
    assert not existing, 'The documented vanity shift is already applied.'
    objects=bpy.data.objects
    targets=[o for o in objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot') and o.name.startswith(PREFIXES)]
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
            old_world.translation.x+=SHIFT
            o.matrix_world=old_world
        else:
            points,mode=datasets[o.name]
            if mode=='shift':
                old_world.translation.x+=SHIFT
                o.matrix_world=old_world
                if guid and guid not in physical:physical[guid]=None
            else:
                changed=[]
                for point in points:
                    point=point.copy()
                    if mode=='trim':
                        point.x=min(point.x+SHIFT,2.618 if 'tile' in o.name else 2.619)
                    elif point.x>-.070 and not ('wall-side rail' in o.name and point.x<-.070+1e-8):
                        point.x+=SHIFT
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
            place[:3,3]/=1000;place[0,3]+=SHIFT
            geometry.edit_object_placement(m,product=e,matrix=place,is_si=True)
        else:replace(e,*payload)

    for cp in objects:
        src=sources.get(cp.get('SceneViewSource'))
        if src and cp.type=='MESH' and src.type=='MESH':cp.data=src.data
    for sc in bpy.data.scenes:
        for o in sc.objects:
            if o.get('SceneViewSource') in ('Bathroom washbasin waste outlet','Bathroom washer waste outlet'):
                o['CoordinationNote']='Existing downstream route retained; shifted fixtures require connection coordination'

    support_group=bpy.data.collections.new('Bathroom countertop C-side front pier')
    for title in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        bpy.data.collections[title].children.link(support_group)
    products=[]
    pier=root.create_entity(m,ifc_class='IfcWall',name='Bathroom countertop C-side front masonry pier')
    products.append(pier)
    identifiers=[]
    def part(name,v,faces,ifc_type,blender_material,kind):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(v,[],faces);mesh.update()
        if blender_material:mesh.materials.append(bpy.data.materials[blender_material])
        o=bpy.data.objects.new(name,mesh);support_group.objects.link(o)
        o['EngineeringCategory']='Structure';o['EngineeringRoom']='Bathroom'
        e=root.create_entity(m,ifc_class=ifc_type,name=name)
        q=np.eye(4);q[:3,3]=tuple(local)
        geometry.edit_object_placement(m,product=e,matrix=q,is_si=True)
        rep=geometry.add_mesh_representation(m,context=body,vertices=[v],faces=[faces])
        geometry.assign_representation(m,product=e,representation=rep)
        if kind:
            mm=next(q for q in m.by_type('IfcMaterial') if q.Name==kind)
            material.assign_material(m,products=[e],type='IfcMaterial',material=mm)
        o['IFC GlobalId']=e.GlobalId
        identifiers.append(e.GlobalId)
        for style in ('schematic','furniture'):
            cp=o.copy();cp.name=f'VIEW {style} Bathroom | '+name
            bpy.data.collections[f'VIEW | {style} | Bathroom | Structure'].objects.link(cp)
            cp.parent=bpy.data.objects[f'VIEW frame | {style} | Bathroom']
            cp.matrix_parent_inverse=Matrix.Identity(4)
            cp['SceneViewSource']=name;cp['SceneViewStyle']=style;cp['SceneViewRoom']='Bathroom'
            follow=cp.constraints.new('COPY_TRANSFORMS')
            follow.target=o;follow.target_space='WORLD';follow.owner_space='LOCAL'
        return e
    footprint=box(-.053,1.519,.012,1.769)
    children=[]
    for row in range(8):
        z=row*.135
        v,faces=extrude(footprint,z,z+.015)
        children.append(part(f'Mortar support C-side pier bed {row+1:02d}',v,faces,'IfcBuildingElementPart',
                    'Brick support · mortar','Masonry mortar - support; unselected'))
        if row<7:
            v,faces=extrude(footprint,z+.015,z+.135)
            children.append(part(f'Brick support C-side pier course {row+1:02d}',v,faces,'IfcBuildingElementPart',
                    'Brick support · clay','Brick250x120x65 - countertop support'))
    aggregate.assign_object(m,products=children,relating_object=pier)
    for side,shape,mapper in (
        ('front',box(-.053,.12,.012,.960),lambda u,v,d:(u,1.519-d,v)),
        ('washer side',box(1.519,.12,1.769,.960),lambda u,v,d:(.012+d,u,v)),
        ('rear',box(-.053,.12,.012,.960),lambda u,v,d:(u,1.769+d,v))):
        for row in range(2):
            z=.12+.6*row
            cut=shape.intersection(box(-10,z+.001,10,z+.599))
            mesh=solid_mesh('Pier tile temporary mesh',cut,mapper,(shape.bounds[0],z),.6,True)
            e=part(f'Bathroom tile | C-side pier {side} {row+1}',[tuple(v.co) for v in mesh.vertices],
                   [list(f.vertices) for f in mesh.polygons],'IfcCovering','Tile · Foggy grey 600 × 600',None)
            e.PredefinedType='CLADDING';products.append(e)
            tile=bpy.data.objects[e.Name]
            uv=tile.data.uv_layers.new(name='Tile photo')
            for i,value in enumerate(mesh.uv_layers.active.data):uv.data[i].uv=value.uv
            tile['SchematicFinishFace']=True
            bpy.data.meshes.remove(mesh)
    spatial.assign_container(m,products=products,relating_structure=room)
    info=pset.add_pset(m,product=room,name='Bathroom_VanityColumnCoordination')
    pset.edit_pset(m,pset=info,properties={'ShiftAwayFromWallCMm':92,'PierWidthMm':65,
        'PierDepthMm':250,'PierHeightFromRoughScreedMm':960,'WCBoxShorteningAtShowerMm':92,
        'ShowerPartitionFixed':True,'PierTile':'Foggy 600 × 600','DrainageStatus':'Fixed downstream network; shifted connections require coordination'})
    path_tmp=path.with_suffix('.ifc.tmp')
    m.write(str(path_tmp))
    verified=ifcopenshell.open(str(path_tmp))
    assert all(verified.by_guid(k).Representation for k in identifiers)
    path_tmp.replace(path)
    print('Coordinated products',len(placements),'new pieces',len(identifiers))
