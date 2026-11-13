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
    profile=get_psets(library)["UserSocketProfile_DN32"]
    profile50=get_psets(library)["UserSocketProfile_DN50"]
    reducer_type=rg.get_type(m,"172720");reducer_props=get_psets(reducer_type)["UserReducerTable"]
    assert reducer_props["article"]=="172720"
    bend45=get_psets(fc.get_type(m,"110120"))["UserFittingTable"]
    wye32=get_psets(fc.get_type(m,"110200"))["UserFittingTable"]
    T=profile['SocketAxialLengthMm']/1000
    stop=T*.86; fitting_engagement=stop-.0005; pipe_engagement=stop-.002
    bend_z1,bend_z2,bend_leg=[bend45[k] for k in ('z1_mm','z2_mm','l1_mm')]
    bend_takeoff=(bend_z1+bend_leg)/1000
    bend_setback=bend_z2/1000+T
    # 170140 body anchors: takeoffs66/64.5 and45mm legs; shared user40mm socket overrides its45mm socket.
    takeoff90=.0645;setback90=.021+T;leg90=.045
    ref90=next((o for o in m.by_type('IfcPipeFittingType') if o.Name=='Manufacturer HTsafe bend 170140'),None)
    if ref90 is None:
        ref90=root.create_entity(m,ifc_class='IfcPipeFittingType',name='Manufacturer HTsafe bend 170140',predefined_type='BEND')
        ref90.Tag='170140'
        data=pset.add_pset(m,product=ref90,name='ManufacturerBendDrawing')
        pset.edit_pset(m,pset=data,properties={'NominalODMm':32,'AngleDegrees':87.5,
            'PlainTipAxisTakeoffMm':64.5,'SocketMouthAxisSetbackMm':66,
            'PlainLegMm':45,'SocketDrawingLengthMm':45,
            'Source':'https://www.ostendorf-kunststoffe.com/wp-content/ok-plugins-data/ok-product-data/Zeichnungen/PDF/170140z.pdf',
            'RouteVariant':'body_anchors_only; shared_user_socket40; modified_angles_not_nativeCAD'})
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
                 "Countertop waste HTR172720 eccentric50_32":"Countertop waste HTR172710 eccentric50_40"}
        e=next((x for x in m.by_type("IfcProduct") if x.Name==name),None)
        if e is None and name in aliases:e=next((x for x in m.by_type("IfcProduct") if x.Name==aliases[name]),None)
        if e is None and 'DN32' in name:
            e=next((x for x in m.by_type('IfcProduct') if x.Name==name.replace('DN32','DN40')),None)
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
            "NominalODMm":32,"WallThicknessMm":profile['WallThicknessMm'],"SocketMaxODMm":44,"SocketAxialLengthMm":40,
            "SocketProfile":"UserSocketProfile_DN32; pipe_socket_geometry",
            "SealAndAxialGrooveDetails":"schematic_not_dimensioned",
            **(properties or {})})
        if article:
            from ifcopenshell.api import type as typ
            t=rg.get_type(m,article) if article in ("112715","115705","172710","172720") else fc.get_type(m,article)
            typ.assign_type(m,related_objects=[e],relating_type=t,should_map_representations=False)
        if obj is not None:obj["IFC GlobalId"]=e.GlobalId;products.append(e)
        return e
    def unit(v):v=np.array(v,float);return v/np.linalg.norm(v)
    def elbow(name,P,u,v,z1=19.5,z2=21,l1=45,article=None,extra=None,dn=32):
        u=unit(u);v=unit(v)
        selected=profile if dn==32 else profile50
        vv,ff,info=sg.elbow_mesh(P,u,v,dn,z1,z2,l1,selected)
        obj=mesh(name,vv,ff)
        entity=product(name,obj,article=article,properties={
            **{k:x for k,x in info.items() if not isinstance(x,list)},
            "NominalODMm":dn,"SocketMaxODMm":selected["SocketMaxODMm"],"SocketAxialLengthMm":selected['SocketAxialLengthMm'],
            **(extra or {})})
        if dn==32 and z1==19.5 and z2==21:
            data=get_psets(entity)['CountertopSocketWaste']
            pset.edit_pset(m,pset=m.by_id(data['id']),properties={
                'ReferenceArticle':'170140','BodyAnchorSource':'manufacturer170140z.pdf',
                'SocketOverride':'UserSocketProfile_DN32 t40; not_unmodified170140_CAD'})
        return entity,info
    def pipe(name,mouth,tip):
        vv,ff=sg.socket_pipe_mesh(mouth,tip,32,profile);obj=mesh(name,vv,ff)
        return product(name,obj,"IfcPipeSegment","RIGIDSEGMENT",
            properties={"AxisLengthMm":round(float(np.linalg.norm(np.array(tip)-mouth))*1000,1)})
    down=np.array([0,0,-1.]);diag=np.array([1,0,-1.])/math.sqrt(2)
    # Solve the wall-stack setback for a direct foot-spigot/reducer connection.
    floor_flow=unit([0,-1,-.03]);cosine=-floor_flow[1]
    offset=reducer_props["AxisOffsetMm"]/1000
    required_axis=takeoff90-fitting_engagement+.0843-.0455+reducer_props['h_mm']/1000
    Y=2.019+cosine*(required_axis-offset*.03)
    rough_wall=2.139;floor=.120;wall=Y-setback90
    wall_projection=(rough_wall-wall)*1000
    Pwasher=np.array([.23,Y,.770]);Pbasin=np.array([1.03,Y,.840])
    ew,iw=elbow("Bathroom washer waste outlet",Pwasher,[0,1,0],down,
        extra={"WallSocketFaceY":wall,"AxisAboveFinishedFloorMm":650,"AxisFromBoilerWallMm":300,
               "OutletGeometry":"integral_elbow_socket_faces_room"})
    eb,ib=elbow("Bathroom washbasin waste outlet",Pbasin,[0,1,0],down,
        extra={"WallSocketFaceY":wall,"AxisAboveFinishedFloorMm":720,"AxisFromBoilerWallMm":1100,
               "OutletGeometry":"integral_elbow_socket_faces_room"})
    assert abs(iw["SocketMouth"][1]-wall)<1e-9 and abs(ib["SocketMouth"][1]-wall)<1e-9
    w1=np.array([.23,Y,Pwasher[2]-takeoff90-bend_setback+fitting_engagement])
    w2=w1+np.array([.19,0,-.19])
    ew1,wi1=elbow("Washer waste DN32 upper45",w1,down,diag,bend_z1,bend_z2,bend_leg,"110120")
    wp_mouth=w1+diag*(bend_takeoff-fitting_engagement);wp_tip=w2-diag*(bend_setback-pipe_engagement)
    wp=pipe("Washer waste DN32 diagonal socket pipe",wp_mouth,wp_tip)
    ew2,wi2=elbow("Washer waste DN32 lower45",w2,diag,down,bend_z1,bend_z2,bend_leg,"110120")
    tee_setback=(wye32['z2_mm']+profile['SocketAxialLengthMm'])/1000
    tee_branch=(wye32['z3_mm']+profile['SocketAxialLengthMm'])/1000
    tee_takeoff=(wye32['L_mm']-wye32['z2_mm'])/1000
    tee_leg=(wye32['L_mm']-wye32['z2_mm']-wye32['z1_mm'])/1000
    teeP=np.array([.42,Y,w2[2]-bend_takeoff-tee_setback+fitting_engagement])
    up=np.array([0,0,1.]);branch=unit([1,0,1])
    top=teeP+up*tee_setback;bottom=teeP-up*tee_takeoff;branchmouth=teeP+branch*tee_branch
    vv,ff=sg.socket_pipe_mesh(top,bottom,32,profile);main=mesh("Countertop waste DN32 45 wye",vv,ff)
    vv,ff=sg.socket_pipe_mesh(branchmouth,teeP-branch*.002,32,profile);side=mesh("temporary wye arm",vv,ff)
    def boolean(target,tool,operation):
        mod=target.modifiers.new("Open pipe junction","BOOLEAN");mod.operation=operation;mod.object=tool
        bpy.context.view_layer.objects.active=target;bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(tool,do_unlink=True)
    boolean(main,side,"UNION")
    def bore(a,b,r):
        a=Vector(a);b=Vector(b)
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=(b-a).length,location=(a+b)/2)
        o=bpy.context.object;o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
    boolean(main,bore(bottom-up*.005,top+up*.005,.0142),"DIFFERENCE")
    boolean(main,bore(teeP-branch*.032,branchmouth+branch*.005,.0142),"DIFFERENCE")
    # Socket bores are preserved by the original hollow profile; the cuts connect the branches internally.
    tee=product("Countertop waste DN32 45 wye",main,predefined="JUNCTION",article="110200",
        properties={"z1Mm":wye32['z1_mm'],"z2Mm":wye32['z2_mm'],"z3Mm":wye32['z3_mm'],"LMm":wye32['L_mm'],
                    "BodyContour":"simplified_boolean_union; dimensioned_endpoint_anchors"})
    # Preserve the earlier3% gravity fall of the basin common run.
    run=unit([-1,0,-.03]);b3=np.array([.58,Y,teeP[2]+.16]);b2=np.array([1.03,Y,b3[2]+.0135])
    eb2,bi2=elbow("Basin waste DN32 turn into3percent run",b2,down,run,
        extra={"AngleSelection":"modified88.28degree_geometry; selected_fitting_and_joint_tolerance_pending"})
    bp1_mouth=Pbasin+down*(takeoff90-fitting_engagement);bp1_tip=np.array(bi2['SocketMouth'])+down*pipe_engagement
    bp1=pipe("Basin waste DN32 vertical socket pipe",bp1_mouth,bp1_tip)
    bp2_mouth=b2+run*(takeoff90-fitting_engagement);bp2_tip=b3-run*(bend_setback-pipe_engagement)
    bp2=pipe("Basin waste DN32 common socket run",bp2_mouth,bp2_tip)
    eb3,bi3=elbow("Basin waste DN32 turn toward wye",b3,run,-branch,bend_z1,bend_z2,bend_leg,
        extra={"ReferenceArticle":"110120","AngleSelection":"modified43.28degrees_for_existing3percent_run; not_exact_catalogue45"})
    bp3_mouth=b3-branch*(bend_takeoff-fitting_engagement)
    bp3_tip=teeP+branch*(tee_branch-pipe_engagement)
    bp3=pipe("Basin waste DN32 wye link",bp3_mouth,bp3_tip)
    # Foot route into surveyed riser490 from C and120 from B.
    out=np.array([.420,2.019])
    footP=np.array([.42,Y,.086]);toward=unit([0,-1,-.03])
    foot,fi=elbow("Countertop waste DN32 wall foot bend",footP,down,toward,
        extra={"AngleSelection":"modified88.28degree_geometry; selected_fitting_pending"})
    collector_mouth=teeP-down*(-tee_takeoff+fitting_engagement)
    collector_tip=np.array(fi['SocketMouth'])+down*pipe_engagement
    collector=pipe("Countertop waste DN32 collector socket pipe",collector_mouth,collector_tip)
    floorP=np.array([.42,2.019,.086-.03*(Y-2.019)-offset/(-toward[1])])
    bend,fl=elbow("Countertop waste DN50 floor bend",floorP,toward,down,25.5,28.3,49,
        extra={"AngleSelection":"modified88.28degrees_for3percent_run; body_anchors172140_shared_socket56",
               "ReferenceArticle":"172140_shared_socket_variant"},dn=50)
    # Native manufacturer172720 geometry:32 female inlet and50 plain outlet.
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
    vv,ff=rg.reducer_mesh(reducer_mouth,toward,reducer_props);obj=mesh("Countertop waste HTR172720 eccentric50_32",vv,ff)
    reducer=product("Countertop waste HTR172720 eccentric50_32",obj,predefined="TRANSITION",article="172720",
        properties={"NominalODMm":50,"d1Mm":50,"d2Mm":33.0,"d3Mm":None,"hMm":75.2,
          "AxisOffsetMm":7.2,"OffsetDirection":"DN50_down_relative_DN32",
          "OffsetSource":"manufacturer_STEP_axes",
          "SocketAxialLengthMm":39.5,"LargePlainLegMm":46,
          "Orientation":"horizontal_run_with3percent_fall","Location":"floor_build_up_before_DN50_downbend",
          "LocationRequirementStatus":"confirmed_by_user",
          "ReducerWallAndSeal":"manufacturer_STEP_tessellation","Engagement40Mm":None,
          "Engagement32Mm":round(fitting_engagement*1000,3),"Engagement50Mm":45.5,
          "SocketMaxODMm":42,"SocketProfile":"manufacturer172720_STEP",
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
        if p is None:
            p=next((p for rel in e.IsNestedBy for p in rel.RelatedObjects
                    if p.is_a('IfcDistributionPort') and (p.Name or '').endswith(' / '+label)),None)
            if p:p.Name=name
        if p is None:p=system.add_port(m,element=e);p.Name=name
        p.FlowDirection=flow;matrix=np.eye(4);matrix[:3,3]=np.array(point)-[4.230,.139,.100]
        geometry.edit_object_placement(m,product=p,matrix=matrix,is_si=True);return p
    edges=[
      (ew,ew1,iw["PlainTip"]),(ew1,wp,wi1["PlainTip"]),(wp,ew2,wp_tip),(ew2,tee,wi2["PlainTip"]),
      (eb,bp1,ib["PlainTip"]),(bp1,eb2,bp1_tip),
      (eb2,bp2,bi2["PlainTip"]),(bp2,eb3,bp2_tip),(eb3,bp3,bi3["PlainTip"]),
      (bp3,tee,bp3_tip),(tee,collector,bottom),(collector,foot,collector_tip),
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
        "Status":"shared_DN32_socket_assembly_proposal",
        "WallPipeAxisBehindInsideFaceMm":m.create_entity('IfcLengthMeasure',round((Y-rough_wall)*1000,2)),
        "ProposedChaseDepthMm":math.ceil((Y-rough_wall)*1000+22),
        "WallOutletFace":"proposed_projecting_from_wall_for_long_eccentric_reducer_fit",
        "WallSocketProjectionFromRoughFaceMm":round(wall_projection,2),
        "WallSocketProjectionFromProposedFinishMm":round(wall_projection-20,2),
        "ChaseStructuralApprovalStatus":"not_approved; increased_socket_envelope_requires_verification",
        "RiserFittingReference":"HTsafeR172720 eccentric50/32 h75.2 offset7.2_down",
        "ReducerPlacement":"horizontal_floor_run_before_DN50_downbend",
        "ReducerPlacementStatus":"confirmed_by_user",
        "ProposedRiserCutAboveRoughScreedMm":None,
        "FloorSealRule":"no_rubber_seal_or_sealing_collar_below_rough_screed",
        "FloorSocketSealCollarMinAboveRoughScreedMm":round(collar_low*1000,1),
        "LowestCouplingAboveRoughScreedMm":round(float(coupling_bottom[2])*1000,1),
        "CommonPipeDiameterMm":32,"ExistingRiserDiameterMm":50,
        "DrainageDiameterRequirement":"all_washer_and_basin_route_DN32_until_DN50_transition_confirmed_by_user",
        "FloorConnectionAssembly":"DN32_wall_foot_bend; horizontal172720_32to50; DN50_downbend; DN50_single_upward_socket",
        "FloorConnectionAxisAboveRoughScreedAtRiserMm":m.create_entity('IfcLengthMeasure',round(float(floorP[2])*1000,2)),
        "OutletAdapterStatus":"selected_basin_trap_and_washer_hose_connection_to_DN32_pending",
        "EngagementAudit":"Socket engagement audit - countertop",
        "AssemblyAllowanceStatus":"modeled_stop_reference; pipe2mm_gap; fitting_plain_leg_limit; verify_products",
        "WasherAxisAboveFinishedFloorMm":650,"BasinAxisAboveFinishedFloorMm":720,
        "ExistingSurveyPreserved":True,
        "FittingAngleStatus":"exact45 washer/wye; basin_and_foot_modified_angles_pending_selected_products",
        "HydraulicCapacityStatus":"combined_washer_basin_capacity_not_calculated"})
    import socket_engagement_audit as audit
    importlib.reload(audit)
    stopmm=round(stop*1000,4)
    audit_rows=audit.record(m,project,"countertop",[
      ("Washer outlet to45",26,iw["PlainTip"],wi1["SocketMouth"],down,stopmm,45),
      ("Washer45 to pipe",34,wi1["PlainTip"],wp_mouth,diag,stopmm,bend_leg),
      ("Washer pipe to45",45,wp_tip,wi2["SocketMouth"],diag,stopmm,None),
      ("Washer45 to wye",29,wi2["PlainTip"],top,down,stopmm,bend_leg),
      ("Basin outlet to pipe",22,ib["PlainTip"],bp1_mouth,down,stopmm,45),
      ("Basin vertical pipe to bend",45,bp1_tip,bi2["SocketMouth"],down,stopmm,None),
      ("Basin bend to common pipe",47,bi2["PlainTip"],bp2_mouth,run,stopmm,45),
      ("Basin common pipe to bend",45,bp2_tip,bi3["SocketMouth"],run,stopmm,None),
      ("Basin bend to wye link",34,bi3["PlainTip"],bp3_mouth,-branch,stopmm,bend_leg),
      ("Basin link to wye",40,bp3_tip,branchmouth,-branch,stopmm,None),
      ("Wye to collector",24,bottom,collector_mouth,down,stopmm,tee_leg*1000),
      ("Collector to foot bend",45,collector_tip,fi["SocketMouth"],down,stopmm,None),
      ("Foot bend to eccentric32 socket",None,fi["PlainTip"],reducer_mouth,toward,39.5,45),
      ("Reducer to50 bend",44.4,tip,fl["SocketMouth"],toward,48.16,46),
      ("Floor50 bend to socket",40,end,socket_mouth,down,48.16,49)])
    # Receiving parts are placed deeper; axes of the two wall outlets remain unchanged.
    # Retained old riser reference remains a survey; proposed cut is separately recorded.
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    assert original.issubset({x.GlobalId for x in m.by_type("IfcProduct")})
    settings=ifcopenshell.geom.settings()
    for e in products:
        if 'HTR172720' in e.Name:
            # Native triangulation is already a closed factory surface. Avoid costly
            # re-sewing tens of thousands of triangles into OCC faces for this check.
            from collections import Counter
            import json
            source=json.loads((project/'exports/fittings/172720_mesh.json').read_text())
            edges=Counter(tuple(sorted((face[i],face[(i+1)%3]))) for face in source['faces'] for i in range(3))
            assert edges and all(n==2 for n in edges.values()),'manufacturer reducer mesh must be closed'
            assert e.Representation.Representations[0].Items
        else:
            assert ifcopenshell.geom.create_shape(settings,e).geometry.verts
    m.write(str(project/"models/house.ifc"))
    (project/"exports/countertop_socket_waste.md").write_text(
      "# Basin/washer — DN32 to eccentric172720 / DN50\n\n"
      "User confirmed the complete washer and basin route DN32 until the DN50 transition. "
      "Shared DN32 pipe and bend socket profile: wall1.8, collar44, drawing t40 mm. "
      "User45-degree bend110120 and wye110200 dimensions are read from IFC. "
      "The90-degree study uses170140 body anchors with the shared user40 mm socket; "
      "it is not unmodified170140 CAD. Modified bend angles remain pending actual fitting selection.\n\n"
      "Eccentric172720:75.2 mm overall, drawing small-socket anchor39.5 mm,50 plain leg46 mm. "
      "Native STEP geometry retained; axis offset7.2 mm is extracted from cylinders. "
      "DN50 is rolled downward. Shower default172710 and all former library types retained.\n\n"
      f"Wall stack axis now {(Y-rough_wall)*1000:.2f} mm behind roughB; outlet sockets project "
      f"{wall_projection-20:.2f} mm beyond the proposed20 mm wall finish. This is a fit proposal, not a survey. "
      "ConfirmedX/height axes retained. The short floor socket pipe is retired; "
      f"foot bend enters the eccentric32 socket directly by{fitting_engagement*1000:.1f} mm, "
      "and its50 spigot enters the50 bend by45.5 mm. DN32 fitting engagement33.9 mm, "
      "ordinary pipe engagement32.4 mm. Manufacturer mounting/thermal instructions still required.\n\n"
      f"Single floor socket full collar remains {collar_low*1000:.1f} mm above rough screed. "
      "Existing riser head condition, wall chase structural approval and actual nozzle/seal fit remain pending. "
      "No new wall/XPS cuts made by this drainage change. "
      "Hydraulic capacity and selected washer discharge compatibility with DN32 remain unverified. "
      "All measured joints are in socket_engagement_countertop.csv.\n",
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
