"""Entrance-control surface marks on bathroom inside wallD.
50mm clearance and900mm AFF are user requirements.
68mm circles/71mm pitch are a separate illustrative layout, not selected box dimensions.
"""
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
    props=get_psets(room);controls=props["Bathroom_EntranceControls"]
    assert controls["RequiredWallFace"]=="bathroom_inside_face"
    scene=bpy.data.scenes["Bathroom - rough survey"];bpy.context.window.scene=scene
    reveal=bpy.data.objects["Yard door XPS - kitchen-side jamb"]
    points=[reveal.matrix_world@Vector(v) for v in reveal.bound_box]
    edge=max(p.y for p in points);wall=max(p.x for p in points)
    finished=props["Bathroom_RoughFloorXPSRequirements"]["FinishedTileTopAboveRoughScreedMm"]/1000
    z=finished+controls["MountingCenterHeightMm"]/1000
    radius=.034;pitch=.071;gap=.050
    start=edge+gap;centres=[start+radius+i*pitch for i in range(3)]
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
    for index,(name,label,y) in enumerate(zip(("light","fan","floor thermostat"),("СВІТЛО","ВЕНТ.","ПІДЛОГА"),centres),1):
        name_ifc="Bathroom entrance backbox "+name
        e=next((o for o in m.by_type("IfcJunctionBox") if o.Name==name_ifc),None)
        if e is None:
            e=root.create_entity(m,ifc_class="IfcJunctionBox",name=name_ifc)
            spatial.assign_container(m,products=[e],relating_structure=room)
        # Identity and placement only; no fabricated final box body/depth in IFC.
        matrix=np.eye(4);matrix[:3,3]=np.array([wall,y,z])-[4.230,.139,.100]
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
        "RequiredBackboxCount":3,"RequestedBathroomWall":"D","RequiredWallFace":"bathroom_inside_face",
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
      "# Three entrance backbox marks\n\n"
      "Inside bathroom wallD, shared with kitchenC. Centre height900mm above bathroom finished floor. "
      "50mm is interpreted edge-to-edge: from the rear/maxY edge of revealXPS to nearest marker/block edge. "
      f"XPS edgeY={edge*1000:.1f}mm; first circle edgeY={start*1000:.1f}; "
      f"illustrative centresY={', '.join(f'{v*1000:.1f}' for v in centres)}mm.\n\n"
      "68mm circles and71mm pitch are illustrative, not selected product dimensions. "
      "Only the Blender cutaway aid has illustrative recesses: boxes68x50mm, chases20x20mm. Source walls and insulation remain unchanged. IFC contains3junction-box identities with explicitly provisional "
      "centres and no invented final body/depth. Upper340mm tails are local continuation marks, not complete supply routes; lower thermostat chase is a proposed sensor-conduit path to floor, sensor position unknown.\n",
      encoding="utf-8")
    # Face the wall from the bathroom in schematic solid view.
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.shading.type="SOLID";area.spaces.active.shading.color_type="MATERIAL"
            area.spaces.active.shading.show_xray=False
            r=area.spaces.active.region_3d;r.view_location=Vector((wall,.20,.85))
            r.view_distance=1.5;r.view_rotation=Vector((-1,0,.03)).to_track_quat('Z','Y');r.view_perspective='ORTHO'
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"gap_mm":50,"height_aff_mm":900,"preview_centres_y_mm":[round(v*1000,1) for v in centres],
            "validation_errors":len(log.statements)}


def add_chase_marks(m,room,col,wall,centres,z,finished,line,text,orange,ink,grey):
    """Illustrative local chase envelopes, not approved structural recesses."""
    width=.020; depth=.020; box_depth=.050; top=z+.34
    # Replace only the cutaway aid by a shallow patch with three recess previews.
    old=bpy.data.objects.get("WallD local marking reference - cutaway aid")
    if old:bpy.data.objects.remove(old,do_unlink=True)
    def cube(name,location,size,mat):
        bpy.ops.mesh.primitive_cube_add(size=1,location=location)
        o=bpy.context.object;o.name=name;o.dimensions=size
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        for c in list(o.users_collection):c.objects.unlink(o)
        col.objects.link(o);o.data.materials.append(mat);o.show_in_front=False
        o["Status"]="ILLUSTRATIVE cutaway aid; not structural wall or approved cut"
        return o
    patch=cube("WallD local marking reference - cutaway aid",(wall+.03,.223,(finished+top+.08)/2),
               (.060,.354,top+.08-finished),grey)
    patch.hide_render=True
    def subtract(cutter):
        mod=patch.modifiers.new("Schematic recess","BOOLEAN");mod.operation="DIFFERENCE";mod.object=cutter
        bpy.context.view_layer.objects.active=patch
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter,do_unlink=True)
    for i,y in enumerate(centres,1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.034,depth=box_depth+.002,
            location=(wall+box_depth/2-.001,y,z),rotation=(0,math.pi/2,0))
        cutter=bpy.context.object;subtract(cutter)
        # Surface outlines denote groove width; recess visible in cutaway patch.
        low=z+.030
        cutter=cube("Temporary chase cutter",(wall+depth/2-.001,y,(low+top)/2),
                    (depth+.002,width,top-low),grey);subtract(cutter)
        for yy in (y-width/2,y+width/2):
            line("Cable chase "+str(i)+" edge",[(wall-.002,yy,low),(wall-.002,yy,top)],orange,.0008)
        line("Cable chase "+str(i)+" continuation",[(wall-.002,y-.014,top-.01),(wall-.002,y,top+.012),(wall-.002,y+.014,top-.01)],orange,.0008)
    # Separate sensor conduit: endpoint at floor is schematic, sensor position remains unknown.
    y=centres[2];end=z-.030
    cutter=cube("Temporary sensor chase cutter",(wall+depth/2-.001,y,(finished+end)/2),
                (depth+.002,width,end-finished),grey);subtract(cutter)
    for yy in (y-width/2,y+width/2):
        line("Floor sensor chase edge",[(wall-.002,yy,finished),(wall-.002,yy,end)],orange,.0008)
    text("Chase size note","ШТРОБИ 20×20* / ПРОДОВЖЕННЯ ↑",.22,top+.035,.009)
    text("Box depth note","ПІДРОЗЕТНИКИ Ø68 × 50* мм",.22,z-.10,.010)
    text("Sensor chase note","ДАТЧИК ПІДЛОГИ ↓",.23,finished+.06,.009)
    text("Provisional chase warning","* ПОПЕРЕДНЬО · НЕ РОЗМІРИ ДЛЯ МОНТАЖУ",.22,finished-.035,.007)
    data=get_psets(room).get("EntranceControlChaseProposal")
    group=m.by_id(data["id"]) if data else pset.add_pset(m,product=room,name="EntranceControlChaseProposal")
    pset.edit_pset(m,pset=group,properties={
      "Status":"schematic_local_marks_only; not_approved_cutting_dimensions",
      "PreviewChaseWidthMm":20,"PreviewChaseDepthMm":20,"PreviewBackboxDepthMm":50,
      "PreviewBackboxDiameterMm":68,"PreviewUpperTailLengthMm":340,
      "UpperRouteStatus":"local_continuation_arrows; power_source_and_full_route_unknown",
      "LowerRoutePurpose":"floor_thermostat_sensor_conduit; sensor_position_unknown",
      "FinalChaseWidthMm":None,"FinalChaseDepthMm":None,
      "StructuralRecessStatus":"not_cut_into_source_IFC_wall; approval_and_wall_structure_pending"})
    for e in m.by_type("IfcJunctionBox"):
        if (e.Name or "").startswith("Bathroom entrance backbox "):
            data=get_psets(e).get("EntranceControlMark")
            if data:pset.edit_pset(m,pset=m.by_id(data["id"]),properties={
              "GeometryStatus":"Blender_schematic_recess_preview; IFC_final_body_unset",
              "PreviewBackboxDepthMm":50})
