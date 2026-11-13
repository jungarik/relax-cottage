"""Toilet-side hygiene shower outlets. Height and fitting envelopes remain proposals."""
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


def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/'models/house.ifc'))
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
    x=min(v.x for v in bounds)
    ya,yb=min(v.y for v in bounds),max(v.y for v in bounds)
    assert abs(yb-ya-.900)<1e-5
    center=(ya+yb)/2
    ff=get_psets(room)['Bathroom_RoughFloorXPSRequirements']['FinishedTileTopAboveRoughScreedMm']/1000
    z=ff+.700
    insulation=get_psets(room)['Bathroom_RoughFloorXPSRequirements']
    bottom=insulation['SelectedThicknessMm']/1000
    assert abs(bottom-.050)<1e-6
    finish=.020  # illustrative finish, not a confirmed partition build-up
    face=x-finish
    collection=bpy.data.collections.get('Hygiene shower hot and cold outlets - proposed')
    if collection is None:
        collection=bpy.data.collections.new('Hygiene shower hot and cold outlets - proposed')
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    source=bpy.data.collections['Washer recessed water connection - candidate']
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    # Derive the preview-to-IFC transform from the authoritative saved wall.
    settings=ifcopenshell.geom.settings();settings.set(settings.USE_WORLD_COORDS,True)
    shape=ifcopenshell.geom.create_shape(settings,partition)
    vv=shape.geometry.verts
    ifcpoints=[Vector(vv[i:i+3]) for i in range(0,len(vv),3)]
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
    forward=Vector((1,0,0)); up=Vector((0,0,1)); right=forward.cross(up)
    assert right==Vector((0,-1,0))
    coordinates={}
    for service,sign in (('cold',1),('hot',-1)):
        yy=center+sign*.075
        color=bpy.data.materials['Water inlet · '+('cold water' if service=='cold' else 'hot water')]
        item=product('IfcPipeFitting','Bathroom hygiene shower '+service+' wall outlet - candidate')
        item.PredefinedType='BEND'
        parts=[]
        # Existing RX+ 16-Rp1/2 candidate, turned onto the toilet face of the partition.
        transform=Matrix.Translation(Vector((face,yy,z))) @ Matrix.Rotation(-math.pi/2,4,'Z') @ Matrix.Translation(Vector((-.080,-(2.139-.020),-.720)))
        for name in ('REHAU RX+ 14563581001 · a40 b27 c41',
                     'REHAU 16 mm inlet · axis 7 mm into rough wall',
                     'RAUTITAN sleeve · illustrative'):
            original=source.objects[name]
            obj=original.copy(); obj.data=original.data.copy()
            obj.name='Hygiene '+service+' · '+name
            collection.objects.link(obj); obj.matrix_world=transform@original.matrix_world
            obj['IFC GlobalId']=item.GlobalId; parts.append(obj)
        # Colour ring identifies service; schematic marker, not a selected cap or escutcheon.
        verts=[]; faces=[]
        for radius in (.014,.009):
            verts.extend([(face-.001,yy+radius*math.cos(i*math.tau/48),z+radius*math.sin(i*math.tau/48)) for i in range(48)])
        for i in range(48):
            j=(i+1)%48; faces.append((i,j,48+j,48+i))
        mesh=bpy.data.meshes.new('Hygiene '+service+' identification ring'); mesh.from_pydata(verts,[],faces); mesh.update()
        ring=bpy.data.objects.new(mesh.name,mesh); collection.objects.link(ring); mesh.materials.append(color)
        ring['Purpose']='service identification only; not selected hardware'
        vertices=[]; polygons=[]
        for obj in parts:
            vertices.append([tuple(obj.matrix_world@v.co+offset) for v in obj.data.vertices])
            polygons.append([tuple(p.vertices) for p in obj.data.polygons])
        rep=geometry.add_mesh_representation(model,context=context,vertices=vertices,faces=polygons)
        geometry.assign_representation(model,product=item,representation=rep)
        geometry.edit_object_placement(model,product=item,matrix=np.eye(4),is_si=True)
        record(item,'HygieneShowerWaterProposal',{
            'Service':service,'WallFace':'shower_partition_toilet_side',
            'ViewingDirection':'from_toilet_toward_partition_positive_X',
            'ViewerSide':'right' if service=='hot' else 'left',
            'ProposedAxisAboveFinishedFloorMm':700,'ProposedInletCentresMm':150,
            'AxisDistanceFromWallBMm':round((yb-yy)*1000,3),
            'WallPlateCandidate':'REHAU RX+ 14563581001 16-Rp1/2',
            'ProposedPartitionFinishMm':20,'FinishStatus':'illustrative_not_selected',
            'Status':'outlet_candidate; final_fitting_and_mounting_pending',
            'PipeRouteStatus':'vertical_to_XPS_top; floor_route_unset',
            'ReverseSupplyCompatibility':'requires_selected_mixer_approved_for_hot_right',
            'FinalMountingHeightMm':None})
        coordinates[service]={'scene_mm':[round(face*1000,3),round(yy*1000,3),round(z*1000,3)],
                              'global_id':item.GlobalId}
        # User-requested straight descents terminate at the top of the saved floor XPS.
        points=[(x+.007,yy,z-.052),(x+.007,yy,bottom)]
        curve=bpy.data.curves.new('Hygiene '+service+' · PEX16 descent to XPS','CURVE')
        curve.dimensions='3D';curve.bevel_depth=.008;curve.bevel_resolution=4
        spline=curve.splines.new('POLY');spline.points.add(1)
        for p,co in zip(spline.points,points):p.co=(*co,1)
        obj=bpy.data.objects.new(curve.name,curve);collection.objects.link(obj);curve.materials.append(color)
        shield_curve=curve.copy();shield_curve.name='Hygiene '+service+' · protective OD25 allowance'
        shield_curve.bevel_depth=.0125
        shield=bpy.data.objects.new(shield_curve.name,shield_curve);collection.objects.link(shield)
        shield.display_type='WIRE';shield.hide_render=True;shield.hide_set(True)
        segment=product('IfcPipeSegment','Bathroom hygiene shower '+service+' local PEX tail - candidate')
        directrix=model.create_entity('IfcPolyline',Points=[model.create_entity('IfcCartesianPoint',Coordinates=tuple(float(v*1000) for v in Vector(p)+offset)) for p in points])
        solid=model.create_entity('IfcSweptDiskSolid',Directrix=directrix,Radius=8.,InnerRadius=5.8)
        rep=model.create_entity('IfcShapeRepresentation',ContextOfItems=context,RepresentationIdentifier='Body',RepresentationType='AdvancedSweptSolid',Items=[solid])
        geometry.assign_representation(model,product=segment,representation=rep)
        geometry.edit_object_placement(model,product=segment,matrix=np.eye(4),is_si=True)
        obj['IFC GlobalId']=segment.GlobalId
        record(segment,'HygieneShowerWaterProposal',{'Service':service,'ProposedOuterDiameterMm':16,
            'WallThicknessStatus':'2.2_mm_illustrative_only','RouteScope':'vertical_from_wall_outlet_to_XPS_top; floor_route_pending',
            'BottomAboveRoughScreedMm':round(bottom*1000),'ProtectiveODAllowanceMm':25})
        if not any(r.RelatingElement==segment and r.RelatedElement==item for r in model.by_type('IfcRelConnectsElements')):
            model.create_entity('IfcRelConnectsElements',GlobalId=ifcopenshell.guid.new(),Name='Hygiene outlet local connection',RelatingElement=segment,RelatedElement=item)
    record(partition,'Bathroom_HygieneWaterOutlets',{
        'LocationRequirement':'toilet_side_midpoint_of_partition_confirmed_by_user',
        'HotSideRequirement':'right_when_facing_hygiene_shower_confirmed_by_user',
        'ColdSide':'left_when_facing_hygiene_shower',
        'ViewingDirection':'positive_X_from_toilet; viewer_right_is_negative_Y',
        'PairAxisFromWallBMm':450,'ProposedInletCentresMm':150,
        'ProposedAxisAboveFinishedFloorMm':700,'HeightStatus':'ergonomic_proposal_not_universal_norm',
        'HeightBasis':'Oras_recommends_comfortable_reach; 700mm_is_project_choice_for_seated_use',
        'HeightSource':'https://stories.oras.com/en/things-you-need-to-know-about-oras-bidetta-questions-and-answers',
        'ColdOutletGlobalId':coordinates['cold']['global_id'],'HotOutletGlobalId':coordinates['hot']['global_id'],
        'MixerCompatibility':'standard_GROHE_hot_left_conflicts_with_requested_hot_right; reverse_supply_solution_pending',
        'ReferenceMixer':'GROHE Grohtherm 800 34558000 preview_only',
        'FinalMixerAndReverseCartridgeStatus':'unselected; do_not_claim_standard_thermostat_compatible',
        'SupplyRoutes':'two_vertical_descents_to_XPS_top_requested_by_user; floor_routes_unset',
        'SupplyBottomAboveRoughScreedMm':round(bottom*1000),
        'ProposedPipeChaseWidthMm':35,'ProposedPipeChaseDepthMm':25,
        'ProposedOutletPocketWidthMm':60,'ProposedOutletPocketHeightMm':80,'ProposedOutletPocketDepthMm':30,
        'RecessStatus':'user_requested_recesses_modeled_in_partition_and_AAC_parts; XPS_uncut',
        'RecessDesignStatus':'candidate_dimensions; AAC_and_opposite_face_coordination_pending'})
    from hygiene_chase_geometry import build as build_chases
    recesses=build_chases(model,partition,scene,x,
        {'cold':center+.075,'hot':center-.075},z,bottom,offset,context)
    assert coordinates['hot']['scene_mm'][1]<coordinates['cold']['scene_mm'][1]
    assert abs((coordinates['hot']['scene_mm'][1]+coordinates['cold']['scene_mm'][1])/2000-center)<1e-6
    assert abs(coordinates['cold']['scene_mm'][1]-coordinates['hot']['scene_mm'][1]-150)<.01
    assert original_ids <= {o.GlobalId for o in model.by_type('IfcProduct')}
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    result={'height_aff_mm':700,'inlet_centres_mm':150,'pair_from_wall_B_mm':450,
            'hot_viewer_side':'right','cold_viewer_side':'left','coordinates':coordinates,
            'validation_errors':len(logger.statements),'original_product_ids_preserved':True,
            'full_supply_routes_created':False,'vertical_descents_to_XPS':True,
            'pipe_bottom_above_rough_screed_mm':round(bottom*1000),'recesses':recesses,
            'standard_mixer_compatibility':'reverse_supply_solution_pending'}
    (project/'exports/hygiene_water_outlets.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
