"""Coordinate the washer and basin cutouts in the existing countertop."""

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
from ifcopenshell.api import geometry, pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement

import house_scene_views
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
        obj.data = mesh(name+' revised body', *box((-.074,1.519,.940),(1.391,2.139,.990)), materials)
        cut(obj, scene, 'Washer cable hatch', box((hatch_x-.125,2.049,.92),(hatch_x+.125,2.140,1.01)))
        cut(obj, scene, 'Basin waste opening', cylinder(trap_x,trap_y,.0225))
        assert len(obj.data.polygons) > 20
    bore = bpy.data.objects.get('Illustrative Ø44 waste bore · size pending')
    if bore:
        bore['Status'] = 'retired cutter; opening is baked into both countertop meshes'
        bore.hide_render = True
    represent(slab, [bpy.data.objects['Bathroom countertop']])
    record(slab,'Bathroom_ConcreteCountertop',{'RearOffsetFromRoughWallBMm':0,
        'BasinBore':'45 mm modeled clearance for G 5/4 threaded shank (41.91 mm); verify actual waste body and clamping range',
        'BasinBoreLocalXMm':1026,'BasinBoreLocalYMm':1769,'WasherCableHatchWidthMm':250,
        'WasherCableHatchDepthMm':90,'WasherCableHatchCenterLocalXMm':226,
        'WasherCableHatchCenterLocalYMm':2094,'WasherCableHatchRearEdgeLocalYMm':2139,
        'BasinBoreDiameterMm':45,'BasinWasteThreadMajorDiameterMm':41.91,
        'WasherCableHatchStatus':'rear-open notch at rough wall B; cover and slab reinforcement unselected'})
    record(room,'Bathroom_FixtureRequirements',{'CountertopRearOffsetFromRoughWallMm':0})

    from mathutils.bvhtree import BVHTree
    for name in ('Bathroom countertop','Finished Bathroom countertop'):
        data=bpy.data.objects[name].data
        tree=BVHTree.FromPolygons([v.co for v in data.vertices],[tuple(f.vertices) for f in data.polygons])
        samples=[(.226,2.138,False),(.226,2.048,True),(.36,2.138,True),
                 (1.026,1.769,False),(1.048,1.769,False),(1.049,1.769,True)]
        for x,y,solid in samples:
            hit=tree.ray_cast(Vector((x,y,1.05)),Vector((0,0,-1)))[0]
            assert (hit is not None)==solid,(name,x,y)
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(file))
    house_scene_views.build(project)
    assert len(bpy.data.scenes)==2
    report={'countertop_guid':slab.GlobalId,'washer_notch_mm':[250,90],
        'notch_center_x_mm':226,'notch_front_y_mm':2049,'rough_wall_b_y_mm':2139,
        'basin_bore_mm':45,'basin_bore_axis_local_mm':[1026,1769],
        'thread_major_diameter_mm':41.91,'radial_clearance_mm':1.545,
        'basis':'G 5/4 male shank only; clamping range and drain body to be confirmed',
        'ifc_errors':len(log.statements)}
    (project/'exports/bathroom_countertop_openings.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report
