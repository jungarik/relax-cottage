"""Wall A storage footprint study; IFC survey is authoritative, dimensions in SI here."""
from pathlib import Path
import json
import bpy
from mathutils import Vector
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.util.element import get_psets
from ifcopenshell.api import root, geometry, pset, spatial


def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    old_ids={o.GlobalId for o in model.by_type('IfcProduct')}
    room=next(o for o in model.by_type('IfcSpace') if o.Name=='Bathroom')
    props=get_psets(room);s=props['Bathroom_ConstructionSurvey']
    width=s['WallCToDAtAMm']/1000
    rear_left=(s['WallCToDAtAMm']-s['WallCToDAtBMm'])/1000
    depth=s['WallAToBFromProjectionToBoilerRoomMm']/1000
    shoulder=width-s['WallALengthFromKitchenSideRoughJambTowardKitchenMm']/1000-s['WallAYardEntranceRoughOpeningWidthMm']/1000-s['WallAProjectionLengthAlongWallMm']/1000
    d=.400;floor=props['Bathroom_RoughFloorXPSRequirements']['FinishedTileTopAboveRoughScreedMm']/1000
    height=2.0  # Explicit illustrative envelope only; final height remains unset.
    side=rear_left*d/depth
    assert 0<shoulder<width and d<s['BoilerDoorRoughJambFromWallAMm']/1000
    # Side edge follows the surveyed taper; final fillers/module sizes are unresolved.
    polygon=[(0,0),(shoulder,0),(shoulder,d),(side,d)]
    verts=[(x,y,z) for z in (floor,floor+height) for x,y in polygon]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    scene=bpy.data.scenes['Bathroom - rough survey']
    name='Wall A tall storage - 400 mm footprint study'
    col=bpy.data.collections.get('Wall A storage - proposal')
    if col is None:
        col=bpy.data.collections.new('Wall A storage - proposal');scene.collection.children.link(col)
    obj=bpy.data.objects.get(name)
    if obj is None:
        obj=bpy.data.objects.new(name,bpy.data.meshes.new(name));col.objects.link(obj)
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update();obj.data=mesh
    mat=bpy.data.materials.get('Wall A storage study - warm oak') or bpy.data.materials.new('Wall A storage study - warm oak')
    mat.diffuse_color=(.43,.29,.16,1);mat.use_nodes=True
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=mat.diffuse_color
    shader.inputs['Roughness'].default_value=.65
    mesh.materials.append(mat);obj.show_in_front=False
    obj['PreviewHeightMm']=2000;obj['FinalHeightStatus']='unset; 2000 mm display assumption'
    # Derive the existing engineering-preview to IFC translation from a retained pipe.
    anchor=next(o for o in model.by_type('IfcPipeSegment') if o.Name=='Bathroom toilet PEX branch from basin cold tee - proposed')
    preview=bpy.data.objects[anchor.Name]
    offset=Vector(anchor.Representation.Representations[0].Items[0].Directrix.Points[0].Coordinates)/1000-preview.matrix_world@Vector(preview.data.splines[0].points[0].co[:3])
    product=next((o for o in model.by_type('IfcFurnishingElement') if o.Name==name),None)
    if product is None:
        product=root.create_entity(model,ifc_class='IfcFurnishingElement',name=name)
        spatial.assign_container(model,products=[product],relating_structure=room)
    if product.Representation:
        for rep in list(product.Representation.Representations):
            geometry.unassign_representation(model,product=product,representation=rep)
            geometry.remove_representation(model,representation=rep)
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    rep=geometry.add_mesh_representation(model,context=context,vertices=[[tuple(Vector(v)+offset) for v in verts]],faces=[faces])
    geometry.assign_representation(model,product=product,representation=rep)
    obj['IfcGlobalId']=product.GlobalId
    def record(owner,title,values):
        old=get_psets(owner).get(title)
        p=model.by_id(old['id']) if old else pset.add_pset(model,product=owner,name=title)
        pset.edit_pset(model,pset=p,properties=values)
    record(product,'WallAStorageStudy',{'ConfirmedDepthMm':400,'Location':'wall_A_from_46mm_step_to_boiler_side_wall',
        'HeightStatus':'unset; 2000 mm illustrative representation only','ModuleWidthsStatus':'unset',
        'RearGapAndFinishStatus':'unset; footprint starts at rough wall for this study',
        'SideFitStatus':'survey taper envelope; filler and cabinet construction pending'})
    record(room,'Bathroom_WallAStorageRequirement',{'RequestedByUser':True,'DepthMm':400,
        'RunFrom':'46mm_wall_A_step','RunTo':'boiler_room_shared_wall','FinalHeightStatus':'unset',
        'FinalModuleWidthsStatus':'unset','StudyEnvelopeGlobalId':product.GlobalId})
    def front(name):
        o=bpy.data.objects[name]
        return min((o.matrix_world@Vector(v)).y for v in o.bound_box)
    area=(shoulder-side/2)*d
    report={'status':'footprint study; not fabrication dimensions','depth_mm':400,
        'rear_run_length_mm':round(shoulder*1000,1),'front_run_length_mm':round((shoulder-side)*1000,1),
        'occupied_floor_m2':round(area,3),'remaining_to_rough_B_mm':round((depth-d)*1000,1),
        'clear_to_countertop_mm':round((front('Bathroom countertop')-d)*1000,1),
        'clear_to_current_toilet_bowl_mm':round((front('Duravit factory IFC bowl and seat')-d)*1000,1),
        'clear_along_boiler_wall_to_rough_door_jamb_mm':round((s['BoilerDoorRoughJambFromWallAMm']/1000-d)*1000,1),
        'limitations':['wall finishes and rear gap reduce clearances','door swings and cabinet fronts not modeled','spare DN50 outlet lies under storage footprint; preserve accessible service space','2000mm height illustrative; module widths unset'],
        'global_id':product.GlobalId}
    assert old_ids<={o.GlobalId for o in model.by_type('IfcProduct')}
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    report['ifc_validation_errors']=len(logger.statements)
    model.write(str(project/'models/house.ifc'))
    (project/'exports/wall_a_storage_study.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
