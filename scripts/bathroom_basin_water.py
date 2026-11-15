"""Proposed pair of PEX wall outlets with regular basin angle valves."""
from pathlib import Path
import math
import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from mathutils import Vector, Matrix
from ifcopenshell.api import root,spatial,geometry,pset
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    source=bpy.data.collections["Washer recessed water connection - candidate"]
    scene=bpy.data.scenes["Bathroom - rough survey"]
    collection=bpy.data.collections.get("Basin hot and cold PEX - proposed")
    if collection is None:
        collection=bpy.data.collections.new("Basin hot and cold PEX - proposed")
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    props=get_psets(room)["Bathroom_BasinWaterConnections"]
    survey=get_psets(room)['Bathroom_ConstructionSurvey']
    left=.0+get_psets(room).get('Bathroom_SurveySceneFrame',{}).get('FixedWallDSceneXMm',3879)/1000-survey['WallCToDAtBMm']/1000
    pset.edit_pset(model,pset=model.by_id(props["id"]),properties={
        "ProposedAxisAboveFinishedFloorMm":600,
        "ProposedHotAxisFromBoilerWallMm":props['ProposedHotAxisFromBoilerWallMm'],
        "ProposedColdAxisFromBoilerWallMm":props['ProposedColdAxisFromBoilerWallMm'],
        "ProposedAxisSpacingMm":150,
        "ProposedPipeAxisBehindRoughWallMm":7,
        "ProposedPEXChaseWidthMm":35,"ProposedPEXChaseDepthMm":25,
        "ProposedFittingPocketWidthMm":60,"ProposedFittingPocketHeightMm":80,
        "ProposedFittingPocketDepthMm":30,
        "HotPipeDrainCrossing":None,
        "HotPipeCrossingStatus":None,
        "RouteArrangement":"both_straight_descents_on_drawer_end_side_of_drain",
        "MixerHoseReachStatus":"verify_selected_hose_length_to_shifted_valves",
        "PositionStatus":"proposed_check_drawer_service_access",
        "ProductSelectionStatus":"candidate_not_confirmed"})
    brass=bpy.data.materials["Water inlet · brass"]
    chrome=bpy.data.materials["Water inlet · chrome"]
    cold=bpy.data.materials["Water inlet · cold water"]
    hot=bpy.data.materials.get("Water inlet · hot water") or bpy.data.materials.new("Water inlet · hot water")
    hot.diffuse_color=(.82,.13,.08,1)
    wall=2.139
    z=.720
    def cylinder(name,x,y,zz,r,length,axis):
        vertices=[]
        for end in (-.5,.5):
            for i in range(64):
                angle=i*math.tau/64
                vertices.append((x+r*math.cos(angle),y+end*length,zz+r*math.sin(angle))
                    if axis=="Y" else (x+r*math.cos(angle),y+r*math.sin(angle),zz+end*length))
        faces=[tuple(range(63,-1,-1)),tuple(range(64,128))]
        faces += [(i,(i+1)%64,(i+1)%64+64,i+64) for i in range(64)]
        data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update()
        obj=bpy.data.objects.new(name,data);collection.objects.link(obj);data.materials.append(chrome)
        return obj
    def line(name,points,r,mat):
        data=bpy.data.curves.new(name,"CURVE")
        data.dimensions="3D";data.bevel_depth=r;data.bevel_resolution=4
        spline=data.splines.new("POLY");spline.points.add(len(points)-1)
        for point,xyz in zip(spline.points,points):point.co=(*xyz,1)
        obj=bpy.data.objects.new(name,data);collection.objects.link(obj);data.materials.append(mat)
        return obj
    context=next(c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    def product(kind,name,objects):
        obj=next((o for o in model.by_type(kind) if o.Name==name),None)
        if obj is None:
            obj=root.create_entity(model,ifc_class=kind,name=name)
            spatial.assign_container(model,products=[obj],relating_structure=room)
        if obj.Representation:
            for old in list(obj.Representation.Representations):
                geometry.unassign_representation(model,product=obj,representation=old)
                geometry.remove_representation(model,representation=old)
        vertices=[];faces=[]
        for part in objects:
            vertices.append([(v.x-4.179,v.y-.139,v.z-.100) for v in
                (part.matrix_world@vertex.co for vertex in part.data.vertices)])
            faces.append([tuple(face.vertices) for face in part.data.polygons])
        rep=geometry.add_mesh_representation(model,context=context,vertices=vertices,faces=faces)
        geometry.assign_representation(model,product=obj,representation=rep)
        geometry.edit_object_placement(model,product=obj,matrix=np.eye(4),is_si=True)
        for part in objects:
            part["IFC GlobalId"]=obj.GlobalId
        return obj
    for service,offset,mat in (("hot",props['ProposedHotAxisFromBoilerWallMm'],hot),("cold",props['ProposedColdAxisFromBoilerWallMm'],cold)):
        x=left+offset/1000
        fitting=[]
        for name in ("REHAU RX+ 14563581001 · a40 b27 c41",
                     "REHAU 16 mm inlet · axis 7 mm into rough wall",
                     "RAUTITAN sleeve · illustrative"):
            original=source.objects[name]
            obj=original.copy();obj.data=original.data.copy()
            obj.name="Basin "+service+" · "+name
            collection.objects.link(obj)
            obj.location.x+=(offset-150)/1000
            obj.matrix_world=Matrix.LocRotScale(obj.location.copy(),obj.rotation_euler.to_quaternion(),obj.scale.copy())
            fitting.append(obj)
        # Manufacturer distances from inlet thread tip, with 13 mm insertion.
        valve=[]
        valve.append(cylinder("Basin "+service+" · G1/2 inlet",x,wall-.0135,z,.0105,.013,"Y"))
        valve.append(cylinder("Basin "+service+" · SCHELL 052120699 body",x,wall-.045,z,.010,.050,"Y"))
        valve.append(cylinder("Basin "+service+" · COMFORT handle open envelope",x,wall-.08175,z,.012,.0235,"Y"))
        valve.append(cylinder("Basin "+service+" · G3/8 upward outlet",x,wall-.056,z+.00925,.00833,.0185,"Z"))
        valve.append(cylinder("Basin "+service+" · rosette Ø54",x,wall-.0215,z,.027,.003,"Y"))
        pipe_points=[]
        for i in range(121):
            zz=.668-i*(.668-.070)/120
            depth=.007
            pipe_points.append((x,wall+depth,zz))
        line("Basin "+service+" · PEX16 proposed descent",pipe_points,.008,mat)
        sleeve=line("Basin "+service+" · protective OD25 allowance",pipe_points,.0125,mat)
        sleeve.display_type="WIRE";sleeve.hide_render=True
        # Copy the existing pipe chase and local fitting pocket.
        for original in source.objects:
            if original.name.startswith(("PEX chase ·","Wall elbow pocket ·")):
                obj=original.copy();obj.data=original.data.copy()
                obj.name="Basin "+service+" · "+original.name
                collection.objects.link(obj)
                obj.location.x+=(offset-150)/1000
                obj.data.materials.clear();obj.data.materials.append(mat)
        elbow=product("IfcPipeFitting","Bathroom basin "+service+" PEX wall elbow - candidate",fitting)
        angle=product("IfcValve","Bathroom basin "+service+" angle valve - SCHELL candidate",valve)
        for item,reference in ((elbow,"14563581001"),(angle,"052120699")):
            data=get_psets(item).get("BasinWaterCandidate")
            group=model.by_id(data["id"]) if data else pset.add_pset(model,product=item,name="BasinWaterCandidate")
            pset.edit_pset(model,pset=group,properties={
                "Reference":reference,"Service":service,
                "Status":"candidate_envelope_pending_final_product_selection",
                "ProposedAxisAboveFinishedFloorMm":600,
                "ProposedAxisFromBoilerWallMm":offset})
        pipe_name="Bathroom basin "+service+" PEX descent - candidate"
        segment=next((o for o in model.by_type("IfcPipeSegment") if o.Name==pipe_name),None)
        if segment is None:
            segment=root.create_entity(model,ifc_class="IfcPipeSegment",name=pipe_name)
            spatial.assign_container(model,products=[segment],relating_structure=room)
        if segment.Representation:
            for old in list(segment.Representation.Representations):
                geometry.unassign_representation(model,product=segment,representation=old)
                geometry.remove_representation(model,representation=old)
        directrix=model.create_entity("IfcPolyline",Points=[
            model.create_entity("IfcCartesianPoint",Coordinates=((point[0]-4.179)*1000,
                (point[1]-.139)*1000,(point[2]-.100)*1000)) for point in pipe_points])
        solid=model.create_entity("IfcSweptDiskSolid",Directrix=directrix,Radius=8.,InnerRadius=5.8)
        rep=model.create_entity("IfcShapeRepresentation",ContextOfItems=context,
            RepresentationIdentifier="Body",RepresentationType="AdvancedSweptSolid",Items=[solid])
        geometry.assign_representation(model,product=segment,representation=rep)
        geometry.edit_object_placement(model,product=segment,matrix=np.eye(4),is_si=True)
        link_name="Basin "+service+" · PEX16 proposed descent"
        collection.objects[link_name]["IFC GlobalId"]=segment.GlobalId
        data=get_psets(segment).get("BasinWaterCandidate")
        group=model.by_id(data["id"]) if data else pset.add_pset(model,product=segment,name="BasinWaterCandidate")
        pset.edit_pset(model,pset=group,properties={"Service":service,
            "Status":"proposed_route_pipe_system_unselected","OuterDiameterMm":16,
            "CandidateWallThicknessMm":2.2})
        # One representative end connection marks the hose direction, not a selected hose length.
        line("Basin "+service+" · mixer hose routing stub",
            [(x,wall-.056,z+.0185),(x,wall-.056,z+.070),(x,wall-.090,z+.105)],.004,mat)
        drain_collection=bpy.data.collections["Countertop waste - concealed wall B"]
        drain_parts=[part for part in drain_collection.objects if part.type=="CURVE" and
            part.name.startswith(("Washer ·","Washbasin ·","Ø40","Ø50",
                "Basin waste tailpiece","A43 horizontal outlet","Extension Ø40"))]
        rightmost_drain=max((part.matrix_world@Vector(point.co[:3])).x+part.data.bevel_depth
            for part in drain_parts for spline in part.data.splines for point in spline.points)
        # Active socket drainage replaces the hidden legacy curves.
        active=bpy.data.collections['Countertop waste - shared socket assembly']
        rightmost_drain=max((part.matrix_world@v.co).x for part in active.objects
                           if part.type=='MESH' for v in part.data.vertices)
        assert x-.0125 > rightmost_drain+.003
        # Verify protected pipe clearance from the existing drain centreline.
        drain=bpy.data.objects["Washbasin · tube Ø40.002"]
        points=drain.data.splines[0].points
        a=Vector(points[0].co[:3]);b=Vector(points[-1].co[:3])
        denominator=(b-a).length_squared
        minimum=min((Vector(p)-a-(b-a)*max(0,min(1,(Vector(p)-a).dot(b-a)/denominator))).length for p in pipe_points)
        assert minimum>.0125+.020+.003,(service,minimum)
        assert abs((wall-.007)-min(v.co.y for v in valve[2].data.vertices)-.0865)<1e-5
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/"models/house.ifc"))
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    # Preserve the user-requested downstream tee when refreshing the basin study.
    if get_psets(room).get("Bathroom_ToiletWaterConnection"):
        import importlib,bathroom_toilet_water
        importlib.reload(bathroom_toilet_water)
        bathroom_toilet_water.build(project)
    return {"hot_axis_mm":props['ProposedHotAxisFromBoilerWallMm'],"cold_axis_mm":props['ProposedColdAxisFromBoilerWallMm'],"height_aff_mm":600,"chases_mm":"35 x 25"}
