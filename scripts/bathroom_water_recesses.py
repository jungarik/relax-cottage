"""Coordinate regular shower supply recesses and the toilet cold-water wall branch."""
from pathlib import Path
import importlib,json
import bpy
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets


def build(project):
    project=Path(project)
    import bathroom_hygiene_water as supplies
    import hygiene_chase_geometry as chases
    import toilet_water_chase_geometry as toilet
    for module in (chases,supplies,toilet):importlib.reload(module)
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    ids={o.GlobalId for o in model.by_type('IfcProduct')}
    scene=bpy.data.scenes['Bathroom - rough survey']
    toilet_report=toilet.build(model,scene)
    shower_report=supplies.build(project,side='shower',model=model,save=False)
    partition=next(o for o in model.by_type('IfcWall') if o.Name=='Bathroom shower partition')
    targets=[scene.objects['Rough shower partition']]+[o for o in scene.objects if o.name.startswith('AAC P')]
    # Actual YZ-overlap of opposing cutter envelopes determines remaining masonry.
    from mathutils import Vector
    boxes={}
    for prefix in ('Hygiene','Shower'):
        boxes[prefix]=[]
        for o in bpy.data.collections[prefix+' supply recess cutters - proposed'].objects:
            points=[o.matrix_world@Vector(v) for v in o.bound_box]
            boxes[prefix].append([(min(p[i] for p in points),max(p[i] for p in points)) for i in range(3)])
    gaps=[]
    for a in boxes['Hygiene']:
        for b in boxes['Shower']:
            if all(min(a[i][1],b[i][1])>max(a[i][0],b[i][0])+1e-6 for i in (1,2)):
                gaps.append((b[0][0]-a[0][1])*1000)
    assert gaps and min(gaps)>0
    props=get_psets(partition)['Bathroom_ShowerWaterOutlets']
    pset.edit_pset(model,pset=model.by_id(props['id']),properties={
        'OpposingRecessMinRemainingMm':round(min(gaps),3),
        'OpposingRecessCheck':'geometric_only; not_structural_approval'})
    fixtures=get_psets(partition)['Bathroom_ShowerFixtures']
    pset.edit_pset(model,pset=model.by_id(fixtures['id']),properties={
        'ShowerSideProposedAxisAboveFinishedFloorMm':1150,
        'ToiletSideProposedAxisAboveFinishedFloorMm':700,
        'SupplyOrder':'hot_on_viewer_right_both_faces; reverse_supply_thermostat_solution_pending',
        'MountingStatus':'outlets_and_recesses_modeled; final_hardware_and_waterproofing_pending'})
    assert ids<={o.GlobalId for o in model.by_type('IfcProduct')}
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    shower_report['validation_errors']=len(logger.statements)
    (project/'exports/shower_water_outlets.json').write_text(json.dumps(shower_report,indent=2),encoding='utf-8')
    result={'validation_errors':len(logger.statements),'toilet_recesses':toilet_report,
        'shower_height_aff_mm':1150,'shower_pipe_bottom_above_rough_screed_mm':50,
        'opposing_recess_min_remaining_mm':round(min(gaps),3),
        'original_product_ids_preserved':True,'XPS_cut':False,
        'structural_approval':'not_claimed; candidate_recess_dimensions'}
    (project/'exports/water_recesses_validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
