"""Dimensioned REHAU RX+ inlet placement relative to rough and finished wall."""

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
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    from room_coordination import bathroom_offset
    frame=bathroom_offset(room)
    collection=bpy.data.collections["Washer recessed water connection - candidate"]
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    # Manufacturer dimensions for 14563581001: a=40, b=27, c=41, z=29 mm.
    a,b,c=40.,27.,41.
    finish=20.
    face=-finish
    pipe_axis=face+b
    back=face+a
    assert pipe_axis==7 and back==20
    wall=2.139
    records=get_psets(room)
    x=records.get('Bathroom_SurveySceneFrame',{}).get('FixedWallDSceneXMm',3879)/1000-records['Bathroom_ConstructionSurvey']['WallCToDAtBMm']/1000+.150
    z=.720
    brass=bpy.data.materials["Water inlet · brass"]
    chrome=bpy.data.materials["Water inlet · chrome"]
    blue=bpy.data.materials["Water inlet · cold water"]
    def cylinder(name,cx,cy,cz,r,length,axis,mat):
        vertices=[]
        for end in (-.5,.5):
            for i in range(64):
                angle=i*math.tau/64
                if axis=="Y":
                    xyz=(cx+r*math.cos(angle),cy+end*length,cz+r*math.sin(angle))
                else:
                    xyz=(cx+r*math.cos(angle),cy+r*math.sin(angle),cz+end*length)
                vertices.append(xyz)
        faces=[tuple(range(63,-1,-1)),tuple(range(64,128))]
        faces += [(i,(i+1)%64,(i+1)%64+64,i+64) for i in range(64)]
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,[],faces);mesh.update()
        obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);mesh.materials.append(mat)
        return obj
    def line(name,points,r,mat):
        data=bpy.data.curves.new(name,"CURVE")
        data.dimensions="3D";data.bevel_depth=r;data.bevel_resolution=4
        spline=data.splines.new("POLY");spline.points.add(len(points)-1)
        for point,coord in zip(spline.points,points):point.co=(*coord,1)
        obj=bpy.data.objects.new(name,data);collection.objects.link(obj);data.materials.append(mat)
        return obj
    elbow=cylinder("REHAU RX+ 14563581001 · a40 b27 c41",x,wall,z,.013,a/1000,"Y",brass)
    cylinder("REHAU 16 mm inlet · axis 7 mm into rough wall",x,wall+.007,z-c/2000,.010,c/1000,"Z",brass)
    cylinder("RAUTITAN sleeve · illustrative",x,wall+.007,z-.041,.012,.022,"Z",brass)
    line("PEX16 cold supply · axis 7 mm into rough wall",
        [(x,wall+.007,z-.052),(x,wall+.007,.070)],.008,blue)
    # Protective sleeve OD25 is a proposed routing allowance.
    shield=line("PEX protective sleeve allowance · OD25",
        [(x,wall+.007,z-.052),(x,wall+.007,.070)],.0125,blue)
    shield.display_type="WIRE"
    shield.hide_render=True
    valve=cylinder("SCHELL 054400699 · in front of finish",x,wall-.035,z,.015,.030,"Y",chrome)
    cylinder("SCHELL G1/2 threaded inlet",x,wall-.0135,z,.0105,.013,"Y",chrome)
    cylinder("SCHELL handle",x,wall-.035,z+.019,.014,.025,"Z",chrome)
    cylinder("SCHELL G3/4 downward outlet",x,wall-.035,z-.027,.0132,.016,"Z",chrome)
    cylinder("SCHELL Ø54 rosette · finished wall face",x,wall-.0215,z,.027,.003,"Y",chrome)
    cylinder("Washer hose nut · illustrative",x,wall-.035,z-.046,.019,.022,"Z",blue)
    line("Washer inlet hose · local routing",
         [(x,wall-.035,z-.057),(x,wall-.035,z-.090),(x,wall-.055,z-.120)],.008,blue)
    # Separate narrow chase and fitting recess, measured from rough masonry.
    def envelope(name,xa,xb,ya,yb,za,zb):
        for y in (ya,yb):
            line(name,[(xa,y,za),(xb,y,za),(xb,y,zb),(xa,y,zb),(xa,y,za)],.001,blue)
        for xx,zz in ((xa,za),(xa,zb),(xb,za),(xb,zb)):
            line(name,[(xx,ya,zz),(xx,yb,zz)],.001,blue)
    envelope("PEX chase · proposed 35 wide x 25 deep",x-.0175,x+.0175,wall,wall+.025,.070,z-.040)
    envelope("Wall elbow pocket · proposed 60 x 80 x 30",x-.030,x+.030,wall,wall+.030,z-.060,z+.020)
    line("Finished face reference · 20 mm before rough wall",
         [(x-.10,wall-.020,z+.070),(x+.10,wall-.020,z+.070)],.001,chrome)
    group=model.by_id(get_psets(room)["Bathroom_WasherWaterConnection"]["id"])
    pset.edit_pset(model,pset=group,properties={
        "WallPlateCandidate":"REHAU RAUTITAN RX+ 14563581001",
        "ManufacturerDimensionAMm":40,"ManufacturerDimensionBMm":27,
        "ManufacturerDimensionCMm":41,"ManufacturerDimensionZMm":29,
        "ProposedWallFinishThicknessMm":20,
        "ProposedThreadFaceProjectionBeyondFinishMm":0,
        "ProposedPipeAxisBehindRoughWallMm":7,
        "ProposedPEXProtectiveSleeveODMm":25,
        "ProposedPEXChaseWidthMm":35,"ProposedPEXChaseDepthMm":25,
        "ProposedFittingPocketWidthMm":60,"ProposedFittingPocketHeightMm":80,
        "ProposedFittingPocketDepthMm":30,
        "ProposedNicheWidthMm":None,"ProposedNicheHeightMm":None,
        "ProposedNicheDepthMm":None,"ProposedNicheBottomAboveFinishedFloorMm":None,
        "WallElbowReachStatus":"short_elbow_face_aligned_with_20mm_finish",
        "NicheDimensionsStatus":"separate_pipe_chase_and_local_fitting_pocket",
        "ChaseGeometryStatus":"proposal_from_fitting_dimensions_verify_mount_and_sleeve",
        "Source":"https://www.rehau.com/downloads/881862/rautitan-drinkwater-en-verwarmingsinstallaties.pdf"})
    context=next(ctx for ctx in model.by_type("IfcGeometricRepresentationSubContext") if ctx.ContextIdentifier=="Body")
    for name,obj in (("Washer PEX wall elbow - REHAU candidate",elbow),("Washer inlet valve - SCHELL candidate",valve)):
        product=next(o for o in model.by_type("IfcProduct") if o.Name==name)
        for old in list(product.Representation.Representations):
            geometry.unassign_representation(model,product=product,representation=old)
            geometry.remove_representation(model,representation=old)
        coords=[tuple(float(v.co[i]+frame[i]) for i in range(3)) for v in obj.data.vertices]
        faces=[tuple(poly.vertices) for poly in obj.data.polygons]
        rep=geometry.add_mesh_representation(model,context=context,vertices=[coords],faces=[faces])
        geometry.assign_representation(model,product=product,representation=rep)
        geometry.edit_object_placement(model,product=product,matrix=np.eye(4),is_si=True)
        obj["IFC GlobalId"]=product.GlobalId
    # PEX and sleeve sit shallower than the saved 34 mm drainage axis.
    drain=get_psets(room)["Bathroom_CountertopWasteDesign"]["WallPipeAxisBehindInsideFaceMm"]
    assert pipe_axis < drain
    assert pipe_axis+25/2 < 25
    assert back < 30
    assert abs(min(v.co.y for v in elbow.data.vertices)-(wall-.020))<1e-6
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/"models/house.ifc"))
    bpy.context.window.scene=bpy.data.scenes["Bathroom - rough survey"]
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"pex_axis_mm":pipe_axis,"drain_axis_mm":drain,"pipe_chase_depth_mm":25,"pocket_depth_mm":30}
