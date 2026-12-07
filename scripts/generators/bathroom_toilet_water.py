"""Basin cold-water tee and toilet outlet study; dimensions are proposals, not rough-in instructions."""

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
import numpy as np
from mathutils import Vector, Matrix
from ifcopenshell.api import root, spatial, geometry, pset
from ifcopenshell.util.element import get_psets


def build(project):
    project = Path(project)
    model = ifcopenshell.open(str(project / 'models/house.ifc'))
    original_ids = {o.GlobalId for o in model.by_type('IfcProduct')}
    room = next(o for o in model.by_type('IfcSpace') if o.Name == 'Bathroom')
    from room_coordination import bathroom_offset
    frame=bathroom_offset(room)
    records = get_psets(room)
    assert records['Bathroom_RoughFloorXPSRequirements']['FinishedTileTopAboveRoughScreedMm'] == 120
    source = bpy.data.collections['Basin hot and cold PEX - proposed']
    scene = bpy.data.scenes['Bathroom - rough survey']
    name = 'Toilet cold water from basin - proposed'
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    blue = bpy.data.materials['Water inlet · cold water']
    brass = bpy.data.materials['Water inlet · brass']
    context = next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier == 'Body')
    cold = records['Bathroom_BasinWaterConnections']
    # Same rough-survey transform as bathroom_basin_water.py; reject stale source positions.
    right=records.get('Bathroom_SurveySceneFrame',{}).get('FixedWallDSceneXMm',3879)/1000
    left=right-records['Bathroom_ConstructionSurvey']['WallCToDAtBMm']/1000
    x = left + cold['ProposedColdAxisFromBoilerWallMm'] / 1000
    wall = 2.139
    y = wall + cold['ProposedPipeAxisBehindRoughWallMm'] / 1000
    ff = .120
    toilet_axis = bpy.data.objects['PARVA 020 K27-004 visible cistern envelope']
    bounds = [toilet_axis.matrix_world @ Vector(v) for v in toilet_axis.bound_box]
    tx = (min(v.x for v in bounds) + max(v.x for v in bounds)) / 2
    if records.get('Bathroom_LayoutRevision'):
        tx=right-records['Bathroom_LayoutRevision']['ToiletAxisFromDMm']/1000
    outlet_x = tx - .250
    outlet_z = ff + .300
    tee_z = outlet_z  # user requested straight branch at the outlet level
    assert outlet_x - x > .025 + .052
    original = bpy.data.objects['Basin cold · PEX16 proposed descent']
    assert abs(original.data.splines[0].points[0].co.x - x) < 1e-5

    def record(product, title, values):
        old = get_psets(product).get(title)
        target = model.by_id(old['id']) if old else pset.add_pset(model, product=product, name=title)
        pset.edit_pset(model, pset=target, properties=values)

    def product(kind, title):
        obj = next((o for o in model.by_type(kind) if o.Name == title), None)
        if obj is None:
            obj = root.create_entity(model, ifc_class=kind, name=title)
            spatial.assign_container(model, products=[obj], relating_structure=room)
        if obj.Representation:
            for old in list(obj.Representation.Representations):
                geometry.unassign_representation(model, product=obj, representation=old)
                geometry.remove_representation(model, representation=old)
        return obj

    def local(p):
        return tuple(float((p[i]+frame[i])*1000) for i in range(3))

    def pipe(title, points, existing=None):
        obj = existing
        if obj is None:
            curve = bpy.data.curves.new(title, 'CURVE')
            curve.dimensions = '3D'; curve.bevel_depth = .008; curve.bevel_resolution = 4
            obj = bpy.data.objects.new(title, curve); collection.objects.link(obj)
            curve.materials.append(blue)
        obj.data.splines.clear()
        spline = obj.data.splines.new('POLY'); spline.points.add(len(points)-1)
        for p, xyz in zip(spline.points, points):
            p.co = (*xyz, 1)
        title_ifc = 'Bathroom basin cold PEX descent - candidate' if existing else title
        item = product('IfcPipeSegment', title_ifc)
        directrix = model.create_entity('IfcPolyline', Points=[model.create_entity('IfcCartesianPoint', Coordinates=local(p)) for p in points])
        solid = model.create_entity('IfcSweptDiskSolid', Directrix=directrix, Radius=8., InnerRadius=5.8)
        rep = model.create_entity('IfcShapeRepresentation', ContextOfItems=context,
            RepresentationIdentifier='Body', RepresentationType='AdvancedSweptSolid', Items=[solid])
        geometry.assign_representation(model, product=item, representation=rep)
        geometry.edit_object_placement(model, product=item, matrix=np.eye(4), is_si=True)
        obj['IFC GlobalId'] = item.GlobalId
        record(item, 'ToiletWaterProposal', {'Status':'proposal_not_installation_specification',
            'Service':'cold_water', 'ProposedOuterDiameterMm':16,
            'WallThicknessStatus':'2.2_mm_display_candidate_only', 'RouteReference':'bathroom_rough_survey'})
        return item

    def meshes(item, parts):
        vertices=[]; faces=[]
        for part in parts:
            vertices.append([tuple(v/1000 for v in local(part.matrix_world @ p.co)) for p in part.data.vertices])
            faces.append([tuple(p.vertices) for p in part.data.polygons])
            part['IFC GlobalId']=item.GlobalId
        rep=geometry.add_mesh_representation(model, context=context, vertices=vertices, faces=faces)
        geometry.assign_representation(model, product=item, representation=rep)
        geometry.edit_object_placement(model, product=item, matrix=np.eye(4), is_si=True)

    def tube(title, a, b, outer=.012, inner=.006):
        a,b=Vector(a),Vector(b); direction=(b-a).normalized()
        u=direction.cross(Vector((0,1,0))).normalized(); v=direction.cross(u)
        verts=[]
        for center,rad in ((a,outer),(b,outer),(a,inner),(b,inner)):
            verts.extend([center+rad*(u*math.cos(i*math.tau/32)+v*math.sin(i*math.tau/32)) for i in range(32)])
        faces=[]
        for i in range(32):
            j=(i+1)%32
            faces.extend([(i,j,32+j,32+i),(64+i,96+i,96+j,64+j),
                          (i,64+i,64+j,j),(32+i,32+j,96+j,96+i)])
        data=bpy.data.meshes.new(title); data.from_pydata(verts,[],faces); data.update()
        obj=bpy.data.objects.new(title,data); collection.objects.link(obj); data.materials.append(brass)
        return obj

    lower=pipe('lower',[(x,y,.070),(x,y,tee_z-.025)],original)
    upper=pipe('Bathroom basin cold PEX above toilet tee - proposed',[(x,y,tee_z+.025),(x,y,.668)])
    tee=product('IfcPipeFitting','Bathroom basin cold tee to toilet - proposed')
    tee.PredefinedType='JUNCTION'
    parts=[tube('Toilet tee · schematic vertical bore',(x,y,tee_z-.025),(x,y,tee_z+.025)),
           tube('Toilet tee · schematic branch bore',(x,y,tee_z),(x+.025,y,tee_z))]
    meshes(tee,parts)
    record(tee,'ToiletWaterProposal',{'ConnectionRequirement':'tee_from_basin_cold_supply_confirmed_by_user',
        'Status':'schematic_envelope_not_selected_fitting','ProposedPortOuterDiameterMm':16,
        'ProposedCentreAboveFinishedFloorMm':300,'AccessRequirement':'no_service_cover_requested_by_user',
        'AccessStatus':'concealed_under_plaster_requested; permanent_joint_system_must_be_verified',
        'JointSelectionRequirement':'non_demountable_system_fitting_approved_for_concealment_by_manufacturer',
        'ConcealmentApprovalStatus':'pending_selected_pipe_fitting_instructions_and_pressure_test',
        'InScreed':False,'ExactFittingDimensionsStatus':'unset; 50_mm_envelope_is_illustrative'})
    points=[(x+.025,y,tee_z),(outlet_x-.052,y,outlet_z)]
    branch=pipe('Bathroom toilet PEX branch from basin cold tee - proposed',points)
    record(branch,'ToiletWaterProposal',{'ProposedBendRadiusMm':None,
        'BendRadiusBasis':None,'RouteShape':'straight_horizontal_confirmed_by_user',
        'Route':'wall_B_above_floor; no_water_pipe_crossings',
        'RecessApprovalStatus':'unapproved; wall_and_insulation_uncut'})
    elbow_parts=[]; valve_parts=[]
    for original in source.objects:
        suffix=original.name.removeprefix('Basin cold · ')
        fitting=suffix.startswith(('REHAU','RAUTITAN sleeve'))
        valve=suffix in ('G1/2 inlet','SCHELL 052120699 body','COMFORT handle open envelope','G3/8 upward outlet','rosette Ø54')
        if not (fitting or valve):
            continue
        obj=original.copy(); obj.data=original.data.copy(); obj.name='Toilet outlet · '+suffix
        collection.objects.link(obj)
        center=Vector((x,y,.720))
        transform=Matrix.Translation(Vector((outlet_x-x,0,outlet_z-.720)))
        if fitting:
            # Rotate the downward-facing inlet toward the basin (negative X).
            transform=transform @ Matrix.Translation(center) @ Matrix.Rotation(math.pi/2,4,'Y') @ Matrix.Translation(-center)
        obj.matrix_world=transform @ original.matrix_world
        (elbow_parts if fitting else valve_parts).append(obj)
    elbow=product('IfcPipeFitting','Bathroom toilet PEX wall elbow - candidate')
    elbow.PredefinedType='BEND'; meshes(elbow,elbow_parts)
    valve=product('IfcValve','Bathroom toilet dedicated angle stop - candidate')
    valve.PredefinedType='ISOLATING'; meshes(valve,valve_parts)
    for item in (elbow,valve):
        record(item,'ToiletWaterProposal',{'Status':'candidate_only; final_toilet_bottom_inlet_model_pending',
            'ProposedAxisAboveFinishedFloorMm':300,'ProposedOffsetTowardBasinFromToiletAxisMm':250,
            'SelectedAxisAboveFinishedFloorMm':None,'SelectedOffsetMm':None,
            'HoseAndTankThreadStatus':'unset; G3/8_valve_preview_requires_compatibility_check',
            'StopValveRequired':True})
    # IFC topology: lower supply -> tee -> basin or toilet branch -> outlet -> stop.
    for a,b in ((lower,tee),(tee,upper),(upper,next(o for o in model.by_type('IfcPipeFitting') if o.Name=='Bathroom basin cold PEX wall elbow - candidate')),
                (tee,branch),(branch,elbow),(elbow,valve)):
        if not any(rel.RelatingElement==a and rel.RelatedElement==b for rel in model.by_type('IfcRelConnectsElements')):
            model.create_entity('IfcRelConnectsElements',GlobalId=ifcopenshell.guid.new(),Name='Toilet water proposed connection',RelatingElement=a,RelatedElement=b)
    record(room,'Bathroom_ToiletWaterConnection',{
        'SupplyRequirement':'branch_from_basin_cold_pipe_using_tee_confirmed_by_user',
        'CisternInletRequirement':'bottom_connection_requested_by_user',
        'SourcePipeGlobalId':lower.GlobalId,'TeeGlobalId':tee.GlobalId,
        'BranchGlobalId':branch.GlobalId,'OutletGlobalId':elbow.GlobalId,'StopValveGlobalId':valve.GlobalId,
        'ProposedOutletAboveFinishedFloorMm':300,'ProposedOutletOffsetTowardBasinMm':250,
        'ProposedTeeAboveFinishedFloorMm':300,'SelectedMountingHeightMm':None,
        'TeeLevelRequirement':'same_level_as_toilet_wall_outlet_confirmed_by_user',
        'BranchShapeRequirement':'straight_no_pipe_bend_confirmed_by_user',
        'SelectedToiletModel':None,'SelectedHoseLengthMm':None,
        'Status':'layout_study_pending_selected_bottom_inlet_toilet',
        'ExistingPARVAPreview':'K27-004_current_manufacturer_lists_side_inlet; not_validated_for_bottom_inlet',
        'NoScreedJoints':True,'NoWaterPipeCrossings':True,
        'TeeAccess':'no_service_cover; plastered_in_wall_requested_by_user',
        'ConcealedJointSelection':'non_demountable_manufacturer_approved_system_pending',
        'ConcealmentApprovalStatus':'verify_selected_system_and_pressure_test_before_covering',
        'StructuralStatus':'no_wall_or_XPS_cut; horizontal_recess_requires_verification',
        'HydraulicStatus':'shared_16mm_candidate_supply_requires_simultaneous_basin_cistern_check',
        'OutletPlacementSource':'https://www.totousa.com/filemanager_uploads/product_assets/InstallationManual/0GU179_IM.pdf',
        'SourceInterpretation':'model_specific_stop_positions; proposed_300x250_is_not_manufacturer_dimension'})
    # Full route stays higher than finished floor, and to the toilet side of both basin supplies.
    assert min(p[2] for p in points)-.008 > ff
    assert min(p[0] for p in points) > x+.008
    assert len(points)==2 and points[0][1:]==points[1][1:]
    if get_psets(room).get('ToiletWaterChaseProposal'):
        from toilet_water_chase_geometry import build as build_chase
        build_chase(model,scene)
    assert original_ids <= {o.GlobalId for o in model.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger(); ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(project/'models/house.ifc'))
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    result={'validation_errors':len(log.statements),'outlet_aff_mm':300,'offset_toward_basin_mm':250,
        'tee_aff_mm':300,'branch_bend_radius_mm':None,'branch_shape':'straight_horizontal',
        'outlet_scene_x_mm':round(outlet_x*1000,3),
        'no_screed_joints':True,'no_water_pipe_crossings':True,'all_original_product_ids_preserved':True,
        'tee_access':'concealed_without_service_cover_requested_by_user',
        'concealed_joint_and_wall_recess':'selected_system_and_recess_verification_pending'}
    (project/'exports/toilet_water_proposal.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
