"""Illustrative furniture layout. Run with Blender Python; all sizes from JSON.
Only rebuilds its own generated collection. No automatic file save.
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
import runpy
from pathlib import Path
import bpy
ROOT = _KITCHEN_PROJECT_ROOT
TAG = 'kitchen_furniture_preview_v1'


def build(data):
    cfg = data['layout_preview']
    p = next(f for f in data['furniture'] if f['id'] == 'peninsula')
    room = data['room']
    depth = cfg['tall_run_depth']
    x = depth + p['clearance_to_tall_units']
    back = room['depth']
    tip = back - p['length']
    assert sum(m['length_along_peninsula'] for m in p['working_modules']) == p['length']
    assert sum(m['length'] for m in cfg['wall_C_modules_from_A']) == room['depth']
    assert cfg['working_cabinet_depth'] + cfg['rear_storage_depth'] + cfg['knee_space'] == p['width']
    assert x + p['width'] < room['width'] and tip >= 0
    ns = runpy.run_path(str(ROOT / 'scripts' / 'geometry.py'))
    scene = next((s for s in bpy.data.scenes if s.get('generator') == ns['TAG']), None)
    if scene is None:
        scene = ns['build'](data)
    if bpy.context.window:
        bpy.context.window.scene = scene
    for c in list(scene.collection.children):
        if c.get('generator') == TAG:
            for o in list(c.objects):
                mesh = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if mesh.users == 0:
                    bpy.data.meshes.remove(mesh)
            bpy.data.collections.remove(c)
    c = bpy.data.collections.new('Furniture_PRELIMINARY')
    c['generator'] = TAG
    c['status'] = cfg['status']
    scene.collection.children.link(c)

    def block(name, bounds):
        obj = ns['box'](c, 'PREVIEW_' + name, bounds)
        obj['status'] = 'illustrative cabinet envelope, not fabrication geometry'
        obj['GeneratorKey'] = 'kitchen:furniture-preview:' + name
        obj['SourceKey'] = 'generator:' + obj['GeneratorKey']
        return obj

    gap = cfg['module_gap']
    top = p['height'] - cfg['countertop_thickness']
    cursor = 0
    for m in cfg['wall_C_modules_from_A']:
        block('C_' + m['id'], (0, depth-cfg['appliance_fronts']['front_thickness'], cursor+gap/2, cursor+m['length']-gap/2, 0, cfg['tall_run_height']))
        cursor += m['length']
    for m in p['working_modules']:
        y1 = back - m['offset_from_wall_B']
        y0 = y1 - m['length_along_peninsula']
        block(m['id'], (x,x+cfg['working_cabinet_depth'],y0+gap/2,y1-gap/2,cfg['plinth_height'],top))
    block('rear_storage', (x+cfg['working_cabinet_depth'],x+cfg['working_cabinet_depth']+cfg['rear_storage_depth'],tip,back,cfg['plinth_height'],top))
    block('countertop', (x,x+p['width'],tip,back,top,p['height']))
    for i in range(p['seating']['seats']):
        cy = tip + (i+0.5)*p['length']/p['seating']['seats']
        cx = x + p['width'] + cfg['seat_center_beyond_counter']
        block('seat_' + str(i+1), (cx-cfg['seat_depth']/2,cx+cfg['seat_depth']/2,cy-cfg['seat_width']/2,cy+cfg['seat_width']/2,0,cfg['seat_height']))
    add_fronts_and_openings(data, c, block)
    scene['preview_note'] = cfg['note']
    print(f'PRELIMINARY: peninsula X={x}..{x+p["width"]}, Y={tip}..{back}, top={p["height"]} mm')
    print(f'Clear aisle={x-depth} mm; end passage={tip} mm; seats={p["seating"]["seats"]}; objects={len(c.objects)}')
    print('Illustrative opening envelopes added; exact appliance doors, plumbing, gas and fillers not validated.')
    return scene



def add_fronts_and_openings(data, collection, block):
    cfg = data['layout_preview']
    f = cfg['appliance_fronts']
    depth = cfg['tall_run_depth']
    height = cfg['tall_run_height']
    cursor = 0
    gap = cfg['module_gap']
    p = next(v for v in data['furniture'] if v['id'] == 'peninsula')
    report = {}
    for module in cfg['wall_C_modules_from_A']:
        name = module['id']
        end = cursor + module['length']
        if name == 'fridge':
            intervals = [(0,f['fridge_split_height'],'freezer'),(f['fridge_split_height'],height,'fridge')]
        elif name == 'oven_microwave':
            ob, ot = f['oven_bottom'], f['oven_bottom'] + f['oven_height']
            mb, mt = f['microwave_bottom'], f['microwave_bottom'] + f['microwave_height']
            intervals = [(0,ob,'lower_storage'),(ob,ot,'oven'),(mb,mt,'microwave'),(mt,height,'upper_storage')]
        elif name == 'dishwasher':
            db, dt = f['dishwasher_bottom'], f['dishwasher_bottom'] + f['dishwasher_height']
            intervals = [(0,db,'plinth'),(db,dt,'dishwasher'),(dt,height,'upper_storage')]
        else:
            intervals = [(0,height,'storage')]
        for z0,z1,part in intervals:
            obj = block('front_' + name + '_' + part,
                        (depth-f['front_thickness'],depth,cursor+gap/2,end-gap/2,z0+gap/2,z1-gap/2))
            obj['front_function'] = part
        if name in f['opening_projection']:
            projection = f['opening_projection'][name]
            z = f['opening_height'][name]
            obj = block('OPENING_ENVELOPE_' + name,
                        (depth,depth+projection,cursor,end,z,z+f['front_thickness']))
            obj.display_type = 'WIRE'
            obj.hide_render = True
            obj['note'] = 'Illustrative maximum opening footprint, not a swept collision test'
            obj['projection_mm'] = projection
            report[name] = {'assumed_projection_mm':projection,
                            'remaining_width_to_peninsula_x_plane_mm':p['clearance_to_tall_units']-projection}
        cursor = end
    print('ILLUSTRATIVE opening envelope report:', json.dumps(report))
    print('Fronts flush at X=', depth, 'mm; opening envelopes use wire display. No full sweep or user-body collision validation.')

if __name__ == '__main__':
    with (ROOT / 'kitchen_data.json').open(encoding='utf-8-sig') as f:
        build(json.load(f))
