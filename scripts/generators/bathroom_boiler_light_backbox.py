"""Wall C switch backbox and JB2 chase; hardware envelopes are proposals."""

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
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector


def build(project):
    project=Path(project);m=ifcopenshell.open(str(project/'models/house.ifc'))
    original={e.GlobalId for e in m.by_type('IfcProduct')}
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    jb=next(e for e in m.by_type('IfcJunctionBox') if e.Name=='Bathroom wall C existing junction box 2')
    survey=get_psets(jb)['ExistingJunctionBoxSurvey']
    assert survey['CentreFromWallAMm']==470 and survey['CentreAboveRoughScreedMm']==2360
    position=get_local_placement(jb.ObjectPlacement)[:3,3]/1000
    position[2]=1.015-.100
    from room_coordination import bathroom_offset
    offset=-bathroom_offset(room);local=position+offset
    context=next(c for c in m.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    def entity(kind,name):
        e=next((e for e in m.by_type(kind) if e.Name==name),None)
        if e is None:
            e=root.create_entity(m,ifc_class=kind,name=name)
            spatial.assign_container(m,products=[e],relating_structure=room)
        if e.Representation:
            for r in list(e.Representation.Representations):
                geometry.unassign_representation(m,product=e,representation=r);geometry.remove_representation(m,representation=r)
        return e
    def record(e,title,values):
        old=get_psets(e).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    box=entity('IfcJunctionBox','Bathroom wall C boiler-light switch backbox')
    box.PredefinedType='USERDEFINED';box.ObjectType='LIGHT_SWITCH_BACKBOX'
    record(box,'BoilerLightSwitchBackbox',{'Wall':'C','WallFace':'bathroom_inside_face',
        'Controls':'boiler_room_lighting','CentreAboveRoughScreedMm':1015,'CentreFromWallAMm':470,
        'HeightDatum':'rough_screed_NOT_XPS','CoordinatesStatus':'user_requested',
        'ConnectedExistingJunctionBoxGlobalId':jb.GlobalId,
        'ProposedDiameterMm':68,'ProposedDepthMm':45,'EnvelopeStatus':'illustrative_until_box_and_switch_series_selected',
        'SelectedDiameterMm':None,'SelectedDepthMm':None,'SwitchSeries':None,
        'CircuitAndCableSelection':'pending; connection_requirement_only'})
    # Hollow envelope, X normal to wall, open on the bathroom side.
    vertices=[]
    for x,r in [(0,.034),(-.045,.034),(-.043,.032),(0,.032)]:
        vertices.extend((x,r*math.cos(i*math.tau/64),r*math.sin(i*math.tau/64)) for i in range(64))
    faces=[(j*64+i,j*64+(i+1)%64,((j+1)%4)*64+(i+1)%64,((j+1)%4)*64+i) for j in range(4) for i in range(64)]
    rep=geometry.add_mesh_representation(m,context=context,vertices=[vertices],faces=[faces]);geometry.assign_representation(m,product=box,representation=rep)
    matrix=np.eye(4);matrix[:3,3]=position;geometry.edit_object_placement(m,product=box,matrix=matrix,is_si=True)
    chase=entity('IfcBuildingElementProxy','Bathroom wall C boiler-light chase to JB2')
    chase.ObjectType='PROPOSED_ELECTRICAL_CHASE'
    z0=.034;z1=2.360-1.015
    vv=[(x,y,z) for x in (-.025,.002) for y,z in [(-.0125,z0),(.0125,z0),(.0125,z1),(-.0125,z1)]]
    ff=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    rep=geometry.add_mesh_representation(m,context=context,vertices=[vv],faces=[ff]);geometry.assign_representation(m,product=chase,representation=rep)
    geometry.edit_object_placement(m,product=chase,matrix=matrix,is_si=True)
    record(chase,'BoilerLightSwitchChase',{'FromBackboxGlobalId':box.GlobalId,'ToJunctionBoxGlobalId':jb.GlobalId,
        'CentreFromWallAMm':470,'BottomAboveRoughScreedMm':1049,'TopAboveRoughScreedMm':2360,
        'CentreToCentreHeightMm':1345,'ProposedWidthMm':25,'ProposedDepthMm':25,
        'EndAtJB2':'measured_centre; JB2_dimensions_unknown',
        'Status':'user_requested_vertical_connection; proposed_chase_envelope',
        'StructuralStatus':'source_wall_uncut; recess_dimensions_require_verification'})
    if not any(r.RelatingElement==box and r.RelatedElement==jb for r in m.by_type('IfcRelConnectsElements')):
        m.create_entity('IfcRelConnectsElements',GlobalId=ifcopenshell.guid.new(),Name='Boiler light backbox connected to existing JB2',RelatingElement=box,RelatedElement=jb)
    name='Bathroom boiler light switch backbox and chase'
    col=bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for sn in ['Bathroom - rough survey','Bathroom - finish design','Bathroom - entrance views']:
        scene=bpy.data.scenes.get(sn)
        if scene and name not in scene.collection.children:scene.collection.children.link(col)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    mat=bpy.data.materials.get('Existing junction box survey marker')
    def lines(title,paths,radius,guid):
        data=bpy.data.curves.new(title,'CURVE');data.dimensions='3D';data.bevel_depth=radius;data.bevel_resolution=2
        for path in paths:
            s=data.splines.new('POLY');s.points.add(len(path)-1)
            for p,v in zip(s.points,path):p.co=(*v,1)
        o=bpy.data.objects.new(title,data);col.objects.link(o);o.location=local;data.materials.append(mat)
        o['IFC GlobalId']=guid;o.show_in_front=False
        return o
    lines(box.Name,[[ (.003,.034*math.cos(i*math.tau/64),.034*math.sin(i*math.tau/64)) for i in range(65)]],.0018,box.GlobalId)
    lines(chase.Name,[[ (.003,-.0125,z0),(.003,-.0125,z1),(.003,.0125,z1),(.003,.0125,z0)]],.0012,chase.GlobalId)
    mesh=bpy.data.meshes.new(box.Name+' hollow envelope');mesh.from_pydata(vertices,[],faces);mesh.update()
    obj=bpy.data.objects.new(box.Name+' hollow envelope',mesh);col.objects.link(obj);obj.location=local
    mesh.materials.append(mat);obj.display_type='WIRE';obj.hide_render=True;obj['IFC GlobalId']=box.GlobalId
    font=bpy.data.curves.new('Boiler light switch label','FONT');font.body='BOILER LIGHT\nA470 · Z1015 rough';font.size=.019
    obj=bpy.data.objects.new('Boiler light switch label',font);col.objects.link(obj);obj.location=local+np.array([.005,-.080,-.070]);obj.rotation_euler=Vector((1,0,0)).to_track_quat('Z','Y').to_euler();font.materials.append(mat)
    for sn in ['Kitchen and Bathroom - IFC preview','Bathroom cutaway render']:
        scene=bpy.data.scenes.get(sn)
        if scene:
            for o in list(scene.objects):
                if o.get('BoilerLightSwitchPreview'):bpy.data.objects.remove(o,do_unlink=True)
            for source in list(col.objects):
                copy=source.copy();copy.data=source.data.copy();copy.location=source.location-Vector(offset)
                copy['BoilerLightSwitchPreview']=True;scene.collection.objects.link(copy)
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    assert original<={e.GlobalId for e in m.by_type('IfcProduct')}
    assert abs(local[1]-.470)<1e-8 and abs(local[2]-1.015)<1e-8
    m.write(str(project/'models/house.ifc'))
    result={'schema_errors':0,'backbox_global_id':box.GlobalId,'JB2_global_id':jb.GlobalId,
        'height_above_rough_screed_mm':1015,'axis_from_A_mm':470,'JB2_height_above_rough_screed_mm':2360,
        'centre_separation_mm':1345,'chase_display_length_mm':1311,'proposed_backbox_mm':[68,45],
        'proposed_chase_mm':[25,25],'controls':'boiler_room_lighting','wall_cut':False}
    (project/'exports/bathroom_boiler_light_backbox.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    bpy.context.window.scene=bpy.data.scenes['Bathroom - rough survey'];bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return result
