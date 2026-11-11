"""Refresh schematic mirror and light symbols from the saved IFC proposal."""
from pathlib import Path
import math
import bpy
import ifcopenshell
from ifcopenshell.util.element import get_psets

def build(project):
    model=ifcopenshell.open(str(Path(project)/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    props=get_psets(room)["Bathroom_FixtureRequirements"]
    mirror=next(o for o in model.by_type("IfcFurnishingElement") if o.Name=="Bathroom oval mirror")
    width=props["MirrorWidthMm"]/1000
    height=props["MirrorHeightMm"]/1000
    bottom=props["MirrorProposedBottomAboveFinishedFloorMm"]/1000
    axis=props["MirrorAxisFromBoilerWallMm"]/1000
    spacing=props["MirrorSideLightProposedAxisOffsetMm"]/1000
    faces=[tuple(range(95,-1,-1)),tuple(range(96,192))]
    faces += [(i,(i+1)%96,(i+1)%96+96,i+96) for i in range(96)]
    def material(name,colour):
        mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color=colour
        return mat
    blue=material("Schematic oval mirror",(.34,.58,.68,1))
    yellow=material("Schematic mirror side lights",(1,.76,.34,1))
    scenes=("Bathroom - rough survey","Kitchen and Bathroom - IFC preview",
            "Bathroom cutaway render","Bathroom - finish design","Bathroom - entrance views")
    for scene_name in scenes:
        scene=bpy.data.scenes[scene_name]
        for obj in list(scene.objects):
            if "mirror" in obj.name.lower() and obj.type in ("MESH","CURVE"):
                bpy.data.objects.remove(obj,do_unlink=True)
        local=scene_name in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views")
        x=(-.070 if local else -4.300)+axis
        y=2.139 if local else 2.
        floor=.120 if local else .020
        z=floor+bottom+height/2
        verts=[(x+width/2*math.cos(i*math.tau/96),y-.018+depth,z+height/2*math.sin(i*math.tau/96))
               for depth in (0,.008) for i in range(96)]
        mesh=bpy.data.meshes.new("Oval mirror 800 x 1000")
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        obj=bpy.data.objects.new("Bathroom oval mirror · 800 x 1000",mesh)
        scene.collection.objects.link(obj)
        mat=bpy.data.materials.get("Finish · silver mirror") if scene_name.startswith("Bathroom - finish") or scene_name=="Bathroom - entrance views" else blue
        mesh.materials.append(mat)
        obj["IFC GlobalId"]=mirror.GlobalId
        for side,dx in (("left",-spacing),("right",spacing)):
            light=next(o for o in model.by_type("IfcLightFixture") if o.Name=="Bathroom mirror "+side+" light")
            cx=x+dx
            # The rectangle locates the fixture. Dimensions await a selected product.
            vertices=[(cx+a,y+b,z+c) for a,b,c in
                ((-.02,-.06,-.2),(.02,-.06,-.2),(.02,-.01,-.2),(-.02,-.01,-.2),
                 (-.02,-.06,.2),(.02,-.06,.2),(.02,-.01,.2),(-.02,-.01,.2))]
            mesh=bpy.data.meshes.new("Mirror side light location")
            mesh.from_pydata(vertices,[],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
            obj=bpy.data.objects.new("Bathroom mirror "+side+" light · location",mesh)
            scene.collection.objects.link(obj)
            mesh.materials.append(yellow)
            obj["IFC GlobalId"]=light.GlobalId
            obj["Status"]="Illustrative fixture envelope"
