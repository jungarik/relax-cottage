"""Coordinate the wall-hung WC from the supplied 243130869 drawing."""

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
from math import cos, sin, pi, sqrt
import json

import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from mathutils import Vector
from ifcopenshell.api import geometry, pset, root, spatial, system
from ifcopenshell.util.system import get_ports
from room_coordination import bathroom_offset
import house_scene_views
import two_scene_workspace


def box(a, b):
    x, y, z = a
    X, Y, Z = b
    return [(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)], [
        (3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]


def combine(parts):
    vertices, faces = [], []
    for verts, polygons in parts:
        faces.extend(tuple(len(vertices)+i for i in face) for face in polygons)
        vertices.extend(verts)
    return vertices, faces


def tube(path, od, wall):
    vertices, faces = [], []
    n = 40
    for position, tangent in path:
        tangent = Vector(tangent).normalized()
        u = tangent.cross(Vector((0, 1, 0)))
        if u.length < .01:
            u = tangent.cross(Vector((1, 0, 0)))
        u.normalize()
        v = tangent.cross(u)
        for radius in (od/2, od/2-wall):
            vertices.extend(tuple(Vector(position)+radius*(cos(2*pi*i/n)*u+sin(2*pi*i/n)*v)) for i in range(n))
    for ring in range(len(path)-1):
        a, b = 2*n*ring, 2*n*(ring+1)
        for i in range(n):
            j = (i+1)%n
            faces.extend(((a+i,a+j,b+j,b+i),(a+n+j,a+n+i,b+n+i,b+n+j)))
    end = 2*n*(len(path)-1)
    for i in range(n):
        j = (i+1)%n
        faces.extend(((i,n+i,n+j,j),(end+i,end+j,end+n+j,end+n+i)))
    return vertices, faces


def straight(a, b, od, wall=.0032):
    axis = Vector(b)-Vector(a)
    return tube([(a,axis),(b,axis)],od,wall)


def arc(start, tangent, turn, radius, angle, od):
    start, tangent, turn = map(Vector,(start,tangent,turn))
    path = [(start+radius*(sin(t)*tangent+(1-cos(t))*turn), cos(t)*tangent+sin(t)*turn)
            for t in (angle*i/16 for i in range(17))]
    return tube(path,od,.0032), path[-1][0]


def bowl(x, y, top):
    # Drawing-based ceramic envelope with a continuous inner well.
    rings = [(1,.520,.360,0), (1,.501,.341,-.045),(.85,.43,.309,-.18),
             (.68,.29,.230,-.315),(.64,.20,.185,-.350),
             (.52,.15,.126,-.348),(.48,.11,.095,-.235),
             (.55,.24,.204,-.105),(.75,.42,.292,-.010),(.77,.453,.305,0)]
    vertices, faces = [], []
    n=64
    for datum, length, width, z in rings:
        rear = .01 + (1-datum)*.28 if z else (0 if datum==1 else .030)
        for i in range(n):
            angle=2*pi*i/n
            t=(1+sin(angle))/2
            vertices.append((x+width/2*cos(angle)*(1-.17*t),y-rear-length*t,top+z))
    # Rescale the footprint to the two exact drawing dimensions.
    dx=max(v[0] for v in vertices)-min(v[0] for v in vertices)
    vertices=[(x+(vx-x)*.360/dx,vy,vz) for vx,vy,vz in vertices]
    for ring in range(len(rings)):
        a,b=ring*n,((ring+1)%len(rings))*n
        faces.extend((a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n))
    return vertices, faces


def apply(project):
    project = Path(project)
    file = project/'models/house.ifc'
    model = ifcopenshell.open(str(file))
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    frame=np.array(bathroom_offset(room))
    ctx=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    two_scene_workspace.restore_sources(project)
    col=bpy.data.collections.get('Bathroom wall-hung WC coordination') or bpy.data.collections.new('Bathroom wall-hung WC coordination')
    for name in ('Bathroom - rough survey','Bathroom - finish design'):
        scene=bpy.data.scenes[name]
        if col.name not in scene.collection.children:
            scene.collection.children.link(col)
    for obj in list(col.objects):
        bpy.data.objects.remove(obj,do_unlink=True)

    def record(item, name, values):
        from ifcopenshell.util.element import get_psets
        old=get_psets(item).get(name)
        group=model.by_id(old['id']) if old else pset.add_pset(model,product=item,name=name)
        pset.edit_pset(model,pset=group,properties=values)

    def clear(item):
        for rep in list(item.Representation.Representations) if item.Representation else []:
            geometry.unassign_representation(model,product=item,representation=rep)
            geometry.remove_representation(model,representation=rep)

    def color(name, rgba):
        mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color=rgba
        return mat

    steel=color('WC carrier steel',(.20,.39,.62,1))
    porcelain=color('WC ceramic white',(.90,.90,.87,1))
    board=color('WC gypsum board',(.65,.67,.61,1))
    drainage=bpy.data.materials['Shower drainage schematic']
    products={}
    def add(name, kind, subtype, mesh, material, category, properties):
        verts, faces=mesh
        item=next((e for e in model.by_type(kind) if e.Name==name),None)
        if not item:
            item=root.create_entity(model,ifc_class=kind,name=name,predefined_type=subtype)
            spatial.assign_container(model,products=[item],relating_structure=room)
        clear(item)
        origin=np.array(verts[0])
        local=[tuple(np.array(v)-origin) for v in verts]
        data=bpy.data.meshes.new(name)
        data.from_pydata(local,[],faces)
        data.update()
        data.materials.append(material)
        obj=bpy.data.objects.new(name,data)
        col.objects.link(obj)
        obj.location=origin
        obj['IFC GlobalId']=item.GlobalId
        obj['EngineeringRoom']='Bathroom'
        obj['EngineeringCategory']=category
        rep=geometry.add_mesh_representation(model,context=ctx,vertices=[local],faces=[faces])
        geometry.assign_representation(model,product=item,representation=rep)
        matrix=np.eye(4)
        matrix[:3,3]=origin+frame
        geometry.edit_object_placement(model,product=item,matrix=matrix,is_si=True)
        record(item,'Bathroom_WallHungWC',{'ReferenceImage':'243130869.webp',**properties})
        products[name]=item.GlobalId
        return item

    old=model.by_guid('2BO7HK0lrEQupwCpHLCt6t')
    clear(old)
    record(old,'Bathroom_WallHungWC',{'Status':'retired; replaced by drawing-based wall-hung WC'})
    for obj in bpy.data.objects:
        if not obj.get('SceneViewSource') and ('Duravit' in obj.name or obj.name.startswith('PREVIEW Bathroom toilet')):
            obj['Status']='retired by wall-hung WC coordination'
    for guid in ('22kz_RVQfDZx10iyVvpZ1r','2YclzLt1T0ngRK2MLnSS5f'):
        item=model.by_guid(guid)
        for port in get_ports(item):
            system.disconnect_port(model,port=port)
        clear(item)
        record(item,'ToiletWasteOffset',{'Status':'retired by wall-hung WC coordination'})
        for obj in bpy.data.objects:
            if obj.get('IFC GlobalId')==guid and not obj.get('SceneViewSource'):
                obj['Status']='retired by wall-hung WC coordination'

    x, wall, floor = 2.005, 2.139, .120
    front, rear = 1.925, 2.100
    h=floor+1.110
    frame_front=front+.025
    drain_y=2.059
    drain_z=floor+.230
    L,R=1.391,2.619
    add('Bathroom WC carrier frame','IfcMember','FRAME',combine([
        box((a,frame_front,0),(a+.035,frame_front+.035,h)) for a in (x-.2125,x+.1775)
    ]+[
        box((x-.1775,frame_front,z),(x+.1775,frame_front+.035,z+.032)) for z in (h-.032,.49,.69)
    ]+[
        box((a,frame_front,h-.032),(a+.035,rear,h)) for a in (x-.2125,x+.1775)
    ]),steel,'Equipment',{'WidthMm':425,'DepthMm':150,'DrawingHeightRangeMm':'1110–1280',
        'SelectedHeightAboveFinishedFloorMm':1110,'DrawingReferenceMarkAboveFloorMm':1000,'DrawingFrontAdjustmentMaxMm':35,'MountingBoltCentersMm':'180 or 230'})
    add('Bathroom concealed WC cistern','IfcSanitaryTerminal','CISTERN',
        box((x-.174,frame_front+.035,.800),(x+.174,rear,h-.105)),porcelain,'Equipment',
        {'GeometryStatus':'schematic envelope; tank dimensions estimated from drawing'})
    wc=add('Bathroom wall-hung WC pan','IfcSanitaryTerminal','TOILETPAN',
        bowl(x,front,floor+.410),porcelain,'Equipment',
        {'ProjectionMm':520,'WidthMm':360,'CeramicHeightMm':350,'ConnectionFaceHeightMm':315,
        'WasteOutletDrawingDiameterMm':100,'WCStudCentersMm':180,'SeatFixingCentersMm':175,
        'RimAboveFinishedFloorMm':410,'RimHeightBasis':'provisional; outlet elevation estimated from side drawing; 320 mm callout is above waste axis',
        'GeometryStatus':'drawing envelope with illustrative ceramic surfaces'})
    plate_z=1.127
    add('Bathroom WC flush plate','IfcDiscreteAccessory','USERDEFINED',
        box((x-.110,front-.012,plate_z-.075),(x+.110,front,plate_z+.075)),porcelain,'Equipment',
        {'WidthMm':220,'HeightMm':150,'ThicknessMm':12,'ButtonDiametersMm':'65 and 48',
        'PlacementStatus':'provisional; drawing does not fully dimension plate centre'})
    # Use a service opening behind the plate and an allowance for the DN110
    # connection behind the pan. Neither opening sizes a fabrication cut.
    def strip(l,r,b,t):
        return box((l,front,b),(r,front+.0125,t))
    ax,bx=x-.0925,x+.0925
    cz,dz=plate_z-.055,plate_z+.055
    wx,wy=x-.065,x+.065
    wz,wt=drain_z-.065,drain_z+.065
    panel=combine([strip(L,wx,floor,wt),strip(wy,R,floor,wt),strip(wx,wy,floor,wz),
        strip(L,R,wt,cz),strip(L,ax,cz,dz),strip(bx,R,cz,dz),strip(L,R,dz,h)])
    add('Bathroom WC gypsumboard face','IfcCovering','CLADDING',panel,board,'Structure',
        {'ThicknessMm':12.5,'ThicknessStatus':'schematic single layer; board system unspecified',
        'StartsAt':'countertop side; ends at rough shower partition','Openings':'schematic clearance only'})
    add('Bathroom WC gypsumboard top','IfcCovering','CLADDING',
        box((L,front,h),(R,wall,h+.0125)),board,'Structure',{'ThicknessMm':12.5})
    add('Bathroom WC gypsumboard shower return','IfcCovering','CLADDING',
        box((R-.0125,front+.0125,floor),(R,wall,h)),board,'Structure',
        {'ThicknessMm':12.5,'Purpose':'closes enclosure at shower-side edge'})
    # Swept centerline study: equal and opposite bends with a diagonal straight.
    radius=.065
    up=(0,0,1)
    left=(-1,0,0)
    q=pi/4
    floor_mouth=(2.179,drain_y,.0195)
    lower,p1=arc(floor_mouth,up,left,radius,q,.110)
    diag=Vector((-1,0,1)).normalized()
    run=((floor_mouth[0]-x)-2*radius*(1-cos(q)))/sin(q)
    p2=p1+run*diag
    upper,p3=arc(p2,diag,(1/sqrt(2),0,1/sqrt(2)),radius,q,.110)
    pan_radius=.075
    p4=(x,drain_y,drain_z-pan_radius)
    outlet,tip=arc(p4,up,(0,-1,0),pan_radius,pi/2,.110)
    assert abs(p3.x-x)<1e-6 and p4[2]>p3.z and abs(tip.z-drain_z)<1e-6
    connectors=[]
    def pipe(name, kind, subtype, mesh, start, end, **info):
        e=add('Bathroom WC '+name,kind,subtype,mesh,drainage,'Services',
            {'NominalDiameterMm':110,'GeometryStatus':'centreline coordination; socket engagement and product dimensions pending',**info})
        ends=[]
        for label,pt,direction in [('downstream',start,'SOURCE'),('upstream',end,'SINK')]:
            port=next((p for p in get_ports(e) if p.Name==label),None) or system.add_port(model,element=e)
            port.Name=label
            port.FlowDirection=direction
            port.PredefinedType='PIPE'
            matrix=np.eye(4)
            matrix[:3,3]=np.array(pt)+frame
            geometry.edit_object_placement(model,product=port,matrix=matrix,is_si=True)
            ends.append(port)
        connectors.append(ends)

    pipe('lower DN110 45-degree bend','IfcPipeFitting','BEND',lower,floor_mouth,p1,AngleDegrees=45)
    pipe('diagonal DN110 pipe','IfcPipeSegment','RIGIDSEGMENT',straight(p1,p2,.110),p1,p2,AxisLengthMm=round(run*1000,1))
    pipe('upper DN110 45-degree bend','IfcPipeFitting','BEND',upper,p2,p3,AngleDegrees=45)
    pipe('vertical DN110 spool','IfcPipeSegment','RIGIDSEGMENT',straight(p3,p4,.110),p3,p4,AxisLengthMm=round((p4[2]-p3.z)*1000,1))
    pipe('carrier drain elbow','IfcPipeFitting','BEND',outlet,p4,tip,AngleDegrees=90)
    wc_port=(x,front,drain_z)
    adapter_path=[(tip,(0,-1,0)),((x,front+.0135,drain_z),(0,-1,0)),(wc_port,(0,-1,0))]
    adapter_vertices,adapter_faces=tube(adapter_path,.110,.0032)
    for i in range(160,240):
        a,b,c=adapter_vertices[i]
        adapter_vertices[i]=(x+(a-x)*100/110,b,drain_z+(c-drain_z)*100/110)
    pipe('pan adapter','IfcPipeFitting','TRANSITION',(adapter_vertices,adapter_faces),tip,wc_port,PanSideDiameterMm=100)
    socket=model.by_guid('3nEk5rP$v63vM8UtrNw5VT')
    pan_port=next(iter(get_ports(wc)),None) or system.add_port(model,element=wc)
    pan_port.Name='Pan waste outlet'
    pan_port.FlowDirection='SOURCE'
    pan_port.PredefinedType='PIPE'
    matrix=np.eye(4)
    matrix[:3,3]=np.array(wc_port)+frame
    geometry.edit_object_placement(model,product=pan_port,matrix=matrix,is_si=True)
    downstream=next(iter(get_ports(socket)))
    for upstream,down in [(pan_port,connectors[-1][1])]+[(p[0],d) for p,d in zip(connectors,[downstream]+[p[1] for p in connectors])]:
        system.connect_port(model,port1=upstream,port2=down)
    record(room,'Bathroom_ToiletWasteOffset',{'TargetAxisFromWallDMm':1874,
        'TargetAxisFromWallBMm':80,'LateralOffsetMm':174,'ProposedBendAngleDegrees':45,'IntermediatePipeRequired':True,
        'OpenSocketMouthAboveRoughScreedMm':None,'MinimumGeometricOffsetMm':None,
        'LowerBendGlobalId':products['Bathroom WC lower DN110 45-degree bend'],
        'UpperBendGlobalId':products['Bathroom WC upper DN110 45-degree bend'],
        'LinkPipeGlobalId':products['Bathroom WC diagonal DN110 pipe'],
        'DirectSocketEngagementMm':None,'MidpointDifferenceMm':0,
        'TargetReference':'current shower-to-countertop bay midpoint',
        'OffsetVerificationStatus':'schematic sweeps only; fitting engagement requires selected hardware',
        'FloorBuildUpStatus':'physical floor and XPS unchanged; penetration coordination pending',
        'ToiletConnectionStatus':'schematic route with connected IFC ports; product fit pending'})
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(file))
    house_scene_views.build(project)
    assert len(bpy.data.scenes)==2
    result={'drawing':'243130869.webp','frame_mm':[425,150,1110],
        'pan_mm':[520,360,350],'bay_mm':[1391,2619],'axis_x_mm':2005,
        'estimated_drain_axis_above_finished_floor_mm':230,'drawing_upper_connection_callout_mm':320,'dn110_offset_mm':174,
        'lower_socket_status':'preserved at surveyed plan and original height',
        'routing_status':'schematic; product fit and floor penetration pending',
        'products':products,'ifc_validation_errors':len(log.statements)}
    (project/'exports/bathroom_wall_hung_wc.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    return result
