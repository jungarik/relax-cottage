"""Record two existing junction boxes; unknown physical sizes remain unset."""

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
import math,json
import bpy,numpy as np
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import root,spatial,geometry,pset
from ifcopenshell.util.element import get_psets
from mathutils import Vector


def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    original={e.GlobalId for e in model.by_type('IfcProduct')}
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    records=get_psets(room);survey=records['Bathroom_ConstructionSurvey']
    from room_coordination import bathroom_offset
    frame=bathroom_offset(room)
    right=records['Bathroom_SurveySceneFrame']['FixedWallDSceneXMm']/1000
    depth=survey['WallAToBFromProjectionToBoilerRoomMm']/1000
    front=right-survey['WallCToDAtAMm']/1000
    rear=right-survey['WallCToDAtBMm']/1000
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    name='Bathroom wall C existing junction boxes'
    col=bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for sn in ['Bathroom - rough survey','Bathroom - finish design','Bathroom - entrance views']:
        scene=bpy.data.scenes.get(sn)
        if scene and name not in scene.collection.children:scene.collection.children.link(col)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    mat=bpy.data.materials.get('Existing junction box survey marker') or bpy.data.materials.new('Existing junction box survey marker')
    mat.diffuse_color=(1,.48,.06,1)
    def record(e,title,values):
        old=get_psets(e).get(title)
        group=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=title)
        pset.edit_pset(model,pset=group,properties=values)
    report=[]
    for index,offset in enumerate((220,470),1):
        y=offset/1000;x=front+(rear-front)*y/depth;z=2.360
        assert z< (survey['WallAHeightMinMm']+(survey['WallBHeightMinMm']-survey['WallAHeightMinMm'])*y/depth)/1000
        title=f'Bathroom wall C existing junction box {index}'
        product=next((e for e in model.by_type('IfcJunctionBox') if e.Name==title),None)
        if product is None:
            product=root.create_entity(model,ifc_class='IfcJunctionBox',predefined_type='JUNCTIONBOX',name=title)
            spatial.assign_container(model,products=[product],relating_structure=room)
        record(product,'ExistingJunctionBoxSurvey',{
            'Status':'existing_reported_by_user; intended_for_future_use',
            'BathroomWall':'C','Face':'bathroom_inside_face',
            'CentreAboveRoughScreedMm':2360,'CentreFromWallAMm':offset,
            'HeightDatum':'top_of_rough_screed; NOT_XPS_top',
            'OffsetReference':'wall_A_inside_plane_along_positiveY',
            'MeasurementInterpretation':'distances_to_box_centres; interpreted_from_user_measurements',
            'PhysicalWidthMm':None,'PhysicalHeightMm':None,'PhysicalDepthMm':None,
            'ShapeAndCoverStatus':'unmeasured','CircuitsAndCableConnections':'unidentified; no_new_routes_assigned',
            'UseRequirement':'retain_as_existing_connection_points_for_subsequent_electrical_design',
            'Representation':'60mm_circle_and_cross_is_location_symbol_only_NOT_box_dimensions'})
        # Local metre coordinates for a schematic position symbol, not a casing.
        paths=[[(.002,.030*math.cos(a*math.tau/48),.030*math.sin(a*math.tau/48)) for a in range(49)],
               [(.002,-.012,0),(.002,.012,0)],[ (.002,0,-.012),(.002,0,.012)]]
        if product.Representation:
            for rep in list(product.Representation.Representations):
                geometry.unassign_representation(model,product=product,representation=rep);geometry.remove_representation(model,representation=rep)
        curves=[model.create_entity('IfcPolyline',Points=[model.create_entity('IfcCartesianPoint',Coordinates=tuple(float(c*1000) for c in p)) for p in path]) for path in paths]
        geometric=model.create_entity('IfcGeometricCurveSet',Elements=curves)
        rep=model.create_entity('IfcShapeRepresentation',ContextOfItems=context,RepresentationIdentifier='Body',RepresentationType='GeometricCurveSet',Items=[geometric])
        geometry.assign_representation(model,product=product,representation=rep)
        matrix=np.eye(4);matrix[:3,3]=np.array([x,y,z])+frame
        geometry.edit_object_placement(model,product=product,matrix=matrix,is_si=True)
        data=bpy.data.curves.new(title+' symbol','CURVE');data.dimensions='3D';data.bevel_depth=.0015;data.bevel_resolution=2
        for path in paths:
            spline=data.splines.new('POLY');spline.points.add(len(path)-1)
            for p,xyz in zip(spline.points,path):p.co=(*xyz,1)
        obj=bpy.data.objects.new(title,data);col.objects.link(obj);obj.location=(x,y,z);data.materials.append(mat)
        obj['IFC GlobalId']=product.GlobalId;obj['Symbol only']='Physical dimensions unknown';obj.show_in_front=False
        font=bpy.data.curves.new(title+' label','FONT');font.body=f'JB{index} · A{offset}\nZ2360 rough';font.size=.018
        label=bpy.data.objects.new(title+' label',font);col.objects.link(label);label.location=(x+.004,y-.060,z+.055)
        label.rotation_euler=Vector((1,0,0)).to_track_quat('Z','Y').to_euler();font.materials.append(mat)
        # Project-coordinate scenes use the same product identity and source transform.
        for sn in ['Kitchen and Bathroom - IFC preview','Bathroom cutaway render']:
            scene=bpy.data.scenes.get(sn)
            if scene:
                previous=next((o for o in scene.objects if o.get('ExistingJunctionBoxSource')==product.GlobalId),None)
                if previous:bpy.data.objects.remove(previous,do_unlink=True)
                copy=obj.copy();copy.data=obj.data.copy();copy.name=title+' project symbol';scene.collection.objects.link(copy)
                copy.location=matrix[:3,3];copy['ExistingJunctionBoxSource']=product.GlobalId
        report.append({'name':title,'global_id':product.GlobalId,'height_above_rough_screed_mm':2360,
            'centre_from_A_mm':offset,'rough_scene_centre_mm':[x*1000,y*1000,z*1000],
            'ifc_centre_mm':list(matrix[:3,3]*1000),'physical_dimensions':None})
    record(room,'Bathroom_ExistingWallCJunctionBoxes',{'Count':2,'Wall':'C','Status':'existing_user_reported; retain_for_future_design',
        'CentreHeightAboveRoughScreedMm':2360,'FirstCentreFromAMm':220,'SecondCentreFromAMm':470,
        'HeightDatum':'rough_screed_NOT_insulation','DimensionsStatus':'unmeasured; display_symbols_only'})
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    assert original <= {e.GlobalId for e in model.by_type('IfcProduct')}
    model.write(str(project/'models/house.ifc'))
    (project/'exports/bathroom_wall_c_junction_boxes.json').write_text(json.dumps({'validation_errors':0,'boxes':report,'symbol_diameter_mm':60,'symbol_is_not_physical_size':True},indent=2),encoding='utf-8')
    bpy.context.window.scene=bpy.data.scenes['Bathroom - rough survey'];bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
