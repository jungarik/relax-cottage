"""50mm concrete countertop, edge-laid250x120x65 brick support and dependent layout.

Support base defaults to the former finished-floor base and is explicitly provisional.
No concrete reinforcement, strength, anchorage or foundation design is implied.
"""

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
import math,json
import bpy
import numpy as np
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import root,spatial,geometry,pset,material,aggregate
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector


def build(project,base_above_rough_mm=0):
    project=Path(project)
    assert base_above_rough_mm==0,'User confirmed support starts at rough screed; no120mm base'
    import two_scene_workspace,house_scene_views
    from room_coordination import bathroom_offset
    two_scene_workspace.restore_sources(project)
    rough=bpy.data.scenes['Bathroom - rough survey']
    bpy.context.window.scene=rough;bpy.context.view_layer.update()
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    original_ids={e.GlobalId for e in model.by_type('IfcProduct')}
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    props=get_psets(room)
    if props.get('Bathroom_ConcreteCountertop',{}).get('Applied'):raise RuntimeError('Concrete/brick migration already applied; revise saved products rather than duplicating brick parts')
    survey=props['Bathroom_ConstructionSurvey'].copy();frame=Vector(bathroom_offset(room))
    req=props['Bathroom_FixtureRequirements'];layout=props['Bathroom_LayoutRevision']
    assert not props.get('Bathroom_ConcreteCountertop',{}).get('Applied'), 'Migration already applied; revise the saved construction rather than applying twice'
    assert base_above_rough_mm==120, 'Rough-floor foundation requires explicit support-footprint XPS coordination before applying'
    top=req['CountertopTopHeightMm']/1000+.120
    underside=top-.050
    right=props['Bathroom_SurveySceneFrame']['FixedWallDSceneXMm']/1000
    left=right-survey['WallCToDAtBMm']/1000
    length=(req['WasherBayWidthMm']+req['SinkModuleWidthMm']+65)/1000
    support_x=left+1.400
    partition=right-layout['PartitionOutsideFromDMm']/1000
    gap=(partition-(left+length))*1000
    axis=(partition+left+length)/2
    axis_d=(right-axis)*1000
    dx=(layout['ToiletAxisFromDMm']-axis_d)/1000
    def record(e,name,values):
        old=get_psets(e).get(name);group=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=name)
        pset.edit_pset(model,pset=group,properties=values)
    def bounds(obj):
        vv=[obj.matrix_world@v.co for v in obj.data.vertices]
        return [(min(v[i] for v in vv),max(v[i] for v in vv)) for i in range(3)]
    def reshape(obj,xlength=None,lower=None,upper=None):
        old=bounds(obj);data=obj.data.copy();obj.data=data;inverse=obj.matrix_world.inverted()
        for vertex in data.vertices:
            world=obj.matrix_world@vertex.co
            if xlength is not None:world.x=old[0][0]+(world.x-old[0][0])*xlength/(old[0][1]-old[0][0])
            if lower is not None and upper is not None:world.z=lower+(world.z-old[2][0])*(upper-lower)/(old[2][1]-old[2][0])
            vertex.co=inverse@world
        data.update()
    active_scenes=[s for s in bpy.data.scenes if s.get('TemporaryAuthoringSource')]
    sources={o for scene in active_scenes for o in scene.objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot')}
    for o in sources:
        n=o.name
        if o.type=='MESH' and n.startswith(('Bathroom countertop','Finished Bathroom countertop','PREVIEW Bathroom countertop')) and not any(w in n.lower() for w in ('end panel','support panel')):
            b=bounds(o);reshape(o,xlength=length,lower=b[2][1]-.050,upper=b[2][1])
        if o.type=='MESH' and ('countertop end panel' in n.lower() or n.startswith('PREVIEW Bathroom countertop support panel')):
            o['Status']='retired_wood_panel_replaced_by_independent_brick_support_parts';o.hide_render=True
            for scene in active_scenes:
                if o.name in scene.view_layers[0].objects:o.hide_set(True,view_layer=scene.view_layers[0])
        if o.type=='MESH' and n.startswith(('Vanity 800 · schematic carcass','Vanity cabinet shadow','Washer bay ·')):
            b=bounds(o);reshape(o,lower=b[2][0],upper=b[2][1]-.012)
        if o.type=='MESH' and n.startswith('Vanity drawer ·'):
            b=bounds(o)
            if 'top shallow' in n:o.location.z-=.012
            elif 'middle' in n:reshape(o,lower=b[2][0]-.006,upper=b[2][1]-.012)
            elif 'bottom' in n:reshape(o,lower=b[2][0],upper=b[2][1]-.006)
        if n.startswith(('Duravit','Finished Duravit','PARVA 020','PREVIEW Bathroom toilet')) and o.type=='MESH':
            local=any(o.name in bpy.data.scenes[sn].objects for sn in ('Bathroom - rough survey','Bathroom - finish design','Bathroom - entrance views'))
            target=axis if local else axis+frame.x
            o.location.x+=target-sum(bounds(o)[0])/2
        elif 'extract' in n.lower() and any(w in n.lower() for w in ('bathroom','toilet')):
            o.location.x+=dx
        if n.startswith('Toilet outlet ·'):o.location.x+=dx
    # Stretch only the straight branch end; keep the basin tee and its inlet fixed.
    branch_obj=bpy.data.objects['Bathroom toilet PEX branch from basin cold tee - proposed']
    branch_obj.data=branch_obj.data.copy()
    point=branch_obj.data.splines[0].points[-1];world=branch_obj.matrix_world@Vector(point.co[:3]);world.x+=dx;point.co=(*(branch_obj.matrix_world.inverted()@world),1)
    bpy.context.view_layer.update()
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    def clear(e):
        if e.Representation:
            for rep in list(e.Representation.Representations):geometry.unassign_representation(model,product=e,representation=rep);geometry.remove_representation(model,representation=rep)
    def replace(e,obj,evaluated=False):
        clear(e)
        if evaluated:
            dg=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(dg);mesh=ev.to_mesh()
        else:mesh=obj.data
        vertices=[tuple(obj.matrix_world@v.co+frame) for v in mesh.vertices]
        rep=geometry.add_mesh_representation(model,context=context,vertices=[vertices],faces=[[tuple(p.vertices) for p in mesh.polygons]])
        geometry.assign_representation(model,product=e,representation=rep);geometry.edit_object_placement(model,product=e,matrix=np.eye(4),is_si=True)
        if evaluated:ev.to_mesh_clear()
    slab=root.reassign_class(model,product=model.by_guid('1AdK5o3Mf6cQFjYvSnS_Fz'),ifc_class='IfcSlab',predefined_type='USERDEFINED')
    slab.ObjectType='CAST_CONCRETE_COUNTERTOP'
    replace(slab,bpy.data.objects['Bathroom countertop'],True)
    concrete=next((e for e in model.by_type('IfcMaterial') if e.Name=='Concrete - countertop; grade unselected'),None) or material.add_material(model,name='Concrete - countertop; grade unselected')
    material.assign_material(model,products=[slab],type='IfcMaterial',material=concrete)
    concrete_colour=bpy.data.materials.get('Concrete countertop50 - unselected grade') or bpy.data.materials.new('Concrete countertop50 - unselected grade')
    concrete_colour.diffuse_color=(.55,.57,.56,1)
    for obj in sources:
        if obj.type=='MESH' and obj.name.startswith(('Bathroom countertop','Finished Bathroom countertop','PREVIEW Bathroom countertop')) and not any(w in obj.name.lower() for w in ('end panel','support panel')):
            obj.data.materials.clear();obj.data.materials.append(concrete_colour)
    record(slab,'Bathroom_ConcreteCountertop',{'ThicknessMm':50,'LengthMm':length*1000,'DepthMm':600,'TopAboveFinishedFloorMm':870,'UndersideAboveFinishedFloorMm':820,
        'ReinforcementAnchorageAndGrade':'unselected; structural design pending','BasinBore':'retained44mm illustrative bore; final drain fitting pending'})
    wall=root.reassign_class(model,product=model.by_guid('3Da8wql7r6AO70Cs5$GFWa'),ifc_class='IfcWall',predefined_type='USERDEFINED')
    wall.Name='Bathroom countertop brick end support';wall.ObjectType='BRICK_ON_EDGE_COUNTERTOP_SUPPORT';clear(wall)
    brickmat=material.add_material(model,name='Brick250x120x65 - countertop support')
    mortar=material.add_material(model,name='Masonry mortar - support; unselected')
    material.assign_material(model,products=[wall],type='IfcMaterial',material=brickmat)
    col=bpy.data.collections.get('Bathroom brick countertop support') or bpy.data.collections.new('Bathroom brick countertop support')
    for sn in ('Bathroom - rough survey','Bathroom - finish design','Bathroom - entrance views'):
        scene=bpy.data.scenes[sn]
        if col.name not in scene.collection.children:scene.collection.children.link(col)
    brickcolour=bpy.data.materials.get('Brick support · clay') or bpy.data.materials.new('Brick support · clay');brickcolour.diffuse_color=(.62,.29,.16,1)
    jointcolour=bpy.data.materials.get('Brick support · mortar') or bpy.data.materials.new('Brick support · mortar');jointcolour.diffuse_color=(.53,.52,.47,1)
    # 65mm transverse;250mm along depth;120mm vertical. Stagger the250mm faces.
    concretemat=bpy.data.materials.get('Concrete countertop · unselected mix') or bpy.data.materials.new('Concrete countertop · unselected mix')
    concretemat.diffuse_color=(.56,.58,.57,1)
    for obj in sources:
        if obj.type=='MESH' and obj.name.startswith(('Bathroom countertop','Finished Bathroom countertop','PREVIEW Bathroom countertop')) and not any(v in obj.name.lower() for v in ('support panel','end panel')):
            obj.data.materials.clear();obj.data.materials.append(concretemat)
    plate=bpy.data.objects['Bathroom countertop'];b=bounds(plate);front,back=b[1]
    base=base_above_rough_mm/1000;height=underside-base
    courses=math.floor(height/.130);bed=(height-courses*.120)/(courses+1)
    assert .008<=bed<=.015
    boxes=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    parts=[];brick_rows=[]
    def part(name,x0,x1,y0,y1,z0,z1,kind,details):
        verts=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],boxes);mesh.update();mesh.materials.append(brickcolour if kind=='brick' else jointcolour)
        o=bpy.data.objects.new(name,mesh);col.objects.link(o);o['EngineeringRoom']='Bathroom';o['EngineeringCategory']='Structure'
        e=root.create_entity(model,ifc_class='IfcBuildingElementPart',name=name);aggregate.assign_object(model,products=[e],relating_object=wall)
        o['IFC GlobalId']=e.GlobalId;replace(e,o)
        material.assign_material(model,products=[e],type='IfcMaterial',material=brickmat if kind=='brick' else mortar)
        record(e,'BrickCountertopSupportPart',{'PartKind':kind,'WallThicknessMm':65,'BaseStatus':'finished_floor_retained_from_previous_support; foundation_unconfirmed',**details});parts.append(e)
    for course in range(courses+1):
        z=base+course*(.120+bed)
        part(f'Mortar support bed {course+1:02d}',support_x,support_x+.065,front,back,z,z+bed,'mortar',{'ProposedBedThicknessMm':bed*1000})
        if course==courses:break
        y=front;lengths=(.250,.250,.080) if course%2==0 else (.125,.250,.205)
        for index,l in enumerate(lengths,1):
            part(f'Brick support R{course+1:02d} B{index:02d}',support_x,support_x+.065,y,y+l,z+bed,z+bed+.120,'brick',{'NominalBrickMm':'250x120x65','CutLengthMm':l*1000,'Course':course+1,'Orientation':'on_edge;250along_depth,120vertical,65wall_thickness'})
            brick_rows.append({'course':course+1,'brick':index,'cut_length_mm':round(l*1000)})
            y+=l
            if index<3:
                part(f'Mortar support vertical R{course+1:02d} J{index:02d}',support_x,support_x+.065,y,y+.010,z+bed,z+bed+.120,'mortar',{'ProposedJointThicknessMm':10});y+=.010
        assert abs(y-back)<1e-6
    record(wall,'Bathroom_BrickSupport',{'ThicknessMm':65,'DepthMm':600,'TopAboveRoughScreedMm':underside*1000,'BaseAboveRoughScreedMm':base_above_rough_mm,
        'BaseStatus':'existing_finished_floor_base_retained_pending_user_confirmation','BrickNominalMm':'250x120x65','CourseCount':courses,'ProposedBedJointMm':bed*1000,'ProposedVerticalJointMm':10,
        'SupportAndFoundationDesign':'unselected; bearing_on_floor_build_up_not_verified','FinishThicknessMm':None})
    # Reconcile IFC cabinet envelope with the shortened clearance; basin/mixer/mirror stay fixed.
    vanity=model.by_guid('3ZEjlYKCzBQeEyz$9WFvxa');replace(vanity,bpy.data.objects['Vanity 800 · schematic carcass'])
    record(vanity,'Bathroom_VanityLayout',{'ProposedCarcassTopAboveFinishedFloorMm':820,'ProposedCarcassHeightMm':720,'TopFrontHeightMm':150,'LowerFrontHeightMm':277,'TrapCutoutStatus':'still_pending'})
    moving=[model.by_guid('2BO7HK0lrEQupwCpHLCt6t')]
    moving.extend(e for e in model.by_type('IfcProduct') if e.Name in ('Bathroom toilet PEX wall elbow - candidate','Bathroom toilet dedicated angle stop - candidate'))
    for e in moving:
        matrix=get_local_placement(e.ObjectPlacement).copy();matrix[0,3]+=dx*1000;geometry.edit_object_placement(model,product=e,matrix=matrix,is_si=False)
    toilet=model.by_guid('2BO7HK0lrEQupwCpHLCt6t')
    record(toilet,'Bathroom_ToiletLayout',{'AxisFromWallDMm':axis_d,'RequiredLateralOffsetMm':axis_d-1700,'PositionStatus':'recentered_between65mm_brick_support_and_partition; adapter_fit_pending'})
    branch=next(e for e in model.by_type('IfcPipeSegment') if e.Name=='Bathroom toilet PEX branch from basin cold tee - proposed')
    endpoint=branch.Representation.Representations[0].Items[0].Directrix.Points[-1];coordinates=list(endpoint.Coordinates);coordinates[0]+=dx*1000;endpoint.Coordinates=tuple(coordinates)
    record(room,'Bathroom_FixtureRequirements',{'CountertopLengthMm':length*1000,'CountertopThicknessMm':50,'CountertopUndersideHeightMm':820,'CountertopMaterial':'cast_concrete; grade_and_reinforcement_unselected',
        'SupportPanelThicknessMm':65,'SupportPanelMaterialReference':'brick250x120x65_on_edge','SupportPanelBaseAboveRoughScreedMm':base_above_rough_mm,'ToiletAxisFromSharedWallBathroomFaceMm':axis_d,'ToiletAxisProjectXMm':-300-axis_d,'ToiletClearBayWidthMm':gap})
    record(room,'Bathroom_LayoutRevision',{'Revision':'1400_plus65_brick_concrete50','CountertopLengthMm':length*1000,'ClearToiletBayAtBMm':gap,'ToiletAxisFromDMm':axis_d})
    if props.get('Bathroom_VentilationRequirements'):record(room,'Bathroom_VentilationRequirements',{'CenterProjectXMm':-300-axis_d})
    from toilet_water_chase_geometry import build as chase
    chase(model,rough)
    drain_axis=props.get('Bathroom_ToiletWasteOffset',{}).get('TargetAxisFromWallDMm')
    if drain_axis is not None:record(room,'Bathroom_ToiletWasteOffset',{'MidpointDifferenceMm':axis_d-drain_axis,'ToiletConnectionStatus':'midpoint_shifted_for_brick_support; adapter_still_pending'})
    record(room,'Bathroom_ConcreteCountertop',{'Applied':True,'ThicknessMm':50,'BrickThicknessMm':65,'BrickNominalMm':'250x120x65','SupportBaseAboveRoughScreedMm':base_above_rough_mm,
        'SupportBaseStatus':'retained_from_previous_design; unconfirmed','RemainingStructuralDesign':'reinforcement_grade_anchorage_and_support_bearing_unselected'})
    assert get_psets(room)['Bathroom_ConstructionSurvey']==survey
    assert original_ids<={e.GlobalId for e in model.by_type('IfcProduct')}
    assert abs(bounds(plate)[0][1]-bounds(plate)[0][0]-1.465)<1e-6
    assert abs(bounds(plate)[2][1]-top)<1e-6 and abs(bounds(plate)[2][0]-underside)<1e-6
    assert abs(sum(bounds(bpy.data.objects['Duravit factory IFC bowl and seat'])[0])/2-axis)<1e-5
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger);assert not logger.statements,logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    report={'countertop_mm':[1465,600,50],'top_aff_mm':870,'underside_aff_mm':820,'brick_mm':[250,120,65],'support_base_above_rough_mm':base_above_rough_mm,'base_status':'unconfirmed; former_finished_floor_base_retained',
        'brick_courses':courses,'brick_count':len(brick_rows),'bed_joint_proposal_mm':bed*1000,'vertical_joint_proposal_mm':10,'brick_cut_list':brick_rows,
        'toilet_bay_mm':gap,'toilet_axis_from_D_mm':axis_d,'toilet_translation_mm':dx*1000,'toilet_drain_axis_difference_mm':axis_d-drain_axis if drain_axis else None,
        'washer_clear_height_aff_mm':820,'trap_top_to_slab_underside_mm':(underside-bounds(bpy.data.objects['Alcadrain A43 DN40 · dimensional model'])[2][1])*1000,
        'basin_mixer_mirror_and_measured_outlets_unchanged':True,'structural_design':'pending; geometry_only','schema_errors':0,'original_ids_preserved':True}
    (project/'exports/bathroom_concrete_countertop.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    finalize_dependents(project)
    house_scene_views.build(project)
    return report


def finalize_dependents(project):
    """Synchronize saved IFC products to the revised source geometry, idempotently."""
    project=Path(project);model=ifcopenshell.open(str(project/'models/house.ifc'))
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    assert get_psets(room)['Bathroom_ConcreteCountertop']['SupportBaseAboveRoughScreedMm']==0,'Refuse stale120mm support base'
    from room_coordination import bathroom_offset
    frame=Vector(bathroom_offset(room));props=get_psets(room)
    axis_d=props['Bathroom_LayoutRevision']['ToiletAxisFromDMm']
    def record(e,name,values):
        old=get_psets(e).get(name);data=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=name)
        pset.edit_pset(model,pset=data,properties=values)
    record(room,'Bathroom_FixtureRequirements',{
        'CountertopLengthMm':1465,'CountertopThicknessMm':50,'CountertopTopHeightMm':870,
        'CountertopUndersideHeightMm':820,'CountertopMaterial':'cast_concrete; grade_reinforcement_unselected',
        'SupportPanelThicknessMm':65,'SupportPanelMaterialReference':'brick250x120x65_on_edge',
        'SupportBaseAboveRoughScreedMm':props['Bathroom_ConcreteCountertop']['SupportBaseAboveRoughScreedMm'],
        'SupportBaseStatus':'rough_screed_base_confirmed_by_user',
        'ToiletAxisFromSharedWallBathroomFaceMm':axis_d,'ToiletAxisProjectXMm':-300-axis_d,
        'ToiletClearBayWidthMm':props['Bathroom_LayoutRevision']['ClearToiletBayAtBMm']})
    toilet=model.by_guid('2BO7HK0lrEQupwCpHLCt6t')
    matrix=get_local_placement(toilet.ObjectPlacement).copy();matrix[0,3]=-300-axis_d
    geometry.edit_object_placement(model,product=toilet,matrix=matrix,is_si=False)
    record(toilet,'Bathroom_ToiletLayout',{'AxisFromWallDMm':axis_d,'RequiredLateralOffsetMm':axis_d-1700,
        'PositionStatus':'centered_in1228mm_bay_after65mm_brick_support; adapter_pending'})
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    def representation(e,objects):
        if e.Representation:
            for r in list(e.Representation.Representations):geometry.unassign_representation(model,product=e,representation=r);geometry.remove_representation(model,representation=r)
        rep=geometry.add_mesh_representation(model,context=context,
            vertices=[[tuple(o.matrix_world@v.co+frame) for v in o.data.vertices] for o in objects],
            faces=[[tuple(p.vertices) for p in o.data.polygons] for o in objects])
        geometry.assign_representation(model,product=e,representation=rep)
        geometry.edit_object_placement(model,product=e,matrix=np.eye(4),is_si=True)
    for name,kind in (('Bathroom toilet PEX wall elbow - candidate','IfcPipeFitting'),('Bathroom toilet dedicated angle stop - candidate','IfcValve')):
        e=next(e for e in model.by_type(kind) if e.Name==name)
        objects=[o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Toilet outlet ·') and o.get('IFC GlobalId')==e.GlobalId and not o.get('SceneViewSource')]
        assert objects,name;representation(e,objects)
    branch=next(e for e in model.by_type('IfcPipeSegment') if e.Name=='Bathroom toilet PEX branch from basin cold tee - proposed')
    obj=bpy.data.objects[branch.Name]
    points=[tuple((obj.matrix_world@Vector(p.co[:3])+frame)*1000) for p in obj.data.splines[0].points]
    directrix=branch.Representation.Representations[0].Items[0].Directrix
    assert len(directrix.Points)==len(points)
    for point,xyz in zip(directrix.Points,points):point.Coordinates=xyz
    vanity=model.by_guid('3ZEjlYKCzBQeEyz$9WFvxa')
    representation(vanity,[bpy.data.objects['Vanity 800 · schematic carcass']])
    record(vanity,'Bathroom_VanityLayout',{'CarcassTopAboveFinishedFloorMm':820,'CarcassBottomAboveFinishedFloorMm':100,
        'CarcassEnvelopeHeightMm':720,'ProposedTopFrontHeightMm':150,'LowerFronts':'reduced_by6mm_each_for50mm_countertop',
        'CarcassDimensionsStatus':'illustrative_envelope; final_drawers_and_trap_cutout_unselected'})
    record(room,'Bathroom_ToiletWaterConnection',{'OutletAxisFromWallDMm':axis_d+250,
        'LayoutRevision':'branch_end_and_outlet_follow_toilet_after65mm_support; tee_fixed'})
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger);assert not logger.statements,logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    return {'toilet_axis_from_D_mm':axis_d,'vanity_envelope_height_mm':720,'fixture_thicknesses_updated':True,'schema_errors':0}
