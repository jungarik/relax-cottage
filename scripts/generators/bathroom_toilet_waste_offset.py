"""Separate DN110 toilet offset components; candidate geometry, not a fitted toilet adapter."""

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
import json
import math
import bpy
import numpy as np
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.api import root, spatial, geometry, pset, system, type as ifc_type
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.system import get_ports


def build(project):
    project = Path(project)
    import two_scene_workspace, house_scene_views
    import pipe_socket_geometry as sg
    import fitting_catalog as fc
    from room_coordination import bathroom_offset
    two_scene_workspace.restore_sources(project)
    model = ifcopenshell.open(str(project / 'models/house.ifc'))
    original_ids = {e.GlobalId for e in model.by_type('IfcProduct')}
    room = next(e for e in model.by_type('IfcSpace') if e.Name == 'Bathroom')
    props = get_psets(room)
    survey = props['Bathroom_ConstructionSurvey']
    layout = props['Bathroom_LayoutRevision']
    frame = bathroom_offset(room)
    right = props['Bathroom_SurveySceneFrame']['FixedWallDSceneXMm'] / 1000
    width = survey['WallCToDAtBMm'] / 1000
    left = right - width
    edge = left + layout['CountertopLengthMm'] / 1000
    partition = right - layout['PartitionOutsideFromDMm'] / 1000
    target_x = (edge + partition) / 2
    source_x = right - survey['ToiletWasteOutletAxisFromBathroomWallDMm'] / 1000
    y = survey['WallAToBFromProjectionToBoilerRoomMm'] / 1000 - survey['ToiletWasteOutletAxisFromWallBMm'] / 1000
    dn = survey['ToiletWasteOutletDiameterMm']
    assert dn == 110 and abs((right-target_x)*1000-layout['ToiletAxisFromDMm']) < 1e-6
    profile_group = next(e for e in model.by_type('IfcGroup') if e.Name == 'Waste pipe socket profiles - user drawing')
    profile = get_psets(profile_group)['UserSocketProfile_DN110']
    # Native manufacturer near-right-angle bends, not bodies fitted to a target offset.
    evidence = json.loads((project/'exports/fittings/175140_axis_evidence.json').read_text())
    native = json.loads((project/'exports/fittings/175140_mesh.json').read_text())
    leg = evidence['plain_leg_mm']
    socket_length = profile['SocketAxialLengthMm']/1000
    fitting_engagement = evidence['chosen_insertion_mm']/1000
    assert fitting_engagement*1000 <= evidence['maximum_nonoverlap_insertion_interval_mm'][0]
    angle = math.radians(evidence['angle_deg'])
    down = np.array([0., 0., -1.])
    horizontal = np.array([math.sin(angle), 0., -math.cos(angle)])
    # User allows the existing head to move vertically, with its thick collar wholly above screed.
    # Saved profile collar ends at 0.25*T below the upward mouth; 0.5 mm is a display clearance.
    collar_clearance = .0005
    floor_mouth_height = socket_length*.25+collar_clearance
    floor_mouth = np.array([source_x, y, floor_mouth_height])
    rlow = np.array([[-1.,0.,0.],[0.,0.,1.],[0.,1.,0.]])
    native_mouth = np.array(evidence['socket_mouth_native_mm'])/1000
    low_tip = floor_mouth+down*fitting_engagement
    low_mouth = rlow@native_mouth+low_tip
    upper_tip = low_mouth+horizontal*fitting_engagement
    ymap = -horizontal
    xmap = (np.array([0.,0.,1.])-math.cos(angle)*ymap)/math.sin(angle)
    rhigh = np.column_stack([xmap,ymap,np.cross(xmap,ymap)])
    upper_mouth = rhigh@native_mouth+upper_tip
    vertices = np.array(native['vertices'])/1000
    lv = [tuple(v) for v in vertices@rlow.T+low_tip]; lf = native['faces']
    uv = [tuple(v) for v in vertices@rhigh.T+upper_tip]; uf = native['faces']
    lower = {'PlainTip':low_tip.tolist(),'SocketMouth':low_mouth.tolist()}
    upper = {'PlainTip':upper_tip.tolist(),'SocketMouth':upper_mouth.tolist()}
    midpoint_x = target_x
    target_x = upper_mouth[0]
    assert np.linalg.norm(np.array(upper['PlainTip'])-(np.array(lower['SocketMouth'])+horizontal*fitting_engagement)) < 1e-9
    stations = sg.socket_stations(dn, profile)
    # Existing head is unmeasured. Candidate bore clearance accommodates the native
    # STEP plain barrel OD110.3; preserve measured/saved outer head envelope.
    stations = [(t,outer,max(bore,.05525) if t < socket_length else bore) for t,outer,bore in stations]
    fv, ff = sg._mesh([(floor_mouth+down*t, down, outer, bore) for t, outer, bore in stations])
    col = bpy.data.collections.get('Toilet DN110 offset - proposed') or bpy.data.collections.new('Toilet DN110 offset - proposed')
    for name in ('Bathroom - rough survey', 'Bathroom - finish design'):
        scene = bpy.data.scenes[name]
        if col.name not in scene.collection.children:
            scene.collection.children.link(col)
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    context = next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier == 'Body')
    material = bpy.data.materials['Shower drainage schematic']

    def record(product, name, values):
        old = get_psets(product).get(name)
        data = model.by_id(old['id']) if old else pset.add_pset(model, product=product, name=name)
        pset.edit_pset(model, pset=data, properties=values)

    products = []
    def component(name, vertices, faces, kind, predefined, extra):
        item = next((e for e in model.by_type(kind) if e.Name == name), None)
        if item is None and '87.5 offset bend' in name:
            item = next((e for e in model.by_type(kind) if e.Name == name.replace('87.5 offset bend', '90 offset bend')), None)
            if item:
                item.Name = name
        if item is None and name == 'Bathroom toilet existing DN110 floor socket - collar above rough screed':
            item = next((e for e in model.by_type(kind) if e.Name == 'Bathroom toilet existing DN110 floor socket - flush rough screed'), None)
            if item:
                item.Name = name
        if item is None:
            item = root.create_entity(model, ifc_class=kind, name=name, predefined_type=predefined)
            spatial.assign_container(model, products=[item], relating_structure=room)
        if item.Representation:
            for rep in list(item.Representation.Representations):
                geometry.unassign_representation(model, product=item, representation=rep)
                geometry.remove_representation(model, representation=rep)
        data = bpy.data.meshes.new(name)
        data.from_pydata(vertices, [], faces)
        data.update()
        obj = bpy.data.objects.new(name, data)
        col.objects.link(obj)
        data.materials.append(material)
        obj['IFC GlobalId'] = item.GlobalId
        obj['EngineeringRoom'] = 'Bathroom'
        obj['EngineeringCategory'] = 'Services'
        obj['Status'] = 'candidate_geometry; final_toilet_adapter_pending'
        obj.show_in_front = False
        rep = geometry.add_mesh_representation(model, context=context,
            vertices=[[tuple(np.array(v)+frame) for v in vertices]], faces=[faces])
        geometry.assign_representation(model, product=item, representation=rep)
        geometry.edit_object_placement(model, product=item, matrix=np.eye(4), is_si=True)
        record(item, 'ToiletWasteOffset', {
            'NominalODMm':dn, 'HeightDatum':'top_of_rough_screed',
            'Status':'manufacturer_geometry_candidate; final_connection_pending',
            'SocketProfile':'native_175140_for_bends; saved_UserSocketProfile_DN110_for_existing_head',
            'GeometryBasis':'175140_manufacturer_STEP_tessellation; existing_head_illustrative',
            'DimensionSourceRequirement':'manufacturer175140_PDF_and_STEP_saved; sockets_native_for_bends',
            'JointStatus':'geometric_engagement_only; actual_products_and_insertion_instructions_pending',
            **extra})
        products.append(item)
        return item

    floor = component('Bathroom toilet existing DN110 floor socket - collar above rough screed', fv, ff,
        'IfcPipeSegment', 'USERDEFINED', {'MouthAboveRoughScreedMm':floor_mouth_height*1000,
        'PositionStatus':'surveyed_plan; adjustable_head_height_confirmed_by_user',
        'CollarBottomAboveRoughScreedMm':collar_clearance*1000,
        'HeightRequirement':'thickest_socket_collar_wholly_above_rough_screed; plain_body_may_extend_below',
        'ClearanceStatus':'0.5mm_geometric_display_allowance_not_installation_tolerance',
        'UndergroundRouteStatus':'unknown; represented_head_profile_only_not_surveyed_pipe_length',
        'HeadProfileStatus':'candidate_profile_not_measured_existing_socket',
        'AxisFromWallDMm':1700, 'AxisFromWallBMm':80})
    low = component('Bathroom toilet DN110 lower87.5 offset bend - candidate', lv, lf,
        'IfcPipeFitting', 'BEND', {'AngleDegrees':87.5, 'TableReferenceOnly':None,
        'BodySelectionStatus':'manufacturer175140_candidate_not_final_selection',
        'IllustrativeBodyRadiusMm':None, 'ReferenceArticle':'175140',
        'SocketAxialLengthMm':63, 'SocketMaxODMm':127.6, 'PlainLegMm':63,
        'PlainLegEngagementMm':fitting_engagement*1000})
    high = component('Bathroom toilet DN110 upper87.5 offset bend - candidate', uv, uf,
        'IfcPipeFitting', 'BEND', {'AngleDegrees':87.5, 'TableReferenceOnly':None,
        'BodySelectionStatus':'manufacturer175140_candidate_not_final_selection',
        'IllustrativeBodyRadiusMm':None, 'ReferenceArticle':'175140',
        'SocketAxialLengthMm':63, 'SocketMaxODMm':127.6, 'PlainLegMm':63,
        'PlainLegEngagementMm':fitting_engagement*1000,
        'OpenSocketMouthAboveRoughScreedMm':upper['SocketMouth'][2]*1000})
    # Distinct ports make the component connections explicit; do not claim a connection to the toilet.
    def port(product, label, point, flow):
        name = product.Name+' / '+label
        existing = list(get_ports(product))
        item = next((e for e in existing if e.Name and e.Name.endswith(' / '+label)), None)
        if item is None:
            item = system.add_port(model, element=product)
        item.Name = name
        item.FlowDirection = flow
        item.PredefinedType = 'PIPE'
        matrix = np.eye(4); matrix[:3,3] = np.array(point)+frame
        geometry.edit_object_placement(model, product=item, matrix=matrix, is_si=True)
        return item
    floor_port = port(floor, 'inlet at screed', floor_mouth, 'SINK')
    low_out = port(low, 'plain outlet', lower['PlainTip'], 'SOURCE')
    low_in = port(low, 'socket inlet', lower['SocketMouth'], 'SINK')
    high_out = port(high, 'plain outlet', upper['PlainTip'], 'SOURCE')
    port(high, 'open socket inlet; toilet adapter pending', upper['SocketMouth'], 'SINK')
    retired_link = next((e for e in model.by_type('IfcPipeSegment') if e.Name == 'Bathroom toilet DN110 diagonal socket pipe - candidate'), None)
    if retired_link:
        for old_port in get_ports(retired_link):
            system.disconnect_port(model, port=old_port)
        if retired_link.Representation:
            for rep in list(retired_link.Representation.Representations):
                geometry.unassign_representation(model, product=retired_link, representation=rep)
                geometry.remove_representation(model, representation=rep)
        record(retired_link, 'ToiletWasteOffset', {'Status':'retired_disconnected_no_geometry; direct_two90_pair_requested_by_user'})
    for a,b in ((low_out,floor_port), (high_out,low_in)):
        if not any(rel.RelatingPort == a and rel.RelatedPort == b for rel in model.by_type('IfcRelConnectsPorts')):
            system.connect_port(model, port1=a, port2=b)
    record(room, 'Bathroom_ToiletWasteOffset', {
        'DiameterMm':dn, 'ExistingSocketMouthAboveRoughScreedMm':floor_mouth_height*1000,
        'ExistingSocketCollarBottomAboveRoughScreedMm':collar_clearance*1000,
        'ExistingSocketHeightRequirement':'adjustable; thickest_collar_above_rough_screed_confirmed_by_user',
        'ExistingAxisFromWallDMm':1700, 'TargetAxisFromWallDMm':(right-target_x)*1000,
        'LateralOffsetMm':(source_x-target_x)*1000, 'TargetAxisFromWallBMm':80,
        'TargetReference':'derived_from_direct_native175140_pair; midpoint_not_required',
        'RequiredLateralOffsetMm':None,
        'DimensionSourceRequirement':'manufacturer175140_PDF_and_STEP_saved',
        'OffsetVerificationStatus':'direct_manufacturer_CAD_pair; intersection_audit_saved; installation_pending',
        'MidpointDifferenceMm':(target_x-midpoint_x)*1000,
        'BendCount':2, 'ProposedBendAngleDegrees':87.5, 'IntermediatePipeRequired':False, 'DirectSocketEngagementMm':fitting_engagement*1000,
        'OpenSocketMouthAboveRoughScreedMm':upper['SocketMouth'][2]*1000,
        'ToiletConnectionStatus':'open_assembly_end; actual_toilet_adapter_and_height_fit_unresolved',
        'FloorBuildUpStatus':'direct_two90_candidate_rises_above120mm_finished_floor; not_concealed_in_floor',
        'FloorSocketGlobalId':floor.GlobalId, 'LowerBendGlobalId':low.GlobalId,
        'LinkPipeGlobalId':None, 'RetiredLinkPipeGlobalId':retired_link.GlobalId if retired_link else None, 'UpperBendGlobalId':high.GlobalId,
        'WallAndXPSCut':False})
    record(room, 'Bathroom_WasteOutletDesign', {
        'AppliesTo':'legacy400mm_display_for_other_outlets_only; toilet_overridden_by_Bathroom_ToiletWasteOffset'})
    # Replace the old +400 mm toilet display only; keep the source assets as retired references.
    for name in ('Waste outlet Ø110 - design outlet', 'Ø110 schematic riser', 'Toilet waste annotation leader'):
        obj = bpy.data.objects.get(name)
        if obj:
            obj['Status'] = 'superseded_by_separate_DN110_flush_socket_and_offset'
            obj.hide_render = True
            for scene in bpy.data.scenes:
                if obj.name in scene.view_layers[0].objects:
                    obj.hide_set(True, view_layer=scene.view_layers[0])
    for obj in bpy.data.objects:
        if obj.type == 'FONT' and not obj.get('SceneViewSource') and obj.data.body.startswith(('Waste outlet tops:', 'Other waste outlet tops:')):
            obj.data.body = 'Other waste outlet tops: +400 mm; toilet socket collar above rough screed'
    assert abs(max(v[2] for v in fv)-floor_mouth_height) < 1e-10
    assert floor_mouth_height-socket_length*.25 > 0
    assert np.linalg.norm(np.array(lower['PlainTip'])-(floor_mouth+down*fitting_engagement)) < 1e-10
    assert abs(upper['SocketMouth'][0]-target_x) < 1e-10
    assert edge < target_x < partition
    assert original_ids <= {e.GlobalId for e in model.by_type('IfcProduct')}
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, logger)
    assert not logger.statements, logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    result = {'diameter_mm':dn, 'offset_mm':round((source_x-target_x)*1000,3),
        'axis_from_D_mm':round((right-target_x)*1000,3), 'axis_from_B_mm':80,
        'floor_socket_mouth_above_rough_screed_mm':round(floor_mouth_height*1000,3),
        'floor_socket_collar_bottom_above_rough_screed_mm':collar_clearance*1000,
        'upper_socket_mouth_above_rough_screed_mm':round(upper['SocketMouth'][2]*1000,3),
        'candidate_bends_degrees':[87.5,87.5], 'intermediate_pipe':False, 'material':material.name,
        'minimum_geometric_offset_interval_mm':evidence['minimum_offset_interval_mm'],
        'midpoint_difference_mm':round((target_x-midpoint_x)*1000,3),
        'geometry_source':'native175140_STEP; existing_head_illustrative',
        'required_offset_mm':None,
        'independent_products':{e.Name:e.GlobalId for e in products},
        'validation_errors':len(logger.statements), 'original_product_ids_preserved':True,
        'toilet_adapter_fit':'unresolved; open_socket_above_finished_floor; no_final_connection_claimed',
        'wall_and_XPS_cuts':False,
        'engagement_mm':{'fitting_plain_leg':fitting_engagement*1000,'direct_bend_to_bend':fitting_engagement*1000}}
    (project/'exports/toilet_waste_offset.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    house_scene_views.build(project)
    return result
