"""Kitchen A/B/C/D: 200 mm aerated-concrete masonry, insulation excluded."""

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
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    ids={e.GlobalId for e in model.by_type('IfcProduct')}
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Kitchen')
    def record(e,title,values):
        old=get_psets(e).get(title);group=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=title)
        pset.edit_pset(model,pset=group,properties=values)
    record(room,'Kitchen_WallConstruction',{'MasonryThicknessMm':200,'Material':'Aerated concrete / газобетон',
        'Status':'confirmed_by_user','ExternalInsulationExcludedFromThickness':True,
        'ExternalInsulationThicknessMm':None,'ExternalInsulationPresence':'unmeasured',
        'InteriorFinishThicknessMm':None,'DensityClass':None,'StrengthClass':None,'Manufacturer':None,
        'GeometryReference':'fixed_measured_inside_faces; reduce_outward_masonry_extent_only'})
    material=next((e for e in model.by_type('IfcMaterial') if e.Name=='Aerated concrete / газобетон'),None)
    if material is None:
        material=model.create_entity('IfcMaterial',Name='Aerated concrete / газобетон',
            Description='User-confirmed gas concrete masonry; density, strength, manufacturer and subtype unselected',Category='Masonry')
    layer_set=next((e for e in model.by_type('IfcMaterialLayerSet') if e.LayerSetName=='Kitchen aerated concrete masonry 200 mm'),None)
    if layer_set is None:
        layer=model.create_entity('IfcMaterialLayer',Material=material,LayerThickness=200.,Name='Газобетон 200 mm')
        layer_set=model.create_entity('IfcMaterialLayerSet',MaterialLayers=[layer],LayerSetName='Kitchen aerated concrete masonry 200 mm',
            Description='Masonry only. External insulation and finish layers not measured and not included.')
    walls=[e for e in model.by_type('IfcWall') if e.Name in ['A','B','C','D']]
    for wall in walls:
        for rel in list(wall.HasAssociations):
            if rel.is_a('IfcRelAssociatesMaterial'):
                others=[e for e in rel.RelatedObjects if e!=wall]
                if others:rel.RelatedObjects=others
                else:model.remove(rel)
        record(wall,'Kitchen_Masonry',{'Material':'газобетон','ThicknessMm':200,
            'ThicknessConfirmed':True,'ExcludesExternalInsulation':True,
            'ExternalInsulationThicknessMm':None,'DensityClass':None,'StrengthClass':None,
            'FixedReference':'measured_kitchen_inside_face'})
        if wall.Name=='C':
            record(wall,'Bathroom_SharedWallD',{'LayersAndMaterial':'200mm gas concrete masonry confirmed; external insulation/finishes unmeasured'})
    model.create_entity('IfcRelAssociatesMaterial',GlobalId=ifcopenshell.guid.new(),Name='Kitchen200mm gas concrete masonry',
        RelatedObjects=walls,RelatingMaterial=layer_set)
    original_openings={e.GlobalId:get_local_placement(e.ObjectPlacement)[:3,3].copy() for e in model.by_type('IfcOpeningElement') if e.Name in ['window_left_opening','door_opening','window_right_opening']}
    model.write(str(project/'models/house.ifc'))
    import kitchen_rough_survey,house_scene_views
    importlib.reload(kitchen_rough_survey);importlib.reload(house_scene_views)
    kitchen_rough_survey.build(project)
    house_scene_views.build(project)
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    assert ids=={e.GlobalId for e in model.by_type('IfcProduct')}
    for guid,old in original_openings.items():
        new=get_local_placement(model.by_guid(guid).ObjectPlacement)[:3,3]
        assert np.max(np.abs(new[[0,2]]-old[[0,2]]))<1e-6
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log);assert not log.statements,log.statements[:3]
    result={'schema_errors':0,'kitchen_walls':['A','B','C','D'],'masonry_thickness_mm':200,'material':'газобетон',
        'external_insulation_excluded':True,'external_insulation_thickness_mm':None,'material_layer_set_assigned':True,
        'inside_faces_and_opening_offsets_heights_preserved':True,'original_product_ids_preserved':True,
        'scene_views_refreshed':2,'other_room_walls':'unchanged_except_shared_kitchenC_bathroomD_material'}
    (project/'exports/kitchen_wall_construction.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    bpy.context.window.scene=bpy.data.scenes['02 House - furniture']
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return result
