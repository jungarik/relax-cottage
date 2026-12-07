"""Bathroom fixture, shelf and visual accessory coordination."""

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
from math import sin, cos, tau
from uuid import NAMESPACE_URL, uuid5
import numpy as np
import bpy
import ifcopenshell
from ifcopenshell.api import geometry, root, pset, spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from mathutils import Vector, Matrix
from shapely.geometry import Point, Polygon
from room_coordination import bathroom_offset

PREFIX = 'VIEW furniture Bathroom | '
MARK = 'BathroomLightingAndShelves'

def bounds(o):
    values = [o.matrix_world@v.co for v in o.data.vertices]
    return [tuple(round(fn(v[i] for v in values),6) for i in range(3)) for fn in (min,max)]

def mat(name, rgb, roughness=.45, metal=0, glow=0):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=roughness
    p.inputs['Metallic'].default_value=metal
    p.inputs['Emission Color'].default_value=m.diffuse_color
    p.inputs['Emission Strength'].default_value=glow
    return m

def revolve(profile, centre=(0,0,0), count=40):
    vertices=[(centre[0]+r*cos(i*tau/count),centre[1]+r*sin(i*tau/count),centre[2]+z)
              for r,z in profile for i in range(count)]
    faces=[tuple(reversed(range(count)))]
    for j in range(len(profile)-1):
        faces.extend((j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i)
                     for i in range(count))
    faces.append(tuple(range(len(vertices)-count,len(vertices))))
    return vertices,faces

def prism(lo,hi):
    x,y,z=lo;a,b,c=hi
    return [(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)], [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]

def build(project):
    path=Path(project)/'models/house.ifc'
    model=ifcopenshell.open(str(path))
    room=next(o for o in model.by_type('IfcSpace') if o.Name=='Bathroom')
    frame=bathroom_offset(room)
    body=get_context(model,'Model','Body','MODEL_VIEW')
    src=bpy.data.collections['SOURCE | Bathroom - finish design']
    target=bpy.data.collections['VIEW | furniture | Bathroom | Structure']
    frame_obj=bpy.data.objects['VIEW frame | furniture | Bathroom']
    previous=bpy.data.collections.get('Bathroom lights and shelf details')
    if previous:
        for obj in list(bpy.data.objects):
            if obj.get(MARK):
                bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.collections.remove(previous)
    new=bpy.data.collections.new('Bathroom lights and shelf details')
    src.children.link(new)
    added=[]
    chrom=mat('Fixture · satin nickel',(.27,.28,.29),.28,.78)
    white=mat('Fixture · matte warm white',(.75,.74,.70),.4)
    diffuser=mat('Fixture · opal diffuser',(.92,.83,.68),.32,glow=1.8)
    graphite=mat('Shower shelf · grey finish proposal',(.27,.28,.29),.43)
    paper=mat('Accessories · white paper',(.89,.88,.83),.86)
    cardboard=mat('Accessories · paper core',(.40,.27,.15),.86)
    amber=mat('Accessories · amber bottle',(.27,.12,.036),.29)
    green=mat('Accessories · muted eucalyptus',(.19,.32,.23),.48)
    cream=mat('Accessories · ivory bottle',(.76,.70,.58),.43)
    black=mat('Accessories · dark pump',(.045,.046,.047),.37)
    clay=mat('Accessories · warm stoneware',(.39,.34,.28),.66)
    soil=mat('Accessories · potting soil',(.055,.038,.023),.92)
    leaf=mat('Accessories · plant leaves',(.055,.21,.083),.5)

    def representation(product,verts,faces):
        if product.Representation:
            for old in list(product.Representation.Representations):
                geometry.unassign_representation(model,product=product,representation=old)
                geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=body,vertices=[verts],faces=[faces])
        geometry.assign_representation(model,product=product,representation=rep)

    def component(name,kind,position,pieces,rotation=None,properties=None):
        vertices=[];faces=[];slots=[]
        for geo,material in pieces:
            pts,polys=geo
            offset=len(vertices)
            vertices.extend(pts)
            faces.extend(tuple(i+offset for i in f) for f in polys)
            slots.extend([material]*len(polys))
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(vertices,[],faces)
        mesh.update()
        for material in dict.fromkeys(slots):
            mesh.materials.append(material)
        for face,material in zip(mesh.polygons,slots):
            face.material_index=mesh.materials.find(material.name)
            face.use_smooth=len(face.vertices)==4 and ('shelf' not in name.lower())
        obj=bpy.data.objects.new(name,mesh)
        new.objects.link(obj)
        obj.location=position
        if rotation is not None:
            obj.rotation_mode='QUATERNION'
            obj.rotation_quaternion=rotation
        obj[MARK]=True
        obj['EngineeringCategory']='Structure' if kind=='IfcLightFixture' else 'Equipment'
        product=next((o for o in model.by_type(kind) if o.Name==name),None)
        if product is None:
            product=root.create_entity(model,ifc_class=kind,name=name)
            product.GlobalId=ifcopenshell.guid.compress(uuid5(NAMESPACE_URL,room.GlobalId+'/'+name).hex)
            added.append(product)
        representation(product,vertices,faces)
        matrix=np.eye(4)
        if rotation is not None:
            matrix[:3,:3]=np.array(rotation.to_matrix())
        matrix[:3,3]=np.asarray(position)+frame
        geometry.edit_object_placement(model,product=product,matrix=matrix,is_si=True)
        if properties:
            existing=get_psets(product).get('Bathroom_VisualCoordination')
            group=model.by_id(existing['id']) if existing else pset.add_pset(model,product=product,name='Bathroom_VisualCoordination')
            pset.edit_pset(model,pset=group,properties=properties)
        obj['IFC GlobalId']=product.GlobalId
        return obj

    def emit(fixture,local_offset,power,diameter,spot=None):
        data=bpy.data.lights.new(fixture.name+' · light output','SPOT' if spot else 'AREA')
        data.energy=power
        data.color=(1,.91,.80)
        if spot:
            data.spot_size=spot
            data.spot_blend=.68
            data.shadow_soft_size=diameter/2
        else:
            data.shape='DISK'
            data.size=diameter
        lamp=bpy.data.objects.new(data.name,data)
        new.objects.link(lamp)
        lamp[MARK]=True
        lamp['BathroomDesignLight']=True
        lamp['EngineeringCategory']='Structure'
        lamp['IFC GlobalId']=fixture['IFC GlobalId']
        lamp.rotation_mode='QUATERNION'
        lamp.rotation_quaternion=fixture.rotation_quaternion
        lamp.location=fixture.location+fixture.rotation_quaternion@Vector(local_offset)

    ceiling=bpy.data.objects['Sloping ceiling - cutaway']
    ceiling.data.calc_loop_triangles()
    corners=[ceiling.matrix_world@v.co for v in ceiling.data.vertices]
    outline=Polygon([(v.x,v.y) for v in corners])
    def ceiling_at(x,y):
        for triangle in ceiling.data.loop_triangles:
            a,b,c=[corners[i] for i in triangle.vertices]
            if not Polygon([(v.x,v.y) for v in (a,b,c)]).buffer(1e-7).covers(Point(x,y)):
                continue
            n=(b-a).cross(c-a).normalized()
            if n.z<0:n=-n
            z=a.z-(n.x*(x-a.x)+n.y*(y-a.y))/n.z
            return (x,y,z),Vector((0,0,1)).rotation_difference(n)
        raise ValueError((x,y))

    general={'Status':'Illustrative fixture envelope and output; product selection pending'}
    x,y=outline.centroid.coords[0]
    position,rotation=ceiling_at(x,y)
    main=component('Bathroom central ceiling light · Ø400','IfcLightFixture',position,
          [(revolve(((.187,-.061),(.196,-.052),(.200,-.040),(.200,-.012),(.192,0))),white),
           (revolve(((.176,-.068),(.188,-.064),(.190,-.060))),diffuser)],
          rotation,{**general,'DiameterMm':400,'Placement':'Bathroom plan centroid'})
    emit(main,(0,0,-.072),36,.35)
    glass=bpy.data.objects['Shower fixed glass - proposal']
    shower_front=bounds(glass)[1][1]
    left=bounds(bpy.data.objects['Finished shower partition'])[1][0]+.001
    right=bounds(bpy.data.objects['Finished kitchen-side wall'])[1][0]-.001
    back=bounds(bpy.data.objects['Wall B grout'])[1][1]-.012
    for depth,y in [('entrance',shower_front+.210),('wall B',back-.210)]:
        for side,x in [('partition',left+.210),('wall D',right-.210)]:
            position,rotation=ceiling_at(x,y)
            fixture=component(f'Bathroom shower ceiling light · {depth} / {side}','IfcLightFixture',position,
                  [(revolve(((.036,-.013),(.041,-.011),(.043,-.006),(.043,0))),white),
                   (revolve(((.031,-.015),(.034,-.013))),diffuser)],
                  rotation,{**general,'PlanInsetFromAdjacentFinishedEdgesMm':210})
            emit(fixture,(0,0,-.019),18,.049,1.65)

    mirror=bounds(bpy.data.objects['Bathroom mirror rectangle · 800 x 1000.003'])
    mirror_z=sum(v[2] for v in mirror)/2
    wall_rotation=Vector((0,0,1)).rotation_difference(Vector((0,1,0)))
    for side,x in [('left',mirror[0][0]-.10),('right',mirror[1][0]+.10)]:
        bezel=revolve(((.027,-.019),(.034,-.015),(.034,0)))
        # The opal column is vertical in room space, along local Y before rotation.
        column,faces=revolve(((.020,-.150),(.024,-.143),(.024,.143),(.020,.150)),count=32)
        column=[(x,z,y-.041) for x,y,z in column]
        faces=[tuple(reversed(face)) for face in faces]
        fixture=component(f'Bathroom mirror {side} light','IfcLightFixture',(x,back,mirror_z),
                          [(bezel,chrom),((column,faces),diffuser)],wall_rotation,general)
        emit(fixture,(0,0,-.07),8,.16)

    floor=bounds(bpy.data.objects['Floor tile 600 nominal'])[1][2]
    shelf_top=floor+1.2
    x0=right-.150
    component('Bathroom shower shelf on wall D','IfcFurniture',(x0,shower_front,shelf_top),
              [(prism((0,0,-.022),(.15,back-shower_front,0)),graphite)],
              properties={'ProjectionMm':150,'TopAboveFinishedFloorMm':1200,
                          'LengthMm':round((back-shower_front)*1000),'Status':'Shelf material and fastening illustrative'})

    def bottle(name,x,y,z,r,h,colour):
        component(name,'IfcFurnishingElement',(x,y,z),[
            (revolve(((r*.82,0),(r,.004),(r,h-.023),(r*.64,h-.010),(r*.42,h))),colour),
            (revolve(((r*.45,h-.004),(r*.45,h+.012),(r*.40,h+.014))),black),
            (revolve(((r+.0002,h*.34),(r+.0002,h*.55))),paper)])
    bottle('Shower accessory · shampoo',x0+.078,shower_front+.16,shelf_top,.035,.17,amber)
    bottle('Shower accessory · body wash',x0+.075,shower_front+.29,shelf_top,.032,.155,green)
    bottle('Shower accessory · conditioner',x0+.075,shower_front+.43,shelf_top,.031,.134,cream)

    ca,cb=bounds(bpy.data.objects['Bathroom WC gypsumboard top'])
    top=cb[2]+.001
    cy=ca[1]+.098
    def roll(name,x,level):
        paper_shell=revolve(((.051,0),(.055,.003),(.055,.099),(.051,.103),(.020,.103),
                             (.020,.001),(.051,0)))
        # Remove lathe end caps to leave the hollow paper core visible.
        paper_shell=(paper_shell[0],paper_shell[1][1:-1])
        core=revolve(((.020,0),(.019,.001),(.019,.102),(.020,.103),(.020,0)))
        core=(core[0],core[1][1:-1])
        component(name,'IfcFurnishingElement',(x,cy,level),[(paper_shell,paper),(core,cardboard)])
    roll('WC shelf accessory · toilet paper',ca[0]+.16,top)
    def reed(a,b,r=.0015):
        length=(Vector(b)-Vector(a)).length
        rot=Vector((0,0,1)).rotation_difference((Vector(b)-Vector(a)).normalized())
        pts,faces=revolve(((r,0),(r,length)),count=8)
        return [tuple(Vector(a)+rot@Vector(v)) for v in pts],faces
    component('WC shelf accessory · reed diffuser','IfcFurnishingElement',(ca[0]+.55,cy,top),
      [(revolve(((.035,0),(.039,.008),(.039,.092),(.027,.109),(.018,.109))),amber),
       (revolve(((.018,.103),(.018,.115))),chrom),
       *[(reed((0,0,.108),p),clay) for p in ((.03,.012,.247),(-.03,.021,.222),(.008,-.025,.258),(-.022,-.015,.237),(.02,.027,.26))]])
    plant=[(revolve(((.044,0),(.051,.008),(.062,.088),(.063,.101),(.054,.101),(.050,.083))),clay),
           (revolve(((.051,.087),(.054,.090))),soil)]
    for j in range(10):
        a=j*2.4
        h=.129+.014*(j%6)
        start=Vector((0,0,.09))
        end=Vector((cos(a)*.068,sin(a)*.068,h+.066))
        plant.append((reed(start,end,.0016),leaf))
        direction=(end-start).normalized()
        side=Vector((-sin(a),cos(a),.05))*.019
        base=end-direction*.036
        tip=end+direction*.043
        centre=(base+tip)/2
        # Thin folded leaf, closed to keep a valid polyhedral volume.
        vertices=[tuple(v) for v in (base,centre+side,tip,centre-side,centre+Vector((0,0,.010)),centre-Vector((0,0,.001)))]
        faces=[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(1,0,5),(2,1,5),(3,2,5),(0,3,5)]
        plant.append(((vertices,faces),leaf))
    component('WC shelf accessory · potted plant','IfcFurnishingElement',(cb[0]-.15,cy,top),plant)
    spatial.assign_container(model,products=added,relating_structure=room)

    # Preserve the basin mounting, rim size and 44 mm drain opening.
    from bathroom_basin_design import basin_mesh
    vertices,faces=basin_mesh()
    basin=model.by_guid('3JtC8qZLT8huU$5vlKl3vo')
    representation(basin,vertices,faces)
    basin_objs=[o for o in bpy.data.objects if o.type=='MESH' and o.get('IFC GlobalId')==basin.GlobalId and o.name.startswith('Vessel basin')]
    result={}
    for original in basin_objs:
        lo,hi=bounds(original)
        centre=Vector(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]))
        inverse=original.matrix_world.inverted()
        data=bpy.data.meshes.new('Vessel basin · steeper sides')
        data.from_pydata([inverse@(centre+Vector(v)) for v in vertices],[],faces)
        data.update()
        for material in original.data.materials:
            if material is not None:data.materials.append(material)
        for polygon in data.polygons:polygon.use_smooth=True
        original.data=data
        result[original.name]=data
    for instance in bpy.data.objects:
        source_name=instance.get('SceneViewSource')
        if source_name in result:instance.data=result[source_name]

    for obj in new.objects:
        copy=obj.copy()
        copy.name=PREFIX+obj.name
        target.objects.link(copy)
        copy['SceneViewSource']=obj.name
        copy['SceneViewRoom']='Bathroom'
        copy['SceneViewStyle']='furniture'
        copy.parent=frame_obj
        copy.matrix_parent_inverse=Matrix.Identity(4)
        follow=copy.constraints.new('COPY_TRANSFORMS')
        follow.name='Follow authoritative source transform'
        follow.target=obj
        follow.target_space='WORLD'
        follow.owner_space='LOCAL'
    temp=path.with_suffix('.ifc.tmp')
    model.write(str(temp))
    readback=ifcopenshell.open(str(temp))
    assert all(readback.by_guid(o['IFC GlobalId']).Representation for o in new.objects if o.type=='MESH')
    temp.replace(path)
    print('Shower finished edges mm:',tuple(round(t*1000) for t in (left,right,shower_front,back)))
    print('Shelf mm:',round((back-shower_front)*1000),150,1200)
