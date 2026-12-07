"""Apply the corrected 3877/3953 survey with kitchen-side D fixed.

The existing rough-scene origin is retained; D stays at scene X=3879 mm.
Thus C is X=2 mm at A and X=-74 mm at B. IFC D is X=-300 mm.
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
import sys,importlib,json
import bpy,bmesh,numpy as np
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector,Matrix


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    ids={e.GlobalId for e in m.by_type('IfcProduct')}
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    props=get_psets(room);survey=props['Bathroom_ConstructionSurvey']
    assert (survey['WallCToDAtAMm'],survey['WallCToDAtBMm'])==(3879,3949),'Survey migration already applied or source differs'
    rough=bpy.data.scenes['Bathroom - rough survey'];bpy.context.window.scene=rough
    right=3.879;depth=survey['WallAToBFromProjectionToBoilerRoomMm']/1000
    def change(y):return .002-.006*max(0,min(1,y/depth))
    def oldleft(y):return -.070*y/depth
    def record(e,title,values):
        old=get_psets(e).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    def move(o,dx):
        matrix=Matrix.LocRotScale(o.location.copy(),o.rotation_euler.to_quaternion(),o.scale.copy()) if o.parent is None else o.matrix_world.copy()
        matrix.translation.x+=dx;o.matrix_world=matrix
    def move_ifc(e,dx):
        matrix=get_local_placement(e.ObjectPlacement).copy();matrix[0,3]+=dx*1000
        geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=False)
    def edit_mesh(o,fn):
        if o.data.users>1:o.data=o.data.copy()
        matrix=o.matrix_world.copy();inverse=matrix.inverted()
        for v in o.data.vertices:
            p=matrix@v.co;fn(p);v.co=inverse@p
        o.data.update()
    # Measured boundary, finish returns, floor edges and ceiling edges.
    local_scenes=[bpy.data.scenes[n] for n in ['Bathroom - rough survey','Bathroom - finish design','Bathroom - entrance views']]
    boundary=set()
    for scene in local_scenes:
        for o in scene.objects:
            if o.type!='MESH':continue
            n=o.name
            if n.startswith(('Rough screed','Wall B','Wall A - full','Wall A survey','Wall D from','Wall D over',
                'Finished Wall D','Finish reflected Wall A - full','Floor tile','Floor grout','Sloping ceiling')):
                boundary.add(o)
    for o in boundary:
        side=o.name.startswith(('Wall D from','Wall D over','Finished Wall D'))
        def deform(p):
            if side or abs(p.x-oldleft(p.y))<.003:p.x+=change(p.y)
        edit_mesh(o,deform)
        # Correct the historical reversed wall label on this boiler-side face.
        if o.name.startswith(('Wall D from','Wall D over')):o['BathroomWallIdentifier']='C'
        if 'ToiletRecessBaseBounds' in o:
            saved=list(o['ToiletRecessBaseBounds']);saved[0]-=.004;o['ToiletRecessBaseBounds']=saved
    # The C-attached assembly keeps dimensions and offsets from C.
    selected=set()
    prefixes=('Bathroom countertop','Finished Bathroom countertop','PREVIEW Bathroom countertop',
        'PREVIEW Bathroom washer support panel','Vanity ','Vessel basin','Schematic basin mixer',
        'Bathroom mirror rectangle','Mirror left','Mirror right','Washer bay','PREVIEW Bathroom washer bay',
        'Washer illustrative','Washer control','Washer dial','Washer display','Washer door','Concept | washer')
    for o in bpy.data.objects:
        if o.name.startswith(prefixes):selected.add(o)
    for name in ['Countertop waste - shared socket assembly','Countertop waste - concealed wall B',
                 'Basin hot and cold PEX - proposed','Washer recessed water connection - candidate',
                 'Washer sockets and vertical electrical chase']:
        col=bpy.data.collections.get(name)
        if col:selected.update(col.objects)
    guids=set()
    for o in selected:
        move(o,-.004)
        if o.type in ('MESH','CURVE'):
            if o.data.users>1:o.data=o.data.copy()
            o.data.transform(o.matrix_world)
            o.matrix_world=Matrix.Identity(4)
        guid=o.get('IFC GlobalId') or o.get('IFC_GlobalId')
        if guid:guids.add(guid)
    for e in m.by_type('IfcProduct'):
        if (e.Name or '').startswith(('Bathroom mirror ','Bathroom vanity -','Bathroom basin cold PEX above toilet tee')):
            guids.add(e.GlobalId)
    for guid in guids:
        e=m.by_guid(guid);move_ifc(e,-.004)
        for rel in getattr(e,'IsNestedBy',[]):
            for port in rel.RelatedObjects:
                if port.is_a('IfcDistributionPort'):move_ifc(port,-.004)
    for o in bpy.data.objects:
        if o.name.startswith(('PARVA 020','PREVIEW Bathroom toilet')):move(o,-.002)
        if 'extract' in o.name.lower() and ('bathroom' in o.name.lower() or 'toilet' in o.name.lower()):move(o,-.002)
    for o in rough.objects:
        if o.type=='CURVE' and o.name.startswith(('Boiler-room rough opening','Waste outlet Ø50 near A and C',
                'Ø50 near A and C schematic riser','Waste outlet Ø50 - design outlet','Ø50 near C schematic riser')):
            if o.data.users>1:o.data=o.data.copy()
            for spline in o.data.splines:
                for point in spline.points:point.co.x+=change(point.co.y)
    toilet=m.by_guid('2BO7HK0lrEQupwCpHLCt6t');move_ifc(toilet,-.002)
    record(room,'Bathroom_ConstructionSurvey',{'WallCToDAtAMm':3877,'WallCToDAtBMm':3953})
    record(room,'Bathroom_SurveySceneFrame',{'FixedWallDSceneXMm':3879,
        'IFCWallDInsideXMm':-300,'WallCSceneXAtAMm':2,'WallCSceneXAtBMm':-74,
        'Reference':'retained_scene_origin; widths_change_only_at_boiler_side_C'})
    record(room,'Bathroom_FixtureRequirements',{'ToiletAxisFromSharedWallBathroomFaceMm':1887.5,
        'ToiletAxisProjectXMm':-2187.5,'ToiletClearBayWidthMm':1255})
    record(room,'Bathroom_LayoutRevision',{'ClearToiletBayAtBMm':1255,'ToiletAxisFromDMm':1887.5,
        'MeasuredWidthAtAMm':3877,'MeasuredWidthAtBMm':3953})
    record(toilet,'Bathroom_ToiletLayout',{'AxisFromWallDMm':1887.5,'RequiredLateralOffsetMm':187.5})
    record(room,'Bathroom_VentilationRequirements',{'CenterProjectXMm':-2187.5})
    # Re-author actual IFC C from the measured side faces, retaining its identity.
    wall=next(e for e in m.by_type('IfcWall') if e.Name=='Bathroom Wall Exterior side')
    context=next(c for c in m.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    vertices=[];faces=[]
    for o in rough.objects:
        if not o.name.startswith(('Wall D from','Wall D over')):continue
        v=[o.matrix_world@p.co for p in o.data.vertices]
        vertices.append([tuple(p+Vector((-4.179,-.139,-.100))) for p in v]+[
            tuple(p+Vector((-4.479,-.139,-.100))) for p in v])
        faces.append([(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    for rep in list(wall.Representation.Representations):
        geometry.unassign_representation(m,product=wall,representation=rep);geometry.remove_representation(m,representation=rep)
    rep=geometry.add_mesh_representation(m,context=context,vertices=vertices,faces=faces)
    geometry.assign_representation(m,product=wall,representation=rep)
    geometry.edit_object_placement(m,product=wall,matrix=np.eye(4),is_si=True)
    record(wall,'Bathroom_WallSurveyRevision',{'BathroomWallIdentifier':'C','KitchenSideDUnmoved':True,
        'InsideXAtAMm':-4177,'InsideXAtBMm':-4253,'ThicknessMm':300,
        'GeometryReference':'measured_rough_scene; 300mm_existing_project_wall_thickness'})
    # Extend the A/B wall ends to the corrected C plane; preserve right ends.
    for name,target in [('Bathroom Wall A',-4177),('Bathroom Wall B',-4253)]:
        e=next(e for e in m.by_type('IfcWall') if e.Name==name)
        matrix=get_local_placement(e.ObjectPlacement);inv=np.linalg.inv(matrix)
        items=[i for r in e.Representation.Representations for i in r.Items if hasattr(i,'Coordinates')]
        minimum=min((matrix@np.array([*p,1]))[0] for item in items for p in item.Coordinates.CoordList)
        for item in items:
            result=[]
            for p in item.Coordinates.CoordList:
                world=matrix@np.array([*p,1.])
                if abs(world[0]-minimum)<.01:world[0]=target
                result.append(tuple((inv@world)[:3]))
            item.Coordinates.CoordList=result
    m.write(str(project/'models/house.ifc'))
    bpy.context.view_layer.update()
    return finish(project,ids)


def finish(project,ids=None):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    if ids is None:ids={e.GlobalId for e in m.by_type('IfcProduct')}
    rough=bpy.data.scenes['Bathroom - rough survey']
    local_scenes=[bpy.data.scenes[n] for n in ['Bathroom - rough survey','Bathroom - finish design','Bathroom - entrance views']]
    right=3.879;depth=2.139
    repair_opening(project)
    # Rebuild only the tee/branch whose two endpoints moved different amounts.
    import bathroom_toilet_water,toilet_water_chase_geometry,bathroom_xps_geometry
    for mod in [bathroom_toilet_water,toilet_water_chase_geometry,bathroom_xps_geometry]:importlib.reload(mod)
    bathroom_toilet_water.build(project)
    bathroom_xps_geometry.build(project)
    for scene in local_scenes:
        for o in scene.objects:
            if o.type!='FONT':continue
            if o.data.body.startswith('C–D:'):o.data.body='C–D: 3877 mm at A / 3953 mm at B'
            if o.data.body.startswith('Existing toilet Ø110:'):o.data.body='Existing toilet Ø110: 1700 mm from D; new WC axis 1887.5 mm'
        scene['WallCToDAtAMm']=3877;scene['WallCToDAtBMm']=3953
    rough['Footprint']='2139 mm A-B, locally2093; C-D3877 atA /3953 atB. D fixed at sceneX3879; C moves.'
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    assert ids=={e.GlobalId for e in m.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log)
    assert not log.statements,log.statements[:3]
    floor=rough.objects['Rough screed - local Z0']
    pts=[floor.matrix_world@v.co for v in floor.data.vertices]
    at_a=min(p.x for p in pts if abs(p.y)<1e-5);at_b=min(p.x for p in pts if abs(p.y-depth)<1e-5)
    assert abs((right-at_a)*1000-3877)<.01 and abs((right-at_b)*1000-3953)<.01
    report={'schema_errors':0,'original_product_ids_retained':True,'wall_D_scene_x_mm':3879,
        'width_at_A_mm':3877,'width_at_B_mm':3953,'wall_C_scene_x_at_A_mm':2,
        'wall_C_scene_x_at_B_mm':-74,'wall_C_delta_at_A_mm':2,'wall_C_delta_at_B_mm':-4,
        'toilet_clear_bay_mm':1255,'toilet_axis_from_D_mm':1887.5,'existing_toilet_waste_from_D_mm':1700,
        'toilet_target_offset_mm':187.5,'countertop_mm':1438,'shower_outside_from_D_mm':1260}
    (project/'exports/bathroom_survey_width_revision.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.window.scene=rough;bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report


def repair_opening(project):
    """Retain the opening/filling IDs when replacing their host representation."""
    project=Path(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    survey=get_psets(room)['Bathroom_ConstructionSurvey']
    wall=next(e for e in m.by_type('IfcWall') if e.Name=='Bathroom Wall Exterior side')
    opening=next(r.RelatedOpeningElement for r in wall.HasOpenings if r.RelatedOpeningElement.Name=='Bathroom to boiler room opening')
    context=next(c for c in m.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    ya=survey['BoilerDoorRoughJambFromWallAMm']/1000
    yb=2.139-survey['BoilerDoorRoughJambFromWallBMm']/1000
    head=survey['BoilerDoorRoughHeadAboveScreedMm']/1000-.100
    def inside(y):return -4.177-.076*y/2.139
    points=[(inside(y)+dx,y-.139,z) for z in (-.100,head) for y,dx in [(ya,.002),(yb,.002),(yb,-.302),(ya,-.302)]]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    for rep in list(opening.Representation.Representations):
        geometry.unassign_representation(m,product=opening,representation=rep);geometry.remove_representation(m,representation=rep)
    rep=geometry.add_mesh_representation(m,context=context,vertices=[points],faces=[faces])
    geometry.assign_representation(m,product=opening,representation=rep)
    geometry.edit_object_placement(m,product=opening,matrix=np.eye(4),is_si=True)
    for rel in opening.HasFillings:
        filling=rel.RelatedBuildingElement
        matrix=get_local_placement(filling.ObjectPlacement).copy()
        matrix[:3,3]=[inside(ya)*1000,(ya-.139)*1000,20]
        geometry.edit_object_placement(m,product=filling,matrix=matrix,is_si=False)
    m.write(str(project/'models/house.ifc'))
    surface=bpy.data.objects['Wall B - cutaway surface']
    if 'ToiletRecessBaseBounds' in surface:
        saved=list(surface['ToiletRecessBaseBounds']);saved[0]=-.074;surface['ToiletRecessBaseBounds']=saved
