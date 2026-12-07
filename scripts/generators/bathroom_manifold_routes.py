"""Bathroom manifold connections to existing local tails and boiler-room entries."""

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
from math import cos,sin,tau
import bpy
import ifcopenshell
import numpy as np
from mathutils import Vector,Matrix
from ifcopenshell.api import root,geometry,spatial,pset,system
from ifcopenshell.util.representation import get_context
from room_coordination import bathroom_offset
from bathroom_grohtherm import tube

def centreline(o):
    sp=o.data.splines[0]
    return [o.matrix_world@p.co.to_3d() for p in sp.points]

def rounded_path(points,radius=.055):
    points=[Vector(p) for p in points]
    result=[points[0]]
    for a,b,c in zip(points,points[1:],points[2:]):
        pre=b+(a-b).normalized()*min(radius,(a-b).length*.42)
        post=b+(c-b).normalized()*min(radius,(c-b).length*.42)
        if (pre-result[-1]).length>1e-7:result.append(pre)
        for i in range(1,9):
            t=i/8
            result.append((1-t)**2*pre+2*t*(1-t)*b+t*t*post)
    result.append(points[-1])
    return result

def shell(path,diameter):
    vertices=[];faces=[];count=16
    previous=None
    for i,p in enumerate(path):
        tangent=path[min(i+1,len(path)-1)]-path[max(i-1,0)]
        direction=tangent.normalized()
        if previous is None:
            radial=direction.cross(Vector((0,1,0)))
            if radial.length<.01:radial=direction.cross(Vector((1,0,0)))
            radial.normalize()
        else:radial=previous.rotation_difference(direction)@radial
        cross=direction.cross(radial)
        for k in range(count):
            angle=tau*k/count
            vertices.append(tuple(p+diameter/2*(cos(angle)*radial+sin(angle)*cross)))
        previous=direction
    faces.append(tuple(reversed(range(count))))
    for ring in range(len(path)-1):
        faces.extend((ring*count+k,ring*count+(k+1)%count,(ring+1)*count+(k+1)%count,(ring+1)*count+k) for k in range(count))
    faces.append(tuple(range((len(path)-1)*count,len(path)*count)))
    return vertices,faces

def build(project):
    project=Path(project);path=project/'models/house.ifc'
    m=ifcopenshell.open(str(path))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=Vector(bathroom_offset(room))
    body=get_context(m,'Model','Body','MODEL_VIEW')
    source=bpy.data.collections.get('Bathroom water distribution links') or bpy.data.collections.new('Bathroom water distribution links')
    for title in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        parent=bpy.data.collections[title]
        if source.name not in parent.children:parent.children.link(source)
    objects=bpy.data.objects
    assert not any((e.Name or '').startswith('Bathroom manifold route ·') for e in m.by_type('IfcProduct'))
    products=[]
    def component(name,kind,verts,faces,colour,properties,existing_source=None):
        mat=bpy.data.materials[colour]
        if existing_source is None:
            mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update();mesh.materials.append(mat)
            obj=objects.new(name,mesh);source.objects.link(obj)
        else:obj=existing_source
        e=root.create_entity(m,ifc_class=kind,name=name);products.append(e)
        loc=np.eye(4);loc[:3,3]=tuple(offset)
        geometry.edit_object_placement(m,product=e,matrix=loc,is_si=True)
        rep=geometry.add_mesh_representation(m,context=body,vertices=[verts],faces=[faces])
        geometry.assign_representation(m,product=e,representation=rep)
        tag=pset.add_pset(m,product=e,name='Bathroom_WaterRouteCoordination')
        pset.edit_pset(m,pset=tag,properties=properties)
        obj['IFC GlobalId']=e.GlobalId;obj['EngineeringCategory']='Services'
        for style in ('schematic','furniture'):
            n=f'VIEW {style} Bathroom | '+obj.name
            cp=objects.get(n)
            if cp is None:
                cp=obj.copy();cp.name=n;bpy.data.collections[f'VIEW | {style} | Bathroom | Services'].objects.link(cp)
                cp.parent=objects[f'VIEW frame | {style} | Bathroom'];cp.matrix_parent_inverse=Matrix.Identity(4)
                c=cp.constraints.new('COPY_TRANSFORMS');c.target=obj;c.target_space='WORLD';c.owner_space='LOCAL'
            cp['IFC GlobalId']=e.GlobalId;cp['SceneViewSource']=obj.name
            cp['SceneViewStyle']=style;cp['SceneViewRoom']='Bathroom'
        return e
    def port(e,label,point,flow):
        p=system.add_port(m,element=e);p.Name=e.Name+' / '+label;p.FlowDirection=flow
        pose=np.eye(4);pose[:3,3]=tuple(Vector(point)+offset)
        geometry.edit_object_placement(m,product=p,matrix=pose,is_si=True)
        return p
    def connect(a,b):
        system.connect_port(m,port1=a,port2=b,direction='SOURCE')
    cold_mat='Water inlet · cold water';hot_mat='Water inlet · hot water'
    def routed(name,service,level,i,endpoint_name,via):
        branch=objects[f'Bathroom {service} potable-water manifold branch shutoff {i}']
        sink=objects[endpoint_name]
        sink_points=centreline(sink)
        end=min((sink_points[0],sink_points[-1]),key=lambda p:p.z)
        x,y,z=branch.location
        start=Vector((x,y,z-.029))
        lane_y=.157 if service=='hot' else .075
        points=[start]
        if service=='hot':
            # Step past the cold header before the hot drops reach its elevation.
            points.extend(((x,y,start.z-.042),(x,lane_y,start.z-.100)))
        points.append((x,lane_y,level))
        points.extend(via(x,level,end))
        points.append(tuple(end))
        path=rounded_path(points)
        verts,faces=shell(path,.016)
        colour=hot_mat if service=='hot' else cold_mat
        sink_guid=sink.get('IFC GlobalId')
        if not sink_guid:
            sv,sf=shell(sink_points,.016)
            sink_product=component('Bathroom washer cold PEX16 local descent','IfcPipeSegment',sv,sf,colour,
                {'Material':'PEX','OutsideDiameterMm':16,'Status':'Existing local Blender water descent recorded in IFC'},
                existing_source=sink)
            sink_guid=sink_product.GlobalId
        valve=m.by_guid(branch['IFC GlobalId'])
        dest=m.by_guid(sink_guid)
        product=component('Bathroom manifold route · '+name,'IfcPipeSegment',verts,faces,colour,
            {'Service':service,'Material':'PEX','OutsideDiameterMm':16,'ManifoldOutletIndex':i,
             'ManifoldValveGlobalId':valve.GlobalId,'ExistingTailGlobalId':sink_guid,
             'FloorAxisAboveRoughScreedMm':round(level*1000),'Status':'Schematic route; protection, recess transitions and clearances pending'})
        connect(port(valve,'branch outlet',start,'SOURCE'),port(product,'manifold end',start,'SINK'))
        connect(port(product,'fixture end',end,'SOURCE'),port(dest,'manifold tie-in',end,'SINK'))
        return product
    routed('cold washer','cold',.077,1,'PEX16 cold supply · axis 7 mm into rough wall',
           lambda x,z,e: [(x,.255,z),(.076,.420,z),(.076,1.99,z),(.076,2.085,max(.062,e.z))])
    routed('cold basin and existing WC tee','cold',.077,3,'Basin cold · PEX16 proposed descent',
           lambda x,z,e: [(x,1.19,z),(1.276,1.75,z),(1.276,2.085,e.z)])
    routed('cold hygiene shower','cold',.077,5,'Hygiene cold · PEX16 descent to XPS',
           lambda x,z,e: [(x,.72,z),(2.56,.72,z),(2.56,e.y-.13,z),(2.56,e.y,z),(e.x-.025,e.y,e.z)])
    routed('cold main shower','cold',.077,7,'Shower cold · PEX16 descent to XPS',
           lambda x,z,e: [(x,.42,z),(2.82,.42,z),(2.82,e.y-.13,z),(2.82,e.y,z),(e.x+.026,e.y,e.z)])
    routed('hot basin','hot',.105,2,'Basin hot · PEX16 proposed descent',
           lambda x,z,e: [(x,1.13,z),(1.126,1.77,z),(1.126,2.075,e.z)])
    routed('hot hygiene shower','hot',.105,4,'Hygiene hot · PEX16 descent to XPS',
           lambda x,z,e: [(x,.86,z),(2.595,.86,z),(2.595,e.y-.13,z),(2.595,e.y,z),(e.x-.025,e.y,e.z)])
    routed('hot main shower','hot',.105,6,'Shower hot · PEX16 descent to XPS',
           lambda x,z,e: [(x,.54,z),(2.87,.54,z),(2.87,e.y-.13,z),(2.87,e.y,z),(e.x+.026,e.y,e.z)])

    boiler_face_project=-4.600
    stub_x=boiler_face_project-offset.x-.050
    for service,colour in (('hot',hot_mat),('cold',cold_mat)):
        valve=objects[f'Bathroom {service} potable-water manifold inlet shutoff']
        x,y,z=valve.location
        start=Vector((x-.075,y,z));end=Vector((stub_x,y,z))
        # A separate transition remains accessible on the bathroom side.
        adapter_end=start+Vector((-.035,0,0))
        v,f=tube(adapter_end,start,.017)
        adapter=component(f'Bathroom manifold route · {service} PP-R inlet transition','IfcPipeFitting',v,f,colour,
            {'Service':service,'Function':'Provisional detachable metal-to-PP-R transition','InterfaceSizes':'Pending product selection'})
        v,f=tube(end,adapter_end,.0125)
        feed=component(f'Bathroom manifold route · {service} PP-R feed from boiler room','IfcPipeSegment',v,f,colour,
            {'Service':service,'Material':'PP-R','IllustrativeOutsideDiameterMm':25,
             'Status':'Provisional route, pipe OD and pressure class pending hydraulic design',
             'PenetrationStatus':'Reservation only; sleeve sizing, fire/moisture detailing and wall opening pending',
             'BoilerEndStatus':'50 mm coordination stub past provisional boiler-side plane'})
        inlet=m.by_guid(valve['IFC GlobalId'])
        connect(port(feed,'bathroom end',adapter_end,'SOURCE'),port(adapter,'PP-R end',adapter_end,'SINK'))
        connect(port(adapter,'valve end',start,'SOURCE'),port(inlet,'PP-R supply',start,'SINK'))
        port(feed,'boiler-room connection',end,'SINK')
    spatial.assign_container(m,products=products,relating_structure=room)
    tmp=path.with_suffix('.ifc.tmp');m.write(str(tmp));tmp.replace(path)
    return len(products)
