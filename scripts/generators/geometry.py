"""Build a measured room in a separate Blender scene.

Run in Blender: exec(compile(open(r'C:/temp/kitchen/scripts/generators/geometry.py',
encoding='utf-8').read(), r'C:/temp/kitchen/scripts/generators/geometry.py', 'exec'))
Dimensions describe the clear interior; walls extend outwards. Floor and
ceiling are zero-thickness reference surfaces, not structural slabs.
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

import json
import math
from pathlib import Path
import bpy

ROOT = _KITCHEN_PROJECT_ROOT
TAG = 'kitchen_geometry_v1'


def positive(value, label, zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label}: a measured finite number is required')
    if value < 0 or (value == 0 and not zero):
        raise ValueError(f'{label}: invalid dimension {value}')
    return value


def validate(data):
    if data.get('units') != 'mm':
        raise ValueError('Expected source units mm')
    r = data['room']
    w, d, h, t = [positive(r.get(k), 'room.' + k) for k in
                   ('width', 'depth', 'height', 'wall_thickness')]
    openings = data.get('openings', [])
    if [o.get('id') for o in openings] != ['window_left', 'door', 'window_right']:
        raise ValueError('Expected window_left, door, window_right in this order')
    end = 0
    for o in openings:
        if o.get('wall') != 'A' or o.get('type') not in ('window', 'door'):
            raise ValueError('Only wall A windows and doors are supported')
        x = positive(o.get('offset_from_left'), o['id'] + '.offset', True)
        ow = positive(o.get('width'), o['id'] + '.width')
        oh = positive(o.get('height'), o['id'] + '.height')
        z = positive(o.get('sill_height'), o['id'] + '.sill', True) if o['type'] == 'window' else 0
        if x < end or x + ow > w or z + oh > h:
            raise ValueError('Opening overlaps or exceeds wall: ' + o['id'])
        end = x + ow
    return w, d, h, t


def box(collection, name, bounds):
    x0, x1, y0, y1, z0, z1 = [v / 1000 for v in bounds]
    verts = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
             (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def surface(collection, name, w, d, z):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0,0,z/1000),(w/1000,0,z/1000),
                     (w/1000,d/1000,z/1000),(0,d/1000,z/1000)], [], [(0,1,2,3)])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def build(data):
    w, d, h, t = validate(data)  # Validate before any Blender mutations.
    scene = next((s for s in bpy.data.scenes if s.get('generator') == TAG), None)
    if scene is None:
        scene = bpy.data.scenes.new('Kitchen')
        scene['generator'] = TAG
    old = [c for c in scene.collection.children if c.get('generator') == TAG]
    for collection in old:
        for obj in list(collection.objects):
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh and mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(collection)
    collection = bpy.data.collections.new('Kitchen_Geometry')
    collection['generator'] = TAG
    scene.collection.children.link(collection)
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'MILLIMETERS'
    box(collection, 'Wall_Left', (-t,0,-t,d+t,0,h))
    box(collection, 'Wall_Right', (w,w+t,-t,d+t,0,h))
    box(collection, 'Wall_Back', (0,w,d,d+t,0,h))
    cursor = 0
    for o in data['openings']:
        x, ow, oh = o['offset_from_left'], o['width'], o['height']
        z = o['sill_height'] if o['type'] == 'window' else 0
        if x > cursor:
            box(collection, 'Wall_A_Pier_' + o['id'], (cursor,x,-t,0,0,h))
        if z > 0:
            box(collection, 'Wall_A_Below_' + o['id'], (x,x+ow,-t,0,0,z))
        if z + oh < h:
            box(collection, 'Wall_A_Above_' + o['id'], (x,x+ow,-t,0,z+oh,h))
        cursor = x + ow
    if cursor < w:
        box(collection, 'Wall_A_End', (cursor,w,-t,0,0,h))
    surface(collection, 'Floor_Reference', w, d, 0)
    ceiling = surface(collection, 'Ceiling_Reference', w, d, h)
    ceiling.hide_viewport = True
    ceiling.hide_render = True
    scene['source_json'] = str(ROOT / 'kitchen_data.json')
    scene['dimensions_interpretation'] = 'clear interior, millimeters'
    if bpy.context.window:
        bpy.context.window.scene = scene
    print(f'Built {scene.name}: {w} x {d} x {h} mm; {len(collection.objects)} objects; 3 openings')
    return scene


if __name__ == '__main__':
    with (ROOT / 'kitchen_data.json').open(encoding='utf-8-sig') as stream:
        build(json.load(stream))

def build_bathroom_entrance_door():
    """Illustrative PVC entrance; opening and alignment derived from IFC."""
    import ifcopenshell
    import ifcopenshell.util.element
    import ifcopenshell.util.placement
    model = ifcopenshell.open(str(ROOT / 'models/house.ifc'))
    door = next(e for e in model.by_type('IfcDoor') if e.Name == 'Bathroom yard entrance')
    opening = door.FillsVoids[0].RelatingOpeningElement
    survey = ifcopenshell.util.element.get_psets(opening)['Bathroom_EntranceSurvey']
    placement = ifcopenshell.util.placement.get_local_placement(door.ObjectPlacement)
    x, y, z = placement[:3, 3]
    w, h = survey['WidthMm'], survey['HeightMm']
    assert w > 0 and h > 0
    requirements = ifcopenshell.util.element.get_psets(door)['Bathroom_EntranceDoorRequirements']
    transom_z = z + requirements['TransomCenterHeightMm']
    name = 'Bathroom yard door - illustrative'
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    def mat(name, color):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.diffuse_color = (*color, 1)
        m.use_nodes = True
        n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        n.inputs['Base Color'].default_value = (*color, 1)
        n.inputs['Roughness'].default_value = 0.35
        return m
    white = mat('Door PVC schematic white', (0.82, 0.84, 0.82))
    infill = mat('Door unspecified infill schematic', (0.63, 0.67, 0.66))
    # Demonstration only: profile 60, depth 70, threshold 20 mm.
    # Exterior frame face is flush with Wall A; profile extends into wall.
    metal = mat("Door schematic handle metal", (0.18, 0.19, 0.2))
    handle_z = z + 1000  # illustrative handle height, not confirmed
    for label, b, material in [
        ('frame left', (x,x+60,y,y+70,z,z+h),white),
        ('frame right',(x+w-60,x+w,y,y+70,z,z+h),white),
        ('frame head',(x+60,x+w-60,y,y+70,z+h-60,z+h),white),
        ('threshold',(x+60,x+w-60,y,y+70,z,z+20),white),
        ('leaf placeholder',(x+65,x+w-65,y+5,y+60,z+25,z+h-65),white),
        ('lower infill',(x+125,x+w-125,y+4,y+61,z+120,transom_z-30),infill),
        ('upper infill',(x+125,x+w-125,y+4,y+61,transom_z+30,z+h-125),infill),
        ('horizontal transom',(x+65,x+w-65,y+3,y+62,transom_z-30,transom_z+30),white),
        ('handle plate right yard view',(x+w-110,x+w-78,y-10,y+4,handle_z-90,handle_z+90),metal),
        ('handle stem',(x+w-102,x+w-86,y-45,y-8,handle_z-8,handle_z+8),metal),
        ('handle lever',(x+w-205,x+w-86,y-48,y-33,handle_z-8,handle_z+8),metal),
    ]:
        obj = box(collection, 'PREVIEW yard door ' + label, b)
        obj.data.materials.append(material)
        obj['IFC_GlobalId'] = door.GlobalId
        obj['Status'] = 'ILLUSTRATIVE profile, leaf and infill; selected product and swing unknown'
    collection['SourceGlobalId'] = door.GlobalId
    collection['Alignment'] = 'exterior_face_flush_to_Wall_A'
    return collection


def build_bathroom_shower_glass():
    """Schematic glass panels and door hardware from IFC enclosure requirements."""
    import ifcopenshell
    import ifcopenshell.util.element
    import ifcopenshell.util.placement
    model = ifcopenshell.open(str(ROOT / 'models/house.ifc'))
    room = next(e for e in model.by_type('IfcSpace') if e.Name == 'Bathroom')
    curb = next(e for e in model.by_type('IfcWall') if e.Name == 'Bathroom shower curb')
    partition = next(e for e in model.by_type('IfcWall') if e.Name == 'Bathroom shower partition')
    requirements = ifcopenshell.util.element.get_psets(room)
    floor = requirements['Bathroom_Survey']['FinishedFloorOffsetMm']
    top = floor + requirements['Bathroom_ShowerEnclosure']['TopHeightMm']
    layout = ifcopenshell.util.element.get_psets(partition)['Bathroom_ShowerLayout']
    x, y, z = ifcopenshell.util.placement.get_local_placement(curb.ObjectPlacement)[:3, 3]
    width = layout['OffsetToShowerFaceMm']
    assert width > 0 and top > floor + 100
    collection = bpy.data.collections.get('Bathroom shower glass - illustrative')
    if collection is None:
        collection = bpy.data.collections.new('Bathroom shower glass - illustrative')
        bpy.context.scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    # Curb height 100 is confirmed. Thickness 8 and mounting on curb centre are illustrative.
    enclosure = requirements['Bathroom_ShowerEnclosure']
    first = enclosure['PanelWidthFromWallCMm']
    second = enclosure['PanelWidthNearPartitionMm']
    assert abs(first + second - width) < 0.001
    split = x + width - first
    # Nominal division from IFC; illustrative 4 mm joint centred on division.
    panels = [box(collection, f'PREVIEW shower glass {first} from wall C', (split+2,x+width,y+46,y+54,floor+100,top)),
              box(collection, f'PREVIEW shower glass {second} near partition', (x,split-2,y+46,y+54,floor+100,top))]
    mat = bpy.data.materials.get('Shower glass schematic') or bpy.data.materials.new('Shower glass schematic')
    mat.diffuse_color = (0.3, 0.65, 0.72, 0.35)
    mat.use_nodes = True
    node = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = (0.65,0.85,0.9,1)
    node.inputs['Roughness'].default_value = 0.08
    node.inputs['Transmission Weight'].default_value = 1
    node.inputs['IOR'].default_value = 1.45
    for obj, nominal in zip(panels, (first, second)):
        obj.data.materials.append(mat)
        obj['Status'] = 'Nominal panel division confirmed; joint, thickness and mounting illustrative; door swing pending'
        obj['NominalWidthMm'] = nominal
        obj['TopHeightAFFMm'] = enclosure['TopHeightMm']
        obj['IFC_SourceGlobalId'] = room.GlobalId
        obj['CeilingGapMm'] = layout['HeightAtFreeEndMm'] - enclosure['TopHeightMm']
    # Illustrative pull on the panel by the partition, near joint: centre 1000 mm AFF.
    handle_mat = bpy.data.materials.get('Shower handle schematic') or bpy.data.materials.new('Shower handle schematic')
    handle_mat.diffuse_color = (0.18,0.2,0.22,1)
    handle_mat.use_nodes = True
    node = next(n for n in handle_mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = (0.18,0.2,0.22,1)
    node.inputs['Metallic'].default_value = 0.8
    node.inputs['Roughness'].default_value = 0.25
    hx = split - 60
    hz = floor + 1000
    for label, bounds in [
        ('pull', (hx-8,hx+8,y+8,y+24,hz-100,hz+100)),
        ('mount lower', (hx-8,hx+8,y+16,y+46,hz-88,hz-72)),
        ('mount upper', (hx-8,hx+8,y+16,y+46,hz+72,hz+88)),
    ]:
        obj = box(collection, 'PREVIEW shower handle ' + label, bounds)
        obj.data.materials.append(handle_mat)
        obj['Status'] = 'ILLUSTRATIVE handle position, height, dimensions and hardware'
    return collection
