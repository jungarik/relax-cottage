"""Rigid kitchen Z coordination using measured yard-aperture bottoms (bathroom is fixed)."""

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
import json, hashlib
import bpy
import numpy as np
import ifcopenshell, ifcopenshell.validate
from ifcopenshell.api import geometry, pset
from ifcopenshell.util.element import get_psets, get_container
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector


def build(project):
    project = Path(project)
    import two_scene_workspace, house_scene_views
    from room_coordination import bathroom_offset, kitchen_z
    two_scene_workspace.restore_sources(project)
    model = ifcopenshell.open(str(project/'models/house.ifc'))
    kitchen = next(e for e in model.by_type('IfcSpace') if e.Name == 'Kitchen')
    bathroom = next(e for e in model.by_type('IfcSpace') if e.Name == 'Bathroom')
    original_ids = {e.GlobalId for e in model.by_type('IfcProduct')}
    original_kitchen_survey = get_psets(kitchen)['Kitchen_ConstructionSurvey'].copy()
    original_openings = get_psets(kitchen)['Kitchen_OpeningMeasurements'].copy()
    bath_frame = bathroom_offset(bathroom)
    bathroom_bottom_mm = 75.
    kitchen_bottom_mm = original_openings['DoorBottomAboveRoughScreedMm']
    common_bottom_mm = bath_frame[2]*1000 + bathroom_bottom_mm
    new_floor_mm = common_bottom_mm-kitchen_bottom_mm
    delta_mm = new_floor_mm-kitchen_z(kitchen)*1000

    def record(e, name, values):
        old = get_psets(e).get(name)
        group = model.by_id(old['id']) if old else pset.add_pset(model, product=e, name=name)
        pset.edit_pset(model, pset=group, properties=values)

    members = {kitchen}
    for e in model.by_type('IfcProduct'):
        if get_container(e) == kitchen or e.is_a('IfcWall') and e.Name in ('A','B','C','D'):
            members.add(e)
    queue = list(members)
    while queue:
        e = queue.pop(); children = []
        for rel in getattr(e, 'IsDecomposedBy', ()): children.extend(rel.RelatedObjects)
        for rel in getattr(e, 'IsNestedBy', ()): children.extend(rel.RelatedObjects)
        for rel in getattr(e, 'HasOpenings', ()): children.append(rel.RelatedOpeningElement)
        for rel in getattr(e, 'HasFillings', ()): children.append(rel.RelatedBuildingElement)
        for child in children:
            if child.is_a('IfcProduct') and child not in members:
                members.add(child); queue.append(child)
    before = {e:get_local_placement(e.ObjectPlacement).copy() for e in model.by_type('IfcProduct') if e.ObjectPlacement}
    def shape_signature(e):
        return hashlib.sha256('\n'.join(x.to_string() for x in model.traverse(e.Representation)).encode()).hexdigest() if e.Representation else None
    signatures = {e:shape_signature(e) for e in members}
    # Hosts first, then dependent openings/fillings: placement API may propagate
    # a host move to its features, so restore each child's captured target last.
    def rank(e):
        if e.is_a('IfcSpace'): return 0
        if e.is_a('IfcWall'): return 1
        if e.is_a('IfcOpeningElement'): return 2
        if e.is_a('IfcDoor') or e.is_a('IfcWindow'): return 3
        return 4
    for e in sorted(members, key=rank):
        if e not in before: continue
        matrix = before[e].copy(); matrix[2,3] += delta_mm
        geometry.edit_object_placement(model, product=e, matrix=matrix, is_si=False)
    record(kitchen, 'Kitchen_CoordinationFrame', {
        'RoughScreedProjectZMm':new_floor_mm,
        'VerticalReference':'bathroom_yard_rough_aperture_bottom; user_directed_alignment',
        'LocalSurveyAndInternalOffsetsUnchanged':True})
    record(kitchen, 'Kitchen_VerticalCoordination', {
        'BathroomBottomAboveRoughScreedMm':75, 'KitchenBottomAboveRoughScreedMm':170,
        'CommonDoorBottomProjectZMm':common_bottom_mm,
        'KitchenRoughScreedProjectZMm':new_floor_mm,
        'BathroomRoughScreedProjectZMm':bath_frame[2]*1000,
        'KitchenMinusBathroomRoughFloorMm':new_floor_mm-bath_frame[2]*1000,
        'Method':'rigid_translation_of_entire_kitchen; dimensions_preserved',
        'Status':'user_directed_coordination_from_measured_aperture_offsets; not_independent_site_levelling'})
    record(bathroom, 'Bathroom_ConstructionSurvey', {
        'WallAYardEntranceBottomAboveRoughScreedMm':75,
        'WallAYardEntranceDerivedRoughHeightMm':get_psets(bathroom)['Bathroom_ConstructionSurvey']['WallAYardEntranceHeadAboveRoughScreedMm']-75})
    record(bathroom, 'Bathroom_YardDoorOpeningDesign', {'BottomAboveRoughScreedMm':75})

    # All existing kitchen source objects move, not the generated view copies.
    names = {o['SceneViewSource'] for o in bpy.data.objects if o.get('SceneViewRoom') == 'Kitchen' and o.get('SceneViewSource')}
    sources = {bpy.data.objects[n] for n in names if n in bpy.data.objects}
    for sn in ('Kitchen','Kitchen - rough survey'):
        sources.update(bpy.data.scenes[sn].objects)
    guids = {e.GlobalId for e in members}
    for o in bpy.data.objects:
        if o.get('SceneViewSource') or o.get('SceneViewRoot'): continue
        guid = o.get('IFC GlobalId') or o.get('IFC_GlobalId') or o.get('IFC_SourceGlobalId')
        if guid in guids or o.get('EngineeringRoom') == 'Kitchen': sources.add(o)
    sources = {o for o in sources if o.type in ('MESH','CURVE','FONT') and not o.get('SceneViewSource') and not o.get('SceneViewRoot')}
    source_before = {o:o.matrix_world.copy() for o in sources}
    for o, matrix in source_before.items():
        target = matrix.copy(); target.translation.z += delta_mm/1000
        o.matrix_world = target
    bpy.context.view_layer.update()
    for o, matrix in source_before.items():
        expected = np.array(matrix); expected[2,3] += delta_mm/1000
        assert np.max(np.abs(np.array(o.matrix_world)-expected)) < 1e-6, o.name

    # Correct only the bathroom aperture's newly measured bottom. Its established
    # jambs and head stay fixed. No threshold material or construction is invented.
    outline = bpy.data.objects['Yard rough doorway - design outline']
    for spline in outline.data.splines:
        for pt in spline.points:
            if pt.co.z < .1: pt.co.z = bathroom_bottom_mm/1000
    raw = [outline.matrix_world@Vector(pt.co[:3]) for spline in outline.data.splines for pt in spline.points]
    lower_x, upper_x = min(v.x for v in raw), max(v.x for v in raw)
    head = max(v.z for v in raw)
    opening = model.by_guid('30JMZ4UHX4NPNMhpUnzBSS')
    solid = opening.Representation.Representations[0].Items[0]
    assert solid.is_a('IfcExtrudedAreaSolid')
    # Synchronize the obsolete bootstrap void to the already accepted designed
    # jamb/head coordinates and the new75mm survey; retain the opening identity.
    width_mm = round((upper_x-lower_x)*1000)
    thickness_mm = get_psets(bathroom)['Bathroom_WallAConstruction']['MasonryThicknessMm']
    solid.SweptArea.OuterCurve.Points.CoordList = [(0.,0.),(float(width_mm),0.),(float(width_mm),float(thickness_mm+2)),(0.,float(thickness_mm+2)),(0.,0.)]
    solid.Depth = round(head*1000)-bathroom_bottom_mm
    matrix = before[opening].copy()
    matrix[:3,3] = [(lower_x+bath_frame[0])*1000, (min(v.y for v in raw)+bath_frame[1])*1000-thickness_mm-1, common_bottom_mm]
    geometry.edit_object_placement(model, product=opening, matrix=matrix, is_si=False)
    record(opening,'Bathroom_RoughOpeningCoordination', {
        'BottomAboveRoughScreedMm':75, 'BottomProjectZMm':common_bottom_mm,
        'MeasuredRoughHeadAboveScreedMm':2167,
        'DesignedHeadAboveScreedMm':round(head*1000),
        'DesignedWidthMm':width_mm,
        'ThresholdConstruction':'unselected; bottom_reference_only',
        'BootstrapVoidStatus':'superseded_by_saved_designed_jambs_head_and_measured_bottom'})
    door = model.by_guid('1MxAIAvQnRHwEZYB1EYDRI')
    assert abs(get_local_placement(door.ObjectPlacement)[2,3]-common_bottom_mm) < 1e-6
    assert abs(get_local_placement(opening.ObjectPlacement)[2,3]-common_bottom_mm) < 1e-6
    for e, old in before.items():
        expected = old.copy()
        if e in members: expected[2,3] += delta_mm
        if e != opening:
            assert np.max(np.abs(get_local_placement(e.ObjectPlacement)-expected)) < 1e-6, e.Name
    assert all(shape_signature(e) == sig for e,sig in signatures.items())
    assert get_psets(kitchen)['Kitchen_OpeningMeasurements'] == original_openings
    assert get_psets(kitchen)['Kitchen_ConstructionSurvey'] == original_kitchen_survey
    assert original_ids == {e.GlobalId for e in model.by_type('IfcProduct')}
    logger = ifcopenshell.validate.json_logger(); ifcopenshell.validate.validate(model, logger)
    assert not logger.statements, logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    report = {'kitchen_translation_z_mm':delta_mm, 'kitchen_rough_floor_project_z_mm':new_floor_mm,
        'bathroom_rough_floor_project_z_mm':bath_frame[2]*1000,
        'common_door_bottom_project_z_mm':common_bottom_mm,
        'kitchen_minus_bathroom_rough_floor_mm':-95,
        'kitchen_aperture_bottom_above_rough_floor_mm':170,
        'bathroom_aperture_bottom_above_rough_floor_mm':75,
        'kitchen_shapes_and_survey_dimensions_unchanged':True,
        'all_product_ids_preserved':True, 'bathroom_boiler_services_not_moved':True,
        'source_objects_translated':sorted(o.name for o in sources), 'schema_errors':0,
        'bathroom_void':'legacy_bootstrap_void_synchronized_to_preexisting_design_jambs_head_and_new_bottom; threshold_construction_unset'}
    (project/'exports/kitchen_door_level_alignment.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    house_scene_views.build(project)
    assert len(bpy.data.scenes) == 2
    return report
