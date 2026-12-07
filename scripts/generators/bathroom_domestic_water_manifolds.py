"""Schematic domestic water distribution on bathroom wall A."""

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
import bpy
import ifcopenshell
import numpy as np
from mathutils import Matrix
from ifcopenshell.api import root, geometry, spatial, pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
from bathroom_grohtherm import cylinder, tube
from bathroom_lighting_and_shelves import bounds, mat, prism
from room_coordination import bathroom_offset

def build(project):
    project=Path(project)
    path=project/'models/house.ifc'
    model=ifcopenshell.open(str(path))
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=bathroom_offset(room)
    body=get_context(model,'Model','Body','MODEL_VIEW')
    source=bpy.data.collections.get('Bathroom domestic water manifold source') or bpy.data.collections.new('Bathroom domestic water manifold source')
    for room_source in ('SOURCE | Bathroom - rough survey','SOURCE | Bathroom - finish design'):
        parent=bpy.data.collections[room_source]
        if source.name not in parent.children:parent.children.link(source)
    objects=bpy.data.objects
    brass=mat('Water manifold · matte brass',(.56,.36,.13),.52,.34)
    steel=mat('Water manifold · bracket',(.38,.40,.43),.68,.22)
    hot=mat('Water manifold · hot red',(.66,.065,.045),.53)
    cold=mat('Water manifold · cold blue',(.045,.26,.64),.53)
    new=[]
    def component(name,kind,position,pieces,properties):
        vertices=[];faces=[];materials=[]
        for (pv,pf),finish in pieces:
            faces.extend(tuple(len(vertices)+i for i in f) for f in pf)
            vertices.extend(pv);materials.extend([finish]*len(pf))
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(vertices,[],faces);mesh.update()
        for finish in dict.fromkeys(materials):mesh.materials.append(finish)
        for face,finish in zip(mesh.polygons,materials):face.material_index=mesh.materials.find(finish.name)
        obj=objects.get(name)
        if obj is None:obj=objects.new(name,mesh);source.objects.link(obj)
        else:obj.data=mesh
        obj.location=position
        obj['EngineeringCategory']='Structure'
        obj['SchematicFinishFace']=True
        e=next((e for e in model.by_type(kind) if e.Name==name),None)
        if e is None:e=root.create_entity(model,ifc_class=kind,name=name);new.append(e)
        for old in list(e.Representation.Representations) if e.Representation else []:
            geometry.unassign_representation(model,product=e,representation=old)
            geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=body,vertices=[vertices],faces=[faces])
        geometry.assign_representation(model,product=e,representation=rep)
        place=np.eye(4);place[:3,3]=np.asarray(position)+offset
        geometry.edit_object_placement(model,product=e,matrix=place,is_si=True)
        key='Bathroom_DomesticWaterManifoldProposal'
        old=get_psets(e).get(key)
        group=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=key)
        pset.edit_pset(model,pset=group,properties=properties)
        obj['IFC GlobalId']=e.GlobalId
        for style in ('schematic','furniture'):
            n=f'VIEW {style} Bathroom | '+name
            view=objects.get(n)
            if view is None:
                view=obj.copy();view.name=n
                bpy.data.collections[f'VIEW | {style} | Bathroom | Structure'].objects.link(view)
                view.parent=objects[f'VIEW frame | {style} | Bathroom']
                view.matrix_parent_inverse=Matrix.Identity(4)
                k=view.constraints.new('COPY_TRANSFORMS');k.target=obj;k.target_space='WORLD';k.owner_space='LOCAL'
            view.data=mesh
            view['SceneViewSource']=name;view['SceneViewStyle']=style;view['SceneViewRoom']='Bathroom'
        return e

    wall=bounds(objects['Finish reflected Wall A - full height'])[0][1]
    floor=bounds(objects['Floor tile 600 nominal'])[1][2]
    x=.80
    register=[]
    for service,above,colour in (('hot',.650,hot),('cold',.350,cold)):
        z=floor+above;y=wall+.075
        base=f'Bathroom {service} potable-water manifold'
        status={'Service':service,'Status':'Schematic layout; model, working pressures and connections pending'}
        outlets=[(i-3)*.035 for i in range(7)]
        pieces=[(cylinder((-.1375,0,0),(.1375,0,0),((.018,0),(.017,.06),(.017,.94),(.018,1))),brass)]
        pieces.extend((tube((u,0,-.011),(u,0,-.029),.009),brass) for u in outlets)
        pieces.append((prism((-.113,.015,-.007),(.113,.022,.007)),colour))
        manifold=component(base,'IfcPipeFitting',(x,y,z),pieces,
            {**status,'OutletCount':7,'PreviewOutletPitchMm':35,'PreviewBodyLengthMm':275,
             'AxisAboveFinishedFloorMm':int(above*1000),'Wall':'A','BranchesAssigned':False,
             'Reference':'Caleffi 354 potable-water modular principle; illustrative seven-outlet envelope'})
        for i,u in enumerate(outlets,1):
            component(base+f' branch shutoff {i}','IfcValve',(x+u,y,z-.029),[
                (tube((0,0,-.029),(0,0,0),.010),brass),
                (tube((0,.005,-.012),(0,.026,-.012),.006),brass),
                (prism((-.009,.024,-.018),(.009,.030,-.006)),colour)],
                {**status,'BranchIndex':i,'ManifoldGlobalId':manifold.GlobalId,'Function':'Individual isolation'})
        component(base+' inlet shutoff','IfcValve',(x-.1375,y,z),[
             (tube((-.075,0,0),(0,0,0),.014),brass),
             (tube((-.037,0,0),(-.037,.029,0),.008),brass),
             (prism((-.062,.027,-.006),(-.014,.034,.006)),colour)],
             {**status,'Function':'Main inlet isolation','ManifoldGlobalId':manifold.GlobalId})
        component(base+' end cap','IfcPipeFitting',(x+.1375,y,z),[
             (cylinder((0,0,0),(.013,0,0),((.018,0),(.021,.15),(.021,.85),(.018,1))),brass)],
             {**status,'Function':'Blind end cap','ManifoldGlobalId':manifold.GlobalId})
        for i,u in enumerate((-.113,.113),1):
            component(base+f' wall bracket {i}','IfcDiscreteAccessory',(x+u,wall,z),[
                 (prism((-.012,0,-.033),(.012,.005,.033)),steel),
                 (prism((-.009,.005,-.017),(.009,.066,-.009)),steel),
                 (prism((-.009,.005,.009),(.009,.066,.017)),steel)],
                 {**status,'Function':'Surface mounting bracket envelope; fasteners pending','ManifoldGlobalId':manifold.GlobalId})
        register.append(manifold)
    assert all(e.Representation for e in register)
    assert x-.213>0.002 and x+.151<2.608
    assert .650+.020<.900
    if new:spatial.assign_container(model,products=new,relating_structure=room)
    temp=path.with_suffix('.ifc.tmp');model.write(str(temp));temp.replace(path)
    return register[0].GlobalId,register[1].GlobalId
