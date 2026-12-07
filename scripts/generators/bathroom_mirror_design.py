"""Refresh mirror, vanity fronts and wire-outlet symbols from IFC requirements."""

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
import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from ifcopenshell.api import root,spatial,pset,geometry
from ifcopenshell.util.element import get_psets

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
    mirror=next(o for o in model.by_type("IfcFurnishingElement") if o.Name=="Bathroom rectangular mirror")
    width=props["MirrorWidthMm"]/1000
    height=props["MirrorHeightMm"]/1000
    bottom=props["MirrorProposedBottomAboveFinishedFloorMm"]/1000
    axis=props["MirrorAxisFromBoilerWallMm"]/1000
    from ifcopenshell.util.placement import get_local_placement
    mirror_matrix=get_local_placement(mirror.ObjectPlacement)
    mirror_matrix[0,3]=(left_project+axis-width/2)*1000
    geometry.edit_object_placement(model,product=mirror,matrix=mirror_matrix,is_si=False)
    spacing=props["MirrorSideLightProposedAxisOffsetMm"]/1000
    beam=(get_psets(room)["Bathroom_ConstructionSurvey"]["WallBHeightMinMm"]-
          get_psets(room)["Bathroom_ConstructionSurvey"]["WallBRingBeamHeightMm"])/1000
    context=mirror.Representation.Representations[0].ContextOfItems
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    def entity(kind,name):
        found=next((o for o in model.by_type(kind) if o.Name==name),None)
        if found is not None:
            return found
        obj=root.create_entity(model,ifc_class=kind,name=name)
        spatial.assign_container(model,products=[obj],relating_structure=room)
        return obj
    vanity=next((o for o in model.by_type('IfcFurniture') if (o.Name or '').startswith('Bathroom vanity - ')),None)
    if vanity is None: vanity=entity("IfcFurniture","Bathroom vanity - 800 mm three drawers")
    vanity.Name=f"Bathroom vanity - {props['SinkModuleWidthMm']} mm three drawers"
    vanity_end=(props['WasherBayWidthMm']+props['SinkModuleWidthMm'])/1000
    group=next((model.by_id(v["id"]) for k,v in get_psets(vanity).items() if k=="Bathroom_VanityLayout"),None)
    if group is None:
        group=pset.add_pset(model,product=vanity,name="Bathroom_VanityLayout")
    pset.edit_pset(model,pset=group,properties={
        "NominalWidthMm":props['SinkModuleWidthMm'],"StartFromBoilerWallMm":600,"DrawerCount":3,
        "ProposedTopFrontHeightMm":150,"LowerFronts":"equal_height",
        "TopDrawerTrapCutout":"required_geometry_pending",
        "CarcassDimensionsStatus":"unselected"})
    matrix=np.eye(4);matrix[:3,3]=[left_project+.600,1.539+frame[1],.020]
    geometry.edit_object_placement(model,product=vanity,matrix=matrix,is_si=True)
    chases={}
    for side,dx in (("left",-spacing),("right",spacing)):
        obj=entity("IfcBuildingElementProxy","Bathroom mirror "+side+" wire chase")
        obj.ObjectType="PROPOSED_CABLE_CHASE"
        z=.020+props["MirrorSideLightProposedAxisAboveFinishedFloorMm"]/1000
        matrix=np.eye(4);matrix[:3,3]=[left_project+axis+dx-.010,2.139+frame[1],z]
        if obj.Representation is None:
            rep=geometry.add_wall_representation(model,context=context,length=.020,
                thickness=.020,height=beam-.100-z)
            geometry.assign_representation(model,product=obj,representation=rep)
        geometry.edit_object_placement(model,product=obj,matrix=matrix,is_si=True)
        chases[side]=obj.GlobalId
    def material(name,colour):
        mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color=colour
        return mat
    blue=material("Schematic rectangular mirror",(.34,.58,.68,1))
    grey=material("Schematic vanity fronts",(.53,.55,.52,1))
    copper=material("Schematic lighting wire",(.90,.46,.12,1))
    def box(scene,name,lo,hi,mat,wire=False):
        x,y,z=lo;a,b,c=hi
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)],[],faces)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        mesh.materials.append(mat)
        if wire:
            obj.display_type="WIRE"
            obj.hide_render=True
        return obj
    def line(scene,name,points,r):
        data=bpy.data.curves.new(name,"CURVE")
        data.dimensions="3D"
        data.bevel_depth=r
        spline=data.splines.new("POLY")
        spline.points.add(len(points)-1)
        for point,xyz in zip(spline.points,points):
            point.co=(*xyz,1)
        obj=bpy.data.objects.new(name,data)
        scene.collection.objects.link(obj)
        data.materials.append(copper)
        return obj
    for scene_name in ("Bathroom - rough survey","Kitchen and Bathroom - IFC preview",
                       "Bathroom cutaway render","Bathroom - finish design","Bathroom - entrance views"):
        scene=bpy.data.scenes[scene_name]
        for obj in list(scene.objects):
            if (("mirror" in obj.name.lower() and obj.type in ("MESH","CURVE")) or
                obj.name.startswith(("Sink left","Sink right","Drawer front","Recessed cabinet pull",
                    "PREVIEW Bathroom sink cabinet","PREVIEW Bathroom drawer bay",
                    "Vanity 1000","Vanity 800","Vanity drawer"))):
                bpy.data.objects.remove(obj,do_unlink=True)
        local=scene_name in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views")
        finish=scene_name in ("Bathroom - finish design","Bathroom - entrance views")
        left=left_local if local else left_project
        wall=2.139 if local else 2.139+frame[1]
        floor=.120 if local else .020
        x=left+axis
        z=floor+bottom
        mat=bpy.data.materials.get("Finish · silver mirror") if finish else blue
        obj=box(scene,"Bathroom mirror rectangle · 800 x 1000",
                (x-width/2,wall-.018,z),(x+width/2,wall-.010,z+height),mat)
        obj["IFC GlobalId"]=mirror.GlobalId
        for side,dx in (("left",-spacing),("right",spacing)):
            cx=x+dx
            cz=floor+props["MirrorSideLightProposedAxisAboveFinishedFloorMm"]/1000
            line(scene,"Mirror "+side+" wire outlet",[(cx,wall+.010,cz),(cx,wall-.035,cz)],.003)
            obj=line(scene,"Mirror "+side+" wire chase",
                [(cx-.010,wall+.002,cz),(cx-.010,wall+.002,beam),
                 (cx+.010,wall+.002,beam),(cx+.010,wall+.002,cz)],.0015)
            obj["IFC GlobalId"]=chases[side]
            obj["Proposed chase width and depth (mm)"]="20 x 20; verify before cutting"
        rear_gap=props.get("CountertopRearOffsetFromRoughWallMm",0)/1000
        front=wall-.600-rear_gap
        obj=box(scene,f"Vanity {props['SinkModuleWidthMm']} · schematic carcass",
            (left+.600,front,floor+.100),(left+vanity_end,wall-rear_gap,floor+.832),grey,True)
        obj["IFC GlobalId"]=vanity.GlobalId
        frontmat=bpy.data.materials.get("Finish · natural oak proposal") if finish else grey
        for label,za,zb in (("bottom",.105,.388),("middle",.391,.674),("top shallow",.677,.827)):
            obj=box(scene,"Vanity drawer · "+label,
                (left+.603,front-.001,floor+za),(left+vanity_end-.003,front+.017,floor+zb),frontmat)
            obj["Status"]="Front layout proposal; internal drawers and siphon cutout pending"
        if finish:
            mixer=next((o for o in scene.objects if o.name.startswith("Basin mixer body")),None)
            if mixer:
                coords=[mixer.matrix_world@v.co for v in mixer.data.vertices]
                delta=x-(min(v.x for v in coords)+max(v.x for v in coords))/2
                for obj in scene.objects:
                    if obj.name.startswith("Basin mixer"):
                        matrix=obj.matrix_world.copy()
                        matrix.translation.x+=delta
                        obj.matrix_world=matrix
    logger=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/"models/house.ifc"))
