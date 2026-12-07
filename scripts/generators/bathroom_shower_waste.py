"""Schematic FALA connection with catalogue-based socket fitting candidates.
Run build(project) in Blender; IFC source coordinates remain millimetres.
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
    assert reducer_table["article"]=="172710", "Re-evaluate this route before choosing the retained concentric alternative"
    original_ids={o.GlobalId for o in m.by_type("IfcProduct")}
    room=next(o for o in m.by_type("IfcSpace") if o.Name=="Bathroom")
    from room_coordination import bathroom_offset
    frame=bathroom_offset(room)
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
    profile50=get_psets(profile_group)["UserSocketProfile_DN50"]
    # Preview coordinates derived from the accepted survey, same transform as drain.
    target=np.array([3.879-survey["KitchenSideWasteOutletAxisFromWallDMm"]/1000,
                     2.139-survey["KitchenSideWasteOutletAxisFromWallBMm"]/1000])
    import drain_relocation_preview
    importlib.reload(drain_relocation_preview)
    drain_relocation_preview.ensure_axis(m,2.079)
    origin=np.array([3.409,2.079])
    # Direct40/50 reducer on the perpendicular FALA nozzle; all following drainage isDN50.
    slope=math.tan(math.radians(2.5));alpha=math.radians(2.5);axis=.075;pipe_start=.085
    def nozzle_pos(distance):return [origin[0],origin[1]-distance,axis]
    a=nozzle_pos(.045);b=nozzle_pos(.085)
    incoming=np.array([0.,-1.,0.]);down=np.array([0.,0.,-1.])
    outgoing=np.array([-math.sqrt(1-2*math.sin(alpha)**2),-math.sin(alpha),-math.sin(alpha)])
    along=(origin[0]-target[0])/(-outgoing[0])
    Pplan=np.array([origin[0],target[1]-outgoing[1]*along,axis-reducer_table["AxisOffsetMm"]/1000])
    Pdown=Pplan+outgoing*along
    plan_v,plan_f,plan_info=socket_geometry.elbow_mesh(Pplan,incoming,outgoing,50,25.5,28.3,49,profile50)
    down_v,down_f,down_info=socket_geometry.elbow_mesh(Pdown,outgoing,down,50,25.5,28.3,49,profile50)
    reducer_mouth=np.array(b)-incoming*.0395
    reducer_tip=reducer_geometry.outlet_point(reducer_mouth,incoming,reducer_table)
    pipe_mouth=reducer_tip-incoming*.0455
    pipe_end=np.array(plan_info["SocketMouth"])+incoming*.0462
    assert np.linalg.norm(pipe_end-pipe_mouth)*1000-56>46.2+.5, "Socket collars overlap on short inlet pipe"
    e=np.array(down_info["PlainTip"])
    floor_socket_mouth=e-down*.0477
    floor_socket_bottom=np.array([*target,-.040])
    collar_low=floor_socket_mouth[2]-.26*.056
    assert collar_low>0
    plan_into_down=np.dot(np.array(plan_info["PlainTip"])-np.array(down_info["SocketMouth"]),outgoing)
    assert .020<plan_into_down<.049
    # Only a lower smooth socket barrel crossesZ0; the whole sealing collar stays above.
    proposed_cut=None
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
        aliases={
          "Bathroom shower DN40 45 degree plan bend - user table":"Bathroom shower DN50 87.5 degree plan bend",
          "Bathroom shower diagonal OD40 link - proposed":"Bathroom shower DN50 inlet socket pipe",
          "Bathroom shower OD40 downward bend - proposed":"Bathroom shower DN50 downward bend",
          "Bathroom shower DN50 double socket - candidate":"Bathroom shower DN50 single floor socket"}
        canonical=aliases.get(name,name)
        entity=next((o for o in m.by_type(kind) if o.Name in (name,canonical)),None)
        name=canonical
        if entity:entity.Name=name
        if entity is None:
            entity=root.create_entity(m,ifc_class=kind,name=name,predefined_type=predefined)
            spatial.assign_container(m,products=[entity],relating_structure=room)
        for rel in entity.IsNestedBy:
            for old_port in rel.RelatedObjects:
                if old_port.is_a("IfcDistributionPort"):system.disconnect_port(m,port=old_port)
        if entity.Representation:
            for rep in list(entity.Representation.Representations):
                geometry.unassign_representation(m,product=entity,representation=rep)
                geometry.remove_representation(m,representation=rep)
        vv=[];ff=[]
        for obj in objects:
            offset=len(vv)
            vv.extend([tuple(float(v.co[i]+frame[i]) for i in range(3)) for v in obj.data.vertices])
            ff.extend([tuple(offset+i for i in f.vertices) for f in obj.data.polygons])
            obj["IFC GlobalId"]=entity.GlobalId
        if objects:
            rep=geometry.add_mesh_representation(m,context=context,vertices=[vv],faces=[ff])
            geometry.assign_representation(m,product=entity,representation=rep)
        geometry.edit_object_placement(m,product=entity,matrix=np.eye(4),is_si=True)
        group_data=get_psets(entity).get("ShowerWasteConnectionProposal")
        group=m.by_id(group_data["id"]) if group_data else pset.add_pset(m,product=entity,name="ShowerWasteConnectionProposal")
        pset.edit_pset(m,pset=group,properties={"Status":"schematic_proposal_not_fabrication",
            "FittingDimensionsStatus":"catalogue_envelopes_and_sockets; grooves_simplified; candidates","ProposedPipeODMm":50 if ("DN50" in name or "40 to 50" in name) else 40,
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
    # The old upstream40 segment is retired above. Reuse former component GUIDs for the new50 route.
    rv,rf=reducer_geometry.reducer_mesh(reducer_mouth,incoming,reducer_table)
    reducer=mesh("FALA direct eccentric172710 40 to50 horizontal",rv,rf,pvc)
    adapter=product("IfcPipeFitting","Bathroom shower 40 to 50 transition - proposed",[reducer],"TRANSITION")
    from ifcopenshell.api import type as ifc_type
    ifc_type.assign_type(m,related_objects=[adapter],relating_type=reducer_geometry.get_type(m),should_map_representations=False)
    ad=get_psets(adapter)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(ad["id"]),properties={
        "NominalODMm":50,"SelectedDrawingArticle":"172710",
        "d1Mm":50,"d2Mm":41.1,"d3Mm":None,"hMm":104.5,
        "AxisOffsetMm":5.1,"OffsetDirection":"DN50_down_relative_DN40",
        "SocketCollarODMm":53.9,"SocketAxialLengthMm":46,"LargePlainLegMm":46,
        "Location":"directly_on_FALA_outlet_before_any_bend",
        "Orientation":"horizontal_negative_Y","ProposedFALASpigotEngagementMm":39.5,
        "EngagementStatus":"verify_actual_nozzle_and_seal; not_a_selected_installation_spec"})
    vv,ff=socket_geometry.socket_pipe_mesh(pipe_mouth,pipe_end,50,profile50)
    pipe=mesh("Shower DN50 inlet socket pipe D63 t56",vv,ff,pvc)
    diagonal_line=product("IfcPipeSegment","Bathroom shower diagonal OD40 link - proposed",[pipe],"RIGIDSEGMENT")
    line_data=get_psets(diagonal_line)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(line_data["id"]),properties={
        "NominalODMm":50,"SocketMaxODMm":63,"SocketAxialLengthMm":56,
        "WallThicknessMm":1.8,"SocketProfileSource":"UserSocketProfile_DN50"})
    from ifcopenshell.api import group as group_api
    group_api.assign_group(m,products=[diagonal_line],group=profile_group)
    plan_body=mesh("Shower DN50 87.5 plan bend D63 t56",plan_v,plan_f,pvc)
    plan_fitting=product("IfcPipeFitting","Bathroom shower DN40 45 degree plan bend - user table",[plan_body],"BEND")
    elbow=mesh("Shower DN50 87.5 downbend D63 t56",down_v,down_f,pvc)
    fitting=product("IfcPipeFitting","Bathroom shower OD40 downward bend - proposed",[elbow],"BEND")
    fitting_type=next((t for t in m.by_type("IfcPipeFittingType") if t.Name=="DN50 87.5 bend - shared user socket"),None)
    if fitting_type is None:
        fitting_type=root.create_entity(m,ifc_class="IfcPipeFittingType",
          name="DN50 87.5 bend - shared user socket",predefined_type="BEND")
        group=pset.add_pset(m,product=fitting_type,name="SharedSocketBend")
        pset.edit_pset(m,pset=group,properties={"DN":50,"AngleDegrees":87.5,
          "z1Mm":25.5,"z2Mm":28.3,"PlainLegLengthMm":49,
          "BodySource":"exports/fittings/172140.pdf",
          "SocketSource":"UserSocketProfile_DN50","SocketAxialLengthMm":56,"SocketMaxODMm":63,
          "VariantStatus":"body_anchors_from172140_with_user_shared_socket_override"})
    for entity,info in [(plan_fitting,plan_info),(fitting,down_info)]:
        ifc_type.assign_type(m,related_objects=[entity],relating_type=fitting_type,should_map_representations=False)
        group=get_psets(entity)["ShowerWasteConnectionProposal"]
        pset.edit_pset(m,pset=m.by_id(group["id"]),properties={
            "NominalODMm":50,"SocketMaxODMm":63,"SocketAxialLengthMm":56,
            "FloorRule":"entire_sealing_collar_above_rough_screed",
            **{k:v for k,v in info.items() if not isinstance(v,list)}})
    sv,sf=socket_geometry.socket_pipe_mesh(floor_socket_mouth,floor_socket_bottom,50,profile50)
    floor_obj=mesh("Shower DN50 single floor socket - seal aboveZ0",sv,sf,pvc)
    coupling=product("IfcPipeFitting","Bathroom shower DN50 double socket - candidate",[floor_obj],"CONNECTOR")
    legacy=get_psets(coupling).get("Ostendorf_HTsafe_Candidate")
    if legacy:pset.edit_pset(m,pset=m.by_id(legacy["id"]),properties={"SelectionStatus":"superseded_single_socket_profile"})
    legacy=get_psets(fitting).get("Ostendorf_HTsafe_Candidate")
    if legacy:pset.edit_pset(m,pset=m.by_id(legacy["id"]),properties={"SelectionStatus":"superseded_DN50_shared_socket_variant"})
    group=get_psets(coupling)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(group["id"]),properties={
        "NominalODMm":50,"SocketMaxODMm":63,"SocketAxialLengthMm":56,
        "ProposedRiserCutAboveRoughScreedMm":None,
        "Component":"single_socket_riser_head_not_double_socket",
        "ConservativeSealCollarMinAboveRoughScreedMm":round(float(collar_low)*1000,1),
        "FloorRule":"only_lower_smooth_barrel_crossesZ0_no_seal_below",
        "ExistingPipeHeadStatus":"verify_or_provide_single_socket_head; surveyed_pipe_head_unknown",
        "BelowFloorGeometryStatus":"proposed_lower_barrel_not_existing_survey"})
    lower=next(o for o in m.by_type("IfcPipeSegment") if o.Name=="Bathroom shower OD50 lower riser - proposed cut")
    props=get_psets(lower)["ShowerWasteConnectionProposal"]
    pset.edit_pset(m,pset=m.by_id(props["id"]),properties={
        "ProposedCutAboveRoughScreedMm":None,"CutLevelStatus":"withdrawn_pending_existing_pipe_head",
        "FloorRule":"no_underground_sealing_collar"})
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
        vv.extend([tuple(float(v.co[i]+frame[i]) for i in range(3)) for v in obj.data.vertices])
        ff.extend([tuple(offset+i for i in f.vertices) for f in obj.data.polygons])
    rep=geometry.add_mesh_representation(m,context=context,vertices=[vv],faces=[ff])
    geometry.assign_representation(m,product=terminal,representation=rep)
    # Schematic system and explicit port connectivity, without asserting real installation.
    members=[terminal,housing,adapter,diagonal_line,plan_fitting,fitting,coupling]
    network=next((o for o in m.by_type("IfcDistributionSystem") if o.Name=="Bathroom shower waste - proposed"),None)
    if network is None: network=system.add_system(m,ifc_class="IfcDistributionSystem");network.Name="Bathroom shower waste - proposed";network.PredefinedType="DRAINAGE"
    system.unassign_system(m,products=[lower],system=network)
    system.assign_system(m,products=members,system=network)
    joints=[nozzle_pos(.0),b,reducer_tip,pipe_end,plan_info["PlainTip"],e]
    def port(entity,label,point,flow):
        name=entity.Name+" / "+label
        p=next((p for p in m.by_type("IfcDistributionPort") if p.Name==name),None)
        if p is None: p=system.add_port(m,element=entity);p.Name=name
        p.FlowDirection=flow
        matrix=np.eye(4);matrix[:3,3]=np.array(point)+frame
        geometry.edit_object_placement(m,product=p,matrix=matrix,is_si=True)
        return p
    for i,point in enumerate(joints):
        p1=port(members[i],"outlet",point,"SOURCE");p2=port(members[i+1],"inlet",point,"SINK")
        system.connect_port(m,port1=p1,port2=p2,direction="SOURCE")
    info=get_psets(terminal)["FALA_Olimp_ProductAndPlacement"]
    pset.edit_pset(m,pset=m.by_id(info["id"]),properties={
        "SiphonGeometryStatus":"illustrative_housing_and_OD40_nozzle_not_selected_dimensions",
        "ConnectionStatus":"FALA40_to_eccentric172710_immediately; DN50_axis5_1mm_lower; two87_5_bends; single_floor_socket",
        "ProposedOutletAxisAboveRoughScreedMm":75,
        "OutletDiameterStatus":"40_mm_route_assumption; manufacturer_lists_50_40; verify_actual_nozzle",
        "ProposedPipePlanLengthMm":round(float(np.linalg.norm(pipe_end-pipe_mouth))*1000,1),
        "OutletAngleToDrainLengthDegrees":90,
        "OutletProjectDirection":"negative_Y",
        "OutletRotationStatus":"confirmed_perpendicular_to_length_by_user",
        "PlanTurnFittingArticle":"172140_body_shared_DN50_socket_variant",
        "SocketFitStatus":"direct40_50_reducer_on_FALA_then_DN50; verify_nozzle_and_existing_riser_socket",
        "ProposedRiserCutAboveRoughScreedMm":None,
        "PreviousCutLevelStatus":"15_7mm_above_screed_withdrawn",
        "CatalogueStudyCutAboveRoughScreedMm":None,
        "CatalogueStudyLowestFittingAboveRoughScreedMm":float(floor_socket_bottom[2])*1000,
        "FloorSealRule":"no_rubber_seal_below_rough_screed",
        "EngagementAudit":"Socket engagement audit - shower",
        "AssemblyAllowanceStatus":"modeled_stop_and_plain_leg_limit; verify_selected_products",
        "FloorSocketSealCollarMinAboveRoughScreedMm":round(float(collar_low)*1000,1),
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
    import socket_engagement_audit as audit
    importlib.reload(audit)
    audit_rows=audit.record(m,project,"shower",[
      ("FALA40 to reducer",39.5,b,reducer_mouth,incoming,46,40),
      ("Reducer50 to inlet pipe",44.4,reducer_tip,pipe_mouth,incoming,48.16,46),
      ("Inlet pipe to plan bend",46.2,pipe_end,plan_info["SocketMouth"],incoming,48.16,float(np.linalg.norm(pipe_end-pipe_mouth))*1000-56),
      ("Plan bend to downbend",48.6,plan_info["PlainTip"],down_info["SocketMouth"],outgoing,48.16,49),
      ("Downbend to floor socket",40,e,floor_socket_mouth,down,48.16,49)])
    # The already-deep direct bend joint uses its tip chamfer within the modeled taper.
    # Validate outlet orthogonality and reference geometry; socket fit is explicitly NOT approved.
    assert abs((np.array(b)-a)[0])<1e-12
    assert b[1]<a[1]
    assert abs(math.degrees(math.acos(np.dot(incoming,outgoing)))-87.5)<1e-7
    # Validate saved geometry, continuity, measured plan and unchanged entity identifiers.
    assert np.allclose(e[:2],target)
    assert Pdown[2]<b[2] and e[2]<Pdown[2]
    settings=ifcopenshell.geom.settings()
    for entity in members[1:]:
        for rel in entity.IsNestedBy:
            for old_port in rel.RelatedObjects:
                if old_port.is_a("IfcDistributionPort"):system.disconnect_port(m,port=old_port)
        if entity.Representation:
            shape=ifcopenshell.geom.create_shape(settings,entity);assert shape.geometry.verts
    assert original_ids.issubset({o.GlobalId for o in m.by_type("IfcProduct")})
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,logger)
    assert not logger.statements,logger.statements[:3]
    m.write(str(project/"models/house.ifc"))
    report=project/"exports/fala_olimp_connection.md"
    report.write_text(
      "# Shower — default eccentric172710\n\n"
      "Concentric112715 is preserved as an alternative IFC type. Active direct reducer on FALA is "
      "eccentric172710 h104.5, socket46, large plain leg46, collar53.9 mm. "
      "The5.1 mm axis offset is read from manufacturerSTEP cylinder axes, rolled down soDN50 lies belowDN40. "
      "Seal grooves and blend contour are simplified, not exact mould tooling.\n\n"
      "Because the new adapter is43 mm longer, the illustrative drain axis is moved15 mm towardB "
      "(now60 mm from roughB). Channel rear is5 mm from proposed finishedB; "
      "rear flange underlaps the proposed wall finish15 mm. Waterproofing/installation detail remains pending. "
      "The inlet pipe has sufficient plain length for46.2 mm entry into the next bend without socket collision. "
      "FALA engagement39.5 mm and reducer50 engagement45.5 mm remain within modeled40/46 mm legs.\n\n"
      f"Full floor collar minimum {collar_low*1000:.1f} mm above rough screed. "
      "Existing riser head still requires verification. No wall/XPS cuts. "
      "Derived finish opening repaired after the15 mm relocation. Measurements in socket_engagement_shower.csv.\n",
      encoding="utf-8")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"validation_errors":len(logger.statements),
            "candidate_cut_level_mm":None,
            "seal_collar_min_mm":round(float(collar_low)*1000,1),"target_xy":target.tolist()}
