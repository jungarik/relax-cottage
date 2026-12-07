"""Coordinate the proposed yard-facing bathroom ventilation terminal."""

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

from math import cos, sin, tau
from pathlib import Path
import bpy
import ifcopenshell
import numpy as np
from ifcopenshell.api import feature, geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
from bathroom_lighting_and_shelves import bounds, mat, prism
from room_coordination import bathroom_offset


def ring(inner, outer, start, end):
    n=64
    vertices=[(r*cos(tau*i/n),y,r*sin(tau*i/n))
              for r,y in ((outer,start),(outer,end),(inner,end),(inner,start))
              for i in range(n)]
    faces=[(j*n+i,j*n+(i+1)%n,((j+1)%4)*n+(i+1)%n,((j+1)%4)*n+i)
           for j in range(4) for i in range(n)]
    return vertices,[tuple(reversed(face)) for face in faces]


def cylinder(radius,start,end):
    n=64
    vertices=[(radius*cos(tau*i/n),y,radius*sin(tau*i/n))
              for y in (start,end) for i in range(n)]
    faces=[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    return vertices,faces+[tuple(range(n)),tuple(reversed(range(n,2*n)))]


def build(project):
    path=Path(project)/'models/house.ifc'
    model=ifcopenshell.open(str(path))
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    wall=model.by_guid('35N_e4xEfBKx1yUrsCjMlj')
    body=get_context(model,'Model','Body','MODEL_VIEW')
    low,high=bounds(bpy.data.objects['Wall A continuation face'])
    origin=(low[0]+.0925,low[1],high[2]-.108)
    clash_top=bounds(bpy.data.objects['Bathroom wall A upper chase over yard opening - proposed recess'])[1][2]
    assert origin[2]-.080>clash_top
    source=bpy.data.collections.get('Bathroom ventilation') or bpy.data.collections.new('Bathroom ventilation')
    for title in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        parent=bpy.data.collections[title]
        if source.name not in parent.children: parent.children.link(source)
    white=mat('Bathroom ventilation · white',(.86,.87,.88),.63)

    def add(name,kind,shape,category=None,element_type=None):
        entity=next((e for e in model.by_type(kind) if e.Name==name),None)
        if entity is None:
            entity=root.create_entity(model,ifc_class=kind,name=name,predefined_type=element_type)
            if category: spatial.assign_container(model,products=[entity],relating_structure=room)
        for old in list(entity.Representation.Representations) if entity.Representation else []:
            geometry.unassign_representation(model,product=entity,representation=old)
            geometry.remove_representation(model,representation=old)
        vertices,faces=shape
        rep=geometry.add_mesh_representation(model,context=body,vertices=[vertices],faces=[faces])
        geometry.assign_representation(model,product=entity,representation=rep)
        placement=np.eye(4)
        placement[:3,3]=np.asarray(origin)+np.asarray(bathroom_offset(room))
        geometry.edit_object_placement(model,product=entity,matrix=placement,is_si=True)
        data=get_psets(entity).get('Bathroom_VentilationCoordination')
        tag=model.by_id(data['id']) if data else pset.add_pset(model,product=entity,name='Bathroom_VentilationCoordination')
        pset.edit_pset(model,pset=tag,properties={'NominalDiameterMm':125,
            'AxisFromWallStepMm':92.5, 'DuctOutsideEdgeFromWallStepMm':30,'AxisBelowRoughCeilingMm':108,
            'Status':'Proposed position; terminal, exterior termination and installation detail pending'})
        if category:
            mesh=bpy.data.meshes.new(name)
            mesh.from_pydata(vertices,[],faces)
            mesh.update()
            mesh.materials.append(white)
            obj=bpy.data.objects.get(name)
            if obj is None:
                obj=bpy.data.objects.new(name,mesh)
                source.objects.link(obj)
            else:
                obj.data=mesh
            obj.location=origin
            obj['IFC GlobalId']=entity.GlobalId
            obj['EngineeringCategory']=category
            obj['EngineeringRoom']='Bathroom'
        return entity

    opening=add('Bathroom wall A ventilation opening','IfcOpeningElement',
                cylinder(.064,-.205,.004))
    if not opening.VoidsElements: feature.add_feature(model,feature=opening,element=wall)
    opening_tag=get_psets(opening)['Bathroom_VentilationCoordination']
    pset.edit_pset(model,pset=model.by_id(opening_tag['id']),properties={
        'OpeningProfile':None,'ProposedRoughOpeningDiameterMm':128})
    retired_names={
        'Bathroom wall A Vents 812 Ø125 to 60 × 204',
        'Bathroom wall A rectangular duct 60 × 204',
        'Bathroom wall A Vents 822 60 × 204 to Ø125',
    }
    for entity in list(model.by_type('IfcDuctFitting')+model.by_type('IfcDuctSegment')):
        if entity.Name in retired_names:
            root.remove_product(model,product=entity)
    for obj in list(bpy.data.objects):
        if obj.name in retired_names or obj.get('SceneViewSource') in retired_names:
            bpy.data.objects.remove(obj,do_unlink=True)
    duct=add('Bathroom wall A ventilation sleeve Ø125','IfcDuctSegment',
             ring(.061,.0625,-.200,.002),'Equipment','RIGIDSEGMENT')
    duct.Description=None
    v,faces=ring(.058,.080,.002,.013)
    for z,width in ((-.040,.072),(-.020,.099),(0,.112),(.020,.099),(.040,.072)):
        points,bar=prism((-width/2,.004,z-.003),(width/2,.011,z+.003))
        faces.extend(tuple(i+len(v) for i in face) for face in bar)
        v.extend(points)
    grille=add('Bathroom wall A ventilation grille Ø125','IfcAirTerminal',(v,faces),'Equipment','GRILLE')
    tmp=path.with_suffix('.ifc.tmp')
    model.write(str(tmp))
    tmp.replace(path)
    return [e.GlobalId for e in (opening,duct,grille)]
