"""User revision: 600 + 800 + 38 countertop, 1260 outside shower width.

Retain survey observations, GlobalIds, existing product choices and AFF levels.
The rough-survey scene is the measured layout frame; historical coordinated
scenes retain their pre-existing survey-to-project reference transforms.
Run build() in the working Blender file.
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
import importlib
import json
import sys
import bpy
import numpy as np
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.api import geometry, pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector,Matrix


def build(project):
    project=Path(project)
    sys.path.insert(0,str(project/'scripts'))
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    ids={e.GlobalId for e in model.by_type('IfcProduct')}
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    records=get_psets(room)
    if records.get('Bathroom_LayoutRevision',{}).get('Revision')=='1400_plus38_shower1260':
        raise ValueError('Revision already applied; use the current IFC and generators for subsequent revisions')
    survey=records['Bathroom_ConstructionSurvey'].copy()
    req=records['Bathroom_FixtureRequirements']
    support=req['SupportPanelThicknessMm']
    assert support==38
    modules=1400
    length=modules+support
    outside=1260
    thickness=records['Bathroom_RoughShowerDesign']['PartitionThicknessMm']
    shower_clear=outside-thickness
    gap=survey['WallCToDAtBMm']-length-outside
    axis_d=outside+gap/2
    local_axis=survey['WallCToDAtAMm']/1000-axis_d/1000
    rough=bpy.data.scenes['Bathroom - rough survey']
    partition=rough.objects['Rough shower partition']
    def bounds(o):
        pts=[o.matrix_world@Vector(p) for p in o.bound_box]
        return [(min(p[i] for p in pts),max(p[i] for p in pts)) for i in range(3)]
    old_partition=bounds(partition)
    target_outer=survey['WallCToDAtAMm']/1000-outside/1000
    partition_dx=target_outer-old_partition[0][0]
    cistern=rough.objects['PARVA 020 K27-004 visible cistern envelope']
    old_toilet=sum(bounds(cistern)[0])/2
    toilet_dx=local_axis-old_toilet
    def record(entity,title,values):
        old=get_psets(entity).get(title)
        group=model.by_id(old['id']) if old else pset.add_pset(model,product=entity,name=title)
        pset.edit_pset(model,pset=group,properties=values)
    def translate_ifc(entity,dx):
        matrix=get_local_placement(entity.ObjectPlacement).copy()
        matrix[0,3]+=dx*1000
        geometry.edit_object_placement(model,product=entity,matrix=matrix,is_si=False)
    record(room,'Bathroom_FixtureRequirements',{
        'CountertopLengthMm':length,'CountertopModuleSpanMm':modules,
        'SinkModuleWidthMm':800,'UnderCounterOrder':'vanity_800_then_washer_600_from_toilet',
        'BasinAxisFromBoilerWallMm':1000,'MirrorAxisFromBoilerWallMm':1000,
        'ToiletPlacementRule':'center_between_outer_partition_face_and_countertop_support_outer_face',
        'ToiletAxisFromSharedWallBathroomFaceMm':axis_d,
        'ToiletAxisProjectXMm':-300-axis_d,
        'ToiletClearBayWidthMm':gap,
        'CountertopGapReference':'toilet_centered_in_clear_gap_between_partition_and_support'})
    record(room,'Bathroom_RoughShowerDesign',{
        'ShowerFaceFromKitchenSideWallDMm':shower_clear,
        'OutsideFaceFromKitchenSideWallDMm':outside,
        'OutsideFaceReference':'rough_wall_D_to_toilet_facing_rough_partition_face'})
    record(room,'Bathroom_BasinWaterConnections',{
        'ProposedHotAxisFromBoilerWallMm':1200,'ProposedColdAxisFromBoilerWallMm':1350})
    record(room,'Bathroom_CountertopWasteDesign',{'BasinAxisFromBoilerWallMm':1000})
    record(room,'Bathroom_VentilationRequirements',{'CenterProjectXMm':-300-axis_d})
    record(room,'Bathroom_ShowerEnclosure',{'PanelWidthNearPartitionMm':shower_clear-201,
        'LeafConfigurationStatus':'200_fixed_panel_plus_revised_nominal_door; hardware_and_swing_pending'})
    record(room,'Bathroom_LayoutRevision',{
        'Revision':'1400_plus38_shower1260','CountertopLengthMm':length,
        'PartitionOutsideFromDMm':outside,'ShowerClearWidthMm':shower_clear,
        'ClearToiletBayAtBMm':gap,'ToiletAxisFromDMm':axis_d,
        'ExistingToiletFloorWasteFromDMm':survey['ToiletWasteOutletAxisFromBathroomWallDMm'],
        'ExistingFloorWasteStatus':'survey_preserved; new_toilet_connection_requires_offset_fit',
        'MeasuredLayoutReference':'Bathroom - rough survey; IFC Bathroom_ConstructionSurvey',
        'HistoricalProjectEnvelopeStatus':'legacy_4000mm_envelope_differs_from3949mm_survey_atB; do_not_use_as_measured_clear_width'})
    countertop=next(e for e in model.by_type('IfcFurniture') if e.Name=='Bathroom countertop')
    solid=countertop.Representation.Representations[0].Items[0]
    points=solid.SweptArea.OuterCurve.Points
    points.CoordList=tuple((float(length) if abs(x-1638)<.01 else x,y) for x,y in points.CoordList)
    panel=next(e for e in model.by_type('IfcFurniture') if e.Name=='Bathroom countertop end panel')
    translate_ifc(panel,-.200)
    # Align the C-side assembly to the measured B-corner, rather than the old
    # 4000 mm bootstrap room width. D remains the fixed kitchen-side datum.
    translate_ifc(countertop,.051)
    translate_ifc(panel,.051)
    toilet=next(e for e in model.by_type('IfcSanitaryTerminal') if e.GlobalId==cistern['IFC_GlobalId'])
    translate_ifc(toilet,toilet_dx)
    record(toilet,'Bathroom_ToiletLayout',{'AxisFromWallDMm':axis_d,'AxisFromWallBMm':80,
        'PositionStatus':'centered_in_revised_measured_clear_bay; actual_selected_toilet_and_waste_adapter_pending',
        'ExistingFloorWasteFromDMm':1700,'RequiredLateralOffsetMm':axis_d-1700})
    for name in ['Bathroom shower partition','Bathroom shower curb']:
        e=next(e for e in model.by_type('IfcWall') if e.Name==name)
        if name.endswith('partition'):
            translate_ifc(e,partition_dx)
            for rel in e.IsDecomposedBy:
                for part in rel.RelatedObjects: translate_ifc(part,partition_dx)
            record(e,'Bathroom_ShowerLayout',{'OffsetToShowerFaceMm':shower_clear,
                'OutsideFaceFromWallDMm':outside,'OffsetReference':'bathroom_wall_D_to_shower_face'})
    # Edit each Blender datablock only once, including linked scene instances.
    for o in list(bpy.data.objects):
        n=o.name
        if o.type not in ('MESH','CURVE','FONT'): continue
        if n.startswith(('Bathroom countertop end panel','Finished Bathroom countertop end panel',
                         'PREVIEW Bathroom washer support panel','PREVIEW Bathroom countertop support panel')):
            o.location.x-=.200
        elif n.startswith(('Bathroom countertop','Finished Bathroom countertop','PREVIEW Bathroom countertop')) and o.type=='MESH':
            if o.data.users>1:o.data=o.data.copy()
            bb=bounds(o);lo,hi=bb[0]
            for v in o.data.vertices:
                world=o.matrix_world@v.co
                world.x=lo+(world.x-lo)*(length/1638)
                v.co=o.matrix_world.inverted()@world
        if n.startswith(('PARVA 020','PREVIEW Bathroom toilet')):
            o.location.x+=toilet_dx
        if 'extract' in n.lower() and ('bathroom' in n.lower() or 'toilet' in n.lower()):
            o.location.x+=toilet_dx
        if n.startswith(('Rough shower partition','Finished shower partition','Bathroom shower partition','AAC P')):
            o.location.x+=partition_dx
        if n.startswith(('Rough shower curb','AAC C')) and o.type=='MESH':
            if o.data.users>1:o.data=o.data.copy()
            # Extend the masonry span at its partition end, retain kitchen edge.
            for v in o.data.vertices:
                world=o.matrix_world@v.co
                if (n.startswith('AAC C01-1') or
                    (n.startswith('AAC C01-2') and world.x<survey['WallCToDAtAMm']/1000-.001) or
                    world.x < old_partition[0][1]+.003):
                    world.x+=partition_dx
                v.co=o.matrix_world.inverted()@world
        if n.startswith(('Vanity recessed plinth','Vanity cabinet shadow')) and o.type=='MESH':
            if o.data.users>1:o.data=o.data.copy()
            for v in o.data.vertices:
                world=o.matrix_world@v.co
                if world.x>.53:world.x=.53+(world.x-.53)*.8
                v.co=o.matrix_world.inverted()@world
        if n.startswith(('Shower door glass','Shower glass hinge')):
            o.location.x+=partition_dx
        if n.startswith('Shower door glass') and o.type=='MESH':
            # Keep the fixed 200 mm panel; grow the door to the moved partition.
            bb=bounds(o);hi=bb[0][1]
            for v in o.data.vertices:
                w=o.matrix_world@v.co
                if w.x>hi-.01:w.x-=partition_dx
                v.co=o.matrix_world.inverted()@w
    for o in bpy.data.objects:
        if o.parent is None:
            o.matrix_world=Matrix.LocRotScale(o.location.copy(),o.rotation_euler.to_quaternion(),o.scale.copy())
    bpy.context.view_layer.update()
    # Curb parent and parts are authored from the revised, uncut local meshes.
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    def replace_mesh(entity,obj,offset):
        for old in list(entity.Representation.Representations) if entity.Representation else []:
            geometry.unassign_representation(model,product=entity,representation=old)
            geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=context,
            vertices=[[tuple(obj.matrix_world@v.co+Vector(offset)) for v in obj.data.vertices]],
            faces=[[tuple(p.vertices) for p in obj.data.polygons]])
        geometry.assign_representation(model,product=entity,representation=rep)
        geometry.edit_object_placement(model,product=entity,matrix=np.eye(4),is_si=True)
    for o in rough.objects:
        if o.name.startswith('AAC C'):
            replace_mesh(model.by_guid(o['IFC GlobalId']),o,(-4.179,-.139,-.100))
            item=model.by_guid(o['IFC GlobalId'])
            record(item,'AAC_CutPiece',{'CutLengthMm':round(bounds(o)[0][1]*1000-bounds(o)[0][0]*1000,2)})
    curb=next(e for e in model.by_type('IfcWall') if e.Name=='Bathroom shower curb')
    replace_mesh(curb,rough.objects['Rough shower curb'],(-4.179,-.139,-.100))
    model.write(str(project/'models/house.ifc'))
    for module_name in ['bathroom_countertop_socket_waste','bathroom_mirror_design','bathroom_basin_design',
                        'bathroom_basin_water','bathroom_water_recesses','bathroom_xps_geometry']:
        module=importlib.import_module(module_name);importlib.reload(module)
        print('REFRESH',module_name,flush=True)
        module.build(project)
    # Record immutable survey observations separately from new target axes.
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    room=model.by_guid(room.GlobalId)
    assert get_psets(room)['Bathroom_ConstructionSurvey']==survey
    assert ids<={e.GlobalId for e in model.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    assert abs(bounds(rough.objects['Bathroom countertop'])[0][1]-bounds(rough.objects['Bathroom countertop'])[0][0]-length/1000)<1e-5
    assert abs(survey['WallCToDAtAMm']/1000-bounds(partition)[0][0]-outside/1000)<1e-5
    assert abs(sum(bounds(cistern)[0])/2-local_axis)<1e-5
    report={'schema_errors':len(log.statements),'original_product_ids_retained':True,
        'countertop_mm':length,'modules_mm':[600,800],'support_mm':support,
        'shower_outside_from_D_mm':outside,'shower_clear_mm':shower_clear,
        'toilet_clear_bay_at_B_mm':gap,'toilet_axis_from_D_mm':axis_d,
        'basin_axis_from_C_mm':1000,'basin_hot_cold_from_C_mm':[1200,1350],
        'survey_unchanged':True,'toilet_floor_waste_offset_required_mm':axis_d-1700,
        'legacy_project_envelope_width_at_B_mm':4000,'measured_width_at_B_mm':3949,
        'note':'Measured rough-layout and historical project envelope use different reference frames; legacy envelope is not a measured installation drawing.'}
    (project/'exports/bathroom_layout_revision.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.window.scene=rough
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    import bathroom_layout_finalize
    importlib.reload(bathroom_layout_finalize)
    return bathroom_layout_finalize.build(project)
