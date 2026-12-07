"""Proposed electrical backbox row and upper chase at the bathroom entrance."""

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
from math import sin,cos,tau
import bpy
import ifcopenshell
import numpy as np
from mathutils import Vector,Matrix
from ifcopenshell.api import root,geometry,spatial,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from bathroom_lighting_and_shelves import bounds,prism,mat
from room_coordination import bathroom_offset

def build(project, *, add_wall_a_riser=False):
    project=Path(project);path=project/'models/house.ifc'
    m=ifcopenshell.open(str(path))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=Vector(bathroom_offset(room))
    body=get_context(m,'Model','Body','MODEL_VIEW')
    objects=bpy.data.objects
    source=bpy.data.collections.get('Bathroom wall A electrical proposals') or bpy.data.collections.new('Bathroom wall A electrical proposals')
    for title in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        parent=bpy.data.collections[title]
        if source.name not in parent.children:parent.children.link(source)
    orange=mat('Bathroom electrical · orange preview',(.92,.30,.055),.74)
    new=[]
    def add(name,kind,origin,shape,values):
        v,f=shape
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(v,[],f);mesh.update();mesh.materials.append(orange)
        o=objects.get(name)
        if o is None:o=objects.new(name,mesh);source.objects.link(o)
        else:o.data=mesh
        o.location=origin;o['EngineeringCategory']='Services'
        e=next((q for q in m.by_type(kind) if q.Name==name),None)
        if e is None:e=root.create_entity(m,ifc_class=kind,name=name);new.append(e)
        for old in list(e.Representation.Representations) if e.Representation else []:
            geometry.unassign_representation(m,product=e,representation=old)
            geometry.remove_representation(m,representation=old)
        rep=geometry.add_mesh_representation(m,context=body,vertices=[v],faces=[f])
        geometry.assign_representation(m,product=e,representation=rep)
        matrix=np.eye(4);matrix[:3,3]=np.asarray(origin)+offset
        geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=True)
        key='Bathroom_EntranceElectricalCoordination'
        saved=get_psets(e).get(key)
        tag=m.by_id(saved['id']) if saved else pset.add_pset(m,product=e,name=key)
        pset.edit_pset(m,pset=tag,properties=values)
        o['IFC GlobalId']=e.GlobalId
        for style in ('schematic','furniture'):
            name_view=f'VIEW {style} Bathroom | '+name
            view=objects.get(name_view)
            if view is None:
                view=o.copy();view.name=name_view
                bpy.data.collections[f'VIEW | {style} | Bathroom | Services'].objects.link(view)
                view.parent=objects[f'VIEW frame | {style} | Bathroom']
                view.matrix_parent_inverse=Matrix.Identity(4)
                k=view.constraints.new('COPY_TRANSFORMS')
                k.target=o;k.target_space='WORLD';k.owner_space='LOCAL'
            view.data=mesh
            view['SceneViewSource']=name;view['SceneViewStyle']=style;view['SceneViewRoom']='Bathroom'
        return e

    if add_wall_a_riser:
        row = [objects[f'Bathroom wall A backbox {i}'] for i in (1, 2, 3)]
        upper = objects['Bathroom wall A upper chase along recessed face - proposed recess']
        low, high = bounds(row[1])
        uplow, uphigh = bounds(upper)
        half = .0125
        x = (low[0]+high[0])/2
        y = bounds(objects['Wall A - full height'])[0][1]
        z0 = high[2]-.003
        z1 = (uplow[2]+uphigh[2])/2
        assert uplow[0] < x-half < x+half < uphigh[0]
        assert low[1] < y-.025 < uplow[1] < y < high[1]
        assert z0 < uplow[2] < z1
        profile = prism((-half,-.025,0),(half,0,z1-z0))
        chase = add('Bathroom wall A backbox vertical chase - proposed recess',
                    'IfcBuildingElementProxy',(x,y,z0),profile,
                    {'Wall':'A','NominalSectionMm':'25 × 25',
                     'Purpose':'Vertical chase from the middle backbox of the row to the upper chase',
                     'LowerBackboxGlobalId':row[1]['IFC GlobalId'],
                     'UpperChaseGlobalId':upper['IFC GlobalId'],
                     'PreviewStatus':'Coordination envelope; wall uncut; circuits unassigned'})
        objects[chase.Name]['EngineeringRoom']='Bathroom'
        if new:
            spatial.assign_container(m,products=new,relating_structure=room)
        tmp=path.with_suffix('.ifc.tmp')
        m.write(str(tmp))
        tmp.replace(path)
        return chase.GlobalId

    def hollow_box():
        n=40
        points=[(r*cos(i*tau/n),y,r*sin(i*tau/n)) for r,y in ((.034,0),(.034,-.045),(.030,-.045),(.030,0)) for i in range(n)]
        faces=[(a*n+i,a*n+(i+1)%n,((a+1)%4)*n+(i+1)%n,((a+1)%4)*n+i) for a in range(4) for i in range(n)]
        return points,faces

    floor=bounds(objects['Floor tile 600 nominal'])[1][2]
    jamb=bounds(objects['Wall A above yard doorway'])[0][0]
    step=bounds(objects['Single wall A step toward boiler room'])[0][0]
    wall_a=bounds(objects['Wall A - full height'])[0][1]
    near=bounds(objects['Wall A continuation face'])[0][1]
    boxes=[]
    for index in range(3):
        x=jamb-.400-index*.071
        assert x+.034<step
        boxes.append(add(f'Bathroom wall A backbox {index+1}','IfcJunctionBox',(x,wall_a+.001,floor+1.050),
                         hollow_box(),{'Wall':'A','HeightAboveFinishedFloorMm':1050,
                         'CentreFromNearJambTowardCMm':400+71*index,'RowPitchMm':71,
                         'ProductStatus':'Illustrative diameter 68 and depth 45; circuit and device unassigned'}))

    def local(e):
        return Vector(get_local_placement(e.ObjectPlacement)[:3,3]/1000)-offset
    jb1=m.by_guid('3$YJFkky9Dde$fhsF7gzd7');jb2=m.by_guid('1WrHj51I9EOhmHy5DRsLBG')
    vertical=m.by_guid('2f4SqazhjENhr$P4HB1z6w')
    p1,p2=local(jb1),local(jb2)
    z=(p1.z+p2.z)/2
    xD=bounds(objects['Entrance hollow backbox 2'])[0][0]
    yD=sum(q[1] for q in bounds(objects['Entrance hollow backbox 2']))/2
    xc=bounds(objects['Wall A - full height'])[0][0]
    beam = objects['Wall B concrete ring beam']
    beam_min, beam_max = bounds(beam)
    wall_b_y = beam_min[1]
    b_axis = round((beam_min[2]-.016)*1000)/1000
    anchor_box=objects['Entrance hollow backbox 4']
    anchor_y=sum(point[1] for point in bounds(anchor_box))/2
    ceiling=objects['Sloping ceiling - cutaway']
    front,back=sorted((ceiling.matrix_world @ v.co for v in ceiling.data.vertices
                       if abs((ceiling.matrix_world @ v.co).x-xD)<.001),key=lambda point: point.y)
    row_axis=front.z+(back.z-front.z)*(anchor_y-front.y)/(back.y-front.y)-.170
    j=(xD,yD,row_axis)
    new_box=add('Bathroom wall D junction box at upper chase junction','IfcJunctionBox',j,
              prism((0,-.034,-.034),(.040,.034,.034)),
              {'Wall':'D','CentreAboveRoughScreedMm':round(j[2]*1000),'CentreAboveFinishedFloorMm':round((j[2]-floor)*1000),'CentreBelowRoughCeilingMm':None,
               'ExistingVerticalChaseGlobalId':vertical.GlobalId,'PreviewStatus':'68 × 68 × 40 envelope; enclosure and circuits pending'})

    for index in (1,3,4):
        lower=objects[f'Entrance hollow backbox {index}']
        low,high=bounds(lower)
        yy=(low[1]+high[1])/2
        # The 71 mm row pitch requires an illustrative envelope narrower than the pitch.
        add(f'Bathroom wall D upper junction box above backbox {index}','IfcJunctionBox',
            (xD,yy,row_axis),prism((0,-.034,-.034),(.040,.034,.034)),
            {'Wall':'D','AlignedAboveBackboxIndex':index,
             'LowerBackboxGlobalId':lower['IFC GlobalId'],
             'CentreAboveRoughScreedMm':round(row_axis*1000),'CentreBelowRoughCeilingMm':170 if index==4 else None,
             'CentreAboveFinishedFloorMm':round((row_axis-floor)*1000),
             'PreviewStatus':'68 × 68 × 40 envelope; final enclosures and wiring pending'})

    def chased(name,a,b,ends):
        a,b=Vector(a),Vector(b)
        horizontal=Vector((b.x-a.x,b.y-a.y,0))
        lateral=Vector((-horizontal.y,horizontal.x,0)).normalized()*.0125
        v=[tuple(point-a+sign*lateral+Vector((0,0,d))) for d in (-.0125,.0125)
           for point,sign in ((a,-1),(b,-1),(b,1),(a,1))]
        faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        return add('Bathroom '+name+' - proposed recess','IfcBuildingElementProxy',tuple(a),(v,faces),
                   {'Purpose':'Electrical chase coordination; not cut into wall',
                    'NominalSectionMm':'25 × 25','HorizontalAxisAboveRoughScreedMm':round(a.z*1000) if abs(a.z-b.z)<1e-5 else None,
                    'StartAxisAboveRoughScreedMm':round(a.z*1000),'EndAxisAboveRoughScreedMm':round(b.z*1000),
                    'EndReferences':ends,'CableStatus':'Circuit identification and structural review pending'})
    corner=(xc,wall_a,z)
    setback1=(step,wall_a,z)
    setback2=(step,near,z)
    inner_d=(xD,near,z)
    chased('wall C existing junction boxes splice',p2,p1,f'{jb2.GlobalId}; {jb1.GlobalId}')
    chased('wall C chase to A',p1,corner,f'{jb1.GlobalId}; wall A inner corner')
    chased('wall A upper chase along recessed face',corner,setback1,'C/A inner corner; wall A step')
    chased('wall A upper chase at 46 mm step',setback1,setback2,'Wall A stepped face')
    chased('wall A upper chase over yard opening',setback2,inner_d,'Wall A step; A/D inner corner')
    left_x=.426
    washer_x=sum(point[0] for point in bounds(objects['Bathroom washer socket box 2']))/2
    left_box=add('Bathroom wall B junction box above left mirror light','IfcJunctionBox',
                 (left_x,wall_b_y,b_axis-.024),
                 prism((-.034,0,-.034),(.034,.040,.034)),
                 {'Wall':'B','Purpose':'Proposed switch and mirror light junction',
                  'CentreAboveRoughScreedMm':round((b_axis-.024)*1000)})
    corner_bd=(xD,wall_b_y,b_axis)
    chased('wall B chase below ring beam',(washer_x,wall_b_y,b_axis),corner_bd,
           f'Washer and both mirror light drops; {left_box.GlobalId}; B/D corner')
    first_y=sum(point[1] for point in bounds(objects['Entrance hollow backbox 1']))/2
    name='Bathroom wall D level chase from wall B - proposed recess'
    obsolete_names=(
        'Bathroom wall D rising chase from wall B - proposed recess',
        'Bathroom wall D horizontal chase to new junction box - proposed recess',
    )
    previous=next((q for q in m.by_type('IfcBuildingElementProxy') if q.Name in obsolete_names), None)
    if previous:
        old=previous.Name
        previous.Name=name
        if objects.get(old): objects[old].name=name
        for style in ('schematic','furniture'):
            old_view=f'VIEW {style} Bathroom | {old}'
            if objects.get(old_view): objects[old_view].name=f'VIEW {style} Bathroom | {name}'
    retired='Bathroom wall D chase 170 mm below rough ceiling - proposed recess'
    superseded=next((q for q in m.by_type('IfcBuildingElementProxy') if q.Name==retired),None)
    if superseded:
        root.remove_product(m,product=superseded)
    for obj in list(objects):
        if obj.name==retired or obj.get('SceneViewSource')==retired:
            bpy.data.objects.remove(obj,do_unlink=True)
    anchor=(xD,anchor_y,row_axis)
    chased('wall D level chase from wall B',anchor,(xD,first_y,row_axis),
           f'Wall D box 4 through box 1 including {new_box.GlobalId}')
    chased('wall D direct chase from B to box 4',corner_bd,anchor,
           'B/D corner below ring beam; wall D box 4')
    def update_drop(guid,names,low,high,new_top,shift_x=0):
        product=m.by_guid(guid)
        placement=get_local_placement(product.ObjectPlacement).copy()
        placement[:3,3]/=1000
        inverse=np.linalg.inv(placement)
        points,faces=prism(low,high)
        vertices=[tuple((inverse @ np.array([*(Vector(point)+offset),1]))[:3]) for point in points]
        for old_rep in list(product.Representation.Representations):
            geometry.unassign_representation(m,product=product,representation=old_rep)
            geometry.remove_representation(m,representation=old_rep)
        rep=geometry.add_mesh_representation(m,context=body,vertices=[vertices],faces=[faces])
        geometry.assign_representation(m,product=product,representation=rep)
        for name in names:
            obj=objects.get(name)
            if obj is None: continue
            previous_data=obj.data
            obj.data=previous_data.copy()
            for spline in obj.data.splines:
                for point in spline.points:
                    point.co.x+=shift_x
                    if point.co.z > low[2]+.002: point.co.z=new_top
            for view in objects:
                if view.get('SceneViewSource')==name: view.data=obj.data
    update_drop('3$EzUISaz33RVxHAKGGB0m',['Bathroom washer cable chase - proposed recess'],
                (washer_x-.0125,wall_b_y,1.114),(washer_x+.0125,wall_b_y+.025,b_axis),
                b_axis,washer_x-sum(
                    [fn(point.co.x for spline in objects['Bathroom washer cable chase - proposed recess'].data.splines
                        for point in spline.points) for fn in (min,max)])/2)
    for side,x,guid in (('left',left_x,'2MtPBvgCzC9fILVoobTSgn'),('right',1.426,'3vlyk5HN9B5BUginVF$PXp')):
        name=f'Mirror {side} wire chase'
        update_drop(guid,[name,name+'.003',name+'.004'],(x-.010,wall_b_y,1.740),
                    (x+.010,wall_b_y+.020,b_axis),b_axis)
    drop='Entrance single central chase outline'
    update_drop(vertical.GlobalId,[drop,drop+'.001'],(xD-.001,yD-.0125,1.054),
                (xD+.024,yD+.0125,j[2]),j[2])
    if new:spatial.assign_container(m,products=new,relating_structure=room)
    tmp=path.with_suffix('.ifc.tmp');m.write(str(tmp));tmp.replace(path)
    assert abs(z-2.360)<1e-5
    return {'backboxes':[o.GlobalId for o in boxes],'junction':new_box.GlobalId,'junction_local':j}
