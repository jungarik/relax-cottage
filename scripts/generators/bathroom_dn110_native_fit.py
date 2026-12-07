"""Rigid manufacturer-CAD fit study from floor socket to open WC end."""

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
import hashlib
import json
import math
import sys

import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from ifcopenshell.api import geometry, pset, root, spatial, system
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.system import get_ports
from room_coordination import bathroom_offset
import house_scene_views
import two_scene_workspace


def native(project, article, cut_y=None):
    sys.path.insert(0,str(project/'.runtime'))
    import gmsh
    source=project/'exports/fittings'/f'{article}.stp'
    gmsh.initialize(['-nopopup'])
    try:
        gmsh.option.setNumber('General.Terminal',0)
        gmsh.model.add(article)
        shapes=gmsh.model.occ.importShapes(str(source))
        gmsh.model.occ.synchronize()
        planes=[np.array(gmsh.model.occ.getCenterOfMass(d,t)) for d,t in gmsh.model.getEntities(2)
                if gmsh.model.getType(d,t)=='Plane']
        plain=min(planes,key=lambda p:p[1])
        mouth=max(planes,key=lambda p:p[1])
        if cut_y is not None:
            limit=gmsh.model.occ.addBox(-100,cut_y,-100,200,200,200)
            gmsh.model.occ.intersect(shapes,[(3,limit)])
            gmsh.model.occ.synchronize()
            plain=np.array([0.,cut_y,0.])
        gmsh.option.setNumber('Mesh.MeshSizeMin',.9)
        gmsh.option.setNumber('Mesh.MeshSizeMax',3)
        gmsh.option.setNumber('Mesh.MeshSizeFromCurvature',32)
        gmsh.model.mesh.generate(2)
        tags,coords,_=gmsh.model.mesh.getNodes()
        index={int(tag):i for i,tag in enumerate(tags)}
        types,_,nodes=gmsh.model.mesh.getElements(2)
        assert list(types)==[2]
        faces=[tuple(index[int(t)] for t in nodes[0][i:i+3]) for i in range(0,len(nodes[0]),3)]
        return np.array(coords).reshape(-1,3),faces,plain,mouth,hashlib.sha256(source.read_bytes()).hexdigest()
    finally:
        gmsh.finalize()


def apply(project):
    project=Path(project)
    file=project/'models/house.ifc'
    model=ifcopenshell.open(str(file))
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    frame=bathroom_offset(room)
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    head=model.by_guid('3nEk5rP$v63vM8UtrNw5VT')
    up=np.array([0.,0.,1.])
    toward_pan=np.array([0.,-1.,0.])
    diagonal=np.array([-1.,0.,1.])/math.sqrt(2)
    floor_mouth=np.array([2179.,2059.,19.5])
    lower_tip=floor_mouth-60*up
    bend45=native(project,'175120')
    top=native(project,'175140')

    def turn(data, tip, down_axis, up_axis, angle):
        verts,faces,plain,mouth,digest=data
        x=(up_axis-math.cos(angle)*down_axis)/math.sin(angle)
        mat=np.column_stack((x,down_axis,np.cross(x,down_axis)))
        return (verts-plain)@mat.T+tip,faces,(mouth-plain)@mat.T+tip,digest

    v1,f1,m1,hash45=turn(bend45,lower_tip,up,diagonal,math.pi/4)
    blank=turn(bend45,np.zeros(3),diagonal,up,math.pi/4)
    demand=2179.-174.
    upper_tip=m1+diagonal*((demand-blank[2][0]-m1[0])/diagonal[0])
    v2,f2,m2,_=turn(bend45,upper_tip,diagonal,up,math.pi/4)
    start=m1-45*diagonal
    end=upper_tip+55*diagonal
    length=float(np.dot(end-start,diagonal))
    assert 150<length<250 and abs(m2[0]-demand)<1e-7
    stock=native(project,'175010',cut_y=64.6023702053558-length)
    vp,fp,_,_,hash_pipe=stock
    x=np.array([0.,1.,0.])
    rp=np.column_stack((x,diagonal,np.cross(x,diagonal)))
    vp=(vp-stock[2])@rp.T+start
    last_tip=m2-45*up
    theta=math.radians(87.5)
    last_axis=math.sin(theta)*toward_pan+math.cos(theta)*up
    vl,fl,end_mouth,hash_last=turn(top,last_tip,up,last_axis,theta)

    def contacts(a, b):
        return len(BVHTree.FromPolygons(a[0].tolist(),a[1],all_triangles=True,epsilon=0).overlap(
            BVHTree.FromPolygons(b[0].tolist(),b[1],all_triangles=True,epsilon=0)))

    checks=[contacts(a,b) for a,b in (((v1,f1),(vp,fp)),((vp,fp),(v2,f2)),((v2,f2),(vl,fl)),((v1,f1),(v2,f2)),((vp,fp),(vl,fl)))]
    assert checks==[0]*5,checks
    assert min(vl[:,1])>1937.5 and max(vl[:,1])<2139

    two_scene_workspace.restore_sources(project)
    col=bpy.data.collections.get('Bathroom WC DN110 factory CAD fit') or bpy.data.collections.new('Bathroom WC DN110 factory CAD fit')
    for name in ('Bathroom - rough survey','Bathroom - finish design'):
        scene=bpy.data.scenes[name]
        if col.name not in scene.collection.children:scene.collection.children.link(col)

    def record(e,name,values):
        previous=get_psets(e).get(name)
        group=model.by_id(previous['id']) if previous else pset.add_pset(model,product=e,name=name)
        pset.edit_pset(model,pset=group,properties=values)

    def place(e,point):
        matrix=np.eye(4)
        matrix[:3,3]=point/1000+frame
        geometry.edit_object_placement(model,product=e,matrix=matrix,is_si=True)

    rows=[
        ('Lower bend DN110 45 - HTsafe 175120','IfcPipeFitting','BEND','175120',v1,f1,lower_tip,m1,hash45,45),
        ('Diagonal socket pipe DN110 - HTsafe 175010 cut','IfcPipeSegment','RIGIDSEGMENT','175010',vp,fp,start,end,hash_pipe,0),
        ('Upper bend DN110 45 - HTsafe 175120','IfcPipeFitting','BEND','175120',v2,f2,upper_tip,m2,hash45,45),
        ('WC approach bend DN110 87.5 - HTsafe 175140','IfcPipeFitting','BEND','175140',vl,fl,last_tip,end_mouth,hash_last,87.5),
    ]
    products=[]
    ports=[]
    for name,kind,subtype,article,verts,faces,plain,mouth,digest,angle in rows:
        product=next((e for e in model.by_type(kind) if e.Name==name),None)
        if product is None:
            product=root.create_entity(model,ifc_class=kind,name=name,predefined_type=subtype)
            spatial.assign_container(model,products=[product],relating_structure=room)
        for rep in list(product.Representation.Representations) if product.Representation else []:
            geometry.unassign_representation(model,product=product,representation=rep)
            geometry.remove_representation(model,representation=rep)
        local=(verts-plain)/1000
        data=bpy.data.meshes.new(name)
        data.from_pydata(local.tolist(),[],faces)
        data.update()
        data.materials.append(bpy.data.materials['Shower drainage schematic'])
        obj=bpy.data.objects.get(name)
        if obj is None:
            obj=bpy.data.objects.new(name,data)
            col.objects.link(obj)
        else:
            obj.data=data
        obj.location=plain/1000
        obj['IFC GlobalId']=product.GlobalId
        obj['EngineeringRoom']='Bathroom'
        obj['EngineeringCategory']='Services'
        rep=geometry.add_mesh_representation(model,context=context,vertices=[local.tolist()],faces=[faces])
        geometry.assign_representation(model,product=product,representation=rep)
        place(product,plain)
        record(product,'Bathroom_DN110NativeFit',{'Article':article,'NominalDN':110,
            'Manufacturer':'Ostendorf','Series':'HTsafe','StepSHA256':digest,
            'FitStatus':'rigid CAD trial; seals and existing socket fit unresolved',
            'AngleDegrees':angle or None,'CutLengthIncludingSocketMm':round(length,3) if not angle else None})
        pair=[]
        for label,point,flow in (('Plain end',plain,'SOURCE'),('Socket mouth',mouth,'SINK')):
            port=next((q for q in get_ports(product) if q.Name==label),None)
            if port is None:port=system.add_port(model,element=product)
            port.Name=label
            port.FlowDirection=flow
            port.PredefinedType='PIPE'
            place(port,point)
            pair.append(port)
        products.append(product)
        ports.append(pair)
    for downstream,upstream in zip(ports,ports[1:]):
        system.connect_port(model,port1=upstream[0],port2=downstream[1],direction='SOURCE')
    record(room,'Bathroom_ToiletWasteOffset',{
        'ToiletConnectionStatus':'HTsafe manufacturer CAD trial; existing floor socket and WC outlet final fit unresolved',
        'ApprovedDimensionSourcePolicy':'user reference table retained; separately authorized unscaled HTsafe factory STEP trial',
        'LateralOffsetMm':174,'BendCount':3,
        'FinalOpenSocketAxisAboveFinishedFloorMm':round(float(end_mouth[2]-120),3),
        'FinalOpenSocketLocalYmm':round(float(end_mouth[1]),3)})
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(file))
    house_scene_views.build(project)
    report={'products':{e.Name:e.GlobalId for e in products},'floor_socket_reference':head.GlobalId,
        'trial_insertion_at_floor_mm':60,'internal_joint_insertions_mm':[45,55,45],
        'offset_mm':174,'intercomponent_triangle_contacts':checks,
        'pipe_cut_length_including_socket_mm':round(length,2),
        'open_end_local_mm':end_mouth.tolist(),
        'height_from_finished_floor_mm':round(float(end_mouth[2]-120),2),
        'residual_to_enclosure_front_mm':round(float(end_mouth[1]-1925),2),
        'gap_from_estimated_pan_axis_mm':round(float(end_mouth[2]-350),2),
        'fitting_at_floor':'position only; existing bore and seal dimensions unmeasured; IFC port intentionally open',
        'fitting_at_pan':'open; requires exact kit interface and axis height',
        'schema_errors':len(log.statements)}
    (project/'exports/bathroom_dn110_native_fit.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report
