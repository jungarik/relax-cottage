"""Schematic rounded rectangular basin and centreline mixer."""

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
from ifcopenshell.api import geometry,root,spatial,pset
from ifcopenshell.util.element import get_psets

def basin_mesh():
    def ring(hx,hy,r,z):
        result=[]
        for (cx,cy),start in zip(((hx-r,hy-r),(-hx+r,hy-r),(-hx+r,-hy+r),(hx-r,-hy+r)),(0,90,180,270)):
            for i in range(24):
                angle=math.radians(start+i*90/24)
                result.append((cx+r*math.cos(angle),cy+r*math.sin(angle),z))
        return result
    rings=[(.277,.177,.06,0),(.30,.20,.06,.15),(.28,.18,.05,.15),
           (.246,.146,.045,.035),(.022,.022,.022,.025),(.022,.022,.022,0),(.277,.177,.06,0)]
    vertices=[v for values in rings for v in ring(*values)]
    faces=[(row*96+i,row*96+(i+1)%96,(row+1)*96+(i+1)%96,(row+1)*96+i)
           for row in range(len(rings)-1) for i in range(96)]
    return vertices,faces

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    props=get_psets(room)["Bathroom_FixtureRequirements"]
    records=get_psets(room)
    from room_coordination import bathroom_offset
    frame=bathroom_offset(room)
    left_project=-.300-records['Bathroom_ConstructionSurvey']['WallCToDAtBMm']/1000
    left_local=records.get('Bathroom_SurveySceneFrame',{}).get('FixedWallDSceneXMm',3879)/1000-records['Bathroom_ConstructionSurvey']['WallCToDAtBMm']/1000
    axis=props["BasinAxisFromBoilerWallMm"]/1000
    rear_gap=props.get("CountertopRearOffsetFromRoughWallMm",0)/1000
    group=model.by_id(props["id"])
    pset.edit_pset(model,pset=group,properties={
        "BasinShape":"rectangle_with_rounded_corners",
        "BasinWidthMm":600,"BasinDepthMm":400,"BasinHeightMm":150,
        "BasinProposedCornerRadiusMm":60,"BasinModelStatus":"illustrative_bowl_until_product_selected",
        "BasinMixerPlacement":"behind_basin_on_centreline",
        "BasinMixerProposedWallOffsetMm":100+rear_gap*1000})
    vertices,faces=basin_mesh()
    basin=next((o for o in model.by_type("IfcSanitaryTerminal") if o.Name=="Bathroom vessel washbasin"),None)
    if basin is None:
        basin=root.create_entity(model,ifc_class="IfcSanitaryTerminal",predefined_type="WASHHANDBASIN",name="Bathroom vessel washbasin")
        spatial.assign_container(model,products=[basin],relating_structure=room)
    context=next(c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    if basin.Representation:
        for old in list(basin.Representation.Representations):
            geometry.unassign_representation(model,product=basin,representation=old)
            geometry.remove_representation(model,representation=old)
    rep=geometry.add_mesh_representation(model,context=context,vertices=[vertices],faces=[faces])
    geometry.assign_representation(model,product=basin,representation=rep)
    matrix=np.eye(4);matrix[:3,3]=[left_project+axis,1.789+frame[1]-rear_gap,.890]
    geometry.edit_object_placement(model,product=basin,matrix=matrix,is_si=True)
    white=bpy.data.materials.get("Finish · white ceramic")
    grey=bpy.data.materials.get("Finish · brushed chrome")
    scenes=("Bathroom - rough survey","Kitchen and Bathroom - IFC preview","Bathroom cutaway render",
            "Bathroom - finish design","Bathroom - entrance views")
    for scene_name in scenes:
        scene=bpy.data.scenes[scene_name]
        local=scene_name in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views")
        left=left_local if local else left_project
        wall=(2.139 if local else 2.139+frame[1])-rear_gap
        floor=.120 if local else .020
        x=left+axis
        top=floor+.870
        for obj in list(scene.objects):
            if obj.name.startswith(("Vessel basin","Finished Vessel basin","PREVIEW Bathroom vessel basin",
                    "Basin mixer","PREVIEW Bathroom GROHE BauLoop","Schematic basin mixer")):
                bpy.data.objects.remove(obj,do_unlink=True)
        mesh=bpy.data.meshes.new("Rounded rectangular vessel basin")
        mesh.from_pydata([(x+a,wall-.350+b,top+c) for a,b,c in vertices],[],faces)
        mesh.update()
        obj=bpy.data.objects.new("Vessel basin 600 × 400 × 150 · fit study",mesh)
        scene.collection.objects.link(obj)
        mesh.materials.append(white)
        obj["IFC GlobalId"]=basin.GlobalId
        obj["Proposed corner radius (mm)"]=60
        for polygon in mesh.polygons:
            polygon.use_smooth=True
        def tube(name,points,r):
            data=bpy.data.curves.new(name,"CURVE")
            data.dimensions="3D"
            data.bevel_depth=r
            data.bevel_resolution=5
            data.use_fill_caps=True
            spline=data.splines.new("POLY")
            spline.points.add(len(points)-1)
            for point,coord in zip(spline.points,points):
                point.co=(*coord,1)
            fixture=bpy.data.objects.new(name,data)
            scene.collection.objects.link(fixture)
            data.materials.append(grey)
            fixture["Status"]="Centreline marker; mixer dimensions illustrative"
        tube("Schematic basin mixer · body",[(x,wall-.100,top),(x,wall-.100,top+.270)],.023)
        tube("Schematic basin mixer · spout",[(x,wall-.100,top+.270),(x,wall-.220,top+.270),
              (x,wall-.250,top+.250),(x,wall-.250,top+.220)],.012)
        tube("Schematic basin mixer · lever",[(x,wall-.100,top+.275),(x,wall-.055,top+.275)],.010)
        coords=[v.co for v in mesh.vertices]
        assert abs(max(v.x for v in coords)-min(v.x for v in coords)-.6)<1e-6
        assert abs(max(v.y for v in coords)-min(v.y for v in coords)-.4)<1e-6
        assert abs(max(v.z for v in coords)-top-.15)<1e-6
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(project/"models/house.ifc"))
