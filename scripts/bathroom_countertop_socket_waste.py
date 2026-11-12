"""Basin/washer socket drainage proposal using saved IFC pipe/fitting/reducer library.
Preserves wall outlet axes and surveyed riser; no masonry or XPS cut.
"""
from pathlib import Path
import math,sys,importlib
import bpy
import numpy as np
import ifcopenshell,ifcopenshell.geom,ifcopenshell.validate
from ifcopenshell.api import root,spatial,geometry,pset,system
from ifcopenshell.util.element import get_psets
from mathutils import Vector

def build(project):
    project=Path(project);sys.path.insert(0,str(project/"scripts"))
    import pipe_socket_geometry as sg, reducer_geometry as rg, fitting_catalog as fc
    for module in (sg,rg,fc):importlib.reload(module)
    m=ifcopenshell.open(str(project/"models/house.ifc"))
    original={o.GlobalId for o in m.by_type("IfcProduct")}
    room=next(o for o in m.by_type("IfcSpace") if o.Name=="Bathroom")
    rg.import_types(m,project);fc.import_catalog(m,project)
    library=next(o for o in m.by_type("IfcGroup") if o.Name=="Waste pipe socket profiles - user drawing")
    profile=get_psets(library)["UserSocketProfile_DN40"]
    profile50=get_psets(library)["UserSocketProfile_DN50"]
    reducer_type=rg.get_type(m);reducer_props=get_psets(reducer_type)["UserReducerTable"]
    assert reducer_props["article"]=="172710", "Re-evaluate this route before choosing the retained concentric alternative"
    context=next(o for o in m.by_type("IfcGeometricRepresentationSubContext") if o.ContextIdentifier=="Body")
    old=bpy.data.collections["Countertop waste - concealed wall B"]
    for o in old.objects:
        if o.name.startswith(("Washer ·","Washbasin ·","Ø40","Ø50","washer Ø40","washbasin Ø40")):
            o.hide_set(True);o.hide_render=True;o["Status"]="superseded_socket_assembly; retained_reference"
    col=bpy.data.collections.get("Countertop waste - shared socket assembly")
    if col is None:col=bpy.data.collections.new("Countertop waste - shared socket assembly")
    for name in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views"):
        scene=bpy.data.scenes.get(name)
        if scene and col.name not in scene.collection.children:scene.collection.children.link(col)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    mat=bpy.data.materials.get("Shower drainage schematic")
    parts=[];products=[]
    def mesh(name,v,f):
        data=bpy.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
        obj=bpy.data.objects.new(name,data);col.objects.link(obj);data.materials.append(mat)
        obj.show_in_front=False;return obj
    def product(name,obj,kind="IfcPipeFitting",predefined="BEND",article=None,properties=None):
        aliases={"Countertop waste DN50 floor bend":"Countertop waste DN40 floor bend",
                 "Countertop waste DN50 single floor socket":"Countertop waste DN50 double socket172510",
                 "Countertop waste HTR172710 eccentric50_40":"Countertop waste HTR112715 50_40"}
        e=next((x for x in m.by_type("IfcProduct") if x.Name==name),None)
        if e is None and name in aliases:e=next((x for x in m.by_type("IfcProduct") if x.Name==aliases[name]),None)
        if e:e.Name=name
        if e is None:e=root.create_entity(m,ifc_class=kind,name=name,predefined_type=predefined);spatial.assign_container(m,products=[e],relating_structure=room)
        elif not e.is_a(kind):e=root.reassign_class(m,product=e,ifc_class=kind,predefined_type=predefined)
        if e.Representation:
            for r in list(e.Representation.Representations):
                geometry.unassign_representation(m,product=e,representation=r);geometry.remove_representation(m,representation=r)
        if obj is not None:
            v=[tuple(np.array(x.co)-[4.230,.139,.100]) for x in obj.data.vertices]
            f=[tuple(x.vertices) for x in obj.data.polygons]
            rep=geometry.add_mesh_representation(m,context=context,vertices=[v],faces=[f])
            geometry.assign_representation(m,product=e,representation=rep)
        geometry.edit_object_placement(m,product=e,matrix=np.eye(4),is_si=True)
        data=get_psets(e).get("CountertopSocketWaste")
        p=m.by_id(data["id"]) if data else pset.add_pset(m,product=e,name="CountertopSocketWaste")
        pset.edit_pset(m,pset=p,properties={
            "Status":"proposed_socket_assembly; installation_pending",
            "NominalODMm":40,"WallThicknessMm":1.8,"SocketMaxODMm":53,"SocketAxialLengthMm":55,
            "SocketProfile":"shared_with_shower; pipe_socket_geometry",
            "SealAndAxialGrooveDetails":"schematic_not_dimensioned",
            **(properties or {})})
        if article:
            from ifcopenshell.api import type as typ
            t=rg.get_type(m,article) if article in ("112715","115705","172710") else fc.get_type(m,article)
            typ.assign_type(m,related_objects=[e],relating_type=t,should_map_representations=False)
        if obj is not None:obj["IFC GlobalId"]=e.GlobalId;products.append(e)
        return e
    def unit(v):v=np.array(v,float);return v/np.linalg.norm(v)
    def elbow(name,P,u,v,z1=21,z2=23.2,l1=46,article=None,extra=None,dn=40):
        u=unit(u);v=unit(v)
        vv,ff,info=sg.elbow_mesh(P,u,v,dn,z1,z2,l1,profile if dn==40 else profile50)
        obj=mesh(name,vv,ff)
        entity=product(name,obj,article=article,properties={
            **{k:x for k,x in info.items() if not isinstance(x,list)},
            "NominalODMm":dn,"SocketMaxODMm":profile["SocketMaxODMm"] if dn==40 else profile50["SocketMaxODMm"],
            **(extra or {})})
        return entity,info
    def pipe(name,mouth,tip):
        vv,ff=sg.socket_pipe_mesh(mouth,tip,40,profile);obj=mesh(name,vv,ff)
        return product(name,obj,"IfcPipeSegment","RIGIDSEGMENT",
            properties={"AxisLengthMm":round(float(np.linalg.norm(np.array(tip)-mouth))*1000,1)})
    down=np.array([0,0,-1.]);diag=np.array([1,0,-1.])/math.sqrt(2)
    # Solve the wall-stack setback for a direct foot-spigot/reducer connection.
    floor_flow=unit([0,-1,-.03]);cosine=-floor_flow[1]
    offset=reducer_props["AxisOffsetMm"]/1000
    required_axis=(67-45.5+84.3-45.5+reducer_props["h_mm"])/1000
    Y=2.019+cosine*(required_axis-offset*.03)
    rough_wall=2.139;floor=.120;wall=Y-.0782
    wall_projection=(rough_wall-wall)*1000
    Pwasher=np.array([.23,Y,.770]);Pbasin=np.array([1.03,Y,.840])
    ew,iw=elbow("Bathroom washer waste outlet",Pwasher,[0,1,0],down,
        extra={"WallSocketFaceY":wall,"AxisAboveFinishedFloorMm":650,"AxisFromBoilerWallMm":300,
               "OutletGeometry":"integral_elbow_socket_faces_room"})
    eb,ib=elbow("Bathroom washbasin waste outlet",Pbasin,[0,1,0],down,
        extra={"WallSocketFaceY":wall,"AxisAboveFinishedFloorMm":720,"AxisFromBoilerWallMm":1100,
               "OutletGeometry":"integral_elbow_socket_faces_room"})
    assert abs(iw["SocketMouth"][1]-wall)<1e-9 and abs(ib["SocketMouth"][1]-wall)<1e-9
    w1=np.array([.23,Y,.6795]);w2=np.array([.42,Y,.4895])
    ew1,wi1=elbow("Washer waste DN40 upper45",w1,down,diag,10,14,44,"111120")
    wp=pipe("Washer waste DN40 diagonal socket pipe",w1+diag*.0105,w2-diag*.0237)
    ew2,wi2=elbow("Washer waste DN40 lower45",w2,diag,down,10,14,44,"111120")
    # Main/branch dimensions from user's111200 table: z1=10,z2=50,z3=50,L104.
    teeP=np.array([.42,Y,.374]);up=np.array([0,0,1.]);branch=unit([1,0,1])
    top=teeP+up*.105;bottom=teeP-up*.054;branchmouth=teeP+branch*.105
    vv,ff=sg.socket_pipe_mesh(top,bottom,40,profile);main=mesh("Countertop waste DN40 45 wye",vv,ff)
    vv,ff=sg.socket_pipe_mesh(branchmouth,teeP-branch*.002,40,profile);side=mesh("temporary wye arm",vv,ff)
    def boolean(target,tool,operation):
        mod=target.modifiers.new("Open pipe junction","BOOLEAN");mod.operation=operation;mod.object=tool
        bpy.context.view_layer.objects.active=target;bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(tool,do_unlink=True)
    boolean(main,side,"UNION")
    def bore(a,b,r):
        a=Vector(a);b=Vector(b)
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=(b-a).length,location=(a+b)/2)
        o=bpy.context.object;o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
    boolean(main,bore(bottom-up*.005,top+up*.005,.0182),"DIFFERENCE")
    boolean(main,bore(teeP-branch*.040,branchmouth+branch*.005,.0182),"DIFFERENCE")
    # Socket bores are preserved by the original hollow profile; the cuts connect the branches internally.
    tee=product("Countertop waste DN40 45 wye",main,predefined="JUNCTION",article="111200",
        properties={"z1Mm":10,"z2Mm":50,"z3Mm":50,"LMm":104,
                    "BodyContour":"simplified_boolean_union; dimensioned_endpoint_anchors"})
    # Preserve the earlier3% gravity fall of the basin common run.
    run=unit([-1,0,-.03]);b2=np.array([1.03,Y,.5475]);b3=np.array([.58,Y,.534])
    eb2,bi2=elbow("Basin waste DN40 turn into3percent run",b2,down,run,
        extra={"AngleSelection":"modified88.28degree_geometry; selected_fitting_and_joint_tolerance_pending"})
    bp1=pipe("Basin waste DN40 vertical socket pipe",Pbasin+down*.0215,np.array(bi2["SocketMouth"])+down*.0453)
    bp2=pipe("Basin waste DN40 common socket run",b2+run*.0215,b3-run*.0237)
    eb3,bi3=elbow("Basin waste DN40 turn toward wye",b3,run,-branch,10,14,44,
        extra={"ReferenceArticle":"111120","AngleSelection":"modified43.28degrees_for_existing3percent_run; not_exact_catalogue45"})
    bp3=pipe("Basin waste DN40 wye link",b3-branch*.0105,teeP+branch*.0597)
    # Foot route into surveyed riser490 from C and120 from B.
    out=np.array([.420,2.019])
    footP=np.array([.42,Y,.086]);toward=unit([0,-1,-.03])
    foot,fi=elbow("Countertop waste DN40 wall foot bend",footP,down,toward,
        extra={"AngleSelection":"modified88.28degree_geometry; selected_fitting_pending"})
    collector=pipe("Countertop waste DN40 collector socket pipe",teeP+up*(-.0105),
        np.array(fi["SocketMouth"])+down*.0453)
    floorP=np.array([.42,2.019,.086-.03*(Y-2.019)-offset/(-toward[1])])
    bend,fl=elbow("Countertop waste DN50 floor bend",floorP,toward,down,25.5,28.3,49,
        extra={"AngleSelection":"modified88.28degrees_for3percent_run; body_anchors172140_shared_socket56",
               "ReferenceArticle":"172140_shared_socket_variant"},dn=50)
    # Horizontal reducer50 male enters the50 bend;40 pipe enters its40 female socket.
    tip=np.array(fl["SocketMouth"])+toward*.0455
    reducer_mouth=rg.mouth_from_tip(tip,toward,reducer_props)
    # The longer eccentric reducer mates directly with the foot bend; no short socket pipe.
    floorpipe=product("Countertop waste DN40 floor socket run",None,"IfcPipeSegment","RIGIDSEGMENT",
        properties={"Status":"superseded_by_long_eccentric_reducer_direct_connection"})
    for rel in floorpipe.IsNestedBy:
        for port0 in rel.RelatedObjects:
            if port0.is_a("IfcDistributionPort"):system.disconnect_port(m,port=port0)
    for rel in list(floorpipe.HasAssignments):
        if rel.is_a("IfcRelAssignsToGroup") and rel.RelatingGroup.is_a("IfcSystem"):
            system.unassign_system(m,products=[floorpipe],system=rel.RelatingGroup)
    vv,ff=rg.reducer_mesh(reducer_mouth,toward,reducer_props);obj=mesh("Countertop waste HTR172710 eccentric50_40",vv,ff)
    reducer=product("Countertop waste HTR172710 eccentric50_40",obj,predefined="TRANSITION",article="172710",
        properties={"NominalODMm":50,"d1Mm":50,"d2Mm":41.1,"d3Mm":None,"hMm":104.5,
          "AxisOffsetMm":5.1,"OffsetDirection":"DN50_down_relative_DN40",
          "OffsetSource":"manufacturer_STEP_axes",
          "SocketAxialLengthMm":46,"LargePlainLegMm":46,
          "Orientation":"horizontal_run_with3percent_fall","Location":"floor_build_up_before_DN50_downbend",
          "LocationRequirementStatus":"confirmed_by_user",
          "ReducerWallAndSeal":"illustrative; undimensioned","Engagement40Mm":45.5,"Engagement50Mm":45.5,
          "SocketMaxODMm":53.9,"SocketProfile":"user172710_eccentric_reducer",
          "TopAboveRoughScreedMm":round(max(v.co.z for v in obj.data.vertices)*1000,1),
          "BottomAboveRoughScreedMm":round(min(v.co.z for v in obj.data.vertices)*1000,1)})
    end=np.array(fl["PlainTip"])
    # ONE floor socket, not a double socket: only its lower barrel may cross Z0.
    socket_mouth=end+up*.0477
    socket_bottom=np.array([.42,2.019,-.030])
    vv,ff=sg.socket_pipe_mesh(socket_mouth,socket_bottom,50,profile50)
    obj=mesh("Countertop waste DN50 single floor socket",vv,ff)
    collar_low=float(socket_mouth[2])-.26*.056
    assert collar_low>0
    coupling=product("Countertop waste DN50 single floor socket",obj,predefined="CONNECTOR",
        properties={"NominalODMm":50,"SocketMaxODMm":63,"SocketAxialLengthMm":56,
          "ReferenceArticle":None,"SupersededComponent":"172510_double_socket",
          "OverallLengthMm":round(float(socket_mouth[2]-socket_bottom[2])*1000,1),
          "SocketDepthMm":None,"Source":"UserSocketProfile_DN50",
          "SocketProfile":"UserSocketProfile_DN50",
          "Location":"existing_DN50_axis_floor_head_proposal",
          "ConservativeSealCollarMinAboveRoughScreedMm":round(collar_low*1000,1),
          "FloorRule":"sealing_collar_entirely_above_Z0; only_lower_plain_barrel_crosses_floor",
          "ExistingPipeHeadStatus":"verify_or_replace_head_to_provide_single_socket; not_surveyed_as_existing",
          "BelowFloorGeometryStatus":"proposed_barrel_envelope_not_existing_pipe_survey"})
    cut=socket_bottom;coupling_bottom=socket_bottom;coupling_top=socket_mouth
    # Create connectivity graph. Ports are located at proposed engagement interfaces, not claimed as-built.
    net=next((x for x in m.by_type("IfcDistributionSystem") if x.Name=="Bathroom countertop waste - socket assembly"),None)
    if net is None:net=system.add_system(m,ifc_class="IfcDistributionSystem");net.Name="Bathroom countertop waste - socket assembly";net.PredefinedType="DRAINAGE"
    system.assign_system(m,products=products,system=net)
    def port(e,label,point,flow):
        name=e.Name+" / "+label
        p=next((p for p in m.by_type("IfcDistributionPort") if p.Name==name),None)
        if p is None:p=system.add_port(m,element=e);p.Name=name
        p.FlowDirection=flow;matrix=np.eye(4);matrix[:3,3]=np.array(point)-[4.230,.139,.100]
        geometry.edit_object_placement(m,product=p,matrix=matrix,is_si=True);return p
    edges=[
      (ew,ew1,iw["PlainTip"]),(ew1,wp,wi1["PlainTip"]),(wp,ew2,w2-diag*.0237),(ew2,tee,wi2["PlainTip"]),
      (eb,bp1,ib["PlainTip"]),(bp1,eb2,np.array(bi2["SocketMouth"])+down*.0453),
      (eb2,bp2,bi2["PlainTip"]),(bp2,eb3,b3-run*.0237),(eb3,bp3,bi3["PlainTip"]),
      (bp3,tee,teeP+branch*.0597),(tee,collector,bottom),(collector,foot,np.array(fi["SocketMouth"])+down*.0453),
      (foot,reducer,fi["PlainTip"]),
      (reducer,bend,tip),(bend,coupling,end)]
    counts={}
    for first,second,point in edges:
        counts[first.id()]=counts.get(first.id(),0)+1;counts[second.id()]=counts.get(second.id(),0)+1
        a=port(first,"out"+str(counts[first.id()]),point,"SOURCE")
        b=port(second,"in"+str(counts[second.id()]),point,"SINK")
        system.connect_port(m,port1=a,port2=b,direction="SOURCE")
    for e,point in [(ew,iw["SocketMouth"]),(eb,ib["SocketMouth"]),(coupling,cut)]:
        port(e,"external",point,"SINK" if e!=coupling else "SOURCE")
    data=get_psets(room)["Bathroom_CountertopWasteDesign"]
    pset.edit_pset(m,pset=m.by_id(data["id"]),properties={
        "Status":"shared_DN40_socket_assembly_proposal",
        "WallPipeAxisBehindInsideFaceMm":round((Y-rough_wall)*1000,2),
        "ProposedChaseDepthMm":math.ceil((Y-rough_wall)*1000+26.5),
        "WallOutletFace":"proposed_projecting_from_wall_for_long_eccentric_reducer_fit",
        "WallSocketProjectionFromRoughFaceMm":round(wall_projection,2),
        "WallSocketProjectionFromProposedFinishMm":round(wall_projection-20,2),
        "ChaseStructuralApprovalStatus":"not_approved; increased_socket_envelope_requires_verification",
        "RiserFittingReference":"HTsafeR172710 eccentric50/40 h104.5 offset5.1_down",
        "ReducerPlacement":"horizontal_floor_run_before_DN50_downbend",
        "ReducerPlacementStatus":"confirmed_by_user",
        "ProposedRiserCutAboveRoughScreedMm":None,
        "FloorSealRule":"no_rubber_seal_or_sealing_collar_below_rough_screed",
        "FloorSocketSealCollarMinAboveRoughScreedMm":round(collar_low*1000,1),
        "LowestCouplingAboveRoughScreedMm":round(float(coupling_bottom[2])*1000,1),
        "CommonPipeDiameterMm":40,"ExistingRiserDiameterMm":50,
        "EngagementAudit":"Socket engagement audit - countertop",
        "AssemblyAllowanceStatus":"modeled_stop_reference; pipe2mm_gap; fitting_plain_leg_limit; verify_products",
        "WasherAxisAboveFinishedFloorMm":650,"BasinAxisAboveFinishedFloorMm":720,
        "ExistingSurveyPreserved":True,
        "FittingAngleStatus":"exact45 washer/wye; basin_and_foot_modified_angles_pending_selected_products",
        "HydraulicCapacityStatus":"combined_washer_basin_capacity_not_calculated"})
    import socket_engagement_audit as audit
    importlib.reload(audit)
    audit_rows=audit.record(m,project,"countertop",[
      ("Washer outlet to45",26,iw["PlainTip"],wi1["SocketMouth"],down,47.3,46),
      ("Washer45 to pipe",34,wi1["PlainTip"],w1+diag*.0105,diag,47.3,44),
      ("Washer pipe to45",45,w2-diag*.0237,wi2["SocketMouth"],diag,47.3,None),
      ("Washer45 to wye",29,wi2["PlainTip"],top,down,47.3,44),
      ("Basin outlet to pipe",22,ib["PlainTip"],Pbasin+down*.0215,down,47.3,46),
      ("Basin vertical pipe to bend",45,np.array(bi2["SocketMouth"])+down*.0453,bi2["SocketMouth"],down,47.3,None),
      ("Basin bend to common pipe",47,bi2["PlainTip"],b2+run*.0215,run,47.3,46),
      ("Basin common pipe to bend",45,b3-run*.0237,bi3["SocketMouth"],run,47.3,None),
      ("Basin bend to wye link",34,bi3["PlainTip"],b3-branch*.0105,-branch,47.3,44),
      ("Basin link to wye",40,teeP+branch*.0597,branchmouth,-branch,47.3,None),
      ("Wye to collector",24,bottom,teeP+up*(-.0105),down,47.3,44),
      ("Collector to foot bend",45,np.array(fi["SocketMouth"])+down*.0453,fi["SocketMouth"],down,47.3,None),
      ("Foot bend to eccentric40 socket",None,fi["PlainTip"],reducer_mouth,toward,46,46),
      ("Reducer to50 bend",44.4,tip,fl["SocketMouth"],toward,48.16,46),
      ("Floor50 bend to socket",40,end,socket_mouth,down,48.16,49)])
    # Receiving parts are placed deeper; axes of the two wall outlets remain unchanged.
    # Retained old riser reference remains a survey; proposed cut is separately recorded.
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    assert original.issubset({x.GlobalId for x in m.by_type("IfcProduct")})
    settings=ifcopenshell.geom.settings()
    for e in products:
        assert ifcopenshell.geom.create_shape(settings,e).geometry.verts
    m.write(str(project/"models/house.ifc"))
    (project/"exports/countertop_socket_waste.md").write_text(
      "# Basin/washer — default eccentric172710\n\n"
      "Previous concentric112715 is retained as an IFC library type but is no longer the active default. "
      "Eccentric172710:104.5 mm overall,40 socket46 mm,50 plain leg46 mm, "
      "socket collar53.9 mm, approximate combined lateral envelope59 mm. "
      "Axis offset5.1 mm is extracted from manufacturerSTEP cylinders. DN50 is rolled downward.\n\n"
      f"Wall stack axis now {(Y-rough_wall)*1000:.2f} mm behind roughB; outlet sockets project "
      f"{wall_projection-20:.2f} mm beyond the proposed20 mm wall finish. This is a fit proposal, not a survey. "
      "ConfirmedX/height axes retained. The short floor socket pipe is retired; "
      "foot bend enters the eccentric40 socket directly by45.5 mm, and its50 spigot enters the50 bend by45.5 mm.\n\n"
      f"Single floor socket full collar remains {collar_low*1000:.1f} mm above rough screed. "
      "Existing riser head condition, wall chase structural approval and actual nozzle/seal fit remain pending. "
      "No wall/XPS cuts made. All measured joints are in socket_engagement_countertop.csv.\n",
      encoding="utf-8")
    bpy.context.window.scene=bpy.data.scenes["Bathroom - rough survey"]
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.shading.type="SOLID";area.spaces.active.shading.show_xray=False
            area.spaces.active.region_3d.view_location=Vector((.65,2.15,.45))
            area.spaces.active.region_3d.view_distance=1.7
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"products":len(products),"validation_errors":len(log.statements),"cut_mm":None,"seal_collar_min_mm":round(collar_low*1000,1)}
