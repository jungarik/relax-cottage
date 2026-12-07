"""Measured rough kitchen openings, including bottom elevations above rough screed."""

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
import sys,importlib,json
import numpy as np,bpy
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    ids={e.GlobalId for e in m.by_type('IfcProduct')}
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Kitchen')
    from room_coordination import kitchen_z
    origin_z_mm=kitchen_z(room)*1000
    wall=next(e for e in m.by_type('IfcWall') if e.Name=='A')
    measurements={'window_left':(750,1556,1304,1025),'window_right':(5334,1557,1314,1030),'door':(3341,953,2077,170)}
    def record(e,title,values):
        old=get_psets(e).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    result=[]
    for rel in wall.HasOpenings:
        e=rel.RelatedOpeningElement;old=get_psets(e)['Kitchen_OpeningSurvey'];key=old['Data.id']
        offset,width,height,measured_bottom=measurements[key]
        is_window=key.startswith('window')
        display_bottom=measured_bottom
        solid=e.Representation.Representations[0].Items[0]
        assert solid.is_a('IfcExtrudedAreaSolid')
        pts=solid.SweptArea.OuterCurve.Points
        old_width=max(v[0] for v in pts.CoordList)-min(v[0] for v in pts.CoordList)
        pts.CoordList=[(float(x*width/old_width),float(y)) for x,y in pts.CoordList]
        solid.Depth=float(height)
        matrix=get_local_placement(e.ObjectPlacement).copy();matrix[0,3]=-100+offset;matrix[2,3]=origin_z_mm+display_bottom
        geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=False)
        record(e,'Kitchen_OpeningSurvey',{'Data.offset_from_left':offset,'Data.width':width,'Data.height':height,
            'Data.sill_height':measured_bottom if is_window else None,'DisplaySillHeightMm':display_bottom})
        record(e,'Kitchen_RoughOpeningSurvey',{'WidthHeightAndOffsetConfirmed':True,
            'RoughWidthMm':width,'RoughHeightMm':height,'NearJambFromWallCMm':offset,
            'OffsetReference':'rough_kitchen_wall_C_inside_face_at_A_to_near_rough_jamb',
            'BottomAboveRoughScreedMm':measured_bottom,
            'BottomLevelStatus':'measured' if measured_bottom is not None else 'unknown; retained_display_level_is_not_a_measurement',
            'DisplayBottomAboveRoughScreedMm':display_bottom,'DisplayHeadAboveRoughScreedMm':display_bottom+height,
            'MeasuredFarJambToWallDMm':1414 if key=='window_right' else None,
            'DerivedFarJambToWallDMm':8306-offset-width,
            'ClosureDifferenceMm':1 if key=='window_right' else None,
            'ClosureStatus':'C_offset_and_width_control_geometry; D_check_preserved_with1mm_discrepancy' if key=='window_right' else None})
        for filling in e.HasFillings:
            product=filling.RelatedBuildingElement
            matrix=get_local_placement(product.ObjectPlacement).copy();matrix[0,3]=-100+offset;matrix[2,3]=origin_z_mm+display_bottom
            geometry.edit_object_placement(m,product=product,matrix=matrix,is_si=False)
            record(product,'Kitchen_RoughOpeningReference',{'OpeningGlobalId':e.GlobalId,'RoughWidthMm':width,'RoughHeightMm':height,
                'ProductFrameLeafAndCutoutDimensions':'unselected; rough_aperture_is_not_product_size'})
        assert offset+width<=8306 and display_bottom+height<2884
        result.append({'id':key,'global_id':e.GlobalId,'near_jamb_from_C_mm':offset,'rough_width_mm':width,
            'rough_height_mm':height,'bottom_above_rough_screed_mm':measured_bottom,'display_bottom_mm':display_bottom,
            'head_above_rough_screed_mm':display_bottom+height,
            'derived_far_jamb_to_D_mm':8306-offset-width})
    record(room,'Kitchen_OpeningMeasurements',{'Window1OffsetFromCMm':750,'Window1WidthMm':1556,'Window1HeightMm':1304,
        'Window2OffsetFromCMm':5334,'Window2WidthMm':1557,'Window2HeightMm':1314,'Window2MeasuredToDMm':1414,
        'Window2DerivedToDMm':1415,'Window2ClosureDifferenceMm':1,
        'DoorOffsetFromCMm':3341,'DoorWidthMm':953,'DoorHeightMm':2077,
        'Window1BottomAboveRoughScreedMm':1025,'Window1HeadAboveRoughScreedMm':2329,
        'Window2BottomAboveRoughScreedMm':1030,'Window2HeadAboveRoughScreedMm':2344,
        'DoorBottomAboveRoughScreedMm':170,'DoorHeadAboveRoughScreedMm':2247,
        'BottomLevelsStatus':'confirmed_by_user; all_from_top_of_rough_screed_NOT_finished_floor_or_XPS'})
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    assert ids=={e.GlobalId for e in m.by_type('IfcProduct')}
    m.write(str(project/'models/house.ifc'))
    import kitchen_rough_survey,house_scene_views
    importlib.reload(kitchen_rough_survey);importlib.reload(house_scene_views)
    kitchen_rough_survey.build(project)
    house_scene_views.build(project)
    report={'schema_errors':0,'original_product_ids_retained':True,'openings':result,
        'window2_measured_to_D_mm':1414,'window2_derived_to_D_mm':1415,'closure_difference_mm':1,
        'scene_views_refreshed':2,'window_sill_levels':'measured_from_rough_screed',
        'door_bottom_level':'170mm_above_rough_screed; final_threshold_and_finished_floor_design_unselected'}
    (project/'exports/kitchen_opening_survey.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
