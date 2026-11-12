"""Schematic FALA connection with catalogue-based socket fitting candidates.
Run build(project) in Blender; IFC source coordinates remain millimetres.
"""
from pathlib import Path
import math
import bpy
import numpy as np
from mathutils import Vector
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.validate
from ifcopenshell.api import root,spatial,geometry,pset,system
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project)
    m=ifcopenshell.open(str(project/"models/house.ifc"))
    import sys, importlib
    sys.path.insert(0,str(project/"scripts"))
    import pipe_socket_geometry as socket_geometry
    importlib.reload(socket_geometry)
    import fitting_catalog
    importlib.reload(fitting_catalog)
    fitting_catalog.import_catalog(m,project)
    import reducer_geometry
    importlib.reload(reducer_geometry)
    reducer_geometry.import_types(m,project)
    reducer_table=get_psets(reducer_geometry.get_type(m))["UserReducerTable"]
    original_ids={o.GlobalId for o in m.by_type("IfcProduct")}
    room=next(o for o in m.by_type("IfcSpace") if o.Name=="Bathroom")
    terminal=next(o for o in m.by_type("IfcWasteTerminal") if o.Name=="Bathroom shower linear drain - FALA Olimp 900")
    survey=get_psets(room)["Bathroom_ConstructionSurvey"]
    assert survey["KitchenSideWasteOutletDiameterMm"]==50
    profile_group=next((o for o in m.by_type("IfcGroup") if o.Name=="Waste pipe socket profiles - user drawing"),None)
    if profile_group is None:
        profile_group=root.create_entity(m,ifc_class="IfcGroup",name="Waste pipe socket profiles - user drawing")
    for dn,(wall,maximum,axial) in socket_geometry.ROWS.items():
        name="UserSocketProfile_DN"+str(dn)
        recorded=get_psets(profile_group).get(name)
        if not recorded:
            properties=pset.add_pset(m,product=profile_group,name=name)
            pset.edit_pset(m,pset=properties,properties={
                "NominalOutsideDiameterMm":dn,"WallThicknessMm":wall,
                "SocketMaxODMm":maximum,"SocketAxialLengthMm":axial,
                "Source":"Screenshot-at-Jul-25-21-10-00.png",
                "SocketAxialLengthMeaning":"drawing_t_not_verified_insertion_depth",
                "SealGrooveDimensionsStatus":"unset",
                "ManufacturerIdentityStatus":"not_provided_in_attached_table"})
    profile40=get_psets(profile_group)["UserSocketProfile_DN40"]
    # Preview coordinates derived from the accepted survey, same transform as drain.
    target=np.array([3.879-survey["KitchenSideWasteOutletAxisFromWallDMm"]/1000,
                     2.139-survey["KitchenSideWasteOutletAxisFromWallBMm"]/1000])
    origin=np.array([3.409,2.064])
    # Exactly perpendicular FALA outlet; true spatial45-degree bend, falling2.5 degrees downstream.
    slope=math.tan(math.radians(2.5));alpha=math.radians(2.5);axis=.075;pipe_start=.085
    def nozzle_pos(distance):return [origin[0],origin[1]-distance,axis]
    a=nozzle_pos(.045);b=nozzle_pos(.085)
    plan_angle=math.radians(45)
    incoming=np.array([0.,-1.,0.])
    dy=-math.cos(plan_angle)/math.cos(alpha)
    d=np.array([-math.sqrt(1-dy*dy),dy])
    L=(origin[0]-target[0])/(-d[0])
    route_origin=np.array([origin[0],target[1]-d[1]*L])
    P45=np.array([*route_origin,axis])
    outgoing=np.array([d[0]*math.cos(alpha),d[1]*math.cos(alpha),-math.sin(alpha)])
    def pos(distance):return [*(route_origin+d*distance),axis-slope*distance]
    table45=get_psets(fitting_catalog.get_type(m,"111120"))["UserFittingTable"]
    plan_v,plan_f,plan_info=socket_geometry.elbow_mesh(P45,incoming,outgoing,40,
        table45["z1_mm"],table45["z2_mm"],table45["l1_mm"],profile40)
    corner_start=np.array(plan_info["SocketThroat"])
    corner_start_distance=origin[1]-corner_start[1]
    corner_end=np.array(plan_info["PlainTip"])
    Pdown=np.array(pos(L))
    # Prior87.5-degree body anchors retained; socket now uses the same55 mm pipe profile.
    down_v,down_f,down_info=socket_geometry.elbow_mesh(Pdown,outgoing,[0,0,-1],40,21,23.2,46,profile40)
    mouth=np.array(down_info["SocketMouth"])
    pipe_end=(mouth+outgoing*.045).tolist() # insertion is a proposed engagement, not source t.
    e=down_info["PlainTip"]
    c=Pdown
    bend_start=L-(23.2+profile40["SocketAxialLengthMm"])/1000*math.cos(alpha)
    # Short reducer: 63 overall, 45 socket, 46 spigot below shoulder.
    reducer_mouth=e[2]+.045
    reducer_tip=reducer_mouth-reducer_table["h_mm"]/1000
    coupling_top=reducer_tip+.046
    coupling_bottom=coupling_top-.106
    proposed_cut=coupling_top-.054
    adapter_bottom=proposed_cut
    collection=bpy.data.collections.get("Shower waste connection - proposed")
    if collection is None: collection=bpy.data.collections.new("Shower waste connection - proposed")
    for sn in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views"):
        sc=bpy.data.scenes.get(sn)
        if sc and collection.name not in sc.collection.children: sc.collection.children.link(collection)
    for o in list(collection.objects): bpy.data.objects.remove(o,do_unlink=True)
    steel=bpy.data.materials["FALA brushed stainless"]
    pvc=bpy.data.materials.get("Shower drainage schematic") or bpy.data.materials.new("Shower drainage schematic")
    pvc.diffuse_color=(.20,.48,.68,1)
    context=next(c for c in m.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    def mesh(name,vertices,faces,mat):
        data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update()
        obj=bpy.data.objects.new(name,data);collection.objects.link(obj);data.materials.append(mat);obj.show_in_front=False
        obj["Geometry status"]="catalogue profiles simplified; FALA housing/nozzle illustrative"
        return obj
    def tube(name,points,radii,mat=pvc):
        vs=[];fs=[];N=32
        points=[Vector(p) for p in points]
        for j,p in enumerate(points):
            tangent=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
            u=tangent.cross(Vector((1,0,0)))
            if u.length<.01: u=tangent.cross(Vector((0,1,0)))
            u.normalize();v=tangent.cross(u).normalized()
            rr=radii[j] if isinstance(radii,list) else radii
            for rad in (rr,rr-.002):
                for k in range(N):
                    q=p+(u*math.cos(k*math.tau/N)+v*math.sin(k*math.tau/N))*rad;vs.append(tuple(q))
        for j in range(len(points)-1):
            for ring in (0,1):
                for k in range(N):
                    base=j*2*N+ring*N;nextbase=(j+1)*2*N+ring*N
                    f=(base+k,base+(k+1)%N,nextbase+(k+1)%N,nextbase+k)
                    fs.append(f if ring==0 else f[::-1])
        for j in (0,len(points)-1):
            for k in range(N):
                base=j*2*N;f=(base+k,base+N+k,base+N+(k+1)%N,base+(k+1)%N)
                fs.append(f if j==0 else f[::-1])
        return mesh(name,vs,fs,mat)
    def profile(name,start,direction,stations,mat=pvc):
        origin_v=Vector(start);axis_v=Vector(direction).normalized()
        u=axis_v.cross(Vector((1,0,0)))
        if u.length<.01: u=axis_v.cross(Vector((0,1,0)))
        u.normalize();v=axis_v.cross(u).normalized()
        vertices=[];faces=[];N=48
        for distance,outer,inner in stations:
            centre=origin_v+axis_v*distance
            for rad in (outer,inner):
                for k in range(N):
                    vertices.append(tuple(centre+(u*math.cos(k*math.tau/N)+v*math.sin(k*math.tau/N))*rad))
        for j in range(len(stations)-1):
            for ring in (0,1):
                for k in range(N):
                    aa=j*2*N+ring*N;bb=(j+1)*2*N+ring*N
                    f=(aa+k,aa+(k+1)%N,bb+(k+1)%N,bb+k)
                    faces.append(f if ring==0 else f[::-1])
        for j in (0,len(stations)-1):
            for k in range(N):
                aa=j*2*N
                f=(aa+k,aa+N+k,aa+N+(k+1)%N,aa+(k+1)%N)
                faces.append(f if j==0 else f[::-1])
        return mesh(name,vertices,faces,mat)
    def double_socket(label,point,direction,diameter,length,depth,bead):
        r=diameter/2
        return profile(label,point,direction,[
            (0,r+.002,r+.0001),(.003,bead,r+.0001),
            (.013,bead,r+.0001),(.016,r+.0022,r+.0001),
            (depth,r+.0022,r+.0001),(depth+.001,r+.0022,r-.001),
            (length-depth-.001,r+.0022,r-.001),
            (length-depth,r+.0022,r+.0001),
            (length-.016,r+.0022,r+.0001),(length-.013,bead,r+.0001),
            (length-.003,bead,r+.0001),(length,r+.002,r+.0001)])
    def catalogue(entity,article,details):
        existing=get_psets(entity).get("Ostendorf_HTsafe_Candidate")
        group=m.by_id(existing["id"]) if existing else pset.add_pset(m,product=entity,name="Ostendorf_HTsafe_Candidate")
        pset.edit_pset(m,pset=group,properties={
            "Manufacturer":"Ostendorf","Article":article,"SelectionStatus":"candidate_not_purchased",
            "SourcePDF":"exports/fittings/"+article+".pdf",
            "SourceURL":"https://www.ostendorf-kunststoffe.com/wp-content/ok-plugins-data/ok-product-data/Zeichnungen/PDF/"+article+"z.pdf",
            "GeometryStatus":"simplified_from_dimension_drawing_not_native_CAD",
            **details})
    def product(kind,name,objects,predefined=None):
        entity=next((o for o in m.by_type(kind) if o.Name==name),None)
        if entity is None:
            entity=root.create_entity(m,ifc_class=kind,name=name,predefined_type=predefined)
            spatial.assign_container(m,products=[entity],relating_structure=room)
        if entity.Representation:
            for rep in list(entity.Representation.Representations):
                geometry.unassign_representation(m,product=entity,representation=rep)
                geometry.remove_representation(m,representation=rep)
        vv=[];ff=[]
        for obj in objects:
            offset=len(vv)
            vv.extend([(v.co.x-4.230,v.co.y-.139,v.co.z-.100) for v in obj.data.vertices])
            ff.extend([tuple(offset+i for i in f.vertices) for f in obj.data.polygons])
            obj["IFC GlobalId"]=entity.GlobalId
        if objects:
            rep=geometry.add_mesh_representation(m,context=context,vertices=[vv],faces=[ff])
            geometry.assign_representation(m,product=entity,representation=rep)
        geometry.edit_object_placement(m,product=entity,matrix=np.eye(4),is_si=True)
        group_data=get_psets(entity).get("ShowerWasteConnectionProposal")
        group=m.by_id(group_data["id"]) if group_data else pset.add_pset(m,product=entity,name="ShowerWasteConnectionProposal")
        pset.edit_pset(m,pset=group,properties={"Status":"schematic_proposal_not_fabrication",
            "FittingDimensionsStatus":"catalogue_envelopes_and_sockets; grooves_simplified; candidates","ProposedPipeODMm":40,
            "ProposedGravitySlopePerMille":round(slope*1000,2),
            "ElevationReference":"rough_screed_top","RiserModificationStatus":"proposed_cut_only_not_existing_survey",
            "HydraulicCapacityStatus":"not_calculated","XPSCoordination":"local_recess_required_verify_fitting_and_cover"})
        return entity
    # Siphon shell is explicitly illustrative, with its envelope reaching drawing top-67.
    z0=.120-.067;z1=.095;cx,cy=origin
    V=[(cx-.055,cy-.045,z0),(cx+.055,cy-.045,z0),(cx+.055,cy+.045,z0),(cx-.055,cy+.045,z0),
       (cx-.055,cy-.045,z1),(cx+.055,cy-.045,z1),(cx+.055,cy+.045,z1),(cx-.055,cy+.045,z1)]
    shell=mesh("FALA siphon housing - illustrative 110 x 90 x 42",V,
        [(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],steel)
    nozzle=tube("FALA outlet OD40 - proposed axis 75 above screed",[a,b],.020,steel)
    # Open the illustrative housing at the outlet; cutter only affects proposal geometry.
    cutter=tube("temporary housing bore",[nozzle_pos(.0),nozzle_pos(.09)],.018,steel)
    # Tube cutters are hollow; use a capped cylinder for the actual wall bore.
    bpy.data.objects.remove(cutter,do_unlink=True)
    aa=Vector(nozzle_pos(.0));bb=Vector(nozzle_pos(.09));mid=(aa+bb)*.5
    bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.018,depth=(bb-aa).length,location=mid)
    cutter=bpy.context.object;cutter.rotation_euler=(bb-aa).to_track_quat('Z','Y').to_euler()
    mod=shell.modifiers.new("Outlet opening","BOOLEAN");mod.operation="DIFFERENCE";mod.object=cutter
    bpy.context.view_layer.objects.active=shell;bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    housing=product("IfcPipeFitting","FALA siphon and OD40 outlet - illustrative",[shell,nozzle],"USERDEFINED")
    direction=[d[0],d[1],-slope]
    # Integral pipe socket receives the drain spigot. No separate DN40 coupling.
    sleeve_entity=product("IfcPipeFitting","Bathroom shower DN40 double socket - candidate",[],"CONNECTOR")
    retired=get_psets(sleeve_entity)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(retired["id"]),properties={
        "Status":"superseded_not_in_active_assembly",
        "Replacement":"integral_DN40_pipe_socket_from_user_drawing"})
    for relationship in sleeve_entity.IsNestedBy:
        for old_port in relationship.RelatedObjects:
            if old_port.is_a("IfcDistributionPort"):
                system.disconnect_port(m,port=old_port)
    for relationship in list(sleeve_entity.HasAssignments):
        if relationship.is_a("IfcRelAssignsToGroup") and relationship.RelatingGroup.is_a("IfcSystem"):
            system.unassign_system(m,products=[sleeve_entity],system=relationship.RelatingGroup)
    # The female45 fitting connects directly to the drain male spigot.
    # Retain the superseded product GlobalId, removing only its obsolete geometry and links.
    line=product("IfcPipeSegment","Bathroom shower OD40 connection - proposed",[],"RIGIDSEGMENT")
    line_data=get_psets(line)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(line_data["id"]),properties={
        "Status":"superseded_removed_from_active_assembly",
        "Replacement":"FALA_spigot_direct_into_45_fitting_female_socket"})
    for relationship in line.IsNestedBy:
        for old_port in relationship.RelatedObjects:
            if old_port.is_a("IfcDistributionPort"):system.disconnect_port(m,port=old_port)
    for relationship in list(line.HasAssignments):
        if relationship.is_a("IfcRelAssignsToGroup") and relationship.RelatingGroup.is_a("IfcSystem"):
            system.unassign_system(m,products=[line],system=relationship.RelatingGroup)
    plan_body=mesh("DN40 45 elbow - shared pipe socket D53 t55",plan_v,plan_f,pvc)
    plan_fitting=product("IfcPipeFitting","Bathroom shower DN40 45 degree plan bend - user table",[plan_body],"BEND")
    from ifcopenshell.api import type as ifc_type
    ifc_type.assign_type(m,related_objects=[plan_fitting],relating_type=fitting_catalog.get_type(m,"111120"),should_map_representations=False)
    engagement=(plan_info["SocketMouth"][1]-b[1])*1000
    fit_data=get_psets(plan_fitting)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(fit_data["id"]),properties={
        "GeometryStatus":"dimensioned_legs_and_shared_pipe_socket; circular_interpolation",
        "SocketProfileSource":"UserSocketProfile_DN40; same generator as straight pipe",
        "WallThicknessMm":1.8,"SocketMaxODMm":53,"SocketAxialLengthMm":55,
        **{k:v for k,v in plan_info.items() if not isinstance(v,list)},
        "ProposedFALASpigotEngagementMm":round(engagement,1),
        "SocketFitStatus":"redundant_inlet_pipe_removed; verify_actual_FALA_spigot_and_engagement",
        "InstallationStatus":"pending_selected_product_fit"})
    v2,f2=socket_geometry.socket_pipe_mesh(pos(.020),pipe_end,40,profile40)
    diagonal_mesh=mesh("Shower DN40 diagonal link - shared pipe socket D53 t55",v2,f2,pvc)
    pipe=diagonal_mesh
    diagonal_line=product("IfcPipeSegment","Bathroom shower diagonal OD40 link - proposed",[diagonal_mesh],"RIGIDSEGMENT")
    from ifcopenshell.api import group
    group.assign_group(m,products=[diagonal_line],group=profile_group)
    elbow=mesh("DN40 87.5 elbow - shared pipe socket D53 t55",down_v,down_f,pvc)
    fitting=product("IfcPipeFitting","Bathroom shower OD40 downward bend - proposed",[elbow],"BEND")
    catalogue(fitting,"171140",{"AngleDegrees":87.5,"SocketDepthMm":None,
        "SocketAxialLengthMm":55,"SocketMaxODMm":53,"SpigotStraightLengthMm":46,
        "InletAxisTakeoffMm":78.2,"OutletAxisTakeoffMm":67,"BeadODMm":53,
        "GeometryStatus":"user_requested_shared_socket_override; not_unmodified_171140_CAD"})
    down_data=get_psets(fitting)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(down_data["id"]),properties={
        "SocketProfileSource":"same_generator_as_pipe_and45_elbow",
        **{k:v for k,v in down_info.items() if not isinstance(v,list)}})
    rv,rf=reducer_geometry.reducer_mesh([*target,reducer_mouth],[0,0,-1],reducer_table)
    reducer=mesh("User HTR112715 - DN40 socket to DN50 spigot in floor",rv,rf,pvc)
    adapter=product("IfcPipeFitting","Bathroom shower 40 to 50 transition - proposed",[reducer],"TRANSITION")
    from ifcopenshell.api import type as ifc_type
    ifc_type.assign_type(m,related_objects=[adapter],relating_type=reducer_geometry.get_type(m),should_map_representations=False)
    old=get_psets(adapter).get("Ostendorf_HTsafe_Candidate")
    if old: pset.edit_pset(m,pset=m.by_id(old["id"]),properties={"SelectionStatus":"superseded_by_user112715_drawing"})
    ad=get_psets(adapter)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(ad["id"]),properties={
        "SelectedDrawingArticle":"112715","d1Mm":50,"d2Mm":41.2,"d3Mm":59.5,"hMm":61.5,
        "Location":"floor_build_up_above_surveyed_DN50",
        "DetailsStatus":"axial_seal_and_wall_contour_schematic"})
    sleeve50=double_socket("Ostendorf 172510 - double socket DN50",
        [*target,coupling_top],[0,0,-1],.050,.106,.052,.03205)
    coupling=product("IfcPipeFitting","Bathroom shower DN50 double socket - candidate",[sleeve50],"CONNECTOR")
    catalogue(coupling,"172510",{"OverallLengthMm":106,"SocketDepthMm":52,"BeadODMm":64.1,
        "EndConfiguration":"two_DN50_female_sockets"})
    # Below-floor existing pipe extent/condition is not surveyed: no fabricated geometry.
    lower=product("IfcPipeSegment","Bathroom shower OD50 lower riser - proposed cut",[],"RIGIDSEGMENT")
    lower_info=get_psets(lower)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(lower_info["id"]),properties={
        "GeometryStatus":"unset_below_floor_not_surveyed",
        "CutLevelStatus":"previous_15_7mm_proposal_withdrawn",
        "ProposedCutAboveRoughScreedMm":round(proposed_cut*1000,1),
        "FittingLowestAboveRoughScreedMm":round(coupling_bottom*1000,1)})
    # Open the channel bottom into the housing, then refresh its IFC body by GlobalId.
    bottom=bpy.data.objects["FALA · channel bottom"]
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.018,depth=.020,location=(cx,cy,.095))
    cutter=bpy.context.object
    mod=bottom.modifiers.new("Siphon inlet","BOOLEAN");mod.operation="DIFFERENCE";mod.object=cutter
    bpy.context.view_layer.objects.active=bottom;bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    parts=[o for o in bpy.data.collections["FALA Olimp 900 - shower drain"].objects
           if o.type=="MESH" and "display only" not in o.name]
    for old in list(terminal.Representation.Representations):
        geometry.unassign_representation(m,product=terminal,representation=old)
        geometry.remove_representation(m,representation=old)
    vv=[];ff=[]
    for obj in parts:
        offset=len(vv)
        vv.extend([(v.co.x-4.230,v.co.y-.139,v.co.z-.100) for v in obj.data.vertices])
        ff.extend([tuple(offset+i for i in f.vertices) for f in obj.data.polygons])
    rep=geometry.add_mesh_representation(m,context=context,vertices=[vv],faces=[ff])
    geometry.assign_representation(m,product=terminal,representation=rep)
    # Schematic system and explicit port connectivity, without asserting real installation.
    members=[terminal,housing,plan_fitting,diagonal_line,fitting,adapter,coupling,lower]
    network=next((o for o in m.by_type("IfcDistributionSystem") if o.Name=="Bathroom shower waste - proposed"),None)
    if network is None: network=system.add_system(m,ifc_class="IfcDistributionSystem");network.Name="Bathroom shower waste - proposed";network.PredefinedType="DRAINAGE"
    system.assign_system(m,products=members,system=network)
    joints=[nozzle_pos(.0),b,corner_end,pipe_end,e,[*target,reducer_tip],[*target,proposed_cut]]
    def port(entity,label,point,flow):
        name=entity.Name+" / "+label
        p=next((p for p in m.by_type("IfcDistributionPort") if p.Name==name),None)
        if p is None: p=system.add_port(m,element=entity);p.Name=name
        p.FlowDirection=flow
        matrix=np.eye(4);matrix[:3,3]=np.array(point)-[4.230,.139,.100]
        geometry.edit_object_placement(m,product=p,matrix=matrix,is_si=True)
        return p
    for i,point in enumerate(joints):
        p1=port(members[i],"outlet",point,"SOURCE");p2=port(members[i+1],"inlet",point,"SINK")
        system.connect_port(m,port1=p1,port2=p2,direction="SOURCE")
    info=get_psets(terminal)["FALA_Olimp_ProductAndPlacement"]
    pset.edit_pset(m,pset=m.by_id(info["id"]),properties={
        "SiphonGeometryStatus":"illustrative_housing_and_OD40_nozzle_not_selected_dimensions",
        "ConnectionStatus":"perpendicular_FALA_outlet_then_111120_plan_bend_and_diagonal_link; socket_fit_unresolved",
        "ProposedOutletAxisAboveRoughScreedMm":75,
        "OutletDiameterStatus":"40_mm_route_assumption; manufacturer_lists_50_40; verify_actual_nozzle",
        "ProposedPipePlanLengthMm":round(float(np.linalg.norm(np.array(pipe_end)-pos(.020)))*1000,1),
        "OutletAngleToDrainLengthDegrees":90,
        "OutletProjectDirection":"negative_Y",
        "OutletRotationStatus":"confirmed_perpendicular_to_length_by_user",
        "PlanTurnFittingArticle":"111120",
        "SocketFitStatus":"inlet_pipe_removed; direct45_socket_on_FALA; engagement_and_seal_fit_pending",
        "ProposedRiserCutAboveRoughScreedMm":None,
        "PreviousCutLevelStatus":"15_7mm_above_screed_withdrawn",
        "CatalogueStudyCutAboveRoughScreedMm":round(proposed_cut*1000,1),
        "CatalogueStudyLowestFittingAboveRoughScreedMm":round(coupling_bottom*1000,1),
        "ExistingRiserSurveyTopAboveRoughScreedMm":400,
        "ExistingRiserSurveyPreserved":True})
    for obj in bpy.data.objects:
        if obj.name=="Ø50 near D schematic riser":
            obj.display_type="WIRE";obj.show_in_front=False
            obj["Status"]="existing survey 400 mm; proposed shortening shown separately"
    scene=bpy.data.scenes["Bathroom - rough survey"];bpy.context.window.scene=scene
    for obj in scene.objects:
        if obj.type=="MESH" and obj.name.startswith("XPS ") and any(v.co.x>2.9 for v in obj.data.vertices):
            obj.hide_set(False)
            obj["Visibility note"]="restored; insulation retained without unapproved cutting"
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.shading.type="SOLID"
            area.spaces.active.shading.color_type="MATERIAL"
            area.spaces.active.region_3d.view_location=Vector((3.37,1.95,.10))
            area.spaces.active.region_3d.view_distance=1.0
    bpy.ops.object.select_all(action="DESELECT")
    # Keep the assembly unselected for a normal schematic view.
    bpy.context.view_layer.objects.active=pipe
    # Validate outlet orthogonality and reference geometry; socket fit is explicitly NOT approved.
    assert abs((np.array(b)-a)[0])<1e-12
    assert b[1]<a[1]
    assert abs(math.degrees(math.acos(np.dot(incoming,outgoing)))-45)<1e-7
    # Validate saved geometry, continuity, measured plan and unchanged entity identifiers.
    assert np.allclose(e[:2],target)
    assert c[2]<b[2] and e[2]<c[2]
    settings=ifcopenshell.geom.settings()
    for entity in members[1:]:
        if entity.Representation:
            shape=ifcopenshell.geom.create_shape(settings,entity);assert shape.geometry.verts
    assert original_ids.issubset({o.GlobalId for o in m.by_type("IfcProduct")})
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,logger)
    assert not logger.statements,logger.statements[:3]
    m.write(str(project/"models/house.ifc"))
    report=project/"exports/fala_olimp_connection.md"
    report.write_text(
        "# Corrected shared sockets and elbow dimension anchors\n\n"
        "DN40 pipe,45 elbow and87.5 elbow share ONE socket generator: wall1.8, maxOD53, socket axial55 mm. "
        "Unspecified seal-groove and collar axial positions remain schematic. t55 is not an insertion instruction.\n\n"
        "45 elbow111120: z1=10,z2=14,l1=44 mm. Interpret z1 as axis intersection to plain-leg start, "
        "z2 as axis intersection to socket throat; l1 is the plain leg length. "
        "Thus socket mouth axis setback=14+55=69 mm and plain tip takeoff=10+44=54 mm. "
        "Circular interpolation fits the dimension anchors; its derived radius24.142 mm is not selected mould tooling. "
        "The bend spatial angle is exactly45 degrees; its roll allows a2.5-degree falling downstream pipe.\n\n"
        "87.5 elbow retains earlier body anchors z1=21,z2=23.2,l1=46 mm, but adopts the user-requested "
        "shared socket55/maxOD53. Its inlet takeoff changes to78.2 mm; outlet takeoff remains67 mm. "
        "It is explicitly a modified schematic fitting, not exact unmodified171140 CAD.\n\n"
        f"Redundant upstream pipe removed. FALA spigot directly enters45 socket; trial engagement {engagement:.1f} mm. "
        "Actual nozzle diameter/length and required seal engagement remain unconfirmed. "
        "The downstream40/50 transition now uses latest user112715 drawing d1=50,d2=41.2,d3=59.5,h61.5, in floor build-up. DN50 double socket retains its own catalogue dimensions.\n\n"
        f"Candidate lower pipe cut {proposed_cut*1000:.1f} mm; lowest coupling {coupling_bottom*1000:.1f} mm "
        "relative to rough screed. Underground existing geometry remains unset. No installation approval. "
        "All XPS remains visible and unchanged. Existing product GlobalIds retained.\n",
        encoding="utf-8")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"validation_errors":len(logger.statements),
            "candidate_cut_level_mm":round(proposed_cut*1000,1),
            "lowest_fitting_mm":round(coupling_bottom*1000,1),"target_xy":target.tolist()}
