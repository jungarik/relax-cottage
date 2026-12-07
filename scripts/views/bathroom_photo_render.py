"""Render the saved bathroom layout with presentation-only finishes."""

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

def render(project):
    project=Path(project)
    downloads=Path('C:/Users/igorp/Downloads')
    old=bpy.context.window.scene
    source=bpy.data.scenes['02 House - furniture']
    scene=bpy.data.scenes.new('TEMP render - Bathroom')
    new_meshes=[]
    new_mats=[]
    new_images=[]
    def material(name,color,rough=.45,metal=0):
        m=bpy.data.materials.new(name); new_mats.append(m)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*color,1)
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        return m,p
    def image(name):
        im=bpy.data.images.load(str(downloads/name),check_existing=False)
        new_images.append(im)
        return im
    def tile(name,img,pattern):
        m,p=material(name,(.50,.50,.48),.42 if pattern else .52)
        n=m.node_tree.nodes; l=m.node_tree.links
        uv=n.new('ShaderNodeUVMap');uv.uv_map='Tile mapping'
        sep=n.new('ShaderNodeSeparateXYZ');l.new(uv.outputs['UV'],sep.inputs[0])
        def math(op,a,b=None):
            node=n.new('ShaderNodeMath');node.operation=op
            for i,value in enumerate((a,b)):
                if value is None: continue
                if isinstance(value,(int,float)):node.inputs[i].default_value=value
                else:l.new(value,node.inputs[i])
            return node.outputs[0]
        xx=math('FRACT',sep.outputs['X']); yy=math('FRACT',sep.outputs['Y'])
        dist=math('MINIMUM',math('MINIMUM',xx,math('SUBTRACT',1,xx)),math('MINIMUM',yy,math('SUBTRACT',1,yy)))
        face=math('GREATER_THAN',dist,.003 if pattern else .0018)
        combine=n.new('ShaderNodeCombineXYZ')
        for i,v in enumerate((xx,yy)):
            if not pattern:v=math('ADD',.27,math('MULTIPLY',v,.46))
            l.new(v,combine.inputs[i])
        tex=n.new('ShaderNodeTexImage');tex.image=img;tex.extension='EXTEND'
        l.new(combine.outputs[0],tex.inputs['Vector'])
        mix=n.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.23,.235,.229,1)
        l.new(face,mix.inputs[0]);l.new(tex.outputs['Color'],mix.inputs[2]);l.new(mix.outputs[0],p.inputs['Base Color'])
        bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.22;bump.inputs['Distance'].default_value=.0012
        l.new(face,bump.inputs['Height']);l.new(bump.outputs[0],p.inputs['Normal'])
        return m
    try:
        grey=tile('Allore Deep Grey 600 mm',image('8736243_14.jpeg'),False)
        pattern=tile('Cersanit Henley 298 mm',image('541519.460.webp'),True)
        white,_=material('Glazed white sanitary ceramic',(.81,.82,.80),.21)
        appliance,_=material('White enamel',(.77,.79,.78),.29)
        wood,p=material('Vanity warm muted oak',(.25,.145,.079),.40)
        n=wood.node_tree.nodes;l=wood.node_tree.links
        tex=n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=6;tex.inputs['Detail'].default_value=3
        tc=n.new('ShaderNodeTexCoord'); scale=n.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=(30,5,1.6)
        l.new(tc.outputs['Generated'],scale.inputs[0]);l.new(scale.outputs[0],tex.inputs['Vector'])
        ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(.115,.068,.038,1);ramp.color_ramp.elements[1].color=(.37,.235,.13,1)
        l.new(tex.outputs['Fac'],ramp.inputs[0]);l.new(ramp.outputs[0],p.inputs['Base Color'])
        metal,_=material('Satin chrome',(.63,.65,.68),.24,.92)
        mirror,_=material('Mirror',(.93,.94,.95),.06,1)
        rubber,_=material('Graphite detail',(.026,.029,.031),.34)
        washer_glass,p=material('Washer smoked glass',(.048,.062,.07),.13,.22)
        clear,p=material('Clear shower glazing',(.992,1,.995),.035)
        p.inputs['Transmission Weight'].default_value=1
        p.inputs['IOR'].default_value=1.45
        # Straight shadow rays keep the transparent shower from darkening the room.
        n=clear.node_tree.nodes;l=clear.node_tree.links
        out=n.get('Material Output')
        light=n.new('ShaderNodeLightPath');transparent=n.new('ShaderNodeBsdfTransparent')
        mix=n.new('ShaderNodeMixShader');l.new(light.outputs['Is Shadow Ray'],mix.inputs[0])
        l.new(p.outputs[0],mix.inputs[1]);l.new(transparent.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],out.inputs[0])
        def uv_mesh(data,mod):
            uv=data.uv_layers.new(name='Tile mapping')
            for poly in data.polygons:
                axis=max(range(3),key=lambda k:abs(poly.normal[k]))
                axes=((1,2),(0,2),(0,1))[axis]
                origins=(-4.253,-.246,.02) if mod==.600 else (-1.46,1.093,.02)
                for li in poly.loop_indices:
                    v=data.vertices[data.loops[li].vertex_index].co
                    uv.data[li].uv=tuple((v[i]-origins[i])/mod for i in axes)
        def link_mesh(name,data,mat):
            obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
            data.materials.clear();data.materials.append(mat)
            for f in data.polygons:f.material_index=0
            if mat in (grey,pattern):uv_mesh(data,.600 if mat==grey else .298)
            return obj
        def surface(name,verts,mat):
            d=bpy.data.meshes.new(name);new_meshes.append(d)
            d.from_pydata(verts,[],[tuple(range(len(verts)))]);d.update()
            return link_mesh(name,d,mat)
        bpy.context.window.scene=source;bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        for o in source.objects:
            if o.type not in {'MESH','CURVE'}:continue
            name=o.get('SceneViewSource','') or o.name
            if not (o.get('SceneViewRoom')=='Bathroom' or o.get('FurnitureWallBody')):continue
            drain=name.startswith('FALA · ')
            if not o.visible_get() and not drain:continue
            key=name.lower()
            if not drain and (key.startswith(('floor ','finish tile','finish floor repair','wall b tile','wall b grout','finished shower curb','bathroom wc carrier','bathroom concealed','cistern flush','brick support','mortar support')) or
                any(k in key for k in ('dimension','witness','basin ø45 bore datum','vanity cabinet shadow','ceiling'))):continue
            material_choice=grey
            if 'shower' in key and ('door glass' in key or 'fixed glass' in key):material_choice=clear
            elif 'mirror' in key:material_choice=mirror
            elif key.startswith(('vanity 800','vanity drawer')):material_choice=wood
            elif key.startswith(('vessel basin','bathroom wall-hung wc pan')):material_choice=white
            elif 'washer door glass' in key:material_choice=washer_glass
            elif 'washer' in key and any(k in key for k in ('display','seal')):material_choice=rubber
            elif 'washer' in key:material_choice=appliance
            elif any(k in key for k in ('mixer','spout','lever','shower rail','shower head','shower glass hinge','shower door handle','hygiene hose','flush plate','fala ·')):
                material_choice=rubber if 'dark channel' in key else metal
            elif key.startswith(('pvc entrance','socket','boiler room door','boiler door casing')):material_choice=appliance
            if drain and o.name not in dg.objects:
                raw=bpy.data.objects.get(name)
                if raw is None or raw.type!='MESH':continue
                d=raw.data.copy()
                from mathutils import Matrix
                transform=Matrix.Translation(Vector((-4.179,-.246,-.100)))@raw.matrix_world
            else:
                evaluated=o.evaluated_get(dg)
                d=bpy.data.meshes.new_from_object(evaluated,depsgraph=dg)
                transform=evaluated.matrix_world
            new_meshes.append(d);d.transform(transform);d.update()
            if len(d.polygons):link_mesh(name,d,material_choice)
        # Finish skin at the saved tile face, with its opening around the centered drain.
        B=1.881;P=-1.46;D=-.30;z=.020; H=2.271
        surface('Allore wall B outside shower',[(-4.253,B,z),(P,B,z),(P,B,H),(-4.253,B,H)],grey)
        surface('Henley shower wall B',[(P,B,z),(D,B,z),(D,B,H),(P,B,H)],pattern)
        surface('Main floor Allore',[(-4.177,-.246,z),(-1.571,-.246,z),(-1.571,-.2,z),(D,-.2,z),(D,.993,z),(-4.220,.993,z)],grey)
        surface('Main floor behind curb line',[(-4.220,.993,z),(P,.993,z),(P,B,z),(-4.253,B,z)],grey)
        def rect(name,x0,y0,x1,y1,mat):
            surface(name,[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],mat)
        a,b,c,d=-1.3273,1.8006,-.433,1.8674
        rect('Henley floor main',P,1.093,D,b,pattern)
        rect('Henley floor drain left',P,b,a,d,pattern)
        rect('Henley floor drain right',c,b,D,d,pattern)
        rect('Henley floor drain rear',P,d,D,B,pattern)
        def cube(name,lo,hi,mat):
            from mathutils import Matrix
            import bmesh
            data=bpy.data.meshes.new(name);new_meshes.append(data)
            bm=bmesh.new();bmesh.ops.create_cube(bm,size=1);bm.to_mesh(data);bm.free()
            data.transform(Matrix.Translation((Vector(lo)+Vector(hi))/2)@Matrix.Diagonal((*[b-a for a,b in zip(lo,hi)],1)))
            data.update();link_mesh(name,data,mat)
        cube('Existing shower curb finished in Allore',(P,.993,.02),(D,1.093,.100),grey)
        # Door jambs are finish surfaces within the saved rough entrance aperture.
        cube('Tiled entry left reveal',(-1.307,-.265,.02),(-1.286,-.198,2.087),grey)
        cube('Tiled entry right reveal',(-.32,-.265,.02),(-.30,-.198,2.087),grey)
        cube('Tiled entry head reveal',(-1.307,-.265,2.067),(-.30,-.198,2.087),grey)
        surface('Allore wall D',[(D,-.2,.02),(D,B,.02),(D,B,H),(D,-.2,2.465)],grey)
        surface('Ceiling along saved room slope',[(-4.253,-.246,2.465),(-4.253,B,H),(D,B,H),(D,-.2,2.465)],appliance)
        def light(name,location,target,power,size,color):
            data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size;data.color=color
            obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
            obj.location=location;obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
        light('Main ceiling soft light',(-2.72,.73,2.34),(-2.65,1.30,.45),135,1.35,(1,.944,.86))
        light('Shower ceiling soft light',(-.90,1.46,2.26),(-.88,1.32,.1),75,.70,(.92,.96,1))
        light('Entrance soft daylight',(-2.82,-.22,1.87),(-2.56,1.42,.85),190,2.0,(.91,.96,1))
        light('Vanity fill',(-3.80,.93,2.15),(-3.35,1.65,.92),45,.60,(1,.94,.86))
        world=bpy.data.worlds.new('Bathroom photo ambient');scene.world=world;world.use_nodes=True
        world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.22
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16
        scene.cycles.use_denoising=True;scene.cycles.max_bounces=7;scene.cycles.transmission_bounces=5
        scene.view_settings.view_transform='AgX';scene.view_settings.exposure=-.72
        scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
        scene.render.resolution_percentage=100
        camera=bpy.data.cameras.new('Bathroom photo camera');obj=bpy.data.objects.new('Bathroom photo camera',camera)
        scene.collection.objects.link(obj);scene.camera=obj
        bpy.context.window.scene=scene
        for name,pos,target,lens,sx,sy in (
            ('bathroom_photo_overview',(-2.18,-.185,1.54),(-2.15,1.43,1.05),13.6,1300,920),
            ('bathroom_photo_shower',(-.91,.47,1.47),(-.94,1.74,1.10),17.8,1000,1080)):
            obj.location=pos;obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
            camera.lens=lens;camera.sensor_fit='HORIZONTAL';camera.clip_start=.045
            scene.render.resolution_x=sx;scene.render.resolution_y=sy
            scene.render.filepath=str(project/'exports'/f'{name}.png')
            bpy.ops.render.render(write_still=True,scene=scene.name)
    finally:
        bpy.context.window.scene=old
        for o in list(scene.objects):bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.scenes.remove(scene)
        for d in new_meshes:
            if d.users==0:bpy.data.meshes.remove(d)
        for m in new_mats:
            if m.users==0:bpy.data.materials.remove(m)
        for im in new_images:
            if im.users==0:bpy.data.images.remove(im)
