"""Pastel bathroom concept: procedural materials, cutaway camera and lighting.
All finishes, light fixtures and washer-front details are illustrative proposals.
IFC geometry and confirmed dimensions are unchanged.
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
from mathutils import Vector
ROOT = _KITCHEN_PROJECT_ROOT


def material(name, color, roughness=.5, metal=0, texture=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color,1)
    nodes = m.node_tree.nodes
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    bs = nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (*color,1)
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Metallic'].default_value = metal
    m.node_tree.links.new(bs.outputs['BSDF'],out.inputs['Surface'])
    if texture:
        tex = nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = 85
        tex.inputs['Detail'].default_value = 3
        ramp = nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (*(v*.88 for v in color),1)
        ramp.color_ramp.elements[1].color = (*(min(v*1.06,1) for v in color),1)
        m.node_tree.links.new(tex.outputs['Fac'],ramp.inputs[0])
        m.node_tree.links.new(ramp.outputs[0],bs.inputs['Base Color'])
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .13
        bump.inputs['Distance'].default_value = .0015
        m.node_tree.links.new(tex.outputs['Fac'],bump.inputs['Height'])
        m.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return m


def setup_bathroom():
    sc = bpy.context.scene
    cream = material('Concept | warm limestone',(.72,.66,.55),.68,texture=True)
    plaster = material('Concept | ivory plaster',(.83,.79,.7),.8,texture=True)
    sage = material('Concept | pastel sage',(.42,.55,.48),.62,texture=True)
    stone = material('Concept | porcelain ivory',(.88,.85,.77),.26)
    oak = material('Concept | pale oak',(.62,.43,.26),.55,texture=True)
    chrome = material('Concept | satin nickel',(.56,.61,.62),.23,.85)
    mirror = material('Concept | mirror',(.93,.95,.96),.025,1)
    dark = material('Concept | charcoal',(.035,.05,.055),.28,.35)
    # Render only bathroom and shared wall; the front wall is a deliberate cutaway.
    keep = {'Bathroom Wall B','Bathroom Wall Exterior side','Bathroom floor reference',
            'Bathroom shower partition','Bathroom shower curb','C'}
    for o in sc.objects:
        n = o.name
        visible = n in keep or n.startswith(('PREVIEW Bathroom ','PREVIEW shower ','PREVIEW bathroom extract','Hygiene |','Regular shower |','PREVIEW entrance control','PREVIEW rocker','PREVIEW thermostat'))
        if n.startswith('PREVIEW Bathroom ') and n.endswith('.001'):
            visible = False
        if n.startswith(('Hygiene |','Regular shower |')) and n.endswith(('.002','.003')):
            visible = False
        if o.type in {'MESH','CURVE','FONT'}:
            o.hide_render = not visible
        if not visible or not hasattr(o.data,'materials'):
            continue
        chosen = None
        if n in {'Bathroom Wall B','Bathroom shower partition','Bathroom shower curb'}: chosen = sage
        elif n in {'C','Bathroom Wall Exterior side'}: chosen = plaster
        elif n == 'Bathroom floor reference': chosen = cream
        elif n.startswith(('Hygiene |','Regular shower |')) or 'BauLoop' in n or 'shower handle' in n: chosen = chrome
        elif 'countertop' in n: chosen = cream
        elif 'sink cabinet' in n or 'support panel' in n: chosen = oak
        elif 'mirror' in n: chosen = mirror
        elif any(k in n for k in ('toilet','basin','washer bay','radiator','socket')): chosen = stone
        if chosen:
            o.data.materials.clear();o.data.materials.append(chosen)
        if o.type == 'MESH' and chosen and len(o.data.polygons)>0 and n != 'Bathroom floor reference':
            if not o.modifiers.get('Concept soft edges'):
                mod = o.modifiers.new('Concept soft edges','BEVEL');mod.width=.003;mod.segments=3
    c = bpy.data.collections.get('Bathroom presentation - illustrative')
    if c is None:
        c = bpy.data.collections.new('Bathroom presentation - illustrative');sc.collection.children.link(c)
    for o in list(c.objects): bpy.data.objects.remove(o,do_unlink=True)
    def move(obj,name):
        obj.name=name
        for col in list(obj.users_collection):col.objects.unlink(obj)
        c.objects.link(obj)
        obj['Status']='Illustrative presentation proposal'
        return obj
    # Washer front is decorative only, within the existing illustrative bay.
    import math
    washer = sc.objects['PREVIEW Bathroom washer bay']
    xs = [(washer.matrix_world @ Vector(point)).x for point in washer.bound_box]
    washer_x = (min(xs) + max(xs)) / 2
    for radius,depth,y,mat,name in [(.215,.012,1.388,stone,'washer rim'),(.17,.014,1.379,dark,'washer glass')]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=radius,depth=depth,location=(washer_x,y,.45),rotation=(math.pi/2,0,0))
        o=move(bpy.context.object,'Concept | '+name);o.data.materials.append(mat)
        for poly in o.data.polygons:poly.use_smooth=True
    bpy.ops.mesh.primitive_cube_add(size=1,location=(washer_x,1.387,.79))
    o=move(bpy.context.object,'Concept | washer controls');o.dimensions=(.48,.012,.055);o.data.materials.append(stone)
    for x in (washer_x-.15,washer_x+.15):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.014,location=(x,1.375,.79))
        o=move(bpy.context.object,'Concept | washer dial');o.data.materials.append(chrome)
    # Neutral studio world and broad softboxes, not a final lighting design.
    sc.world = sc.world or bpy.data.worlds.new('Bathroom concept world')
    sc.world.use_nodes=True
    bg=next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.78,.83,.9,1);bg.inputs['Strength'].default_value=.35
    for name,loc,target,power,size,color in [
        ('front softbox',(-2.3,-1.7,3.6),(-2.3,1,1),450,4,(1,.9,.78)),
        ('overhead softbox',(-2.5,.7,3.7),(-2.5,1,.2),220,3,(1,.96,.89)),
        ('shower fill',(-.9,.5,2.5),(-.9,1.7,1.2),60,1,(.88,.94,1)),
    ]:
        data=bpy.data.lights.new('Concept | '+name,'AREA');data.energy=power;data.shape='DISK';data.size=size;data.color=color
        o=bpy.data.objects.new('Concept | '+name,data);c.objects.link(o);o.location=loc
        o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new('Bathroom pastel camera');o=bpy.data.objects.new('Bathroom pastel camera',data);c.objects.link(o)
    o.location=(-2.45,-5.8,3.15);target=Vector((-2.3,1.05,1.15))
    o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler();data.type='ORTHO';data.ortho_scale=4.9
    sc.camera=o
    sc.render.engine='CYCLES';sc.cycles.samples=40;sc.cycles.use_denoising=True
    sc.render.resolution_x=1440;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
    sc.render.filepath=str(ROOT/'exports/bathroom_pastel.png')
    sc['BathroomFinishStatus']='Pastel concept only; sage, warm limestone, pale oak; not confirmed IFC finishes'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'models/house_preview.blend'))
    return sc


def render(data=None):
    setup_bathroom()
    (ROOT/'exports').mkdir(exist_ok=True)
    bpy.ops.render.render(write_still=True)
