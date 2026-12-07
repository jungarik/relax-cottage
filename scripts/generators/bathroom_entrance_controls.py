"""Entrance-control surface marks on bathroom inside wallD.
50mm clearance and900mm AFF are user requirements.
68mm circles/71mm pitch are a separate illustrative layout, not selected box dimensions.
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
import math
import bpy
import numpy as np
import ifcopenshell,ifcopenshell.validate
from mathutils import Vector,Matrix
from ifcopenshell.api import root,spatial,geometry,pset
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project);m=ifcopenshell.open(str(project/"models/house.ifc"))
    original={o.GlobalId for o in m.by_type("IfcProduct")}
    room=next(o for o in m.by_type("IfcSpace") if o.Name=="Bathroom")
    from room_coordination import bathroom_offset
    frame=bathroom_offset(room)
    props=get_psets(room);controls=props["Bathroom_EntranceControls"]
    assert controls["RequiredWallFace"]=="bathroom_inside_face"
    scene=bpy.data.scenes["Bathroom - rough survey"];bpy.context.window.scene=scene
    reveal=bpy.data.objects["Yard door XPS - kitchen-side jamb"]
    points=[reveal.matrix_world@Vector(v) for v in reveal.bound_box]
    edge=max(p.y for p in points);wall=max(p.x for p in points)
    finished=props["Bathroom_RoughFloorXPSRequirements"]["FinishedTileTopAboveRoughScreedMm"]/1000
    z=finished+controls["MountingCenterHeightMm"]/1000
    radius=.034;pitch=.071;gap=.050
    start=edge+gap;centres=[start+radius+i*pitch for i in range(4)]
    assert abs((centres[0]-radius-edge)-gap)<1e-9
    assert abs(z-finished-.900)<1e-9
    col=bpy.data.collections.get("Bathroom entrance three backbox marks - proposed")
    if col is None:col=bpy.data.collections.new("Bathroom entrance three backbox marks - proposed")
    for name in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views"):
        s=bpy.data.scenes.get(name)
        if s and col.name not in s.collection.children:s.collection.children.link(col)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    old=bpy.data.collections.get("Bathroom entrance controls - illustrative")
    if old:
        for o in old.objects:
            o.hide_viewport=True;o.hide_render=True;o["Status"]="superseded_by_wallD_backbox_marks"
    def material(name,color):
        mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color=(*color,1);mat.use_nodes=True
        shader=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value=(*color,1)
        shader.inputs["Roughness"].default_value=.7
        return mat
    orange=material("Entrance layout orange",(.95,.28,.035))
    ink=material("Entrance layout dark",(.035,.045,.055))
    grey=material("WallD schematic reference surface",(.43,.45,.46))
    def line(name,pts,mat=orange,width=.001):
        data=bpy.data.curves.new(name,"CURVE");data.dimensions="3D";data.bevel_depth=width;data.bevel_resolution=2
        sp=data.splines.new("POLY");sp.points.add(len(pts)-1)
        for point,xyz in zip(sp.points,pts):point.co=(*xyz,1)
        obj=bpy.data.objects.new(name,data);col.objects.link(obj);data.materials.append(mat)
        obj.show_in_front=False;return obj
    # Text axes: local+X along-Y, local+Y along+Z, facing into bathroom(-X).
    basis=Matrix(((0,0,-1),(-1,0,0),(0,1,0)))
    def text(name,body,y,zz,size=.015,mat=ink):
        data=bpy.data.curves.new(name,"FONT");data.body=body;data.size=size;data.align_x="CENTER"
        obj=bpy.data.objects.new(name,data);col.objects.link(obj)
        obj.location=(wall-.026,y,zz);obj.rotation_euler=basis.to_euler();data.materials.append(mat)
        obj.show_in_front=False;return obj
    # The source scene intentionally omits this wall for cutaway viewing.
    # A small zero-thickness reference face locates the marks without creating a new wall.
    mesh=bpy.data.meshes.new("WallD marking reference")
    mesh.from_pydata([(wall,.046,z-.16),(wall,.40,z-.16),(wall,.40,z+.16),(wall,.046,z+.16)],[],[(0,3,2,1)])
    obj=bpy.data.objects.new("WallD local marking reference - cutaway aid",mesh);col.objects.link(obj);mesh.materials.append(grey)
    obj["Status"]="reference_surface_at_survey_wall_plane; not_new_wall_geometry";obj.hide_render=True
    entities=[]
    for index,(name,label,y) in enumerate(zip(("light","fan","floor thermostat","position 4"),("СВІТЛО","ВЕНТ.","ПІДЛОГА","4"),centres),1):
        name_ifc="Bathroom entrance backbox "+name
        e=next((o for o in m.by_type("IfcJunctionBox") if o.Name==name_ifc),None)
        if e is None:
            e=root.create_entity(m,ifc_class="IfcJunctionBox",name=name_ifc)
            spatial.assign_container(m,products=[e],relating_structure=room)
        # Identity and placement only; no fabricated final box body/depth in IFC.
        matrix=np.eye(4);matrix[:3,3]=np.array([wall,y,z])+frame
        geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=True)
        data=get_psets(e).get("EntranceControlMark")
        p=m.by_id(data["id"]) if data else pset.add_pset(m,product=e,name="EntranceControlMark")
        pset.edit_pset(m,pset=p,properties={
            "Function":name,"BathroomWall":"D","WallFace":"bathroom_inside",
            "HeightAboveFinishedFloorMm":900,"PlacementStatus":"surface_mark_only; centre_provisional_until_box_selected",
            "RequiredNearestBlockEdgeToRevealXPSMm":50,
            "ClearanceReference":"maxY_edge_of_kitchen_side_reveal_XPS_to_nearest_circle_edge",
            "GapInterpretationStatus":"edge_to_edge_design_interpretation",
            "FinalBoxDiameterMm":None,"FinalBoxDepthMm":None,
            "PreviewCircleDiameterMm":68,"PreviewPitchMm":71,
            "PreviewCentreYMm":round(y*1000,1),
            "PreviewWallPlaneXMm":round(wall*1000,1),
            "PreviewCentreAboveRoughScreedMm":round(z*1000,1),
            "FinalProductStatus":"unselected",
            "GeometryStatus":"no_recess_or_final_body_modelled; Blender_curve_mark_only",
            "WetZoneStatus":"exact_zone_and_selected_device_check_pending"})
        pts=[(wall-.002,y+radius*math.cos(k*math.tau/96),z+radius*math.sin(k*math.tau/96)) for k in range(97)]
        ring=line("Backbox mark "+str(index)+" - "+label,pts)
        ring["IFC GlobalId"]=e.GlobalId;ring["Status"]="ILLUSTRATIVE68mm; no_hole_cut"
        line("Backbox centre "+str(index)+" horizontal",[(wall-.002,y-.009,z),(wall-.002,y+.009,z)],ink,.0005)
        line("Backbox centre "+str(index)+" vertical",[(wall-.002,y,z-.009),(wall-.002,y,z+.009)],ink,.0005)
        text("Backbox label "+str(index),label,y,z-.060,.012)
        entities.append(e)
    # 50mm edge-to-edge dimension above the first mark.
    x=wall-.026;dim_z=z+.105
    line("50mm clearance dimension",[(x,edge,dim_z),(x,start,dim_z)],ink,.0006)
    for y in (edge,start):
        line("50mm dimension witness",[(x,y,z+.055),(x,y,z+.120)],ink,.0005)
        line("50mm dimension tick",[(x,y-.003,dim_z-.004),(x,y+.003,dim_z+.004)],ink,.0007)
    text("Clearance label","50 мм",(edge+start)/2,dim_z+.010,.014)
    # Height from the actual finished-floor reference.
    hy=.36
    line("900mm AFF dimension",[(x,hy,finished),(x,hy,z)],ink,.0006)
    for zz in (finished,z):line("Height dimension witness",[(x,hy-.010,zz),(x,hy+.010,zz)],ink,.0006)
    text("Control height label","900 мм",hy+.020,(finished+z)/2,.020)
    text("Wall identifier","СТІНА D · САНВУЗОЛ",.245,z+.137,.012)
    pset.edit_pset(m,pset=m.by_id(controls["id"]),properties={
        "RequiredBackboxCount":4,"RequestedBathroomWall":"D","RequiredWallFace":"bathroom_inside_face",
        "RevealInsulationEdgeClearanceMm":50,
        "RevealInsulationClearanceReference":"insulation_edge_to_nearest_block_edge_along_wall_positiveY",
        "GapInterpretationStatus":"edge_to_edge_design_interpretation",
        "MountingStatus":"900mm_AFF_confirmed;50mm_XPS_edge_gap_requested;box_dimensions_and_series_pending",
        "PreviewWallStatus":"current_wallD_inside_surface_marks",
        "PreviewCircleDiameterMm":68,"PreviewPitchMm":71,
        "PreviewFirstCentreFromRevealXPSEdgeMm":84,
        "PreviewFirstCentreYMm":round(centres[0]*1000,1),
        "ExactDoorOffsetMm":None,
        "ThermostatSensorModeStatus":"inside_bathroom; selected_controller_and_sensor_mode_pending"})
    add_chase_marks(m,room,col,wall,centres,z,finished,line,text,orange,ink,grey)
    assert all(original_id in {o.GlobalId for o in m.by_type("IfcProduct")} for original_id in original)
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    m.write(str(project/"models/house.ifc"))
    (project/"exports/entrance_control_marks.md").write_text(
      "# Four entrance backbox marks\n\n"
      "Inside bathroom wallD, shared with kitchenC. Centre height900mm above bathroom finished floor. "
      "50mm is interpreted edge-to-edge: from the rear/maxY edge of revealXPS to nearest marker/block edge. "
      f"XPS edgeY={edge*1000:.1f}mm; first circle edgeY={start*1000:.1f}; "
      f"illustrative centresY={', '.join(f'{v*1000:.1f}' for v in centres)}mm.\n\n"
      "68mm circles and71mm pitch are illustrative, not selected product dimensions. "
      "Only the Blender cutaway aid has illustrative recesses: boxes68x45mm, upper and lower chases25x25mm. Source walls and insulation remain unchanged. IFC contains four junction-box identities with explicitly provisional "
      "centres and no invented final body/depth. One25x25mm proposed vertical chase rises from the central box to the existing sloping ceiling; boxes are hollow68x45mm envelopes, matching the countertop study. One separate25x25mm floor-heating descent runs from the thermostat box bottom to finished floor120mm above rough screed; descent length866mm. Heating cable and sensor positions beyond the wall remain unselected.\n",
      encoding="utf-8")
    # Face the wall from the bathroom in schematic solid view.
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.shading.type="SOLID";area.spaces.active.shading.color_type="MATERIAL"
            area.spaces.active.shading.show_xray=False
            r=area.spaces.active.region_3d;r.view_location=Vector((wall,.20,1.35))
            r.view_distance=3.3;r.view_rotation=Vector((-1,0,.03)).to_track_quat('Z','Y');r.view_perspective='ORTHO'
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"gap_mm":50,"height_aff_mm":900,"preview_centres_y_mm":[round(v*1000,1) for v in centres],
            "validation_errors":len(log.statements)}


def add_chase_marks(m,room,col,wall,centres,z,finished,line,text,orange,ink,grey):
    """One central rise and hollow backboxes, matching the countertop study."""
    survey=get_psets(room)["Bathroom_ConstructionSurvey"]
    y=centres[1]
    # Same existing lower surveyed ceiling plane used by finish design.
    ya=survey["WallAStepDepthMm"]/1000
    yb=survey["WallAToBFromProjectionToBoilerRoomMm"]/1000
    za=survey["WallAHeightMinMm"]/1000;zb=survey["WallBHeightMinMm"]/1000
    top=za+(zb-za)*(y-ya)/(yb-ya)
    width=.025;depth=.025;box_depth=.045;bottom=z+.034
    old=bpy.data.objects.get("WallD local marking reference - cutaway aid")
    if old:bpy.data.objects.remove(old,do_unlink=True)
    context=next(c for c in m.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    def body(e,vertices,faces):
        if e.Representation:
            for rep in list(e.Representation.Representations):
                geometry.unassign_representation(m,product=e,representation=rep)
                geometry.remove_representation(m,representation=rep)
        rep=geometry.add_mesh_representation(m,context=context,vertices=[vertices],faces=[faces])
        geometry.assign_representation(m,product=e,representation=rep)
    for index,cy in enumerate(centres,1):
        e=next(o for o in m.by_type("IfcJunctionBox") if (o.Name or "")=="Bathroom entrance backbox "+("light","fan","floor thermostat","position 4")[index-1])
        local=[]
        for x,r in ((0,.034),(box_depth,.034),(box_depth,.032),(0,.032)):
            local.extend((x,r*math.cos(i*math.tau/64),r*math.sin(i*math.tau/64)) for i in range(64))
        faces=[(j*64+i,j*64+(i+1)%64,((j+1)%4)*64+(i+1)%64,((j+1)%4)*64+i) for j in range(4) for i in range(64)]
        mesh=bpy.data.meshes.new("Entrance backbox shell");mesh.from_pydata([(wall+x,cy+yy,z+zz) for x,yy,zz in local],[],faces);mesh.update()
        obj=bpy.data.objects.new("Entrance hollow backbox "+str(index),mesh);col.objects.link(obj);mesh.materials.append(orange)
        obj["IFC GlobalId"]=e.GlobalId;obj["Status"]="proposed68x45mm; matches_countertop_study; final_product_unselected";obj.show_in_front=False
        body(e,local,faces)
        data=get_psets(e)["EntranceControlMark"]
        pset.edit_pset(m,pset=m.by_id(data["id"]),properties={"GeometryStatus":"proposed_hollow_box_body_same_as_countertop_study","PreviewBackboxDepthMm":45})
    name="Bathroom entrance central cable chase - proposed recess"
    e=next((o for o in m.by_type("IfcBuildingElementProxy") if o.Name==name),None)
    if e is None:
        e=root.create_entity(m,ifc_class="IfcBuildingElementProxy",name=name);spatial.assign_container(m,products=[e],relating_structure=room)
    e.ObjectType="PROPOSED_CABLE_CHASE"
    h=top-bottom
    vertices=[(xx,yy,zz) for xx in (0,depth) for yy in (-width/2,width/2) for zz in (0,h)]
    faces=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    body(e,vertices,faces)
    matrix=np.eye(4);matrix[:3,3]=np.array([wall,y,bottom])+frame
    geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=True)
    for d in (0,depth):
        o=line("Entrance single central chase outline",[(wall+d-.001,y-width/2,bottom),(wall+d-.001,y-width/2,top),(wall+d-.001,y+width/2,top),(wall+d-.001,y+width/2,bottom),(wall+d-.001,y-width/2,bottom)],orange,.0015)
        o["IFC GlobalId"]=e.GlobalId
    # Separate floor-heating descent, terminating at the saved finished-floor plane.
    lower_y=centres[2];lower_top=z-.034;lower_h=lower_top-finished
    lower_name="Bathroom entrance floor heating downward chase - proposed recess"
    lower=next((o for o in m.by_type("IfcBuildingElementProxy") if o.Name==lower_name),None)
    if lower is None:
        lower=root.create_entity(m,ifc_class="IfcBuildingElementProxy",name=lower_name)
        spatial.assign_container(m,products=[lower],relating_structure=room)
    lower.ObjectType="PROPOSED_CABLE_CHASE"
    lower_vertices=[(xx,yy,zz) for xx in (0,depth) for yy in (-width/2,width/2) for zz in (0,lower_h)]
    body(lower,lower_vertices,faces)
    matrix=np.eye(4);matrix[:3,3]=np.array([wall,lower_y,finished])+frame
    geometry.edit_object_placement(m,product=lower,matrix=matrix,is_si=True)
    for d in (0,depth):
        o=line("Entrance floor heating downward chase outline",[(wall+d-.001,lower_y-width/2,finished),(wall+d-.001,lower_y-width/2,lower_top),(wall+d-.001,lower_y+width/2,lower_top),(wall+d-.001,lower_y+width/2,finished),(wall+d-.001,lower_y-width/2,finished)],orange,.0015)
        o["IFC GlobalId"]=lower.GlobalId
    text("Floor heating descent label","ТЕПЛА ПІДЛОГА · ДО ЧИСТОВОЇ ПІДЛОГИ",.22,finished-.035,.008)
    assert abs(finished-.120)<1e-9 and abs(lower_h-.866)<1e-9
    text("Chase size note","ОДНА ШТРОБА 25×25* ДО СТЕЛІ",.22,top+.035,.011)
    text("Box depth note","ПІДРОЗЕТНИКИ Ø68 × 45* мм",.22,z-.10,.010)
    text("Provisional chase warning","* ПОПЕРЕДНІ РОЗМІРИ, ЯК НАД СТІЛЬНИЦЕЮ",.22,z-.14,.007)
    data=get_psets(room).get("EntranceControlChaseProposal")
    group=m.by_id(data["id"]) if data else pset.add_pset(m,product=room,name="EntranceControlChaseProposal")
    pset.edit_pset(m,pset=group,properties={
      "Status":"single_central_rise_to_existing_ceiling; proposed_dimensions_match_countertop_study",
      "UpperChaseCount":1,"CentralBackboxIndex":2,
      "PreviewChaseWidthMm":25,"PreviewChaseDepthMm":25,"PreviewBackboxDepthMm":45,
      "PreviewBackboxDiameterMm":68,"PreviewUpperTailLengthMm":None,
      "ChaseTopAboveRoughScreedMm":round(top*1000,3),"ChaseBottomAboveRoughScreedMm":round(bottom*1000,3),
      "ChaseTopReference":"existing_lower_surveyed_sloping_ceiling_plane; endpoint_projection_not_new_measurement",
      "UpperRouteStatus":"one_vertical_chase_from_centre_box_to_ceiling_confirmed_by_user",
      "LowerRoutePurpose":"floor_heating_from_thermostat_box_to_finished_floor_confirmed_by_user",
      "LowerChaseCount":1,"LowerBackboxIndex":3,
      "LowerChaseBottomAboveRoughScreedMm":round(finished*1000,3),
      "LowerChaseTopAboveRoughScreedMm":round(lower_top*1000,3),
      "LowerChaseEndReference":"bathroom_finished_floor; not_rough_screed",
      "FinalChaseWidthMm":None,"FinalChaseDepthMm":None,
      "StructuralRecessStatus":"proposed_envelope_only; source_walls_and_insulation_uncut"})
    assert top>bottom and len([o for o in col.objects if o.name.startswith("Entrance single central chase outline")])==2
