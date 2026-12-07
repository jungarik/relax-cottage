"""Proposed PVC entrance-door appearance; profile sizes await product selection."""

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
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    door=next(o for o in model.by_type("IfcDoor") if o.Name=="Bathroom yard entrance")
    groups=get_psets(door)
    group=model.by_id(groups["Bathroom_EntranceDoorRequirements"]["id"])
    pset.edit_pset(model,pset=group,properties={
        "DoorConstruction":"steel_reinforced_PVC",
        "GlazingStatus":"unconfirmed",
        "ProfileAndColourStatus":"white_profiles_for_visual_proposal",
        "InfillStatus":"opaque_infill_for_visual_proposal"})
    material=bpy.data.materials.get("Door · white PVC")
    if material is None:
        material=bpy.data.materials.new("Door · white PVC")
        material.use_nodes=True
        node=next(n for n in material.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        node.inputs["Base Color"].default_value=(.82,.85,.84,1)
        node.inputs["Roughness"].default_value=.28
        material.diffuse_color=(.82,.85,.84,1)
    panel=bpy.data.materials.new("Door · opaque sandwich infill proposal")
    panel.use_nodes=True
    node=next(n for n in panel.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    node.inputs["Base Color"].default_value=(.75,.78,.77,1)
    node.inputs["Roughness"].default_value=.4
    panel.diffuse_color=(.75,.78,.77,1)
    metal=bpy.data.materials["Finish · brushed chrome"]
    pieces=[
        ("outer frame left",(2.893,.030,.120),(2.953,.100,2.167),material),
        ("outer frame right",(3.799,.030,.120),(3.859,.100,2.167),material),
        ("outer frame head",(2.953,.030,2.107),(3.799,.100,2.167),material),
        ("leaf left",(2.957,.042,.143),(3.039,.113,2.103),material),
        ("leaf right",(3.713,.042,.143),(3.795,.113,2.103),material),
        ("leaf head",(3.039,.042,2.021),(3.713,.113,2.103),material),
        ("leaf bottom",(3.039,.042,.143),(3.713,.113,.225),material),
        ("infill - glazing pending",(3.039,.052,.225),(3.713,.102,2.021),panel),
        ("threshold",(2.953,.022,.120),(3.799,.108,.140),metal),
        ("handle plate",(3.740,.114,1.005),(3.763,.122,1.155),material),
        ("handle lever",(3.645,.123,1.073),(3.756,.154,1.087),material)]
    from ifcopenshell.util.placement import get_local_placement
    from room_coordination import bathroom_offset
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    frame_exterior_y=get_local_placement(door.ObjectPlacement)[1,3]/1000-bathroom_offset(room)[1]
    y_shift=frame_exterior_y-pieces[0][1][1]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    for scene_name in ("Bathroom - finish design","Bathroom - entrance views"):
        scene=bpy.data.scenes[scene_name]
        for obj in list(scene.objects):
            if obj.name.startswith(("Yard door","PVC entrance ·")):
                bpy.data.objects.remove(obj,do_unlink=True)
        collection=bpy.data.collections.new("PVC entrance door - "+scene_name)
        scene.collection.children.link(collection)
        for label,lo,hi,mat in pieces:
            x,y,z=lo;a,b,c=hi
            y+=y_shift;b+=y_shift
            mesh=bpy.data.meshes.new("PVC entrance · "+label)
            mesh.from_pydata([(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)],[],faces)
            mesh.update()
            obj=bpy.data.objects.new("PVC entrance · "+label,mesh)
            collection.objects.link(obj);mesh.materials.append(mat)
            mod=obj.modifiers.new("Profile edge radius","BEVEL");mod.width=.0015;mod.segments=3
            obj.visible_camera=scene_name=="Bathroom - entrance views"
            obj["IFC GlobalId"]=door.GlobalId
            obj["Status"]="PVC construction confirmed; white and opaque infill illustrative"
    import ifcopenshell.validate as validation
    logger=validation.json_logger()
    validation.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    model.write(str(project/"models/house.ifc"))
    return door.GlobalId
