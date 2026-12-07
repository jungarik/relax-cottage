"""GROHE 34558000 envelope and wall outlet coordination, both partition faces."""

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
import bpy
import numpy as np
import ifcopenshell
from ifcopenshell.api import root,geometry,spatial,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
from room_coordination import bathroom_offset
from bathroom_lighting_and_shelves import revolve,bounds

def cylinder(a,b,profile):
    start,end=Vector(a),Vector(b)
    axis=end-start
    rotation=Vector((0,0,1)).rotation_difference(axis.normalized())
    v,f=revolve([(r,t*axis.length) for r,t in profile])
    return [tuple(start+rotation@Vector(q)) for q in v],f

def tube(a,b,r):
    return cylinder(a,b,((r,0),(r,1)))

def build(project):
    project=Path(project)
    path=project/'models/house.ifc'
    m=ifcopenshell.open(str(path))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=bathroom_offset(room)
    ctx=get_context(m,'Model','Body','MODEL_VIEW')
    objects=bpy.data.objects
    source=bpy.data.collections.get('Bathroom thermostatic shower fittings') or bpy.data.collections.new('Bathroom thermostatic shower fittings')
    for title in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        parent=bpy.data.collections[title]
        if source.name not in parent.children:parent.children.link(source)
    chrome=bpy.data.materials['Finish · brushed chrome']
    additions=[]
    def edit(e,group,props):
        rec=get_psets(e).get(group)
        tag=m.by_id(rec['id']) if rec else pset.add_pset(m,product=e,name=group)
        pset.edit_pset(m,pset=tag,properties=props)
    def create(name,kind,origin,shapes,props):
        vertices=[];faces=[]
        for v,f in shapes:
            faces.extend(tuple(len(vertices)+i for i in face) for face in f)
            vertices.extend(v)
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(vertices,[],faces);mesh.update();mesh.materials.append(chrome)
        for poly in mesh.polygons:poly.use_smooth=len(poly.vertices)==4
        obj=objects.get(name)
        if obj is None:obj=objects.new(name,mesh);source.objects.link(obj)
        else:obj.data=mesh
        obj.location=origin
        obj['EngineeringCategory']='Structure'
        obj['SchematicFinishFace']=True
        product=next((e for e in m.by_type(kind) if e.Name==name),None)
        if product is None:product=root.create_entity(m,ifc_class=kind,name=name);additions.append(product)
        for old in list(product.Representation.Representations) if product.Representation else []:
            geometry.unassign_representation(m,product=product,representation=old)
            geometry.remove_representation(m,representation=old)
        rep=geometry.add_mesh_representation(m,context=ctx,vertices=[vertices],faces=[faces])
        geometry.assign_representation(m,product=product,representation=rep)
        place=np.eye(4);place[:3,3]=np.array(origin)+offset
        geometry.edit_object_placement(m,product=product,matrix=place,is_si=True)
        edit(product,'Bathroom_ThermostaticShowerFitting',props)
        obj['IFC GlobalId']=product.GlobalId
        for style in ('schematic','furniture'):
            n=f'VIEW {style} Bathroom | '+name
            cp=objects.get(n)
            if cp is None:
                cp=obj.copy();cp.name=n
                bpy.data.collections[f'VIEW | {style} | Bathroom | Structure'].objects.link(cp)
                cp.parent=objects[f'VIEW frame | {style} | Bathroom'];cp.matrix_parent_inverse=Matrix.Identity(4)
                follow=cp.constraints.new('COPY_TRANSFORMS');follow.target=obj;follow.target_space='WORLD';follow.owner_space='LOCAL'
            cp.data=mesh
            cp['SceneViewSource']=name;cp['SceneViewStyle']=style;cp['SceneViewRoom']='Bathroom'
            cp.display_type='TEXTURED'
        return product

    for label,search,face,sign,outlet_z in (
        ('Shower','shower',2.720,1,1.270),
        ('Hygiene shower','hygiene',2.618,-1,.820),
    ):
        ports={}
        for service in ('hot','cold'):
            name=f'Bathroom {("hygiene shower" if search=="hygiene" else "shower")} {service} wall outlet - candidate'
            product=next(e for e in m.by_type('IfcPipeFitting') if e.Name==name)
            src=next(o for o in objects if o.name.startswith(label.split()[0]+' '+service+' · REHAU RX+'))
            a,b=bounds(src)
            y=(a[1]+b[1])/2
            front=(b[0] if sign>0 else a[0])
            ports[service]=(product,y,front,(a[2]+b[2])/2)
        hot,cold=ports['hot'],ports['cold']
        assert abs(abs(hot[1]-cold[1])-.150)<1e-6
        midpoint=(hot[1]+cold[1])/2
        assert abs(hot[3]-cold[3])<1e-6
        outlet_z=(hot[3]+cold[3])/2
        cx=sign*.073
        end_y=-sign*.084
        product=create(f'Bathroom {label.lower()} GROHE Grohtherm 800 34558000','IfcValve',(face,midpoint,outlet_z),[
            cylinder((cx,-.1525,0),(cx,.1525,0),((.022,0),(.025,.012),(.025,.18),(.023,.20),(.023,.80),(.025,.82),(.025,.988),(.022,1))),
            tube((cx,end_y,-.025),(cx,end_y,-.041),.0105),
            tube((cx+sign*.023,sign*.116,0),(cx+sign*.025,sign*.116,0),.008),
            tube((cx+sign*.023,-sign*.116,0),(cx+sign*.025,-sign*.116,0),.008)],
            {'Article':'34558000','BodyLengthMm':305,'WallToBodyAxisMm':73,
             'InletCentresMm':150,'AxisAboveFinishedFloorMm':round((outlet_z-.120)*1000),
             'HotSupplySide':'Right as viewed facing mixer','ReverseSupplyCartridgeReference':'GROHE 47175000; verify supply configuration on exact unit before installation',
             'OutletThread':'G 1/2','RepresentationStatus':'Illustrative envelope from supplied GROHE drawing'})
        for service,(wall,y,front,_) in ports.items():
            gap=abs(front-face)
            connector=create(f'Bathroom {label.lower()} {service} connector and escutcheon','IfcPipeFitting',(face,y,outlet_z),[
               cylinder((0,0,0),(sign*.030,0,0),((.035,0),(.035,.10),(.018,.90),(.016,1))),
               cylinder((sign*gap,0,0),(sign*.058,0,0),((.011,0),(.015,.50),(.015,.88),(.013,1)))],
               {'Service':service,'WallOutletGlobalId':wall.GlobalId,'MixerGlobalId':product.GlobalId,
               'WallConnectionThread':'G 1/2','EscutcheonDiameterMm':70,
               'GeometryStatus':'Centred connector envelope; confirm thread reach against installed finish'})
            edit(wall,'Bathroom_GrohthermOutletCoordination',{'OutletCentresMm':150,'MixerGlobalId':product.GlobalId,
                'ConnectorGlobalId':connector.GlobalId,'FinishedWallLocalXMm':face*1000,
                'WallThread':'Rp 1/2 candidate','SupplySide':'Hot right / cold left'})
        if search=='hygiene':
            hx=face-.079;hy=midpoint+.235;hz=outlet_z+.054
            create('Bathroom hygiene shower handset','IfcSanitaryTerminal',(hx,hy,hz),
                   [cylinder((0,0,-.110),(0,0,.008),((.010,0),(.011,.80),(.014,1))),
                    tube((0,0,0),(-.022,0,.020),.015)],
                   {'RepresentationStatus':'Illustrative hand spray; exact model pending'})
            start=Vector((face+cx,midpoint+end_y,outlet_z-.041))
            finish=Vector((hx,hy,hz-.110))
            p0=start;p1=start+Vector((-.014,-.06,-.43));p2=finish+Vector((-.015,.05,-.39));p3=finish
            points=[(1-t)**3*p0+3*(1-t)**2*t*p1+3*(1-t)*t*t*p2+t**3*p3 for t in (i/36 for i in range(37))]
            create('Bathroom hygiene shower flexible hose','IfcPipeSegment',tuple(start),
                   [tube(a-start,b-start,.0055) for a,b in zip(points,points[1:])],
                   {'RepresentationStatus':'Illustrative flexible hose following the shown hanger position'})

    prefixes=('Hygiene | GROHE','Hygiene | connector','Hygiene | flexible hose','Hygiene | spray head','Hygiene mixer','Hygiene hose')
    for o in objects:
        n=o.get('SceneViewSource',o.name)
        if n.startswith(prefixes) or n=='Shower mixer' or n.startswith('Shower mixer.'):
            o.hide_render=True;o.hide_viewport=True
    if additions:spatial.assign_container(m,products=additions,relating_structure=room)
    tmp=path.with_suffix('.ifc.tmp');m.write(str(tmp));tmp.replace(path)
