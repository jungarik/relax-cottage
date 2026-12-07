"""Proposed AAC cutting layout, with explicit joint and bedding assumptions."""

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
from ifcopenshell.api import geometry, pset, root, aggregate
from ifcopenshell.util.element import get_psets

def build(project):
    project = Path(project)
    model = ifcopenshell.open(str(project / "models/house.ifc"))
    room = next(o for o in model.by_type("IfcSpace") if o.Name == "Bathroom")
    survey = get_psets(room)["Bathroom_ConstructionSurvey"]
    design = get_psets(room)["Bathroom_RoughShowerDesign"]
    assert design["PartitionProjectionFromWallBMm"] == 900
    assert design["PartitionThicknessMm"] == 100
    assert design["CurbHeightMm"] == 200
    assert design["ShowerFaceFromKitchenSideWallDMm"] == 940
    scene = bpy.data.scenes["Bathroom - rough survey"]
    oldwall = scene.objects["Rough shower partition"]
    oldcurb = scene.objects.get("Rough shower curb")
    wallpoints = [oldwall.matrix_world @ v.co for v in oldwall.data.vertices]
    curbpoints = [oldcurb.matrix_world @ v.co for v in oldcurb.data.vertices] if oldcurb else [o.matrix_world @ v.co for o in scene.objects if o.name.startswith("AAC C") for v in o.data.vertices]
    x0 = min(v.x for v in wallpoints) * 1000
    y0 = min(v.y for v in wallpoints) * 1000
    y1 = max(v.y for v in wallpoints) * 1000
    x1 = min(v.x for v in curbpoints) * 1000
    x2 = max(v.x for v in curbpoints) * 1000
    assert abs(y1-y0-900) < .01 and abs(x2-x1-940) < .01
    low = survey["WallBHeightMinMm"]
    high = min(v.z for v in wallpoints if abs(v.y-y0/1000) < .001 and v.z > 1) * 1000
    joint, bedding, headgap, kerf = 2., 25., 10., 3.
    # Twelve courses. Long and short pieces swap ends every course.
    pieces = []
    for course in range(12):
        lengths = (600., 298.) if course % 2 == 0 else (298., 600.)
        cursor = y0
        bottom = bedding + course * (200 + joint)
        for index, length in enumerate(lengths):
            end = cursor + length
            def ceiling(y):
                return high + (low-high)*(y-y0)/(y1-y0) - headgap
            za = min(bottom+200, ceiling(cursor))
            zb = min(bottom+200, ceiling(end))
            assert 100 < min(za,zb)-bottom <= 200.01
            pieces.append((f"P{course+1:02d}-{index+1}", course+1,
                           (x0,x0+100,cursor,end,bottom,za,zb)))
            cursor = end + joint
        assert abs(cursor-joint-y1) < .01
    for index, (a,b) in enumerate(((x1+joint,x1+joint+600),(x1+joint+602,x2))):
        pieces.append((f"C01-{index+1}",1,(a,b,y0,y0+100,bedding,200.,200.)))
    assert 2*298+kerf <= 600
    assert len(pieces) == 26
    # 12 full-length pieces + 6 blocks for twelve short pieces + 2 curb blocks.
    source_count = 20
    def vertices(box):
        xa,xb,ya,yb,z,za,zb = box
        return [(xa,ya,z),(xb,ya,z),(xb,yb,z),(xa,yb,z),
                (xa,ya,za),(xb,ya,za),(xb,yb,zb),(xa,yb,zb)]
    faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    collection = bpy.data.collections.new("Shower AAC 600x200x100 - 20 stock blocks")
    scene.collection.children.link(collection)
    context = next(c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    wall = next(o for o in model.by_type("IfcWall") if o.Name=="Bathroom shower partition")
    curb = next(o for o in model.by_type("IfcWall") if o.Name=="Bathroom shower curb")
    assert not wall.IsDecomposedBy and not curb.IsDecomposedBy
    # Map rough survey preview to project coordinates, keeping the kitchen wall fixed.
    offset = np.array([-300-survey["WallCToDAtAMm"], -139., -100.])
    assert abs(y1+offset[1]-2000) < .01
    def shape(product, box):
        verts = [(np.array(v)+offset).tolist() for v in vertices(box)]
        rep = geometry.add_mesh_representation(model,context=context,
                vertices=[[tuple(q/1000 for q in v) for v in verts]],faces=[faces])
        previous = list(product.Representation.Representations) if product.Representation else []
        for old in previous:
            geometry.unassign_representation(model,product=product,representation=old)
            geometry.remove_representation(model,representation=old)
        geometry.assign_representation(model,product=product,representation=rep)
        geometry.edit_object_placement(model,product=product,matrix=np.eye(4),is_si=True)
    shape(wall,(x0,x0+100,y0,y1,0,high,low))
    shape(curb,(x1,x2,y0,y0+100,0,200,200))
    for name, course, box in pieces:
        parent = wall if name.startswith("P") else curb
        product = root.create_entity(model,ifc_class="IfcBuildingElementPart",name="AAC "+name)
        aggregate.assign_object(model,products=[product],relating_object=parent)
        shape(product,box)
        group = pset.add_pset(model,product=product,name="AAC_CutPiece")
        pset.edit_pset(model,pset=group,properties={"Course":course,
            "StockLengthMm":600,"StockHeightMm":200,"StockThicknessMm":100,
            "CutLengthMm":round(box[3]-box[2] if name.startswith("P") else box[1]-box[0],2),
            "Status":"proposed_cut_layout"})
        mesh = bpy.data.meshes.new("AAC "+name)
        mesh.from_pydata([tuple(q/1000 for q in v) for v in vertices(box)],[],faces)
        mesh.update()
        obj = bpy.data.objects.new("AAC "+name,mesh)
        collection.objects.link(obj)
        material = bpy.data.materials.get("AAC course "+str(course%2))
        if material is None:
            material = bpy.data.materials.new("AAC course "+str(course%2))
            material.diffuse_color = (.78,.77,.69,1) if course%2 else (.65,.69,.64,1)
        mesh.materials.append(material)
        obj["IFC GlobalId"] = product.GlobalId
        obj["Course"] = course
        obj["Piece label"] = name
    for parent in (wall,curb):
        group = pset.add_pset(model,product=parent,name="AAC_BlockLayout")
        pset.edit_pset(model,pset=group,properties={
            "Material":"AAC partition block","StockLengthMm":600,"StockHeightMm":200,
            "StockThicknessMm":100,"ProposedThinJointMm":joint,
            "ProposedBaseBedMm":bedding,"ProposedHeadMovementGapMm":headgap,
            "SawKerfMm":kerf,"Status":"proposed_masonry_layout",
            "StockBlockCount":18 if parent==wall else 2,
            "InstalledPieceCount":24 if parent==wall else 2,
            "WallTiesAndGlassDoorAnchorage":"pending_selected_AAC_system"})
    oldwall.hide_render = True
    oldcurb.hide_render = True
    oldwall.hide_set(True)
    oldcurb.hide_set(True)
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,logger)
    assert not logger.statements, logger.statements[:3]
    model.write(str(project / "models/house.ifc"))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project / "models/house_preview.blend"))
    return {"stock_blocks":source_count,"recommended_order":22,"pieces":len(pieces),
            "partition_courses":12,"top_course_height_range_mm":
            [round(low-headgap-(bedding+11*202),1),round(high-headgap-(bedding+11*202),1)],
            "curb_cut_lengths_mm":[600,336]}
