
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

import bpy
import csv
import io
import math
import ifcopenshell
from ifcopenshell.api import geometry, spatial
from ifcopenshell.util.representation import get_context
from uuid import NAMESPACE_URL, uuid5
from mathutils import Matrix
from bathroom_tile_layout import bounds, solid_mesh, JOINT
from room_coordination import bathroom_offset
from shapely.geometry import box

def reveal_tiles():
    obj = bpy.data.objects
    left = bounds(obj['Yard door XPS - boiler-side jamb'])[1][0]
    right = bounds(obj['Yard door XPS - kitchen-side jamb'])[0][0]
    head = bounds(obj['Yard door XPS - head'])[0][2]
    front = bounds(obj['Yard door XPS - head'])[1][1]
    frame = bounds(obj['PVC entrance · outer frame head'])[1][1]
    floor = bounds(obj['Floor tile 600 nominal'])[1][2]
    half = JOINT / 2
    for name, x, sign in [('left jamb', left, 1), ('right jamb', right, -1)]:
        for row in range(math.ceil((head-floor)/.600)):
            z = floor + row*.600
            poly = box(frame+half, z+half, front-half, min(z+.600, head)-half)
            yield f'Yard entrance reveal {name} {row+1:02}', poly, (
                lambda u,v,d,x=x,sign=sign:(x+sign*d,u,v)), (frame,z)
    middle = (left+right)/2
    for index, (a, b) in enumerate([(left,middle),(middle,right)],1):
        yield f'Yard entrance reveal head {index:02}', box(
            a+half,frame+half,b-half,front-half), lambda u,v,d:(u,v,head-d), (a,frame)

def install(project):
    path = project/'models/house.ifc'
    model = ifcopenshell.open(str(path))
    room = next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    transform = bathroom_offset(room)
    context = get_context(model,'Model','Body','MODEL_VIEW')
    material = bpy.data.materials['Tile · Foggy grey 600 × 600']
    collection = bpy.data.collections['Bathroom tile layout']
    rough = bpy.data.collections['SOURCE | Bathroom - rough survey']
    target = bpy.data.collections['VIEW | furniture | Bathroom | Structure']
    frame = bpy.data.objects['VIEW frame | furniture | Bathroom']
    products, rows = [], []
    for label, poly, mapper, anchor in reveal_tiles():
        name = 'Bathroom tile | '+label
        key = ifcopenshell.guid.compress(uuid5(NAMESPACE_URL,room.GlobalId+'/'+name).hex)
        assert not bpy.data.objects.get(name)
        mesh = solid_mesh(name,poly,mapper,anchor,.6,True)
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        rough.objects.link(obj)
        obj['IFC GlobalId'] = key
        obj['Nominal size mm'] = 600
        obj['BathroomTileLayout'] = True
        obj['EngineeringCategory'] = 'Structure'
        view = obj.copy()
        view.name = 'VIEW furniture Bathroom | '+name
        target.objects.link(view)
        view['SceneViewSource'] = name
        view['SceneViewRoom'] = 'Bathroom'
        view['SceneViewStyle'] = 'furniture'
        view.parent = frame
        view.matrix_parent_inverse = Matrix.Identity(4)
        follow = view.constraints.new('COPY_TRANSFORMS')
        follow.target = obj
        follow.target_space = 'WORLD'
        follow.owner_space = 'LOCAL'
        product = model.create_entity('IfcCovering',GlobalId=key,Name=name,PredefinedType='CLADDING')
        rep = geometry.add_mesh_representation(model,context=context,
            vertices=[[tuple(float(x) for x in v.co[:]+transform) for v in mesh.vertices]],
            faces=[[list(face.vertices) for face in mesh.polygons]])
        geometry.assign_representation(model,product=product,representation=rep)
        products.append(product)
        u,v,x,y = poly.bounds
        rows.append([600,name,key,round((x-u)*1000,3),round((y-v)*1000,3),round(poly.area,6)])
    spatial.assign_container(model,products=products,relating_structure=room)
    temp = path.with_suffix('.ifc.tmp')
    model.write(str(temp))
    check = ifcopenshell.open(str(temp))
    assert len(rows)==10 and all(check.by_guid(e.GlobalId).Representation for e in products)
    temp.replace(path)
    return rows
