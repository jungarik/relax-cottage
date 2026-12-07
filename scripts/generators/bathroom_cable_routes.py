"""Purpose-coded cable routes inside the coordinated bathroom chases."""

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

from math import sin,cos,tau
from pathlib import Path
import bpy
import ifcopenshell
import numpy as np
from mathutils import Matrix,Vector
from ifcopenshell.api import geometry,pset,root,spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
from bathroom_lighting_and_shelves import bounds,mat
from room_coordination import bathroom_offset


def tube(points):
    vertices=[]
    for i,point in enumerate(points):
        incoming=(point-points[max(0,i-1)]).normalized()
        outgoing=(points[min(i+1,len(points)-1)]-point).normalized()
        tangent=(incoming+outgoing).normalized()
        side=tangent.cross(Vector((0,0,1) if abs(tangent.z)<.9 else (1,0,0))).normalized()
        up=tangent.cross(side)
        vertices.extend(tuple(point+.0025*(side*cos(tau*j/8)+up*sin(tau*j/8))) for j in range(8))
    faces=[(i*8+j,i*8+(j+1)%8,(i+1)*8+(j+1)%8,(i+1)*8+j)
           for i in range(len(points)-1) for j in range(8)]
    faces.extend((tuple(reversed(range(8))),tuple(range(len(vertices)-8,len(vertices)))))
    return vertices,faces


def build(project):
    path=Path(project)/'models/house.ifc'
    m=ifcopenshell.open(str(path))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    body=get_context(m,'Model','Body','MODEL_VIEW')
    offset=bathroom_offset(room)
    objects=bpy.data.objects
    collection=bpy.data.collections.get('Bathroom cable routes') or bpy.data.collections.new('Bathroom cable routes')
    for title in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        parent=bpy.data.collections[title]
        if collection.name not in parent.children: parent.children.link(collection)

    def span(short):
        obj=objects['Bathroom '+short+' - proposed recess']
        pts=[obj.matrix_world@v.co for v in obj.data.vertices]
        return [sum((pts[i] for i in indices),Vector())/4
                for indices in ((0,3,4,7),(1,2,5,6))]

    b_start,b_corner=span('wall B chase below ring beam')
    _,d_first=span('wall D direct chase from B to box 4')
    d_last=span('wall D level chase from wall B')[1]
    _,wall_a_end=span('wall A upper chase over yard opening')
    reserve=[span(name)[0] for name in ('wall C existing junction boxes splice','wall C chase to A',
             'wall A upper chase along recessed face','wall A upper chase at 46 mm step',
             'wall A upper chase over yard opening')]+[wall_a_end]
    def chase_axis(name):
        source=objects[name]
        pts=[source.matrix_world@v.co for v in source.data.vertices]
        return (min(v.x for v in pts)+max(v.x for v in pts))/2
    left_chase=chase_axis('Mirror left wire chase')
    right_chase=chase_axis('Mirror right wire chase')
    left=.426  # existing fixture lead endpoint; not a final terminal assignment
    right=1.426
    mirror_lo,mirror_hi=bounds(objects['Bathroom wall B junction box above left mirror light'])
    mirror=Vector(tuple((a+b)/2 for a,b in zip(mirror_lo,mirror_hi)))
    bx,by,bz=b_start
    dx,_,dz=d_first
    warm=(.98,.64,.065)
    routes=[
      ('SO-01','Пральна машина',(.11,.51,.94),
       [(bx,by+.006,1.114),(bx,by+.006,bz+.005),tuple(b_corner+Vector((0,.006,.005))),
        tuple(d_first+Vector((.004,0,.005))),tuple(d_last+Vector((.004,0,.005)))],
       'До середнього підрозетника пральної машини та ряду коробок D'),
      ('LT-01','Керування підсвіткою дзеркала',warm,
       [(dx,.201,1.054),(dx,.201,dz),tuple(d_first),tuple(b_corner),(left,by,bz),(left,by,2.161)],
       'Від підрозетника керування D до коробки над лівим світильником'),
      ('LT-02','Лівий світильник дзеркала',warm,
       [(left,by+.005,2.161),(left,by+.005,1.740)],'Коробка B до лівого світильника'),
      ('LT-03','Правий світильник дзеркала',warm,
       [(left,by+.009,2.161),(left,by+.009,bz-.006),(right,by+.009,bz-.006),(right,by+.009,1.740)],
       'Коробка B до правого світильника'),
      ('LT-04','Вимикач освітлення котельні',warm,
       [(-.0117,.470,1.049),(-.0117,.470,2.360)],'Від вимикача C до існуючої коробки JB2'),
      ('FH-01','Терморегулятор теплої підлоги — спуск',(.69,.25,.86),
       [(3.89,.272,.986),(3.89,.272,.120)],'Призначення жил і продовження траси уточнити'),
      ('RS-01','Резерв по стінах C та A',(.63,.68,.69),
       reserve,'Від JB2 через JB1 до кута A–D; обидва кінці резерву, прохід до кухні не заданий'),
    ]
    created=[]
    for code,purpose,color,route,ends in routes:
        points=list(map(Vector,route))
        name=f'Bathroom cable {code}'
        entity=next((e for e in m.by_type('IfcCableSegment') if e.Tag==code),None)
        if entity is None:
            entity=root.create_entity(m,ifc_class='IfcCableSegment',name=f'{code} · {purpose}',predefined_type='CABLESEGMENT')
            entity.Tag=code
            created.append(entity)
        vertices,faces=tube(points)
        for old in list(entity.Representation.Representations) if entity.Representation else []:
            geometry.unassign_representation(m,product=entity,representation=old)
            geometry.remove_representation(m,representation=old)
        rep=geometry.add_mesh_representation(m,context=body,vertices=[vertices],faces=[faces])
        geometry.assign_representation(m,product=entity,representation=rep)
        matrix=np.eye(4);matrix[:3,3]=offset
        geometry.edit_object_placement(m,product=entity,matrix=matrix,is_si=True)
        saved=get_psets(entity).get('Bathroom_CableRoute')
        tag=m.by_id(saved['id']) if saved else pset.add_pset(m,product=entity,name='Bathroom_CableRoute')
        pset.edit_pset(m,pset=tag,properties={'Mark':code,'Purpose':purpose,'Endpoints':ends,
            'RouteLengthMm':round(sum((b-a).length for a,b in zip(points,points[1:]))*1000),
            'Status':'Proposed schematic route; cable type, core count, section, circuit and bend detailing unassigned'})
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(vertices,[],faces)
        mesh.update()
        mesh.materials.append(mat('Bathroom cable '+code.split('-')[0],color,.65))
        obj=objects.get(name)
        if obj is None:
            obj=objects.new(name,mesh);collection.objects.link(obj)
        else:
            obj.data=mesh
        obj.location=(0,0,0)
        obj.rotation_euler=(0,0,0)
        obj.scale=(1,1,1)
        obj['IFC GlobalId']=entity.GlobalId
        obj['SceneCoordinateFrame']='ROOM_LOCAL'
        obj['EngineeringCategory']='Services'
        obj['EngineeringRoom']='Bathroom'
        obj['CableMark']=code
        obj['CablePurpose']=purpose
        for style in ('schematic','furniture'):
            view_name=f'VIEW {style} Bathroom | {name}'
            view=objects.get(view_name)
            if view is None:
                view=obj.copy();view.name=view_name
                bpy.data.collections[f'VIEW | {style} | Bathroom | Services'].objects.link(view)
                view.parent=objects[f'VIEW frame | {style} | Bathroom']
                view.matrix_parent_inverse=Matrix.Identity(4)
                constraint=view.constraints.new('COPY_TRANSFORMS')
                constraint.target=obj
                constraint.target_space='WORLD';constraint.owner_space='LOCAL'
            view.data=mesh
            view['SceneViewSource']=name;view['SceneViewStyle']=style;view['SceneViewRoom']='Bathroom'
            view['CableMark']=code;view['CablePurpose']=purpose
    if created: spatial.assign_container(m,products=created,relating_structure=room)
    tmp=path.with_suffix('.ifc.tmp')
    m.write(str(tmp));tmp.replace(path)
    return [r[0] for r in routes]
