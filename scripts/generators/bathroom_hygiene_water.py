"""Toilet-side hygiene shower outlets. Height and fitting envelopes remain proposals."""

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
import math
import json
import bpy
import ifcopenshell
import ifcopenshell.validate
import ifcopenshell.geom
import numpy as np
from mathutils import Vector, Matrix
from ifcopenshell.api import root, spatial, geometry, pset
from ifcopenshell.util.element import get_psets


def build(project, side='hygiene', model=None, save=True):
    project=Path(project)
    if model is None:model=ifcopenshell.open(str(project/'models/house.ifc'))
    assert side in ('hygiene','shower')
    shower=side=='shower'
    prefix='Shower' if shower else 'Hygiene'
    service_label='shower' if shower else 'hygiene shower'
    prop_title='ShowerWaterProposal' if shower else 'HygieneShowerWaterProposal'
    record_title='Bathroom_ShowerWaterOutlets' if shower else 'Bathroom_HygieneWaterOutlets'
    height=1150 if shower else 600
    inward=-1 if shower else 1
    original_ids={o.GlobalId for o in model.by_type('IfcProduct')}
    room=next(o for o in model.by_type('IfcSpace') if o.Name=='Bathroom')
    partition=next(o for o in model.by_type('IfcWall') if o.Name=='Bathroom shower partition')
    layout=get_psets(partition)['Bathroom_ShowerLayout']
    fixtures=get_psets(partition)['Bathroom_ShowerFixtures']
    survey=get_psets(room)['Bathroom_ConstructionSurvey']
    assert layout['ProjectionFromWallBMm']==900 and layout['ThicknessMm']==100
    assert fixtures['InletCentersMm']==150
    scene=bpy.data.scenes['Bathroom - rough survey']
    wall=scene.objects['Rough shower partition']
    bounds=[wall.matrix_world@Vector(v) for v in wall.bound_box]
    x=max(v.x for v in bounds) if shower else min(v.x for v in bounds)
    ya,yb=min(v.y for v in bounds),max(v.y for v in bounds)
    assert abs(yb-ya-.900)<1e-5
    center=(ya+yb)/2 if shower else ya+.300
    ff=get_psets(room)['Bathroom_RoughFloorXPSRequirements']['FinishedTileTopAboveRoughScreedMm']/1000
    z=ff+height/1000
    insulation=get_psets(room)['Bathroom_RoughFloorXPSRequirements']
    bottom=insulation['SelectedThicknessMm']/1000
    assert abs(bottom-.050)<1e-6
    finish=.020  # illustrative finish, not a confirmed partition build-up
    face=x-inward*finish
    collection_name='Shower hot and cold outlets - proposed' if shower else 'Hygiene shower hot and cold outlets - proposed'
    collection=bpy.data.collections.get(collection_name)
    if collection is None:
        collection=bpy.data.collections.new(collection_name)
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    source=bpy.data.collections['Washer recessed water connection - candidate']
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    # Derive the preview-to-IFC transform from the authoritative saved wall.
    # The authored wall mesh supplies the placement frame. Recess booleans do
    # not change its outside extents; avoid an expensive OCC boolean solely
    # to recover the uncut bounding box.
    from ifcopenshell.util.placement import get_local_placement
    matrix=get_local_placement(partition.ObjectPlacement)
    item=partition.Representation.Representations[0].Items[0]
    assert item.is_a('IfcPolygonalFaceSet')
    ifcpoints=[Vector((matrix@np.array([*p,1.]))[:3]/1000) for p in item.Coordinates.CoordList]
    offset=Vector(tuple(min(p[i] for p in ifcpoints)-min(p[i] for p in bounds) for i in range(3)))
    for i in (0,1):
        assert abs((max(p[i] for p in ifcpoints)-min(p[i] for p in ifcpoints))-(max(p[i] for p in bounds)-min(p[i] for p in bounds)))<1e-5

    def record(obj,name,values):
        saved=get_psets(obj).get(name)
        target=model.by_id(saved['id']) if saved else pset.add_pset(model,product=obj,name=name)
        pset.edit_pset(model,pset=target,properties=values)

    def product(kind,name):
        obj=next((o for o in model.by_type(kind) if o.Name==name),None)
        if obj is None:
            obj=root.create_entity(model,ifc_class=kind,name=name)
            spatial.assign_container(model,products=[obj],relating_structure=room)
        if obj.Representation:
            for old in list(obj.Representation.Representations):
                geometry.unassign_representation(model,product=obj,representation=old)
                geometry.remove_representation(model,representation=old)
        return obj

    # Looking from the toilet toward +X: viewer-right is -Y (toward the free end).
    forward=Vector((inward,0,0)); up=Vector((0,0,1)); right=forward.cross(up)
    assert right==Vector((0,-inward,0))
    coordinates={}
    from pex_convergence_geometry import paths as convergence_paths, minimum_separation
    common_center=center-.150 if shower else center
    route_plan=convergence_paths(x+inward*.007,
        {'cold':center+inward*.075,'hot':center-inward*.075},z,bottom,common_center)
    separation=minimum_separation(route_plan['routes']['cold']['all'],route_plan['routes']['hot']['all'])
    assert separation>=.025-1e-6, 'Protected pipe allowances overlap'
    for service,sign in (('cold',inward),('hot',-inward)):
        yy=center+sign*.075
        color=bpy.data.materials['Water inlet · '+('cold water' if service=='cold' else 'hot water')]
        item=product('IfcPipeFitting','Bathroom '+service_label+' '+service+' wall outlet - candidate')
        item.PredefinedType='BEND'
        parts=[]
        # Existing RX+ 16-Rp1/2 candidate, turned onto the toilet face of the partition.
        source_axis=get_psets(room).get('Bathroom_SurveySceneFrame',{}).get('FixedWallDSceneXMm',3879)/1000-survey['WallCToDAtBMm']/1000+.150
        transform=Matrix.Translation(Vector((face,yy,z))) @ Matrix.Rotation(-inward*math.pi/2,4,'Z') @ Matrix.Translation(Vector((-source_axis,-(2.139-.020),-.720)))
        for name in ('REHAU RX+ 14563581001 · a40 b27 c41',
                     'REHAU 16 mm inlet · axis 7 mm into rough wall',
                     'RAUTITAN sleeve · illustrative'):
            original=source.objects[name]
            obj=original.copy(); obj.data=original.data.copy()
            obj.name=prefix+' '+service+' · '+name
            collection.objects.link(obj); obj.matrix_world=transform@original.matrix_world
            obj['IFC GlobalId']=item.GlobalId; parts.append(obj)
        # Colour ring identifies service; schematic marker, not a selected cap or escutcheon.
        verts=[]; faces=[]
        for radius in (.014,.009):
            verts.extend([(face-inward*.001,yy+radius*math.cos(i*math.tau/48),z+radius*math.sin(i*math.tau/48)) for i in range(48)])
        for i in range(48):
            j=(i+1)%48; faces.append((i,j,48+j,48+i))
        mesh=bpy.data.meshes.new(prefix+' '+service+' identification ring'); mesh.from_pydata(verts,[],faces); mesh.update()
        ring=bpy.data.objects.new(mesh.name,mesh); collection.objects.link(ring); mesh.materials.append(color)
        ring['Purpose']='service identification only; not selected hardware'
        vertices=[]; polygons=[]
        for obj in parts:
            vertices.append([tuple(obj.matrix_world@v.co+offset) for v in obj.data.vertices])
            polygons.append([tuple(p.vertices) for p in obj.data.polygons])
        rep=geometry.add_mesh_representation(model,context=context,vertices=vertices,faces=polygons)
        geometry.assign_representation(model,product=item,representation=rep)
        geometry.edit_object_placement(model,product=item,matrix=np.eye(4),is_si=True)
        record(item,prop_title,{
            'Service':service,'WallFace':'shower_side' if shower else 'shower_partition_toilet_side',
            'ViewingDirection':'from_shower_negative_X' if shower else 'from_toilet_toward_partition_positive_X',
            'ViewerSide':'right' if service=='hot' else 'left',
            'ProposedAxisAboveFinishedFloorMm':height,'ProposedInletCentresMm':150,
            'AxisDistanceFromWallBMm':round((yb-yy)*1000,3),
            'WallPlateCandidate':'REHAU RX+ 14563581001 16-Rp1/2',
            'ProposedPartitionFinishMm':20,'FinishStatus':'illustrative_not_selected',
            'Status':'outlet_candidate; final_fitting_and_mounting_pending',
            'PipeRouteStatus':'compact_convergence_to_shared_chase; floor_route_unset',
            'ReverseSupplyCompatibility':'requires_selected_mixer_approved_for_hot_right',
            'FinalMountingHeightMm':None})
        coordinates[service]={'scene_mm':[round(face*1000,3),round(yy*1000,3),round(z*1000,3)],
                              'global_id':item.GlobalId}
        points=route_plan['routes'][service]['all']
        curve=bpy.data.curves.new(prefix+' '+service+' · PEX16 descent to XPS','CURVE')
        curve.dimensions='3D';curve.bevel_depth=.008;curve.bevel_resolution=4
        spline=curve.splines.new('POLY');spline.points.add(len(points)-1)
        for p,co in zip(spline.points,points):p.co=(*co,1)
        obj=bpy.data.objects.new(prefix+' '+service+' · PEX16 descent to XPS',curve);collection.objects.link(obj);curve.materials.append(color)
        shield_curve=curve.copy();shield_curve.name=prefix+' '+service+' · protective OD25 allowance'
        shield_curve.bevel_depth=.0125
        shield=bpy.data.objects.new(prefix+' '+service+' · protective OD25 allowance',shield_curve);collection.objects.link(shield)
        shield.display_type='WIRE';shield.hide_render=True;shield.hide_set(True)
        segment=product('IfcPipeSegment','Bathroom '+service_label+' '+service+' local PEX tail - candidate')
        directrix=model.create_entity('IfcPolyline',Points=[model.create_entity('IfcCartesianPoint',Coordinates=tuple(float(v*1000) for v in Vector(p)+offset)) for p in points])
        solid=model.create_entity('IfcSweptDiskSolid',Directrix=directrix,Radius=8.,InnerRadius=5.8)
        rep=model.create_entity('IfcShapeRepresentation',ContextOfItems=context,RepresentationIdentifier='Body',RepresentationType='AdvancedSweptSolid',Items=[solid])
        geometry.assign_representation(model,product=segment,representation=rep)
        geometry.edit_object_placement(model,product=segment,matrix=np.eye(4),is_si=True)
        obj['IFC GlobalId']=segment.GlobalId
        record(segment,prop_title,{'Service':service,'ProposedOuterDiameterMm':16,
            'WallThicknessStatus':'2.2_mm_illustrative_only','RouteScope':'compact_double45_offset_then_shared_vertical_chase_to_XPS; floor_route_pending',
            'BottomAboveRoughScreedMm':round(bottom*1000),'ProtectiveODAllowanceMm':25,
            'ProposedBendRadiusMm':48,'BendFormerRequired':True,
            'BendStatus':'candidate_RAUTITAN_flex16_3D_former; final_product_and_former_pending',
            'ProposedSharedLaneFromWallBMm':round((yb-route_plan['routes'][service]['target_y'])*1000,3)})
        if not any(r.RelatingElement==segment and r.RelatedElement==item for r in model.by_type('IfcRelConnectsElements')):
            model.create_entity('IfcRelConnectsElements',GlobalId=ifcopenshell.guid.new(),Name='Hygiene outlet local connection',RelatingElement=segment,RelatedElement=item)
    record(partition,record_title,{
        'LocationRequirement':'shower_side_midpoint_of_partition_confirmed_by_user' if shower else 'toilet_side_midpoint_of_partition_confirmed_by_user',
        'HotSideRequirement':'right_when_facing_mixer_confirmed_by_user',
        'ColdSide':'left_when_facing_mixer',
        'ViewingDirection':'negative_X_from_shower; viewer_right_is_positive_Y' if shower else 'positive_X_from_toilet; viewer_right_is_negative_Y',
        'PairAxisFromWallBMm':round((yb-center)*1000),'ProposedInletCentresMm':150,
        'ProposedAxisAboveFinishedFloorMm':height,'HeightStatus':'ergonomic_proposal_not_universal_norm',
        'HeightBasis':'GROHE_general_shower_controls_1050_to1300_by_body_height; 1150_project_choice' if shower else '600mm_above_finished_floor_confirmed_by_user',
        'HeightSource':'https://cdn.cloud.grohe.com/Literature/Brochures/EN/GROHE_F-digital_Deluxe_Planning_EN/original/GROHE_F-digital_Deluxe_Planning_EN.pdf' if shower else 'https://stories.oras.com/en/things-you-need-to-know-about-oras-bidetta-questions-and-answers',
        'ColdOutletGlobalId':coordinates['cold']['global_id'],'HotOutletGlobalId':coordinates['hot']['global_id'],
        'MixerCompatibility':'standard_GROHE_hot_left_conflicts_with_requested_hot_right; reverse_supply_solution_pending',
        'ReferenceMixer':'GROHE Grohtherm 800 34558000 preview_only',
        'FinalMixerAndReverseCartridgeStatus':'unselected; do_not_claim_standard_thermostat_compatible',
        'SupplyRoutes':'two_pipes_converge_into_one_shared_chase_per_face_requested_by_user; floor_routes_unset',
        'SupplyBottomAboveRoughScreedMm':round(bottom*1000),
        'ProposedPipeChaseWidthMm':65,'ProposedPipeChaseDepthMm':25,
        'ProposedSharedChaseAxisFromWallBMm':round((yb-common_center)*1000),
        'ProposedSharedPipePitchMm':30,'ProposedConvergenceBendRadiusMm':48,
        'ProposedSharedChaseTopAboveRoughScreedMm':round(route_plan['join_z']*1000,3),
        'SharedChaseOffsetStatus':'150mm_toward_A_from_pair_axis_is_proposed' if shower else 'shared_chase_centered_on_pair_axis',
        'ShiftRequirement':'shower_shared_chase_toward_A_beyond_hygiene_hot_pipe_requested_by_user' if shower else 'merge_hygiene_supplies_requested_by_user',
        'BendFormerStatus':'required_for_candidate_R48; final_pipe_and_former_unselected',
        'ProposedOutletPocketWidthMm':60,'ProposedOutletPocketHeightMm':80,'ProposedOutletPocketDepthMm':30,
        'RecessStatus':'user_requested_recesses_modeled_in_partition_and_AAC_parts; XPS_uncut',
        'RecessDesignStatus':'candidate_dimensions; AAC_and_opposite_face_coordination_pending'})
    from hygiene_chase_geometry import build as build_chases
    recesses=build_chases(model,partition,scene,x,
        {'cold':center+inward*.075,'hot':center-inward*.075},z,bottom,offset,context,prefix=prefix,inward=inward,
        route_plan=route_plan)
    assert (coordinates['hot']['scene_mm'][1]-coordinates['cold']['scene_mm'][1])*(-inward)>0
    assert abs((coordinates['hot']['scene_mm'][1]+coordinates['cold']['scene_mm'][1])/2000-center)<1e-6
    assert abs(abs(coordinates['cold']['scene_mm'][1]-coordinates['hot']['scene_mm'][1])-150)<.01
    assert original_ids <= {o.GlobalId for o in model.by_type('IfcProduct')}
    if save:
        logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
        assert not logger.statements,logger.statements[:3]
        model.write(str(project/'models/house.ifc'))
        bpy.context.window.scene=scene
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    result={'height_aff_mm':height,'inlet_centres_mm':150,'pair_from_wall_B_mm':round((yb-center)*1000),
            'hot_viewer_side':'right','cold_viewer_side':'left','coordinates':coordinates,
            'validation_errors':len(logger.statements) if save else None,'original_product_ids_preserved':True,
            'full_supply_routes_created':False,'vertical_descents_to_XPS':True,
            'pipe_bottom_above_rough_screed_mm':round(bottom*1000),'recesses':recesses,
            'common_chase_axis_from_B_mm':round((yb-common_center)*1000),
            'shared_chase_width_mm':65,'shared_chase_depth_mm':25,'proposed_bend_radius_mm':48,
            'minimum_pipe_axis_separation_mm':round(separation*1000,3),
            'standard_mixer_compatibility':'reverse_supply_solution_pending'}
    (project/('exports/shower_water_outlets.json' if shower else 'exports/hygiene_water_outlets.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
