"""Schematic FALA outlet / gravity connection study. Not selected fitting geometry.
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
    original_ids={o.GlobalId for o in m.by_type("IfcRoot")}
    room=next(o for o in m.by_type("IfcSpace") if o.Name=="Bathroom")
    terminal=next(o for o in m.by_type("IfcWasteTerminal") if o.Name=="Bathroom shower linear drain - FALA Olimp 900")
    survey=get_psets(room)["Bathroom_ConstructionSurvey"]
    assert survey["KitchenSideWasteOutletDiameterMm"]==50
    # Preview coordinates derived from the accepted survey, same transform as drain.
    target=np.array([3.879-survey["KitchenSideWasteOutletAxisFromWallDMm"]/1000,
                     2.139-survey["KitchenSideWasteOutletAxisFromWallBMm"]/1000])
    origin=np.array([3.409,2.064])
    delta=target-origin; L=float(np.linalg.norm(delta));d=delta/L
    slope=.03; radius=.035; axis=.075
    pipe_start=.085; bend_start=L-radius
    def pos(distance): return [*(origin+d*distance),axis-slope*max(0,distance-pipe_start)]
    a=pos(.045);b=pos(pipe_start);c=pos(bend_start)
    # Smooth illustrative 90-degree turn; real socket take-offs pending selection.
    bend=[]
    for i in range(25):
        t=math.pi*.5*i/24
        xy=np.array(c[:2])+d*radius*math.sin(t)
        bend.append([*xy,c[2]-radius*(1-math.cos(t))])
    e=bend[-1];adapter_bottom=e[2]-.020
    assert adapter_bottom>.0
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
        obj["Geometry status"]="illustrative fittings, not manufacturer dimensional model"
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
        rep=geometry.add_mesh_representation(m,context=context,vertices=[vv],faces=[ff])
        geometry.assign_representation(m,product=entity,representation=rep)
        geometry.edit_object_placement(m,product=entity,matrix=np.eye(4),is_si=True)
        group_data=get_psets(entity).get("ShowerWasteConnectionProposal")
        group=m.by_id(group_data["id"]) if group_data else pset.add_pset(m,product=entity,name="ShowerWasteConnectionProposal")
        pset.edit_pset(m,pset=group,properties={"Status":"schematic_proposal_not_fabrication",
            "FittingDimensionsStatus":"illustrative_unselected","ProposedPipeODMm":40,
            "ProposedGravitySlopePerMille":30,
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
    cutter=tube("temporary housing bore",[pos(.0),pos(.09)],.018,steel)
    # Tube cutters are hollow; use a capped cylinder for the actual wall bore.
    bpy.data.objects.remove(cutter,do_unlink=True)
    aa=Vector(pos(.0));bb=Vector(pos(.09));mid=(aa+bb)*.5
    bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.018,depth=(bb-aa).length,location=mid)
    cutter=bpy.context.object;cutter.rotation_euler=(bb-aa).to_track_quat('Z','Y').to_euler()
    mod=shell.modifiers.new("Outlet opening","BOOLEAN");mod.operation="DIFFERENCE";mod.object=cutter
    bpy.context.view_layer.objects.active=shell;bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    housing=product("IfcPipeFitting","FALA siphon and OD40 outlet - illustrative",[shell,nozzle],"USERDEFINED")
    pipe=tube("Shower OD40 pipe - proposed 3 percent fall",[b,c],.020)
    line=product("IfcPipeSegment","Bathroom shower OD40 connection - proposed",[pipe],"RIGIDSEGMENT")
    elbow=tube("Shower OD40 downward bend - envelope pending",bend,.020)
    fitting=product("IfcPipeFitting","Bathroom shower OD40 downward bend - proposed",[elbow],"BEND")
    reducer=tube("Shower transition 40 to 50 - dimensions pending",
                 [e,[*target,adapter_bottom]],[.020,.025])
    adapter=product("IfcPipeFitting","Bathroom shower 40 to 50 transition - proposed",[reducer],"TRANSITION")
    riser=tube("Shower OD50 lower riser - proposed cut",
               [[*target,adapter_bottom],[*target,0.0]],.025)
    lower=product("IfcPipeSegment","Bathroom shower OD50 lower riser - proposed cut",[riser],"RIGIDSEGMENT")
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
    members=[terminal,housing,line,fitting,adapter,lower]
    network=next((o for o in m.by_type("IfcDistributionSystem") if o.Name=="Bathroom shower waste - proposed"),None)
    if network is None: network=system.add_system(m,ifc_class="IfcDistributionSystem");network.Name="Bathroom shower waste - proposed";network.PredefinedType="DRAINAGE"
    system.assign_system(m,products=members,system=network)
    joints=[pos(.0),b,c,e,[*target,adapter_bottom]]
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
        "ConnectionStatus":"proposed_OD40_pipe_30_per_mille_downbend_and_40_to_50_transition",
        "ProposedOutletAxisAboveRoughScreedMm":75,
        "OutletDiameterStatus":"40_mm_route_assumption; manufacturer_lists_50_40; verify_actual_nozzle",
        "ProposedPipePlanLengthMm":round((bend_start-pipe_start)*1000,1),
        "ProposedRiserCutAboveRoughScreedMm":round(adapter_bottom*1000,1),
        "ExistingRiserSurveyTopAboveRoughScreedMm":400,
        "ExistingRiserSurveyPreserved":True})
    for obj in bpy.data.objects:
        if obj.name=="Ø50 near D schematic riser":
            obj.display_type="WIRE";obj.show_in_front=False
            obj["Status"]="existing survey 400 mm; proposed shortening shown separately"
    scene=bpy.data.scenes["Bathroom - rough survey"];bpy.context.window.scene=scene
    for obj in scene.objects:
        if obj.type=="MESH" and obj.name.startswith("XPS ") and any(v.co.x>2.9 for v in obj.data.vertices):
            obj.hide_set(True)
            obj["Visibility note"]="hidden locally to inspect proposed shower waste"
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.shading.type="SOLID"
            area.spaces.active.shading.color_type="MATERIAL"
            area.spaces.active.region_3d.view_location=Vector((3.37,1.95,.10))
            area.spaces.active.region_3d.view_distance=1.0
    bpy.ops.object.select_all(action="DESELECT")
    # Keep the assembly unselected for a normal schematic view.
    bpy.context.view_layer.objects.active=pipe
    # Validate saved geometry, continuity, measured plan and unchanged entity identifiers.
    assert np.allclose(e[:2],target)
    assert c[2]<b[2] and e[2]<c[2]
    settings=ifcopenshell.geom.settings()
    for entity in members[1:]:
        shape=ifcopenshell.geom.create_shape(settings,entity);assert shape.geometry.verts
    assert original_ids.issubset({o.GlobalId for o in m.by_type("IfcRoot")})
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,logger)
    assert not logger.statements,logger.statements[:3]
    m.write(str(project/"models/house.ifc"))
    report=project/"exports/fala_olimp_connection.md"
    report.write_text(
        "# Shower waste connection proposal\n\n"
        "Schematic only. Manufacturer lists 50/40 mm connection and an included adapter. "
        "Actual spigot diameter, axis, socket lengths and supplied product revision must be checked.\n\n"
        f"Surveyed DN50 axis: 580 mm from D, 315 mm from B. Existing riser top: 400 mm above rough screed, retained as survey.\n\n"
        f"Proposal: illustrative siphon housing, OD40 spigot axis 75 mm above rough screed, "
        f"OD40 straight plan length {(bend_start-pipe_start)*1000:.1f} mm at assumed 30 per mille fall, "
        f"35 mm centreline radius downward bend and illustrative 40-to-50 transition. "
        f"Proposed lower riser top {adapter_bottom*1000:.1f} mm above screed. "
        "This cut level is an envelope study, not a site instruction: actual sockets and existing below-floor "
        "pipe/invert may prevent this arrangement. Local XPS recess and screed cover require coordination.\n\n"
        "No surveyed pipe was shortened. No floor slope was changed. Fittings have open bores and IFC ports. "
        "Product dimensional drawing, riser socket condition, below-floor depth and hydraulic sizing remain pending.\n",
        encoding="utf-8")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"validation_errors":len(logger.statements),"pipe_plan_length_mm":round((bend_start-pipe_start)*1000,1),
            "proposed_cut_level_mm":round(adapter_bottom*1000,1),"target_xy":target.tolist()}
