"""Shared bathroom D / kitchen C: 200 mm, bathroom inside face fixed."""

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
import bpy,numpy as np
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement


def build(project):
    project=Path(project);m=ifcopenshell.open(str(project/'models/house.ifc'))
    wall=m.by_guid('1Z3CAslOrLfwvfSX$Qq7xa')
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    before={e.GlobalId for e in m.by_type('IfcProduct')}
    placement=get_local_placement(wall.ObjectPlacement).copy()
    assert abs(placement[0,3]+300)<1e-6
    solid=wall.Representation.Representations[0].Items[0]
    points=solid.SweptArea.OuterCurve.Points
    previous=max(p[0] for p in points.CoordList)-min(p[0] for p in points.CoordList)
    assert abs(previous-300)<1e-5 or abs(previous-200)<1e-5
    points.CoordList=tuple((x*200/previous,y) for x,y in points.CoordList)
    def record(e,title,values):
        old=get_psets(e).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    record(wall,'Bathroom_SharedWallD',{'BathroomIdentifier':'D','KitchenIdentifier':'C',
        'ThicknessMm':200,'ThicknessStatus':'confirmed_by_user',
        'FixedBathroomInsideProjectXMm':-300,'KitchenInsideProjectXMm':-100,
        'ThicknessChangeDirection':'kitchen_face_moved_toward_bathroom; bathroom_face_unchanged',
        'FullSharedWallHeightPreservedMm':solid.Depth,
        'LayersAndMaterial':'unselected; total_geometric_thickness_only'})
    record(wall,'Kitchen_WallReference',{'Data.coordinate':-100,
        'Data.description':'shared kitchen C / bathroom D; kitchen face X=-100; bathroom face X=-300'})
    record(room,'Bathroom_WallDThickness',{'ThicknessMm':200,'InsideFaceUnchanged':True,
        'SharedKitchenWallGlobalId':wall.GlobalId,'KitchenFaceProjectXMm':-100})
    # Refresh the existing full-height IFC-preview mesh without touching its material.
    for o in bpy.data.objects:
        if (o.type=='MESH' and o.name in bpy.data.scenes['Kitchen and Bathroom - IFC preview'].objects
            and not o.get('RepresentationNote')
            and (o.get('IFC GlobalId')==wall.GlobalId or o.get('IFC_GlobalId')==wall.GlobalId)):
            if o.data.users>1:o.data=o.data.copy()
            inv=o.matrix_world.inverted()
            for v in o.data.vertices:
                p=o.matrix_world@v.co;p.x=-.300+(p.x+.300)*200/previous;v.co=inv@p
            o.data.update()
    # Local bathroom scenes use a ceiling-cutaway display; full height stays in IFC.
    collection_name='Bathroom wall D 200 mm - cutaway display'
    col=bpy.data.collections.get(collection_name) or bpy.data.collections.new(collection_name)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    rough=bpy.data.scenes['Bathroom - rough survey']
    if collection_name not in rough.collection.children:rough.collection.children.link(col)
    survey=get_psets(room)['Bathroom_ConstructionSurvey']
    right=get_psets(room)['Bathroom_SurveySceneFrame']['FixedWallDSceneXMm']/1000
    depth=survey['WallAToBFromProjectionToBoilerRoomMm']/1000
    ya=depth-survey['WallAToBAtDoorProjectionMm']/1000
    a=survey['WallAHeightMinMm']/1000;b=survey['WallBHeightMinMm']/1000
    za=a+(b-a)*ya/depth
    vertices=[(x,y,z) for x in (right,right+.200) for y,z in [(ya,0),(depth,0),(depth,b),(ya,za)]]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    mesh=bpy.data.meshes.new('Bathroom wall D 200 mm display');mesh.from_pydata(vertices,[],faces);mesh.update()
    obj=bpy.data.objects.new('Bathroom wall D · 200 mm · ceiling cutaway',mesh);col.objects.link(obj)
    obj.color=(.64,.57,.48,1);obj['IFC GlobalId']=wall.GlobalId
    obj['RepresentationNote']='Clipped at bathroom ceiling for viewing; full existing shared wall height retained in IFC'
    for o in bpy.data.objects:
        if o.name.startswith('Finished kitchen-side wall') and o.type=='MESH':
            mod=o.modifiers.get('Shared wall D 200 mm') or o.modifiers.new('Shared wall D 200 mm','SOLIDIFY')
            mod.thickness=.200;mod.offset=1
            o['SharedWallThicknessMm']=200;o['IFC GlobalId']=wall.GlobalId
            o['RepresentationNote']='Bathroom ceiling-cutaway face; full wall preserved in IFC'
    # Thickness, fixed face and surveyed clear widths are checked independently.
    assert abs(max(p[0] for p in points.CoordList)-200)<1e-6
    assert np.array_equal(placement,get_local_placement(wall.ObjectPlacement))
    assert before=={e.GlobalId for e in m.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log)
    assert not log.statements,log.statements[:3]
    m.write(str(project/'models/house.ifc'))
    report={'schema_errors':0,'wall_global_id':wall.GlobalId,'thickness_mm':200,
        'bathroom_inside_x_mm':-300,'kitchen_inside_x_mm':-100,'bathroom_clear_widths_mm':[survey['WallCToDAtAMm'],survey['WallCToDAtBMm']],
        'full_shared_wall_height_mm':solid.Depth,'original_product_ids_retained':True,
        'bathroom_equipment_and_electrical_positions':'unchanged','local_display':'ceiling_cutaway'}
    (project/'exports/bathroom_wall_d_thickness.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.window.scene=rough;bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
