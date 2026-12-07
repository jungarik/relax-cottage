"""Place proposed socket boxes and cable chase above the washer."""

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
from ifcopenshell.api import geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets

def build(project):
    project = Path(project)
    model = ifcopenshell.open(str(project / "models/house.ifc"))
    room = next(o for o in model.by_type("IfcSpace") if o.Name == "Bathroom")
    survey = get_psets(room)["Bathroom_ConstructionSurvey"]
    beam_bottom = survey["WallBHeightMinMm"] - survey["WallBRingBeamHeightMm"]
    face_y = 2000.
    group = pset.add_pset(model,product=room,name="Bathroom_WasherSocketDesign")
    pset.edit_pset(model,pset=group,properties={
        "Count":3,"GroupAxisFromBoilerWallMm":300,
        "ProposedAxisAboveFinishedFloorMm":960,
        "ProposedBoxDiameterMm":68,"ProposedBoxDepthMm":45,
        "ProposedCentreSpacingMm":71,
        "ProposedChaseWidthMm":25,"ProposedChaseDepthMm":25,
        "ChaseTopReference":"underside_of_ring_beam",
        "ChaseTopAboveRoughScreedMm":beam_bottom,
        "Status":"layout_proposal_dimensions_pending_selected_boxes",
        "StructuralCheckStatus":"box_recess_depth_requires_verification"})
    context = next(c for c in model.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
    scene = bpy.data.scenes["Bathroom - rough survey"]
    slab = scene.objects["Bathroom countertop"]
    points = [slab.matrix_world @ v.co for v in slab.data.vertices]
    wall = max(v.y for v in points)
    left = min(v.x for v in points)
    floor = max(v.z for v in points) - .870
    z = floor + .960
    assert z-.034 > max(v.z for v in points)
    # Legacy mirror lower edge is 1050 mm above finished floor.
    assert .960+.034 < 1.050
    collection = bpy.data.collections.new("Washer sockets and vertical electrical chase")
    scene.collection.children.link(collection)
    material = bpy.data.materials.new("Socket boxes - layout")
    material.diffuse_color = (.83,.42,.12,1)
    ids = []
    for index,offset in enumerate((229.,300.,371.),1):
        product = root.create_entity(model,ifc_class="IfcJunctionBox",name=f"Bathroom washer socket box {index}")
        spatial.assign_container(model,products=[product],relating_structure=room)
        profile = model.create_entity("IfcCircleHollowProfileDef",ProfileType="AREA",Radius=34.,WallThickness=2.)
        solid = model.create_entity("IfcExtrudedAreaSolid",SweptArea=profile,
            ExtrudedDirection=model.create_entity("IfcDirection",(0.,0.,1.)),Depth=45.)
        rep = model.create_entity("IfcShapeRepresentation",ContextOfItems=context,
            RepresentationIdentifier="Body",RepresentationType="SweptSolid",Items=[solid])
        geometry.assign_representation(model,product=product,representation=rep)
        matrix = np.eye(4)
        matrix[:3,:3] = ((1,0,0),(0,0,1),(0,-1,0))
        matrix[:3,3] = [(-4300+offset)/1000,face_y/1000,.020+.960]
        geometry.edit_object_placement(model,product=product,matrix=matrix,is_si=True)
        ids.append(product.GlobalId)
        vertices = []
        for y,r in ((wall,.034),(wall+.045,.034),(wall+.045,.032),(wall,.032)):
            vertices.extend((left+offset/1000+r*math.cos(i*math.tau/64),y,z+r*math.sin(i*math.tau/64)) for i in range(64))
        faces = [(j*64+i,j*64+(i+1)%64,((j+1)%4)*64+(i+1)%64,((j+1)%4)*64+i)
                 for j in range(4) for i in range(64)]
        mesh = bpy.data.meshes.new(product.Name)
        mesh.from_pydata(vertices,[],faces)
        mesh.update()
        obj = bpy.data.objects.new(product.Name,mesh)
        collection.objects.link(obj)
        mesh.materials.append(material)
        obj["IFC GlobalId"] = product.GlobalId
        obj["SceneCoordinateFrame"] = "ROOM_LOCAL"
    chase = root.create_entity(model,ifc_class="IfcBuildingElementProxy",name="Bathroom washer cable chase - proposed recess")
    chase.ObjectType = "PROPOSED_CABLE_CHASE"
    spatial.assign_container(model,products=[chase],relating_structure=room)
    bottom = 120+960+34
    height = beam_bottom-bottom
    assert height > 0
    rep = geometry.add_wall_representation(model,context=context,length=.025,thickness=.025,height=height/1000)
    geometry.assign_representation(model,product=chase,representation=rep)
    matrix = np.eye(4)
    matrix[:3,3] = [(-4300+300-12.5)/1000,2.,(bottom-100)/1000]
    geometry.edit_object_placement(model,product=chase,matrix=matrix,is_si=True)
    # An outline identifies the recess envelope without resembling installed cable.
    data = bpy.data.curves.new(chase.Name,"CURVE")
    data.dimensions = "3D"
    data.bevel_depth = .0015
    x = left+.300
    za,zb = bottom/1000,beam_bottom/1000
    for depth in (0,.025):
        spline = data.splines.new("POLY")
        spline.points.add(4)
        for point,xyz in zip(spline.points,((x-.0125,wall+depth,za),(x-.0125,wall+depth,zb),
                (x+.0125,wall+depth,zb),(x+.0125,wall+depth,za),(x-.0125,wall+depth,za))):
            point.co = (*xyz,1)
    obj = bpy.data.objects.new(chase.Name,data)
    collection.objects.link(obj)
    data.materials.append(material)
    obj["IFC GlobalId"] = chase.GlobalId
    obj["SceneCoordinateFrame"] = "ROOM_LOCAL"
    for index,offset in enumerate((229.,300.,371.),1):
        obj = bpy.data.objects.get(f"PREVIEW Bathroom socket {index}")
        coords = [obj.matrix_world @ v.co for v in obj.data.vertices]
        centre = sum(v.x for v in coords)/len(coords)
        midz = (min(v.z for v in coords)+max(v.z for v in coords))/2
        matrix = obj.matrix_world.copy()
        matrix.translation.x += (-4300+offset)/1000-centre
        matrix.translation.z += .980-midz
        obj.matrix_world = matrix
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log)
    assert not log.statements, log.statements[:3]
    assert abs((229+371)/2-300)<.001
    model.write(str(project/"models/house.ifc"))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return {"axis_aff_mm":960,"centres_from_boiler_wall_mm":[229,300,371],
            "chase_top_above_rough_screed_mm":beam_bottom,"chase_length_mm":height}
