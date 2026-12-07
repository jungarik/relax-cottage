"""Coordinate the under-mounted basin, acrylic worktop and bathroom finish revisions."""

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
from uuid import NAMESPACE_URL,uuid5
import numpy as np
import bpy,bmesh
import ifcopenshell
from ifcopenshell.api import geometry,root,spatial,pset,material
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from mathutils import Matrix,Vector
from shapely import constrained_delaunay_triangles
from shapely.geometry import Point,Polygon,box
from shapely.ops import unary_union
from room_coordination import bathroom_offset
from bathroom_lighting_and_shelves import bounds,mat,revolve,prism
from math import pi

MARK='BathroomUndermountRevision'
PREFIX='VIEW furniture Bathroom | '

def rounded(cx,cy,hx,hy,r):
    coords=[]
    for j,(x,y) in enumerate(((cx+hx-r,cy+hy-r),(cx-hx+r,cy+hy-r),(cx-hx+r,cy-hy+r),(cx+hx-r,cy-hy+r))):
        coords.extend((x+r*cos((j+i/24)*tau/4),y+r*sin((j+i/24)*tau/4)) for i in range(24))
    return Polygon(coords)

def extrude(poly,z0,z1):
    verts=[];faces=[];index={}
    def v(point,z):
        key=(*point,z)
        if key not in index:
            index[key]=len(verts)
            verts.append(key)
        return index[key]
    for tri in constrained_delaunay_triangles(poly).geoms:
        ring=list(tri.exterior.coords)[:-1]
        faces.extend(([v(q,z1) for q in ring],[v(q,z0) for q in reversed(ring)]))
    for boundary in (poly.exterior,*poly.interiors):
        ring=list(boundary.coords)
        for a,b in zip(ring,ring[1:]):
            faces.append((v(a,z0),v(b,z0),v(b,z1),v(a,z1)))
    bm=bmesh.new()
    bv=[bm.verts.new(v) for v in verts]
    for f in faces:bm.faces.new([bv[i] for i in f])
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.verts.index_update()
    faces=[tuple(v.index for v in f.verts) for f in bm.faces]
    assert all(e.is_manifold for e in bm.edges)
    bm.free()
    return verts,faces

def build(project,photo=None):
    project=Path(project)
    path=project/'models/house.ifc'
    model=ifcopenshell.open(str(path))
    room=next(o for o in model.by_type('IfcSpace') if o.Name=='Bathroom')
    f=bathroom_offset(room)
    body=get_context(model,'Model','Body','MODEL_VIEW')
    objects=bpy.data.objects
    source=bpy.data.collections['SOURCE | Bathroom - finish design']
    target=bpy.data.collections['VIEW | furniture | Bathroom | Structure']
    frame=objects['VIEW frame | furniture | Bathroom']
    slab=model.by_guid('1AdK5o3Mf6cQFjYvSnS_Fz')
    basin=model.by_guid('3JtC8qZLT8huU$5vlKl3vo')
    boiler=model.by_guid('0TQZ3owizBLgSCm8kxVJRp')
    opening=model.by_guid('1uQJpaxojCIQLdFQCUhKP2')
    collections=bpy.data.collections
    new=collections.get('Bathroom wall-mounted basin fittings') or collections.new('Bathroom wall-mounted basin fittings')
    if new.name not in source.children:source.children.link(new)
    for old in list(objects):
        if old.get(MARK):
            objects.remove(old,do_unlink=True)
    additions=[]
    
    def replace_rep(product,verts,faces):
        if product.Representation:
            for old in list(product.Representation.Representations):
                geometry.unassign_representation(model,product=product,representation=old)
                geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=body,vertices=[verts],faces=[faces])
        geometry.assign_representation(model,product=product,representation=rep)

    def local_to_ifc(product,verts,faces):
        inv=np.linalg.inv(get_local_placement(product.ObjectPlacement))
        inv[:3,3]/=1000
        replace_rep(product,[tuple((inv@np.array([*(np.asarray(p)+f),1]))[:3]) for p in verts],faces)

    def prop(product,name,values):
        old=get_psets(product).get(name)
        group=model.by_id(old['id']) if old else pset.add_pset(model,product=product,name=name)
        pset.edit_pset(model,pset=group,properties=values)
        
    helsinki=bool(photo and 'helsinki' in Path(photo).stem.lower())
    acrylic_name='Hanex B-031 Helsinki · acrylic solid surface' if helsinki else 'Acrylic solid surface'
    acrylic=mat('Countertop · acrylic solid surface',(.82,.82,.80) if helsinki else (.67,.64,.58),.28)
    tree=acrylic.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    if photo:
        image=next((n for n in tree.nodes if n.type=='TEX_IMAGE'),None) or tree.nodes.new('ShaderNodeTexImage')
        image.image=bpy.data.images.load(str(photo),check_existing=True)
        image.image.pack()
        coord=next((n for n in tree.nodes if n.type=='TEX_COORD'),None) or tree.nodes.new('ShaderNodeTexCoord')
        scale=next((n for n in tree.nodes if n.type=='VECT_MATH'),None) or tree.nodes.new('ShaderNodeVectorMath')
        scale.operation='SCALE'
        scale.inputs['Scale'].default_value=5.5
        image.projection='BOX'
        image.projection_blend=.15
        tree.links.new(coord.outputs['Object'],scale.inputs[0])
        tree.links.new(scale.outputs['Vector'],image.inputs['Vector'])
        tree.links.new(image.outputs['Color'],shader.inputs['Base Color'])
    white=mat('Door casing · white',(.83,.84,.83),.4)
    chrome=bpy.data.materials['Finish · brushed chrome']
    ceramic=bpy.data.materials['Finish · white ceramic']
    ctr=objects['Bathroom countertop']
    crd=[ctr.matrix_world@v.co for v in ctr.data.vertices]
    lo,hi=bounds(ctr)
    mount=get_local_placement(basin.ObjectPlacement)
    bx=.926  # Established basin axis along the worktop, in bathroom-local metres.
    by=lo[1]+.075+.200
    old_ps=get_psets(slab).get('Bathroom_AcrylicCountertop')
    region=unary_union([
        Polygon([(round(crd[i].x,6),round(crd[i].y,6)) for i in face.vertices])
        for face in ctr.data.polygons if face.normal.z>.99
    ])
    outline=Polygon(region.exterior)
    cut=rounded(bx,by,.250,.200,.045)
    assert outline.buffer(1e-6).covers(cut) and abs(outline.intersection(cut).area-cut.area)<1e-6
    sheet_bottom=hi[2]-.012
    fascia_bottom=hi[2]-.030
    front_return=box(lo[0]-.001,lo[1]-.001,hi[0]+.001,lo[1]+.012)
    end_return=box(hi[0]-.012,lo[1]-.001,hi[0]+.001,hi[1]+.001)
    return_outline=outline.intersection(front_return.union(end_return))
    counter_v,counter_f=extrude(outline.difference(cut),sheet_bottom,hi[2])
    return_v,return_f=extrude(return_outline,fascia_bottom,sheet_bottom)
    start=len(counter_v)
    counter_v.extend(return_v)
    counter_f.extend(tuple(start+i for i in face) for face in return_f)
    local_to_ifc(slab,counter_v,counter_f)
    cut_v,cut_f=extrude(cut,sheet_bottom-.001,hi[2]+.001)
    opening.Name='Bathroom undermount basin cutout'
    opening.Description='Illustrative opening; final cut from selected basin template'
    slab.ObjectType='ACRYLIC_SOLID_SURFACE_COUNTERTOP'
    for association in list(slab.HasAssociations):
        if association.is_a('IfcRelAssociatesMaterial'):
            material.unassign_material(model,products=[slab])
            break
    mat_ifc=next((m for m in model.by_type('IfcMaterial') if m.Name==acrylic_name),None)
    if mat_ifc is None:mat_ifc=material.add_material(model,name=acrylic_name)
    material.assign_material(model,products=[slab],type='IfcMaterial',material=mat_ifc)
    prop(slab,'Bathroom_AcrylicCountertop',{'ThicknessMm':12,'FrontEdgeOverallHeightMm':30,'ExposedEdgeReturnDepthMm':18,'BasinCutoutWidthMm':500,'BasinCutoutDepthMm':400,'BasinOuterEdgeFromFrontMm':30,'FrontEdgeToCutoutMm':75,
        'CutoutCornerRadiusMm':45,'BasinCutoutStatus':'Provisional geometry; use supplier template for fabrication',
        'VisualReference':Path(photo).name if photo else 'provisional warm neutral acrylic',
        'AcrylicProduct':'Hanex B-031 Helsinki' if helsinki else None})
    if not old_ps:
        previous=get_psets(slab).get('Bathroom_ConcreteCountertop')
        if previous:
            pset.edit_pset(model,pset=model.by_id(previous['id']),properties={
                'BasinBore':None,'BasinBoreDiameterMm':None,'BasinWasteThreadMajorDiameterMm':None,
                'BasinBoreBasinGlobalId':None,'BasinBoreOpeningGlobalId':None,
                'Status':'Historical coordination record; countertop material and cutout superseded'})
    basin.Name='Bathroom undermount washbasin'
    basin.ObjectType='UNDERMOUNT_WASHBASIN'
    # Drawing dimensions in metres. Undimensioned transitions are approximated.
    profile=((.027,.027,.026,0),(.031,.031,.029,.031),
             (.130,.103,.049,.045),(.210,.166,.052,.076),(.272,.213,.058,.114),
             (.298,.236,.061,.155),(.305,.245,.065,.162),(.305,.245,.065,.174),
             (.294,.234,.061,.178),(.265,.215,.048,.178),(.250,.200,.045,.164),
             (.218,.170,.046,.105),(.151,.113,.045,.072),(.024,.024,.023,.051),
             (.023,.023,.022,.008))
    basin_v=[(x,y,z) for hx,hy,r,z in profile
             for j,(a,b) in enumerate(((hx-r,hy-r),(-hx+r,hy-r),(-hx+r,-hy+r),(hx-r,-hy+r)))
             for i in range(24)
             for x,y in ((a+r*cos((j+i/24)*pi/2),b+r*sin((j+i/24)*pi/2)),)]
    basin_f=[(j*96+i,j*96+(i+1)%96,((j+1)%len(profile))*96+(i+1)%96,((j+1)%len(profile))*96+i)
             for j in range(len(profile)) for i in range(96)]

    basin_points=[(bx+x,by+y,sheet_bottom-.178+z) for x,y,z in basin_v]
    mount[:3,3]=1000*(np.array([bx,by,sheet_bottom-.178])+f)
    mount[:3,3]/=1000
    geometry.edit_object_placement(model,product=basin,matrix=mount,is_si=True)
    replace_rep(basin,basin_v,basin_f)
    local_to_ifc(opening,cut_v,cut_f)
    prop(basin,'Bathroom_UndermountBasin',{'NominalWidthMm':610,'NominalDepthMm':490,'NominalHeightMm':178,'ReferenceProduct':'Geberit VariForm 500.767.01.2','DrawingInnerWidthMm':500,'DrawingInnerDepthMm':400,
        'Mounting':'Below countertop; rim at underside','WasteCoordination':'Outlet height changes; confirm service connection',
        'ProductSelection':'Illustrative geometry pending product'})
    for o in list(objects):
        if o.get('SceneViewSource') or o.type!='MESH':continue
        guid=o.get('IFC GlobalId')
        if guid not in (slab.GlobalId,basin.GlobalId):continue
        if o.name.startswith('PREVIEW Bathroom countertop support'):continue
        local=any(c.name in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design','SOURCE | Bathroom - entrance views','Bathroom finished interior - proposal','Bathroom basin live geometry') for c in o.users_collection)
        if o.name=='Bathroom countertop':local=True
        pts,faces,finish=(counter_v,counter_f,acrylic) if guid==slab.GlobalId else (basin_points,basin_f,ceramic)
        offset=Vector((0,0,0) if local else f)
        inverse=o.matrix_world.inverted()
        data=bpy.data.meshes.new(o.name+' · revised')
        data.from_pydata([inverse@(Vector(v)+offset) for v in pts],[],faces)
        data.update()
        data.materials.append(finish)
        if guid==basin.GlobalId:
            for face in data.polygons:face.use_smooth=True
        o.data=data
        for mod in list(o.modifiers):
            if mod.type=='BOOLEAN' and mod.object and 'bore' in mod.object.name.lower():o.modifiers.remove(mod)
        for view in objects:
            if view.get('SceneViewSource')==o.name:
                view.data=data
                for mod in list(view.modifiers):
                    if mod.type=='BOOLEAN' and mod.object and 'bore' in mod.object.name.lower():view.modifiers.remove(mod)
    for o in objects:
        if o.name.startswith(('Basin Ø45 bore datum','Bathroom tile | Countertop top','Bathroom tile | Countertop front edge','Bathroom tile | Countertop end edge','Schematic basin mixer','Basin mixer ','VIEW furniture Bathroom | Bathroom tile | Countertop top','VIEW furniture Bathroom | Bathroom tile | Countertop front edge','VIEW furniture Bathroom | Bathroom tile | Countertop end edge','VIEW furniture Bathroom | Schematic basin mixer','VIEW schematic Bathroom | Schematic basin mixer')):
            o.hide_render=True;o.hide_viewport=True

    shadow=objects['Vanity cabinet shadow']
    low,high=bounds(shadow)
    cabinet=Polygon([(low[0],low[1]),(high[0],low[1]),(high[0],high[1]),(low[0],high[1])])
    cavity=rounded(bx,by,.320,.260,.068)
    low_verts,low_faces=extrude(cabinet,low[2],sheet_bottom-.182)
    high_verts,high_faces=extrude(cabinet.difference(cavity),sheet_bottom-.182,high[2])
    data=bpy.data.meshes.new('Vanity cabinet shadow with basin clearance')
    data.from_pydata(low_verts+high_verts,[],low_faces+[tuple(i+len(low_verts) for i in face) for face in high_faces])
    data.update()
    for finish in shadow.data.materials:data.materials.append(finish)
    shadow.data=data
    shadow['UndermountRelief']=True
    o=objects.get(PREFIX+shadow.name)
    if o:o.data=data

    def tube(a,b,r,steps=32):
        a,b=Vector(a),Vector(b)
        rotation=Vector((0,0,1)).rotation_difference((b-a).normalized())
        verts,faces=revolve(((r,0),(r,(b-a).length)),count=steps)
        return [tuple(a+rotation@Vector(v)) for v in verts],faces
    def component(name,kind,position,pieces):
        v=[];faces=[]
        for pts,polys in pieces:
            faces.extend(tuple(len(v)+i for i in poly) for poly in polys)
            v.extend(pts)
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(v,[],faces);mesh.update();mesh.materials.append(chrome)
        for poly in mesh.polygons:poly.use_smooth=len(poly.vertices)==4
        o=objects.new(name,mesh);new.objects.link(o);o.location=position
        o[MARK]=True;o['EngineeringCategory']='Structure'
        product=next((e for e in model.by_type(kind) if e.Name==name),None)
        if product is None:
            product=root.create_entity(model,ifc_class=kind,name=name)
            product.GlobalId=ifcopenshell.guid.compress(uuid5(NAMESPACE_URL,room.GlobalId+'/'+name).hex)
            additions.append(product)
        placement=np.eye(4);placement[:3,3]=np.asarray(position)+f
        geometry.edit_object_placement(model,product=product,matrix=placement,is_si=True)
        replace_rep(product,v,faces)
        prop(product,'Bathroom_WallMountedBasinFitting',{'Status':'Illustrative; concealed rough-in remains to be coordinated'})
        o['IFC GlobalId']=product.GlobalId
        view=o.copy();view.name=PREFIX+o.name;target.objects.link(view)
        view['SceneViewSource']=o.name;view['SceneViewRoom']='Bathroom';view['SceneViewStyle']='furniture'
        view.parent=frame;view.matrix_parent_inverse=Matrix.Identity(4)
        follow=view.constraints.new('COPY_TRANSFORMS');follow.target=o;follow.target_space='WORLD';follow.owner_space='LOCAL'
    if not any(e.Name=='Bathroom countertop GROHE mixer' for e in model.by_type('IfcValve')):
        wall=2.127
        mixer_x=bx+.116
        component('Bathroom wall basin mixer control','IfcValve',(mixer_x,wall,1.095),
            [tube((0,0,0),(0,-.009,0),.028),tube((0,-.009,0),(0,-.038,0),.019),
             tube((0,-.040,0),(.028,-.040,0),.004)])
        reach=wall-by
        component('Bathroom wall basin spout','IfcFlowTerminal',(bx,wall,1.095),
            [tube((0,.002,0),(0,-.012,0),.027),tube((0,-.010,0),(0,-reach-.002,0),.012),
             tube((0,-reach,0),(0,-reach,-.018),.011)])
    if additions:spatial.assign_container(model,products=additions,relating_structure=room)

    # Align the door to the slanted partition face through the measured jambs.
    a=objects['Finished Wall D from A to boiler doorway']
    b=objects['Finished Wall D from boiler doorway to B']
    aa=min((v.co for v in a.data.vertices),key=lambda v:-v.y)
    bb=min((v.co for v in b.data.vertices),key=lambda v:v.y)
    slope=(bb.x-aa.x)/(bb.y-aa.y)
    door_parts=[]
    for o in objects:
        if o.type!='MESH' or o.get('SceneViewSource') or not o.name.startswith(('Boiler room door - finish proposal','Boiler door casing','Boiler door lever')):continue
        casing='casing' in o.name
        leaf='finish proposal' in o.name
        if not o.get('DoorAlignedToWall'):
            mesh=o.data.copy()
            for v in mesh.vertices:
                v.co.x+=aa.x+(v.co.y-aa.y)*slope+.020
            mesh.update()
            o['DoorAlignedToWall']=True
            o.data=mesh
        if casing:
            o.data.materials.clear();o.data.materials.append(white)
        o['IFC GlobalId']=boiler.GlobalId
        for view in objects:
            if view.get('SceneViewSource')==o.name:view.data=o.data;view['IFC GlobalId']=boiler.GlobalId
        if any(c.name=='Bathroom finished interior - proposal' for c in o.users_collection):
            door_parts.append(o)
    v=[];faces=[]
    for o in door_parts:
        faces.extend(tuple(len(v)+i for i in face.vertices) for face in o.data.polygons)
        v.extend(tuple(o.matrix_world@pt.co) for pt in o.data.vertices)
    assert len(door_parts)==5
    local_to_ifc(boiler,v,faces)
    prop(boiler,'Bathroom_DoorFinishAlignment',{'Alignment':'Bathroom-side plane of boiler-room partition',
        'CasingColour':'White','Status':'Illustrative door finish'})

    # Restore the full top of the D-side finish to the sloping ceiling profile.
    wall_obj=objects['Finished kitchen-side wall']
    if not wall_obj.get('FinishToCeiling'):
        ceiling=objects['Sloping ceiling - cutaway']
        near,far=sorted([v.co for v in ceiling.data.vertices],key=lambda v:v.x)[-2:]
        low,high=sorted((near,far),key=lambda v:v.y)
        for vert in wall_obj.data.vertices:
            if vert.co.z>1:
                vert.co.z=low.z+(high.z-low.z)*(vert.co.y-low.y)/(high.y-low.y)-wall_obj.location.z
        wall_obj.data.update()
        wall_obj['FinishToCeiling']=True
    # Move the existing waste assembly with the new basin base datum.
    tail_ifc=model.by_guid('2rqCC5AZT5Yu_whZT5ECb5')
    trap_ifc=next((item for item in model.by_type('IfcPipeFitting') if item.GlobalId=='122q6oqIz6FQflfDy$ZgUG'),None)
    tail_matrix=get_local_placement(tail_ifc.ObjectPlacement)
    delta=np.array([bx,by,sheet_bottom-.178])+f-tail_matrix[:3,3]/1000
    bpy.context.view_layer.update()
    for name in ('Alcadrain A43 DN40 · dimensional model','A43 horizontal outlet Ø40 · product envelope','Basin waste tailpiece · through countertop'):
        part=objects.get(name)
        if part is not None:
            old_world=part.matrix_world.copy()
            old_world.translation+=Vector(delta)
            part.matrix_world=old_world
    for product,group in ((tail_ifc,'Bathroom_BasinWasteFitStudy'),(trap_ifc,'Bathroom_WashbasinTrapFitStudy')):
        if product is None:continue
        matrix=get_local_placement(product.ObjectPlacement)
        matrix[:3,3]=matrix[:3,3]/1000+delta
        geometry.edit_object_placement(model,product=product,matrix=matrix,is_si=True)
        prop(product,group,{'AttachmentDatum':'Undermount basin drain seat',
            'WallOutletConnection':'Unconnected; downstream connection requires coordination'})

    # Move the four existing light fixtures inwards and keep their IFC identities.
    ceiling=objects['Sloping ceiling - cutaway']
    ceiling.data.calc_loop_triangles()
    points=[ceiling.matrix_world@v.co for v in ceiling.data.vertices]
    glass=bounds(objects['Shower fixed glass - proposal'])
    front,back=glass[1][1],2.127
    left,right=2.720,3.878
    for light in list(objects):
        if not light.name.startswith('Bathroom shower ceiling light ·') or light.type!='MESH':continue
        x=left+.210 if light.name.endswith('partition') else right-.210
        y=front+.210 if 'entrance' in light.name else back-.210
        for tri in ceiling.data.loop_triangles:
            a,b,c=(points[i] for i in tri.vertices)
            if not Polygon([(v.x,v.y) for v in (a,b,c)]).buffer(1e-7).covers(Point(x,y)):continue
            normal=(b-a).cross(c-a).normalized()
            if normal.z<0:normal=-normal
            z=a.z-(normal.x*(x-a.x)+normal.y*(y-a.y))/normal.z
            light.location=(x,y,z)
            light.rotation_quaternion=Vector((0,0,1)).rotation_difference(normal)
            break
        else:raise ValueError((x,y))
        emitter=objects[light.name+' · light output']
        emitter.rotation_quaternion=light.rotation_quaternion
        emitter.location=light.location+light.rotation_quaternion@Vector((0,0,-.019))
        product=model.by_guid(light['IFC GlobalId'])
        placement=np.eye(4)
        placement[:3,:3]=np.asarray(light.rotation_quaternion.to_matrix())
        placement[:3,3]=np.asarray(light.location)+f
        geometry.edit_object_placement(model,product=product,matrix=placement,is_si=True)
        prop(product,'Bathroom_VisualCoordination',{'PlanInsetFromAdjacentFinishedEdgesMm':210})
    temp=path.with_suffix('.ifc.tmp')
    model.write(str(temp))
    check=ifcopenshell.open(str(temp))
    assert check.by_guid(opening.GlobalId).VoidsElements[0].RelatingBuildingElement.GlobalId==slab.GlobalId
    assert check.by_guid(basin.GlobalId).Representation and check.by_guid(boiler.GlobalId).Representation
    temp.replace(path)
