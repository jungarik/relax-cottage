"""Coordinate the basin, trap and countertop bore from one fixture datum."""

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
from ifcopenshell.api import feature, root, spatial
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
    basin = model.by_guid('3JtC8qZLT8huU$5vlKl3vo')
    trap = model.by_guid('122q6oqIz6FQflfDy$ZgUG')
    bowl_name = 'Vessel basin 600 × 400 × 150 · fit study'
    bowl = bpy.data.objects[bowl_name]
    bpy.context.window.scene = rough
    bpy.context.view_layer.update()
    if not bowl.get('BasinCenteredDatum'):
        low=Vector(tuple(min(v.co[i] for v in bowl.data.vertices) for i in range(3)))
        high=Vector(tuple(max(v.co[i] for v in bowl.data.vertices) for i in range(3)))
        center=Vector(((low.x+high.x)/2,(low.y+high.y)/2,low.z))
        matrix=bowl.matrix_world.copy()
        bowl.data=bowl.data.copy()
        bowl.data.transform(Matrix.Translation(-center))
        matrix.translation=matrix@center
        bowl.matrix_world=matrix
        bowl['BasinCenteredDatum']=True
        bowl['ReplacementOrigin']='Keep this object and replace its mesh with origin at the center of the basin base.'
    finish_bowl=next(o for o in finish.objects if not o.get('SceneViewSource') and o.get('IFC GlobalId')==basin.GlobalId)
    finish_bowl.data=bowl.data
    finish_bowl.constraints.clear()
    link=finish_bowl.constraints.new('COPY_TRANSFORMS')
    link.target=bowl
    bpy.context.view_layer.update()
    datum=bowl.matrix_world.translation.copy()
    assert abs(datum.x-.926)<1e-5 and abs(datum.y-1.769)<1e-5
    for name in ('Illustrative Ø44 waste bore · size pending','Extension Ø40 · A43 to wall B'):
        old=bpy.data.objects.get(name)
        if old:
            data=old.data
            bpy.data.objects.remove(old,do_unlink=True)
            if data.users==0:
                if isinstance(data,bpy.types.Mesh):bpy.data.meshes.remove(data)
                elif isinstance(data,bpy.types.Curve):bpy.data.curves.remove(data)

    col=bpy.data.collections.get('Bathroom basin live geometry') or bpy.data.collections.new('Bathroom basin live geometry')
    for scene in (rough,finish):
        if col.name not in scene.collection.children:scene.collection.children.link(col)
    cutter=bpy.data.objects.get('Basin Ø45 bore datum')
    if cutter is None:
        v,f=cylinder(0,0,.0225)
        # Tall cutter keeps the opening if the replacement basin sits a little higher.
        v=[(x,y,-.40 if z<.95 else .35) for x,y,z in v]
        cutter=bpy.data.objects.new('Basin Ø45 bore datum',mesh('Basin Ø45 live cutter',v,f))
        col.objects.link(cutter)
    cutter.parent=bowl
    cutter.matrix_parent_inverse=Matrix.Identity(4)
    cutter.matrix_basis=Matrix.Identity(4)
    cutter.hide_render=True
    cutter['LiveCountertopCutter']=True
    cutter['EngineeringCategory']='Equipment'
    trap_body=bpy.data.objects['Alcadrain A43 DN40 · dimensional model']
    trap_nozzle=bpy.data.objects['A43 horizontal outlet Ø40 · product envelope']
    tail=bpy.data.objects['Basin waste tailpiece · through countertop']
    for obj in (trap_body,trap_nozzle,tail):
        if obj.parent != bowl:
            mat=obj.matrix_world.copy()
            mat.translation.x -= .100
            obj.parent=bowl
            obj.matrix_parent_inverse=Matrix.Identity(4)
            obj.matrix_world=mat
        obj['EngineeringCategory']='Services'
    trap_nozzle['IFC GlobalId']=trap.GlobalId
    for scene,name in ((rough,'Bathroom countertop'),(finish,'Finished Bathroom countertop')):
        obj=bpy.data.objects[name]
        bpy.context.window.scene=scene
        obj.modifiers.clear()
        materials=tuple(obj.data.materials)
        obj.data=mesh(name+' rear notch body',*box((-.074,1.519,.940),(1.391,2.139,.990)),materials)
        cut(obj,scene,'Washer cable hatch',box((.101,2.049,.92),(.351,2.140,1.01)))
        mod=obj.modifiers.new('Live basin-centered Ø45 bore','BOOLEAN')
        mod.object=cutter
        mod.operation='DIFFERENCE'
        mod.solver='EXACT'
        obj['LiveBasinBore']=True
        cutter.hide_set(True,view_layer=scene.view_layers[0])
    bpy.context.window.scene=rough
    bpy.context.view_layer.update()
    represent(slab,[bpy.data.objects['Bathroom countertop']])

    # Keep the opening semantically hosted by the countertop, with placement
    # linked to the basin so downstream IFC tools can move the assembly.
    def relative(item, offset):
        parent=basin.ObjectPlacement
        axis=model.createIfcAxis2Placement3D(model.createIfcCartesianPoint(tuple(float(x) for x in offset)))
        old=item.ObjectPlacement
        item.ObjectPlacement=model.createIfcLocalPlacement(parent,axis)
        if old and model.get_total_inverses(old)==0:
            from ifcopenshell.util.element import remove_deep2
            remove_deep2(model,old)

    center=np.array(datum)
    placement=np.eye(4)
    placement[:3,3]=center+frame
    geometry.edit_object_placement(model,product=basin,matrix=placement,is_si=True,should_transform_children=True)
    represent(basin,[bowl])
    opening=next((e for e in model.by_type('IfcOpeningElement') if e.Name=='Countertop bore Ø45 - vessel basin datum'),None)
    if opening is None:
        opening=root.create_entity(model,ifc_class='IfcOpeningElement',name='Countertop bore Ø45 - vessel basin datum',predefined_type='OPENING')
        feature.add_feature(model,feature=opening,element=slab)
    relative(opening,(0,0,0))
    clear(opening)
    v,f=cylinder(0,0,.0225)
    v=[(x,y,z-center[2]) for x,y,z in v]
    rep=geometry.add_mesh_representation(model,context=body,vertices=[v],faces=[f])
    geometry.assign_representation(model,product=opening,representation=rep)

    cutout='Basin waste tailpiece - G 5/4 envelope'
    waste=next((e for e in model.by_type('IfcPipeSegment') if e.Name==cutout),None)
    if waste is None:
        waste=root.create_entity(model,ifc_class='IfcPipeSegment',name=cutout,predefined_type='RIGIDSEGMENT')
        spatial.assign_container(model,products=[waste],relating_structure=room)
    tail['IFC GlobalId']=waste.GlobalId
    temporary=[]
    dg=bpy.context.evaluated_depsgraph_get()
    def evaluated_mesh(o):
        source=o.evaluated_get(dg)
        data=bpy.data.meshes.new_from_object(source,depsgraph=dg)
        obj=bpy.data.objects.new('Temporary IFC mesh',data)
        obj.matrix_world=source.matrix_world
        temporary.append(obj)
        return obj
    relative(trap,(0,0,-139.5))
    relative(waste,(0,0,0))
    represent(trap,[trap_body,evaluated_mesh(trap_nozzle)])
    represent(waste,[evaluated_mesh(tail)])
    for obj in temporary:
        data=obj.data
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(data)
    record(slab,'Bathroom_ConcreteCountertop',{'BasinBore':'live Ø45 bore referenced to vessel basin center',
        'BasinBoreDiameterMm':45,'BasinBoreLocalXMm':None,'BasinBoreLocalYMm':None,
        'BasinBoreBasinGlobalId':basin.GlobalId,'BasinBoreOpeningGlobalId':opening.GlobalId})
    record(trap,'Bathroom_WashbasinTrapFitStudy',{'AttachmentDatum':'vessel basin base center',
        'BasinGlobalId':basin.GlobalId,'WallOutletConnection':'unconnected; obsolete rigid extension removed'})
    record(waste,'Bathroom_BasinWasteFitStudy',{'AttachmentDatum':'vessel basin base center',
        'BasinGlobalId':basin.GlobalId,'GeometryStatus':'illustrative tailpiece envelope; selected product pending'})
    from mathutils.bvhtree import BVHTree
    def check(scene,obj,x,y,solid):
        bpy.context.window.scene=scene
        bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        tree=BVHTree.FromObject(obj,dg)
        assert (tree.ray_cast(Vector((x,y,1.05)),Vector((0,0,-1)))[0] is not None)==solid,(scene.name,x,y)
    for scene,name in ((rough,'Bathroom countertop'),(finish,'Finished Bathroom countertop')):
        obj=bpy.data.objects[name]
        check(scene,obj,datum.x,datum.y,False)
        check(scene,obj,datum.x+.100,datum.y,True)
        check(scene,obj,.226,2.138,False)
    old_x=bowl.location.x
    try:
        bowl.location.x+=.030
        for scene,name in ((rough,'Bathroom countertop'),(finish,'Finished Bathroom countertop')):
            obj=bpy.data.objects[name]
            check(scene,obj,datum.x,datum.y,True)
            check(scene,obj,datum.x+.030,datum.y,False)
        bpy.context.window.scene=rough
        bpy.context.view_layer.update()
        assert abs(trap_body.matrix_world.translation.x+.070)<1e-5
    finally:
        bowl.location.x=old_x
        bpy.context.view_layer.update()

    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(file))
    house_scene_views.build(project)
    for scene in bpy.data.scenes:
        style='schematic' if scene.name.startswith('01') else 'furniture'
        name='Bathroom countertop' if style=='schematic' else 'Finished Bathroom countertop'
        obj=bpy.data.objects[f'VIEW {style} Bathroom | {name}']
        assert obj.modifiers.get('Live basin-centered Ø45 bore')
        check(scene,obj,datum.x+frame[0],datum.y+frame[1],False)
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    (project/'exports/bathroom_countertop_openings.json').write_text(json.dumps({
        'washer_notch_mm':[250,90],'notch_rear_wall':'rough B',
        'basin_bore_mm':45,'current_basin_center_local_mm':[round(datum.x*1000),round(datum.y*1000)],
        'basin_global_id':basin.GlobalId,'trap_global_id':trap.GlobalId,'opening_global_id':opening.GlobalId,
        'old_wall_extension_removed':True,'validated_shift_mm':30,'ifc_errors':len(log.statements)
    },indent=2),encoding='utf8')
    return {'bore_axis_mm':(round(datum.x*1000),round(datum.y*1000)),'diameter_mm':45,'movement_test_mm':30}
