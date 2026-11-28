"""Circular bends for manifold PEX above the bathroom XPS."""
from math import acos,tan,ceil,cos
from pathlib import Path
from itertools import combinations
import bpy
import ifcopenshell
import numpy as np
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from bathroom_manifold_routes import centreline,shell
from room_coordination import bathroom_offset

RADIUS=.048
CONFIG=(
 ('cold washer','cold',1,'PEX16 cold supply · axis 7 mm into rough wall',None,.42),
 ('cold basin and existing WC tee','cold',3,'Basin cold · PEX16 proposed descent',None,1.19),
 ('cold hygiene shower','cold',5,'Hygiene cold · PEX16 descent to XPS',2.470,.72),
 ('cold main shower','cold',7,'Shower cold · PEX16 descent to XPS',2.830,.42),
 ('hot basin','hot',2,'Basin hot · PEX16 proposed descent',None,1.13),
 ('hot hygiene shower','hot',4,'Hygiene hot · PEX16 descent to XPS',2.525,.86),
 ('hot main shower','hot',6,'Shower hot · PEX16 descent to XPS',2.890,.54),
)

def bends(points):
    p=[Vector(v) for v in points]
    before=[0.0]*len(p);after=[0.0]*len(p);arcs={}
    for i,(a,b,c) in enumerate(zip(p,p[1:],p[2:]),1):
        u=(b-a).normalized();v=(c-b).normalized()
        angle=acos(max(-1,min(1,u.dot(v))))
        if angle<1e-5:continue
        distance=RADIUS*tan(angle/2)
        before[i]=after[i]=distance
        begin=b-u*distance
        centre=begin+RADIUS*(v-u*cos(angle)).normalized()
        axis=u.cross(v).normalized()
        steps=max(8,ceil(angle/.08))
        arcs[i]=[centre+Quaternion(axis,angle*k/steps)@(begin-centre) for k in range(steps+1)]
    for i,(a,b) in enumerate(zip(p,p[1:])):
        assert (b-a).length+1e-6>=after[i]+before[i+1],(tuple(a),tuple(b),after[i]+before[i+1])
    result=[p[0]]
    for i in range(1,len(p)-1):result.extend(arcs.get(i,[p[i]]))
    result.append(p[-1])
    unique=[result[0]]
    for q in result[1:]:
        if (q-unique[-1]).length>1e-6:unique.append(q)
    return unique

def plan(cold_shift=0):
    result=[]
    for name,service,index,src,approach,turn in CONFIG:
        valve=bpy.data.objects[f'Bathroom {service} potable-water manifold branch shutoff {index}']
        target=bpy.data.objects[src]
        original=centreline(target)
        low=min((original[0],original[-1]),key=lambda v:v.z)
        end=Vector((low.x,low.y,.180))
        x,y,z=valve.location
        if service=='cold': y+=cold_shift
        start=Vector((x,y,z-.029))
        level=.080
        change=0.
        if approach is not None:change=.035 if service=='hot' else -.035
        exit_x=x+change
        route=[start]
        if change:
            route.extend(((x,y,start.z-.090),(exit_x,y,start.z-.180)))
        route.append((exit_x,y,level))
        if 'hygiene' in name:
            approach=2.47 if service=='cold' else 2.525
            turn=.960 if service=='cold' else .790
        elif 'main shower' in name:
            approach=2.83 if service=='cold' else 2.89
            turn=.620 if service=='cold' else .450
        if approach is not None:
            route.extend(((exit_x,turn,level),(approach,turn,level),(approach,end.y,level)))
        elif name=='cold washer':
            route.extend(((exit_x,.255,level),(end.x,.420,level)))
        elif service=='hot':
            route.extend(((exit_x,1.19,level),(end.x,1.79,level)))
        else:
            route.extend(((exit_x,1.13,level),(end.x,1.75,level)))
        route.extend(((end.x,end.y,level),end))
        centres=bends(route)
        assert min(v.z for v in centres)-.0125>=.050-1e-6
        assert level+.0125<=.112
        tail=[v for v in original if v.z>end.z+1e-6]
        if original[0].z>original[-1].z:tail.append(end)
        else:tail.insert(0,end)
        result.append((name,target,end,centres,tail,level))
    return result

def audit(plans):
    geometry_set={}
    for name,_,_,path,_,_ in plans:
        v,f=shell(path,.016)
        geometry_set[name]=BVHTree.FromPolygons(v,f)
    return [(a,b) for a,b in combinations(geometry_set,2) if geometry_set[a].overlap(geometry_set[b])]


def apply(project):
    project=Path(project)
    path=project/'models/house.ifc'
    model=ifcopenshell.open(str(path))
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=Vector(bathroom_offset(room))
    context=get_context(model,'Model','Body','MODEL_VIEW')
    plans=plan()
    assert not audit(plans)
    def geometry_at(e,points):
        vertices,faces=shell(points,.016)
        inv=np.linalg.inv(get_local_placement(e.ObjectPlacement));inv[:3,3]/=1000
        coords=[tuple((inv@np.array([*(Vector(v)+offset),1]))[:3]) for v in vertices]
        for old in list(e.Representation.Representations):
            geometry.unassign_representation(model,product=e,representation=old)
            geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=context,vertices=[coords],faces=[faces])
        geometry.assign_representation(model,product=e,representation=rep)
        return vertices,faces
    def edit(e,values):
        key='Bathroom_WaterRouteCoordination'
        old=get_psets(e).get(key)
        group=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=key)
        pset.edit_pset(model,pset=group,properties=values)
    def replace_curve(obj,points):
        data=obj.data.copy()
        data.splines.clear()
        spline=data.splines.new('POLY')
        spline.points.add(len(points)-1)
        inverse=obj.matrix_world.inverted()
        for p,v in zip(spline.points,points):p.co=(*(inverse@v),1)
        obj.data=data
        for view in bpy.data.objects:
            if view.get('SceneViewSource')==obj.name:view.data=data
    ports={q.Name:q for q in model.by_type('IfcDistributionPort')}
    protection={
      'Hygiene cold · PEX16 descent to XPS':'Hygiene cold · protective OD25 allowance',
      'Hygiene hot · PEX16 descent to XPS':'Hygiene hot · protective OD25 allowance',
      'Shower cold · PEX16 descent to XPS':'Shower cold · protective OD25 allowance',
      'Shower hot · PEX16 descent to XPS':'Shower hot · protective OD25 allowance',
      'PEX16 cold supply · axis 7 mm into rough wall':'PEX protective sleeve allowance · OD25',
    }
    for name,target,end,points,tail,level in plans:
        obj=bpy.data.objects['Bathroom manifold route · '+name]
        product=model.by_guid(obj['IFC GlobalId'])
        terminal=model.by_guid(target['IFC GlobalId'])
        vertices,faces=geometry_at(product,points)
        mesh=bpy.data.meshes.new(obj.name+' · screed route R48')
        mesh.from_pydata(vertices,[],faces);mesh.update()
        for mat in obj.data.materials:mesh.materials.append(mat)
        obj.data=mesh
        for cp in bpy.data.objects:
            if cp.get('SceneViewSource')==obj.name:cp.data=mesh
        geometry_at(terminal,tail)
        replace_curve(target,tail)
        sleeve=bpy.data.objects.get(protection.get(target.name,''))
        if sleeve is not None:replace_curve(sleeve,tail)
        for port_name in (product.Name+' / fixture end',terminal.Name+' / manifold tie-in'):
            placement=np.eye(4);placement[:3,3]=tuple(end+offset)
            geometry.edit_object_placement(model,product=ports[port_name],matrix=placement,is_si=True)
        edit(product,{'FloorAxisAboveRoughScreedMm':int(round(level*1000)),
                     'XPSUpperFaceAboveRoughScreedMm':50,'AssumedProtectiveEnvelopeODMm':25,
                     'MinimumAxisBendRadiusMm':48,'FixtureTieInAboveRoughScreedMm':180,
                     'FloorCrossings':False,'HeaderReordering':'Above screed near manifolds',
                     'Status':'Coordination geometry with R48 rated REHAU bend brackets; protection and cover to verify'})
        edit(terminal,{'ManifoldTieInAboveRoughScreedMm':180,'Status':'Existing wall tail ties into new rise from screed'})
    tmp=path.with_suffix('.ifc.tmp');model.write(str(tmp));tmp.replace(path)
    print('Saved seven circular-bend routes and existing connections.')
