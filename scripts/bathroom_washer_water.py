"""Illustrative recessed washer inlet assembly; candidate products remain unselected."""
from pathlib import Path
import math
import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from ifcopenshell.api import root,spatial,geometry,pset
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    props=get_psets(room)["Bathroom_WasherWaterConnection"]
    assert not bpy.data.collections.get("Washer recessed water connection - candidate")
    pset.edit_pset(model,pset=model.by_id(props["id"]),properties={
        "ProposedAxisFromBoilerWallMm":150,"ProposedAxisAboveFinishedFloorMm":600,
        "ProposedNicheWidthMm":160,"ProposedNicheHeightMm":240,
        "ProposedNicheDepthMm":65,"ProposedNicheBottomAboveFinishedFloorMm":450,
        "GeometryStatus":"illustrative_candidate_envelopes",
        "NicheStructuralStatus":"requires_wall_recess_verification",
        "NicheDimensionsStatus":"recoordinate_for_projecting_valve_and_hose",
        "ProposedWallFinishThicknessMm":20,"ProposedThreadFaceProjectionBeyondFinishMm":25})
    scene=bpy.data.scenes["Bathroom - rough survey"]
    collection=bpy.data.collections.new("Washer recessed water connection - candidate")
    scene.collection.children.link(collection)
    x=-.070+.150
    wall=2.139
    z=.120+.600
    def material(name,colour):
        mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color=colour
        return mat
    brass=material("Water inlet · brass",(.55,.34,.10,1))
    chrome=material("Water inlet · chrome",(.62,.67,.70,1))
    blue=material("Water inlet · cold water",(.08,.35,.80,1))
    def cylinder(name,center,radius,length,axis,mat):
        verts=[]
        for end in (-.5,.5):
            for i in range(48):
                angle=i*math.tau/48
                if axis=="Y":
                    point=(center[0]+radius*math.cos(angle),center[1]+end*length,center[2]+radius*math.sin(angle))
                else:
                    point=(center[0]+radius*math.cos(angle),center[1]+radius*math.sin(angle),center[2]+end*length)
                verts.append(point)
        faces=[tuple(range(47,-1,-1)),tuple(range(48,96))]
        faces += [(i,(i+1)%48,(i+1)%48+48,i+48) for i in range(48)]
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
        obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);mesh.materials.append(mat)
        return obj
    def line(name,points,r,mat):
        data=bpy.data.curves.new(name,"CURVE");data.dimensions="3D"
        data.bevel_depth=r;data.bevel_resolution=4
        spline=data.splines.new("POLY");spline.points.add(len(points)-1)
        for point,coord in zip(spline.points,points):point.co=(*coord,1)
        obj=bpy.data.objects.new(name,data);collection.objects.link(obj);data.materials.append(mat)
        return obj
    elbow=cylinder("REHAU RX+ 14563581001 · candidate envelope",(x,wall-.0315,z),.016,.027,"Y",brass)
    cylinder("REHAU inlet stem · candidate",(x,wall+.055,z-.020),.011,.041,"Z",brass)
    cylinder("RAUTITAN sleeve 16 · candidate",(x,wall+.055,z-.043),.012,.025,"Z",brass)
    line("PEX16 cold supply · local stub",[(x,wall+.055,z-.055),(x,wall+.055,z-.150)],.008,blue)
    valve=cylinder("SCHELL 054400699 · candidate body",(x,wall-.060,z),.015,.030,"Y",chrome)
    cylinder("SCHELL G1/2 connection · candidate",(x,wall-.0385,z),.0105,.013,"Y",chrome)
    cylinder("SCHELL handle · candidate",(x,wall-.060,z+.019),.014,.025,"Z",chrome)
    cylinder("SCHELL G3/4 downward outlet · candidate",(x,wall-.060,z-.027),.0132,.016,"Z",chrome)
    cylinder("SCHELL rosette Ø54 · recessed",(x,wall-.0215,z),.027,.003,"Y",chrome)
    cylinder("Washer hose nut · clearance study",(x,wall-.060,z-.046),.019,.022,"Z",blue)
    line("Washer inlet hose · routing stub",[(x,wall-.060,z-.057),(x,wall-.060,z-.100),(x,wall-.010,z-.125)],.008,blue)
    # Recess boundaries are a proposal, with no boolean cut in the structural wall.
    xa,xb=x-.080,x+.080
    za,zb=.120+.450,.120+.690
    for depth in (0,.065):
        line("Water niche · 160 x 240 x 65 proposal",
             [(xa,wall+depth,za),(xb,wall+depth,za),(xb,wall+depth,zb),
              (xa,wall+depth,zb),(xa,wall+depth,za)],.0015,blue)
    for xx,zz in ((xa,za),(xa,zb),(xb,za),(xb,zb)):
        line("Water niche depth edge",[(xx,wall,zz),(xx,wall+.065,zz)],.0015,blue)
    line("Wall outlet reach - fitting selection pending",[(x,wall+.055,z),(x,wall-.018,z)],.012,brass)
    context=next(c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    for kind,name,meshobj,reference in (
        ("IfcPipeFitting","Washer PEX wall elbow - REHAU candidate",elbow,"14563581001"),
        ("IfcValve","Washer inlet valve - SCHELL candidate",valve,"054400699")):
        product=root.create_entity(model,ifc_class=kind,name=name)
        spatial.assign_container(model,products=[product],relating_structure=room)
        # Local survey preview to coordinated project coordinates.
        coords=[(v.co.x-4.230,v.co.y-.139,v.co.z-.100) for v in meshobj.data.vertices]
        faces=[tuple(poly.vertices) for poly in meshobj.data.polygons]
        rep=geometry.add_mesh_representation(model,context=context,vertices=[coords],faces=[faces])
        geometry.assign_representation(model,product=product,representation=rep)
        geometry.edit_object_placement(model,product=product,matrix=np.eye(4),is_si=True)
        group=pset.add_pset(model,product=product,name="WasherWaterCandidate")
        pset.edit_pset(model,pset=group,properties={"Reference":reference,
            "Status":"candidate_not_selected","Geometry":"illustrative_envelope"})
        meshobj["IFC GlobalId"]=product.GlobalId
    collection["Status"]="Proposed position and recess; fit actual valve, hose/AquaStop and wall construction before cutting"
    assert z<.952
    assert abs(x-.080)<1e-6
    logger=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/"models/house.ifc"))
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
