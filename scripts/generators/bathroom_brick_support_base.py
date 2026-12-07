"""Correct the brick support to the explicitly confirmed rough-screed base Z0."""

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
import json,math
import bpy
import numpy as np
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import root,geometry,pset,material,aggregate
from ifcopenshell.util.element import get_psets
from mathutils import Vector


def build(project):
    project=Path(project)
    import two_scene_workspace
    from room_coordination import bathroom_offset
    two_scene_workspace.restore_sources(project)
    rough=bpy.data.scenes['Bathroom - rough survey'];bpy.context.window.scene=rough;bpy.context.view_layer.update()
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    ids={e.GlobalId for e in model.by_type('IfcProduct')}
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom');frame=Vector(bathroom_offset(room))
    wall=model.by_guid('3Da8wql7r6AO70Cs5$GFWa')
    col=bpy.data.collections['Bathroom brick countertop support']
    support=get_psets(wall)['Bathroom_BrickSupport']
    top=support['TopAboveRoughScreedMm']/1000
    allpoints=[o.matrix_world@v.co for o in col.objects for v in o.data.vertices]
    x0,x1=min(v.x for v in allpoints),max(v.x for v in allpoints)
    y0,y1=min(v.y for v in allpoints),max(v.y for v in allpoints)
    assert abs(x1-x0-.065)<1e-6 and abs(y1-y0-.600)<1e-6 or abs(y1-y0-.620)<1e-6
    y1=2.139  # Rough inside wall B; do not retain the former20mm furniture finish setback.
    # Seven full 120 mm courses; horizontal beds fill the remainder.
    courses=7;bed=(top-courses*.120)/(courses+1)
    assert bed>0
    body=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    brick=next(e for e in model.by_type('IfcMaterial') if e.Name=='Brick250x120x65 - countertop support')
    mortar=next(e for e in model.by_type('IfcMaterial') if e.Name=='Masonry mortar - support; unselected')
    def record(e,name,values):
        old=get_psets(e).get(name);p=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=name)
        pset.edit_pset(model,pset=p,properties=values)
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    cutlist=[]
    def part(name,xa,xb,ya,yb,za,zb,isbrick,props):
        vertices=[(xa,ya,za),(xb,ya,za),(xb,yb,za),(xa,yb,za),(xa,ya,zb),(xb,ya,zb),(xb,yb,zb),(xa,yb,zb)]
        obj=bpy.data.objects.get(name)
        e=next((e for e in model.by_type('IfcBuildingElementPart') if e.Name==name),None)
        if e is None:e=root.create_entity(model,ifc_class='IfcBuildingElementPart',name=name)
        aggregate.assign_object(model,products=[e],relating_object=wall)
        material.assign_material(model,products=[e],type='IfcMaterial',material=brick if isbrick else mortar)
        if e.Representation:
            for rep in list(e.Representation.Representations):geometry.unassign_representation(model,product=e,representation=rep);geometry.remove_representation(model,representation=rep)
        rep=geometry.add_mesh_representation(model,context=body,vertices=[[tuple(Vector(p)+frame) for p in vertices]],faces=[faces])
        geometry.assign_representation(model,product=e,representation=rep);geometry.edit_object_placement(model,product=e,matrix=np.eye(4),is_si=True)
        mesh=bpy.data.meshes.new(name+' rough-base');mesh.from_pydata(vertices,[],faces);mesh.update()
        mesh.materials.append(bpy.data.materials['Brick support · clay' if isbrick else 'Brick support · mortar'])
        if obj:obj.data=mesh
        else:obj=bpy.data.objects.new(name,mesh);col.objects.link(obj)
        obj['IFC GlobalId']=e.GlobalId;obj['EngineeringRoom']='Bathroom';obj['EngineeringCategory']='Structure'
        obj['BaseReference']='rough_screed_Z0_confirmed_by_user'
        record(e,'BrickSupportPiece',props)
    for row in range(courses+1):
        z=row*(.120+bed)
        part(f'Mortar support bed {row+1:02d}',x0,x1,y0,y1,z,z+bed,False,{'ProposedBedThicknessMm':round(bed*1000,3),'BaseReference':'rough_screed_Z0'})
        if row==courses:break
        y=y0
        for index,length in enumerate((.250,.250,.100) if row%2==0 else (.125,.250,.225),1):
            part(f'Brick support R{row+1:02d} B{index:02d}',x0,x1,y,y+length,z+bed,z+bed+.120,True,
                {'NominalBrickMm':'250x120x65','CutLengthMm':length*1000,'Course':row+1,'Orientation':'250along_depth,120vertical,65wall_thickness'})
            cutlist.append({'course':row+1,'brick':index,'cut_length_mm':round(length*1000)})
            y+=length
            if index<3:
                part(f'Mortar support vertical R{row+1:02d} J{index:02d}',x0,x1,y,y+.010,z+bed,z+bed+.120,False,{'ProposedJointThicknessMm':10});y+=.010
        assert abs(y-y1)<1e-6
    record(wall,'Bathroom_BrickSupport',{'BaseAboveRoughScreedMm':0,'BaseStatus':'rough_screed_confirmed_by_user','TopAboveRoughScreedMm':round(top*1000,3),'Courses':7,'CourseCount':7,'HorizontalBedProposalMm':round(bed*1000,3),'ProposedBedJointMm':round(bed*1000,3),'DepthMm':620,'RearGapToRoughWallBMm':0})
    record(room,'Bathroom_ConcreteCountertop',{'SupportBaseAboveRoughScreedMm':0,'SupportBaseStatus':'rough_screed_confirmed_by_user'})
    record(room,'Bathroom_FixtureRequirements',{'SupportBaseAboveRoughScreedMm':0,'SupportBaseStatus':'rough_screed_confirmed_by_user'})
    record(room,'Bathroom_RoughFloorXPSRequirements',{'CountertopBrickSupportExclusionMm':'65x620; flush_to_rough_wall_B; starts_at_rough_screed; no_XPS_under_support'})
    assert abs(min(v.co.z for o in col.objects for v in o.data.vertices))<1e-8
    assert abs(max(v.co.z for o in col.objects for v in o.data.vertices)-top)<1e-6
    assert ids<={e.GlobalId for e in model.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log);assert not log.statements,log.statements[:3]
    model.write(str(project/'models/house.ifc'))
    # Recut existing XPS only at this actual support footprint, using the same stock schedule.
    import bathroom_xps_geometry
    bathroom_xps_geometry.build(project)
    # Finishes are source previews: keep them clear of the new support as well.
    cutter_mesh=bpy.data.meshes.new('Brick support floor clearance helper')
    cutter_mesh.from_pydata([(xa,ya,za) for za in (-.01,.95) for xa,ya in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]],[],faces);cutter_mesh.update()
    cutter=bpy.data.objects.new('Brick support floor clearance helper',cutter_mesh)
    finish=bpy.data.scenes['Bathroom - finish design'];finish.collection.objects.link(cutter)
    cutter.hide_render=True;cutter.display_type='WIRE'
    bpy.context.window.scene=finish;bpy.context.view_layer.update()
    changed=[]
    for obj in list(finish.objects):
        if obj.type!='MESH' or not obj.name.startswith(('Floor tile','Floor grout')):continue
        pts=[obj.matrix_world@v.co for v in obj.data.vertices]
        if not (max(v.x for v in pts)>x0 and min(v.x for v in pts)<x1 and max(v.y for v in pts)>y0 and min(v.y for v in pts)<y1):continue
        states=[(mod,mod.show_viewport) for mod in obj.modifiers]
        for mod,_ in states:mod.show_viewport=False
        mod=obj.modifiers.new('Clear brick support footprint','BOOLEAN');mod.operation='DIFFERENCE';mod.object=cutter
        bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
        mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        obj.modifiers.remove(mod)
        for old,state in states:old.show_viewport=state
        obj.data=mesh;changed.append(obj.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    if cutter_mesh.users==0:bpy.data.meshes.remove(cutter_mesh)
    from bathroom_concrete_countertop import finalize_dependents
    finalize_dependents(project)  # Refuses any stale120mm base before writing.
    path=project/'exports/bathroom_concrete_countertop.json';report=json.loads(path.read_text())
    report.update({'support_base_above_rough_mm':0,'base_status':'rough_screed_confirmed_by_user','brick_courses':7,'brick_count':21,
        'bed_joint_proposal_mm':round(bed*1000,3),'brick_cut_list':cutlist,'XPS_support_footprint_removed_m2':.065*.620,
        'finish_preview_objects_cleared':changed,'schema_errors':0})
    path.write_text(json.dumps(report,indent=2),encoding='utf8')
    import house_scene_views
    house_scene_views.build(project)
    assert len(bpy.data.scenes)==2
    return report
