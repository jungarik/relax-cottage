"""Ventilation schematics derived from IFC requirements; no final service routes."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def build_bathroom_extract():
    import bpy
    import math
    import ifcopenshell
    import ifcopenshell.util.element
    from mathutils import Vector
    model = ifcopenshell.open(str(ROOT / 'models/house.ifc'))
    room = next(e for e in model.by_type('IfcSpace') if e.Name == 'Bathroom')
    props = ifcopenshell.util.element.get_psets(room)
    survey = props['Bathroom_Survey']
    vent = props['Bathroom_VentilationRequirements']
    floor = survey['FinishedFloorOffsetMm'] / 1000
    z = floor + (survey['CeilingHeightAtWallBMm'] - vent['CenterOffsetBelowWallTopMm']) / 1000
    radius = vent['DuctDiameterMm'] / 2000
    # Toilet is still illustrative; its current centre is not a final IFC placement.
    toilet = bpy.data.objects['PREVIEW Bathroom toilet']
    corners = [toilet.matrix_world @ Vector(v) for v in toilet.bound_box]
    x = (min(v.x for v in corners) + max(v.x for v in corners)) / 2
    y = survey['LengthAlongSharedWallMm'] / 1000
    assert radius > 0 and z - radius > floor
    name = 'Bathroom ventilation - schematic'
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    mat = bpy.data.materials.get('Ventilation schematic dark') or bpy.data.materials.new('Ventilation schematic dark')
    mat.diffuse_color = (0.12,0.16,0.18,1)
    mat.use_nodes = True
    node = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = (0.12,0.16,0.18,1)
    # Disc represents confirmed duct diameter; 12 mm depth is illustrative.
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=0.012,
                                      location=(x,y-0.006,z), rotation=(math.pi/2,0,0))
    obj = bpy.context.object
    obj.name = 'PREVIEW bathroom extract D125 above toilet'
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj['IFC_SourceGlobalId'] = room.GlobalId
    obj['DuctDiameterMm'] = vent['DuctDiameterMm']
    obj['CenterHeightAFFMm'] = round((z-floor)*1000)
    obj['Status'] = 'Schematic duct mouth; no selected fan, faceplate or final X; depth illustrative'
    return obj
