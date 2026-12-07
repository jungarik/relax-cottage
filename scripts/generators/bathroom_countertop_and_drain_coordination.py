"""Center the linear shower drain and coordinate countertop openings."""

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

import json
import math
from pathlib import Path

import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from mathutils import Matrix, Vector
from ifcopenshell.api import geometry, pset, system
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.system import get_ports

import house_scene_views
import pipe_socket_geometry as sockets
import two_scene_workspace
from bathroom_wall_hung_wc import box
from room_coordination import bathroom_offset


def apply(project):
    project = Path(project)
    file = project/'models/house.ifc'
    model = ifcopenshell.open(str(file))
    room = next(e for e in model.by_type('IfcSpace') if e.Name == 'Bathroom')
    frame = np.array(bathroom_offset(room))
    body = next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier == 'Body')
    two_scene_workspace.restore_sources(project)
    rough = bpy.data.scenes['Bathroom - rough survey']
    finish = bpy.data.scenes['Bathroom - finish design']

    def record(item, name, values):
        old = get_psets(item).get(name)
        group = model.by_id(old['id']) if old else pset.add_pset(model, product=item, name=name)
        pset.edit_pset(model, pset=group, properties=values)

    def mesh(name, vertices, faces, materials=()):
        data = bpy.data.meshes.new(name)
        data.from_pydata(vertices, [], faces)
        data.update()
        for material in materials:
            data.materials.append(material)
        return data

    def clear(item):
        for rep in list(item.Representation.Representations) if item.Representation else []:
            geometry.unassign_representation(model, product=item, representation=rep)
            geometry.remove_representation(model, representation=rep)

    def represent(item, objects):
        clear(item)
        placement = np.linalg.inv(get_local_placement(item.ObjectPlacement).copy())
        vertices, faces = [], []
        for obj in objects:
            faces.extend(tuple(len(vertices)+i for i in face.vertices) for face in obj.data.polygons)
            for vertex in obj.data.vertices:
                point = np.array(obj.matrix_world @ vertex.co) + frame
                vertices.append(tuple((placement @ np.r_[point*1000, 1])[:3]/1000))
        rep = geometry.add_mesh_representation(model, context=body, vertices=[vertices], faces=[faces])
        geometry.assign_representation(model, product=item, representation=rep)

    def cylinder(x, y, radius):
        n = 64
        vertices = [(x+radius*math.cos(i*math.tau/n), y+radius*math.sin(i*math.tau/n), z)
                    for z in (.92, 1.01) for i in range(n)]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
        for i in range(n):
            j = (i+1) % n
            faces.append((i, j, j+n, i+n))
        return vertices, faces

    def cut(obj, scene, name, shape):
        bpy.context.window.scene = scene
        cutter = bpy.data.objects.new(name, mesh(name, *shape))
        scene.collection.objects.link(cutter)
        mod = obj.modifiers.new(name, 'BOOLEAN')
        mod.object = cutter
        mod.operation = 'DIFFERENCE'
        mod.solver = 'EXACT'
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        data = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(data)

    slab = model.by_guid('1AdK5o3Mf6cQFjYvSnS_Fz')
    hatch_x = .226
    trap_x, trap_y = 1.026, 1.769
    for scene, name in ((rough, 'Bathroom countertop'), (finish, 'Finished Bathroom countertop')):
        obj = bpy.data.objects[name]
        bpy.context.window.scene = scene
        obj.modifiers.clear()
        obj.matrix_world = Matrix.Identity(4)
        materials = tuple(obj.data.materials)
        obj.data = mesh(name+' revised body', *box((-.074,1.539,.940),(1.391,2.139,.990)), materials)
        cut(obj, scene, 'Washer cable hatch', box((hatch_x-.125,2.014,.92),(hatch_x+.125,2.104,1.01)))
        cut(obj, scene, 'Basin waste opening', cylinder(trap_x,trap_y,.022))
        assert len(obj.data.polygons) > 20
    bore = bpy.data.objects.get('Illustrative Ø44 waste bore · size pending')
    if bore:
        bore['Status'] = 'retired cutter; opening is baked into both countertop meshes'
        bore.hide_render = True
    represent(slab, [bpy.data.objects['Bathroom countertop']])
    record(slab,'Bathroom_ConcreteCountertop',{'RearOffsetFromRoughWallBMm':0,
        'BasinBore':'44 mm through-hole on saved A43 trap axis; verify chosen waste fitting',
        'BasinBoreLocalXMm':1026,'BasinBoreLocalYMm':1769,'WasherCableHatchWidthMm':250,
        'WasherCableHatchDepthMm':90,'WasherCableHatchCenterLocalXMm':226,
        'WasherCableHatchCenterLocalYMm':2059,
        'WasherCableHatchStatus':'schematic opening; cover and slab reinforcement unselected'})
    record(room,'Bathroom_FixtureRequirements',{'CountertopRearOffsetFromRoughWallMm':0})

    terminal = model.by_guid('08bpFFGXbBThcfymG2F6lC')
    left, right = 2.719, 3.879
    target_x = (left+right)/2
    grille = bpy.data.objects['FALA · Olimp grille - pattern illustrative']
    extent = [float((grille.matrix_world @ p.co).x) for p in grille.data.vertices]
    shift = target_x - (min(extent)+max(extent))/2
    drain_parts = list(bpy.data.collections['FALA Olimp 900 - shower drain'].objects)
    for obj in drain_parts:
        obj.location.x += shift
    bpy.context.window.scene = rough
    bpy.context.view_layer.update()
    represent(terminal,[o for o in drain_parts if 'display only' not in o.name])
    record(terminal,'FALA_Olimp_ProductAndPlacement',{'PlacementStatus':'centered_between_rough_shower_partition_and_wall_D',
        'RoughShowerWidthMm':1160,'AxisFromWallDMm':580,'AxisFromPartitionMm':580,
        'FlangeEndClearanceToRoughWallsMm':110,'FitStatus':'centered; confirm finish and waterproofing',
        'ConnectionStatus':'reducer, straight DN50 socket pipe, downbend, existing floor socket',
        'PlanTurnFittingArticle':None})

    # Move the illustrative finish opening while preserving the finished floor outside it.
    opening_y = (2.079-.0338,2.079+.0338)
    old_left,old_right = 2.939+.0212,3.879-.0212
    new_left,new_right = old_left+shift,old_right+shift
    for scene in (finish, bpy.data.scenes.get('Bathroom - entrance views')):
        if scene is None or abs(shift)<1e-6:
            continue
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
        tiles = [o for o in scene.objects if o.type=='MESH' and o.name.startswith(('Floor tile 600 nominal','Floor grout bed','Finish floor repair after drain relocation'))]
        for obj in tiles:
            points = [obj.matrix_world @ Vector(co) for co in obj.bound_box]
            if (max(p.x for p in points)<=new_left or min(p.x for p in points)>=old_left or
                    max(p.y for p in points)<=opening_y[0] or min(p.y for p in points)>=opening_y[1]):
                continue
            cut(obj,scene,'Centered drain finish opening',box((new_left,opening_y[0],.09),(old_left,opening_y[1],.13)))
        material = next(o.data.materials[0] for o in tiles if o.name.startswith('Floor tile') and o.data.materials)
        name = 'Finish tile patch at former shower drain end'
        patch = bpy.data.objects.new(name,mesh(name,*box((new_right,opening_y[0],.109),(old_right,opening_y[1],.120)),[material]))
        collection = next(o for o in tiles if o.name.startswith('Floor tile')).users_collection[0]
        collection.objects.link(patch)
        patch['EngineeringCategory']='Structure'

    bpy.context.window.scene = rough
    housing = model.by_guid('11QgYt9sLCa8PHxYL5G08Y')
    reducer = model.by_guid('3Fs9GzBV9Et8B1txFM8IDl')
    line = model.by_guid('2jT8NL4L95G9iluRQBQihU')
    plan = model.by_guid('0BuYrrFT9EpuRG4oUvozZ4')
    bend = model.by_guid('0MLZJRwjn1Y9xOYFULMoW7')
    floor = model.by_guid('35ib7QHknC1gbhK4fZ5AuE')
    def source_parts(item):
        return [o for o in bpy.data.collections['Shower waste connection - proposed'].objects
                if o.get('IFC GlobalId')==item.GlobalId]

    for item in (housing,reducer):
        for obj in source_parts(item):
            obj.location.x = target_x-3.409
    bpy.context.view_layer.update()
    for item in (housing,reducer):
        represent(item,source_parts(item))

    def port(item,label):
        return next(p for p in get_ports(item) if p.Name==item.Name+' / '+label)

    def local(port_entity):
        return get_local_placement(port_entity.ObjectPlacement)[:3,3]/1000-frame

    def place(port_entity, point):
        matrix = np.eye(4)
        matrix[:3,3] = np.array(point)+frame
        geometry.edit_object_placement(model,product=port_entity,matrix=matrix,is_si=True)

    for item in (terminal,housing,reducer,line,plan,bend,floor):
        for q in get_ports(item):
            system.disconnect_port(model,port=q)
    for item,label,y,z in ((terminal,'outlet',2.079,.075),(housing,'inlet',2.079,.075),
                           (housing,'outlet',1.994,.075),(reducer,'inlet',1.994,.075),
                           (reducer,'outlet',1.929,.0699)):
        place(port(item,label),(target_x,y,z))
    tip = np.array([target_x,1.929,.0699])
    previous_tip = np.array([target_x,1.824,local(port(bend,'outlet'))[2]])
    z_cross = previous_tip[2]+.0745
    intersection = np.array([target_x,1.824,z_cross])
    alpha = math.atan2(tip[2]-z_cross,tip[1]-intersection[1])
    run = np.array([0.,-math.cos(alpha),-math.sin(alpha)])
    down = (0.,0.,-1.)
    profile_group = next(e for e in model.by_type('IfcGroup') if e.Name=='Waste pipe socket profiles - user drawing')
    profile = get_psets(profile_group)['UserSocketProfile_DN50']
    verts,faces,info = sockets.elbow_mesh(intersection,run,down,50,25.5,28.3,49,profile)
    # Check the socket engagements against the actual chosen hardware before fabrication.
    mouth = np.array(info['SocketMouth'])
    start = tip+np.array([0.,.0444,0.])
    end = mouth+run*.045
    vv,ff = sockets.socket_pipe_mesh(start,end,50,profile)
    assert np.linalg.norm(end-start)>.100
    for item,v,f in ((line,vv,ff),(bend,verts,faces)):
        obj, = source_parts(item)
        obj.data = mesh(obj.name+' centered geometry',v,f,tuple(obj.data.materials))
        represent(item,[obj])
    for obj in source_parts(plan):
        obj['Status']='retired; centered drain aligns with floor outlet'
        obj.hide_render = True
    clear(plan)
    network = next(e for e in model.by_type('IfcDistributionSystem') if e.Name=='Bathroom shower waste - proposed')
    system.unassign_system(model,products=[plan],system=network)
    record(plan,'ShowerWasteConnectionProposal',{'Status':'retired; no plan bend required'})
    record(bend,'ShowerWasteConnectionProposal',{'AngleDegrees':info['AngleDegrees'],
        'Status':'schematic centered route; verify engagement and fitting fit'})
    place(port(line,'inlet'),tip)
    place(port(line,'outlet'),end)
    place(port(bend,'inlet'),end)
    place(port(bend,'outlet'),previous_tip)
    assert np.linalg.norm(np.array(info['PlainTip'])-previous_tip)<1e-6
    route = (terminal,housing,reducer,line,bend,floor)
    for a,b in zip(route,route[1:]):
        out, inlet = port(a,'outlet'),port(b,'inlet')
        place(inlet,local(out))
        system.connect_port(model,port1=out,port2=inlet,direction='SOURCE')

    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(file))
    house_scene_views.build(project)
    assert len(bpy.data.scenes)==2
    report={'shower_drain_from_partition_and_D_mm':580,'shower_y_from_rough_B_mm':60,
        'drain_lateral_shift_mm':round(shift*1000,2),'countertop_depth_mm':600,
        'countertop_rear_offset_mm':0,'washer_hatch_mm':[250,90],
        'washer_hatch_axis_local_mm':[226,2059],'basin_bore_mm':44,'basin_bore_local_mm':[1026,1769],
        'route':'schematic; fixed surveyed floor outlet; fitting engagement and waterproofing pending',
        'ifc_validation_errors':len(log.statements)}
    (project/'exports/bathroom_countertop_and_drain_coordination.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report
