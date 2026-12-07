"""Place independent bathroom electrical mechanisms in the confirmed backbox order."""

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
from ifcopenshell.api import geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from mathutils import Matrix, Vector
from bathroom_lighting_and_shelves import bounds, prism
from room_coordination import bathroom_offset

FUNCTIONS = {
    'A': [('socket', 'Розетка')]*3,
    'D': [('switch','Основний плафон'), ('switch','Вентилятор'),
          ('switch','Світло в душі'), ('thermostat','Терморегулятор теплої підлоги')],
    'B': [('socket','Розетка'), ('socket','Розетка'),
          ('switch','Вимикач дзеркального освітлення')],
}
BOX = {'A':'Bathroom wall A backbox', 'D':'Entrance hollow backbox', 'B':'Bathroom washer socket box'}
DEVICE = {'socket':('IfcOutlet','POWEROUTLET'),
          'switch':('IfcSwitchingDevice','TOGGLESWITCH'),
          'thermostat':('IfcUnitaryControlElement','THERMOSTAT')}


def build(project):
    path = Path(project)/'models/house.ifc'
    model = ifcopenshell.open(str(path))
    room = next(x for x in model.by_type('IfcSpace') if x.Name=='Bathroom')
    offset = np.array(bathroom_offset(room))
    body = get_context(model,'Model','Body','MODEL_VIEW')
    objects = bpy.data.objects
    source = bpy.data.collections['Bathroom wall A electrical proposals']

    def props(e,key,values):
        old = get_psets(e).get(key)
        group = model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=key)
        pset.edit_pset(model,pset=group,properties=values)

    colors = []
    for key,rgb in [('plate',(.86,.87,.84)),('controls',(.30,.34,.37))]:
        mat = bpy.data.materials.get('Bathroom electrical '+key) or bpy.data.materials.new('Bathroom electrical '+key)
        mat.diffuse_color = (*rgb,1)
        colors.append(mat)

    ex = Vector((1,0,0))
    ey = Vector((0,1,0))
    ez = Vector((0,0,1))
    axes = {'A':(ex,ey),'B':(-ex,-ey),'D':(ey,-ex)}
    result = []
    for wall, items in FUNCTIONS.items():
        across,normal = axes[wall]
        for index,(kind,purpose) in enumerate(items,1):
            box = objects[f'{BOX[wall]} {index}']
            low,high = bounds(box)
            centre = Vector(tuple((a+b)/2 for a,b in zip(low,high)))
            coord = 1 if wall in ('A','B') else 0
            centre[coord] = high[coord] if wall=='A' else low[coord]
            tag = f'{wall}-{index:02d}'
            name = 'Bathroom electrical device '+tag
            part_class,predefined = DEVICE[kind]
            part = next((e for e in model.by_type(part_class) if e.Name==name),None)
            if part is None:
                part = root.create_entity(model,ifc_class=part_class,predefined_type=predefined,name=name)
                part.Tag = tag
                spatial.assign_container(model,products=[part],relating_structure=room)
            else:
                for rep in list(part.Representation.Representations):
                    geometry.unassign_representation(model,product=part,representation=rep)
                    geometry.remove_representation(model,representation=rep)
            parts = [((-.035,0,-.038),(.035,.007,.038))]
            if kind=='socket':
                parts.append(((-.023,.007,-.021),(.023,.011,.021)))
            elif kind=='switch':
                parts.append(((-.023,.007,-.024),(.023,.011,.024)))
            else:
                parts.extend([((-.025,.007,-.003),(.025,.011,.023)),
                              ((-.017,.007,-.025),(.017,.011,-.012))])
            verts,faces,slots = [],[],[]
            for slot,(a,b) in enumerate(parts):
                v,f = prism(a,b)
                faces.extend(tuple(len(verts)+i for i in face) for face in f)
                verts.extend(tuple(across*u+normal*d+ez*z) for u,d,z in v)
                slots.extend([min(slot,1)]*len(f))
            rep = geometry.add_mesh_representation(model,context=body,vertices=[verts],faces=[faces])
            geometry.assign_representation(model,product=part,representation=rep)
            loc=np.eye(4)
            loc[:3,3]=np.array(centre)+offset
            geometry.edit_object_placement(model,product=part,matrix=loc,is_si=True)
            props(part,'Bathroom_DeviceCoordination',{
                'Wall':wall,'PositionInRow':index,'Function':purpose,
                'BackboxGlobalId':box['IFC GlobalId'],
                'ConnectionStatus':'Open; circuit and terminals unassigned'})
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts,[],faces)
            for material in colors:
                mesh.materials.append(material)
            for face,slot in zip(mesh.polygons,slots):
                face.material_index=slot
            mesh.update()
            obj=objects.get(name)
            if obj is None:
                obj=objects.new(name,mesh)
                source.objects.link(obj)
            else:
                obj.data=mesh
            obj.location=centre
            obj['IFC GlobalId']=part.GlobalId
            obj['SceneCoordinateFrame']='ROOM_LOCAL'
            obj['EngineeringCategory']='Services'
            obj['ElectricalDeviceFunction']=purpose
            obj['ElectricalDevicePosition']=tag
            for style in ('schematic','furniture'):
                display_name=f'VIEW {style} Bathroom | '+name
                view=objects.get(display_name)
                if view is None:
                    view=obj.copy()
                    view.name=display_name
                    bpy.data.collections[f'VIEW | {style} | Bathroom | Services'].objects.link(view)
                    view.parent=objects[f'VIEW frame | {style} | Bathroom']
                    view.matrix_parent_inverse=Matrix.Identity(4)
                    follow=view.constraints.new('COPY_TRANSFORMS')
                    follow.target=obj
                    follow.target_space='WORLD'
                    follow.owner_space='LOCAL'
                view.data=mesh
                view['SceneViewSource']=name
                view['SceneViewStyle']=style
                view['SceneViewRoom']='Bathroom'
            result.append(part.GlobalId)

    d4 = objects['Entrance hollow backbox 4']
    y4 = sum(v[1] for v in bounds(d4))/2
    fh = objects['Bathroom cable FH-01']
    y0 = sum(v[1] for v in bounds(fh))/2
    dy = y4-y0
    if abs(dy)>1e-6:
        for name in ('Bathroom cable FH-01','Entrance floor heating downward chase outline',
                     'Entrance floor heating downward chase outline.001','Floor heating descent label'):
            objects[name].location.y += dy
        for guid in (fh['IFC GlobalId'],objects['Entrance floor heating downward chase outline']['IFC GlobalId']):
            e=model.by_guid(guid)
            loc=get_local_placement(e.ObjectPlacement)
            loc[:3,3]/=1000
            loc[1,3]+=dy
            geometry.edit_object_placement(model,product=e,matrix=loc,is_si=True)
    props(model.by_guid(fh['IFC GlobalId']),'Bathroom_CableRoute',{
        'Endpoints':'D-04, терморегулятор; нижній кінець до чистої підлоги відкритий'})
    lt = next(e for e in model.by_type('IfcCableSegment') if e.Tag=='LT-01')
    props(lt,'Bathroom_CableRoute',{'Endpoints':'Наявна траса від D-02 до лівого світильника; керування призначено B-03; маршрут від B-03 уточнити'})
    objects['Backbox label 3'].data.body='ДУШ'
    if not objects.get('Backbox label 4'):
        old=objects['Backbox label 3']
        label=old.copy()
        label.data=old.data.copy()
        label.name='Backbox label 4'
        old.users_collection[0].objects.link(label)
        label.location.y=y4
        label.data.body='ПІДЛОГА'
    temp=path.with_suffix('.ifc.tmp')
    model.write(str(temp))
    temp.replace(path)
    return result
