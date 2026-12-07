"""Existing Ø50 kitchen sewer outlet location at the rough-screed datum."""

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
import sys,importlib,math,json
import numpy as np,bpy
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import root,spatial,geometry,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    from two_scene_workspace import restore_sources
    restore_sources(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    original={e.GlobalId for e in m.by_type('IfcProduct')}
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Kitchen')
    solid=room.Representation.Representations[0].Items[0]
    matrix=get_local_placement(room.ObjectPlacement)
    corners=[(matrix@np.array([*p,0.,1.]))[:2] for p in solid.SweptArea.OuterCurve.Points.CoordList[:4]]
    ca,da,db,cb=corners
    along=db-cb;normal=np.array([along[1],-along[0]])/np.linalg.norm(along)
    if normal[1]>0:normal=-normal
    x=ca[0]+160
    y=cb[1]+(1070-(x-cb[0])*normal[0])/normal[1]
    from room_coordination import kitchen_z
    origin_z=kitchen_z(room)
    point=np.array([x,y,origin_z*1000])
    assert abs(np.dot(point[:2]-cb,normal)-1070)<1e-6
    assert abs(point[0]-ca[0]-160)<1e-6
    name='Kitchen existing sewer outlet Ø50 at rough screed'
    e=next((e for e in m.by_type('IfcPipeSegment') if e.Name==name),None)
    if e is None:
        e=root.create_entity(m,ifc_class='IfcPipeSegment',predefined_type='USERDEFINED',name=name)
        spatial.assign_container(m,products=[e],relating_structure=room)
    e.ObjectType='EXISTING_WASTE_PIPE_OUTLET_LOCATION'
    def record(product,title,values):
        old=get_psets(product).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=product,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    record(e,'Kitchen_ExistingSewerOutlet',{'Status':'existing_outlet_location_reported_by_user',
        'ReportedDiameterMm':50,'AxisFromWallBMm':1070,'AxisFromWallCMm':160,
        'AxisAtRoughScreedMm':0,'HeightDatum':'top_of_rough_screed_NOT_XPS_or_finished_floor',
        'OffsetInterpretation':'wall_inside_rough_face_to_pipe_axis',
        'WallBDistanceReference':'perpendicular_to_current_coordinated_B_plane',
        'WallBPlanStatus':'kitchen_A_perpendicular_C_coordination_assumption; diagonals_unmeasured',
        'PhysicalPipeLengthMm':None,'WallThicknessMm':None,'SocketAndHeadCondition':'unmeasured',
        'UndergroundRouteAndInvert':'unknown','NewRouteAssigned':False,
        'Representation':'true50mm_circle_at_datum_and_location_cross_only; no_invented_riser_length'})
    record(room,'Kitchen_ExistingSewerSurvey',{'OutletGlobalId':e.GlobalId,'DiameterMm':50,
        'AxisFromWallBMm':1070,'AxisFromWallCMm':160,'AxisAboveRoughScreedMm':0,
        'HeightReference':'rough_screed_top','Use':'existing_connection_point_for_future_kitchen_drainage'})
    if e.Representation:
        for rep in list(e.Representation.Representations):
            geometry.unassign_representation(m,product=e,representation=rep);geometry.remove_representation(m,representation=rep)
    origin=m.create_entity('IfcCartesianPoint',Coordinates=(0.,0.,0.))
    axis=m.create_entity('IfcAxis2Placement3D',Location=origin)
    circle=m.create_entity('IfcCircle',Position=axis,Radius=25.)
    curve_set=m.create_entity('IfcGeometricCurveSet',Elements=[circle])
    context=next(c for c in m.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    rep=m.create_entity('IfcShapeRepresentation',ContextOfItems=context,RepresentationIdentifier='Body',RepresentationType='GeometricCurveSet',Items=[curve_set])
    geometry.assign_representation(m,product=e,representation=rep)
    placement=np.eye(4);placement[:3,3]=point/1000
    geometry.edit_object_placement(m,product=e,matrix=placement,is_si=True)
    colname='Kitchen existing sewer outlet - survey'
    col=bpy.data.collections.get(colname) or bpy.data.collections.new(colname)
    for sn in ['Kitchen - rough survey','Kitchen and Bathroom - IFC preview','House - kitchen bathroom boiler room','Kitchen']:
        scene=bpy.data.scenes.get(sn)
        if scene and colname not in scene.collection.children:scene.collection.children.link(col)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    material=bpy.data.materials.get('Kitchen surveyed sewer outlet') or bpy.data.materials.new('Kitchen surveyed sewer outlet')
    material.diffuse_color=(.12,.70,.80,1)
    def line(title,paths,location,radius=.0015):
        data=bpy.data.curves.new(title,'CURVE');data.dimensions='3D';data.bevel_depth=radius;data.bevel_resolution=2
        for path in paths:
            s=data.splines.new('POLY');s.points.add(len(path)-1)
            for p,v in zip(s.points,path):p.co=(*v,1)
        obj=bpy.data.objects.new(title,data);col.objects.link(obj);obj.location=location
        data.materials.append(material);obj.show_in_front=False
        obj['EngineeringRoom']='Kitchen';obj['EngineeringCategory']='Services'
        return obj
    paths=[[(.025*math.cos(i*math.tau/64),.025*math.sin(i*math.tau/64),0) for i in range(65)],
        [(-.014,0,0),(.014,0,0)],[(0,-.014,0),(0,.014,0)]]
    marker=line(name,paths,point/1000);marker['IFC GlobalId']=e.GlobalId
    projection=point[:2]-normal*1070
    line('Kitchen sewer outlet survey dimensions',[
        [(ca[0]/1000,y/1000,origin_z+.003),(x/1000,y/1000,origin_z+.003)],
        [(x/1000,y/1000,origin_z+.003),(projection[0]/1000,projection[1]/1000,origin_z+.003)]],(0,0,0),.0009)
    font=bpy.data.curves.new('Kitchen sewer outlet label','FONT')
    font.body='Ø50 · Z0 ROUGH\nC160 / B1070 mm';font.size=.055
    label=bpy.data.objects.new('Kitchen sewer outlet label',font);col.objects.link(label)
    label.location=(x/1000+.080,y/1000-.080,origin_z+.003);font.materials.append(material)
    label['EngineeringRoom']='Kitchen';label['EngineeringCategory']='Notes'
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    assert original<={e.GlobalId for e in m.by_type('IfcProduct')}
    m.write(str(project/'models/house.ifc'))
    import house_scene_views
    importlib.reload(house_scene_views);house_scene_views.build(project)
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic'];bpy.context.view_layer.update()
    copy=next(o for o in bpy.context.scene.objects if o.get('SceneViewSource')==name)
    assert copy.visible_get(view_layer=bpy.context.view_layer)
    assert copy.data is marker.data
    report={'schema_errors':0,'global_id':e.GlobalId,'diameter_mm':50,'axis_from_B_mm':1070,
        'axis_from_C_mm':160,'rough_screed_height_mm':0,'project_coordinates_mm':point.tolist(),
        'distance_to_B_verified_mm':float(np.dot(point[:2]-cb,normal)),
        'distance_to_C_verified_mm':float(x-ca[0]),'new_pipe_route':False,'pipe_length_and_socket_unknown':True,
        'scene_views_refreshed':2,'visible_in_kitchen_schematic':True}
    (project/'exports/kitchen_sewer_outlet.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
