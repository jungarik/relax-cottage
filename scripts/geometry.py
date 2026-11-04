"""Build a measured room in a separate Blender scene.

Run in Blender: exec(compile(open(r'C:/temp/kitchen/scripts/geometry.py',
encoding='utf-8').read(), r'C:/temp/kitchen/scripts/geometry.py', 'exec'))
Dimensions describe the clear interior; walls extend outwards. Floor and
ceiling are zero-thickness reference surfaces, not structural slabs.
"""
import json
import math
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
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