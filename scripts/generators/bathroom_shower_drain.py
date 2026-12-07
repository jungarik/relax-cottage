"""FALA Olimp 900: source dimensions, IFC terminal and coordinated Blender preview.
Run build(project) in the working Blender. Then run bathroom_shower_waste.build(project) to restore the coordinated outlet and connection proposal. Dimensions in metres only at bpy/API boundary.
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
import bpy
import numpy as np
import ifcopenshell
import ifcopenshell.validate
import ifcopenshell.geom
from ifcopenshell.api import root, spatial, geometry, pset
from ifcopenshell.util.element import get_psets

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    props=get_psets(room)
    width=props["Bathroom_RoughShowerDesign"]["ShowerFaceFromKitchenSideWallDMm"]
    assert width==940
    assert props["Bathroom_RoughFloorXPSRequirements"]["FinishedTileTopAboveRoughScreedMm"]==120
    name="Bathroom shower linear drain - FALA Olimp 900"
    terminal=next((o for o in model.by_type("IfcWasteTerminal") if o.Name==name),None)
    if terminal is None:
        terminal=root.create_entity(model,ifc_class="IfcWasteTerminal",predefined_type="FLOORTRAP",name=name)
        spatial.assign_container(model,products=[terminal],relating_structure=room)
    data=get_psets(terminal).get("FALA_Olimp_ProductAndPlacement")
    group=model.by_id(data["id"]) if data else pset.add_pset(model,product=terminal,name="FALA_Olimp_ProductAndPlacement")
    pset.edit_pset(model,pset=group,properties={
        "Manufacturer":"FALA / TOYA","Series":"Olimp","ProductReferenceCandidate":"75424",
        "Material":"stainless steel","ChannelLengthMm":900,"FlangeOverallLengthMm":940,
        "ManufacturerChannelWidthMm":70,"ManufacturerApproxOverallWidthMm":110,
        "DrawingAdjustableHeightMinMm":90,"DrawingAdjustableHeightMaxMm":140,
        "DrawingTopToSiphonBottomMm":67,"DrawingTopToFlangeMm":25,
        "DrawingSecondaryVerticalDimensionMm":15,
        "ManufacturerCurrentSiphonHeightMm":52,
        "SourceConflict":"attached drawing 67 mm versus current 75424 siphon 52 mm; verify supplied revision",
        "AttachedDrawing":"174566459.webp",
        "ManufacturerSource":"https://toya24.pl/pl-PL/products/odplyw-liniowy-olimp-90-cm-wet-dry-10011552",
        "PlacementWall":"B","Orientation":"parallel_to_B","PlacementStatus":"proposed_centered_in_rough_shower",
        "PreviewAxisFromRoughWallBMm":60,"PreviewTopAboveRoughScreedMm":120,
        "PreviewFinishAllowanceMm":20,"RoughShowerWidthMm":width,
        "FlangeEndClearanceToRoughWallsMm":0,
        "FitStatus":"zero_flange_end_tolerance; finish_and_waterproofing_detail_unresolved",
        "GeometryStatus":"simplified_channel_flange_and_illustrative_grille_pattern",
        "SiphonGeometryStatus":"unset_pending_revision_and_dimensions",
        "ConnectionStatus":"unconnected; existing_shower_DN50_at_580_from_D_and_315_from_B; invert_pending",
        "FloorSlopeStatus":"pending; floor_not_regraded",
    })
    collection=bpy.data.collections.get("FALA Olimp 900 - shower drain")
    if collection is None:
        collection=bpy.data.collections.new("FALA Olimp 900 - shower drain")
    for sn in ("Bathroom - rough survey","Bathroom - finish design","Bathroom - entrance views"):
        scene=bpy.data.scenes.get(sn)
        if scene and collection.name not in scene.collection.children:
            scene.collection.children.link(collection)
    for obj in list(collection.objects): bpy.data.objects.remove(obj,do_unlink=True)
    steel=bpy.data.materials.get("FALA brushed stainless") or bpy.data.materials.new("FALA brushed stainless")
    steel.use_nodes=True
    shader=next(n for n in steel.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value=(.55,.60,.64,1)
    shader.inputs["Metallic"].default_value=.95
    shader.inputs["Roughness"].default_value=.26
    steel.diffuse_color=(.55,.60,.64,1)
    dark=bpy.data.materials.get("FALA slot shadow") or bpy.data.materials.new("FALA slot shadow")
    dark.diffuse_color=(.009,.012,.014,1)
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    parts=[]
    def box(label,lo,hi,mat=steel,record=True):
        x,y,z=lo;a,b,c=hi
        mesh=bpy.data.meshes.new(label)
        mesh.from_pydata([(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)],[],faces)
        mesh.update()
        obj=bpy.data.objects.new("FALA · "+label,mesh);collection.objects.link(obj)
        mesh.materials.append(mat)
        obj["IFC GlobalId"]=terminal.GlobalId
        if record: parts.append(obj)
        return obj
    # Derived from the accepted rough shower: X 2939..3879, B Y2139.
    x0=2.939; x1=3.879; cy=2.079; top=.120
    # Flange is below tile; ring leaves channel open.
    for label,lo,hi in [
        ("flange front",(x0,cy-.055,.094),(x1,cy-.035,.095)),
        ("flange rear",(x0,cy+.035,.094),(x1,cy+.055,.095)),
        ("flange left",(x0,cy-.035,.094),(x0+.020,cy+.035,.095)),
        ("flange right",(x1-.020,cy-.035,.094),(x1,cy+.035,.095)),
        ("channel bottom",(x0+.020,cy-.035,.0938),(x1-.020,cy+.035,.095)),
        ("channel front",(x0+.020,cy-.035,.095),(x1-.020,cy-.0338,top)),
        ("channel rear",(x0+.020,cy+.0338,.095),(x1-.020,cy+.035,top)),
        ("channel left",(x0+.020,cy-.035,.095),(x0+.0212,cy+.035,top)),
        ("channel right",(x1-.0212,cy-.035,.095),(x1-.020,cy+.035,top))]:
        box(label,lo,hi)
    plate=box("Olimp grille - pattern illustrative",(x0+.023,cy-.031,top-.0015),(x1-.023,cy+.031,top))
    # Repeated alternating angular slots, based on the supplied photo; not fabrication geometry.
    for i in range(10):
        xx=x0+.045+i*.084
        yy=cy+(-.019 if i%2 else .014)
        for a,b,c,d in [(xx,yy,xx+.066,yy+.004),(xx,yy,xx+.004,yy+.018),(xx+.062,yy-.014,xx+.066,yy+.004)]:
            cutter=box("temporary slot",(a,b,.116),(c,d,.123),record=False)
            modifier=plate.modifiers.new("Grille slot","BOOLEAN");modifier.operation="DIFFERENCE";modifier.object=cutter
            bpy.context.view_layer.objects.active=plate
            bpy.ops.object.modifier_apply(modifier=modifier.name)
            bpy.data.objects.remove(cutter,do_unlink=True)
    # Trim only preview finish tiles and grout within the channel opening.
    cutter=box("floor opening helper",(x0+.0212,cy-.0338,.090),(x1-.0212,cy+.0338,.130),record=False)
    for obj in list(bpy.data.objects):
        if obj.type=="MESH" and obj.name.startswith(("Floor tile 600 nominal","Floor grout bed")):
            xs=[v.co.x for v in obj.data.vertices];ys=[v.co.y for v in obj.data.vertices]
            if max(xs)>x0 and min(xs)<x1 and max(ys)>cy-.035 and min(ys)<cy+.035:
                mod=obj.modifiers.new("FALA drain opening","BOOLEAN");mod.operation="DIFFERENCE";mod.object=cutter
                # Some finish objects belong to a different scene.
                original=bpy.context.window.scene
                owner=next((sc for sc in bpy.data.scenes if obj.name in sc.objects),None)
                if owner: bpy.context.window.scene=owner
                bpy.context.view_layer.objects.active=obj
                if obj.data.users>1: obj.data=obj.data.copy()
                bpy.ops.object.modifier_apply(modifier=mod.name)
                bpy.context.window.scene=original
    bpy.data.objects.remove(cutter,do_unlink=True)
    # Dark recess at top gives true visible slots without changing floor build-up.
    box("dark channel recess - display only",(x0+.022,cy-.032,.1178),(x1-.022,cy+.032,.1182),dark,False)
    if terminal.Representation:
        for old in list(terminal.Representation.Representations):
            geometry.unassign_representation(model,product=terminal,representation=old)
            geometry.remove_representation(model,representation=old)
    context=next(c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    vertices=[[(v.co.x-4.230,v.co.y-.139,v.co.z-.100) for v in o.data.vertices] for o in parts]
    flat=[]; polygons=[]
    for obj,vs in zip(parts,vertices):
        offset=len(flat);flat.extend(vs)
        polygons.extend([tuple(offset+i for i in f.vertices) for f in obj.data.polygons])
    rep=geometry.add_mesh_representation(model,context=context,vertices=[flat],faces=[polygons])
    geometry.assign_representation(model,product=terminal,representation=rep)
    geometry.edit_object_placement(model,product=terminal,matrix=np.eye(4),is_si=True)
    # Validate that the saved terminal geometry can be tessellated by IfcOpenShell.
    settings=ifcopenshell.geom.settings();settings.set("use-world-coords",True)
    shape=ifcopenshell.geom.create_shape(settings,terminal)
    assert len(shape.geometry.verts)>0
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger)
    assert not logger.statements,logger.statements[:3]
    old_ids={o.GlobalId for o in ifcopenshell.open(str(project/"models/house.ifc")).by_type("IfcRoot")}
    assert old_ids.issubset({o.GlobalId for o in model.by_type("IfcRoot")})
    model.write(str(project/"models/house.ifc"))
    (project/"exports/fala_olimp_fit.md").write_text(
        "# FALA Olimp 900 — placement study\n\n"
        "Attached drawing: 900 mm channel, 940 mm flange length, 90–140 mm adjustable height, "
        "67 mm top-to-siphon-bottom, 25 mm top-to-flange, secondary 15 mm vertical dimension.\n\n"
        "Current manufacturer 75424: channel 70 mm wide, flange approximately 110 mm overall; "
        "52 mm siphon height conflicts with supplied drawing. Confirm supplied revision.\n\n"
        "Placement proposal: centered across 940 mm rough shower, parallel to B; flange rear meets "
        "proposed finished B face 20 mm in front of rough B; grille at 120 mm above rough screed. "
        "Zero flange end tolerance. 900 mm channel leaves only 20 mm per end to rough side faces; "
        "side finishes and waterproofing require coordination. No installation fit approval.\n\n"
        "Siphon body, legs, outlet direction, connecting pipe, hydraulic slope and floor grading remain unresolved. "
        "Grille slot pattern is illustrative. No surveyed openings or existing risers changed.\n",
        encoding="utf-8")
    scene=bpy.data.scenes["Bathroom - rough survey"]
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"GlobalId":terminal.GlobalId,"IFC_validation_errors":len(logger.statements),"flange_end_clearance_mm":0}
