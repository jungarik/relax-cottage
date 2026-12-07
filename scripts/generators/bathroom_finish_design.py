"""Warm bathroom finish proposal in the single working Blender file."""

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
from mathutils import Vector
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.util.element import get_psets
from ifcopenshell.api import pset

def build(project):
    project=Path(project)
    model=ifcopenshell.open(str(project/"models/house.ifc"))
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    survey=get_psets(room)["Bathroom_ConstructionSurvey"]
    source=bpy.data.scenes["Bathroom - rough survey"]
    assert not bpy.data.scenes.get("Bathroom - finish design")
    scene=bpy.data.scenes.new("Bathroom - finish design")
    collection=bpy.data.collections.new("Bathroom finished interior - proposal")
    scene.collection.children.link(collection)
    def material(name,color,roughness=.5,metallic=0):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        n.inputs["Base Color"].default_value=(*color,1)
        n.inputs["Roughness"].default_value=roughness
        n.inputs["Metallic"].default_value=metallic
        m.diffuse_color=(*color,1)
        return m
    stone=material("Finish · warm limestone porcelain",(.58,.52,.42),.62)
    floorstone=material("Finish · warm floor porcelain",(.39,.36,.31),.65)
    grout=material("Finish · warm grey grout",(.26,.25,.22),.85)
    plaster=material("Finish · warm white ceiling",(.79,.77,.70),.85)
    counter=material("Finish · ivory countertop",(.77,.73,.64),.3)
    ceramic=material("Finish · white ceramic",(.88,.90,.89),.22)
    chrome=material("Finish · brushed chrome",(.55,.59,.61),.25,.92)
    dark=material("Finish · graphite details",(.022,.027,.03),.36,.3)
    rubber=material("Finish · washer seal",(.025,.027,.028),.67)
    white=material("Finish · appliance white",(.78,.80,.79),.28)
    oak=material("Finish · natural oak proposal",(.46,.28,.135),.42)
    nodes=oak.node_tree.nodes
    links=oak.node_tree.links
    tex=nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value=4
    tex.inputs["Detail"].default_value=3
    coords=nodes.new("ShaderNodeTexCoord")
    mapping=nodes.new("ShaderNodeVectorMath"); mapping.operation="MULTIPLY"
    mapping.inputs[1].default_value=(12,12,.35)
    links.new(coords.outputs["Generated"],mapping.inputs[0])
    links.new(mapping.outputs["Vector"],tex.inputs["Vector"])
    ramp=nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=(.16,.075,.025,1)
    ramp.color_ramp.elements[1].color=(.52,.32,.15,1)
    links.new(tex.outputs["Fac"],ramp.inputs[0])
    links.new(ramp.outputs["Color"],next(n for n in nodes if n.type=="BSDF_PRINCIPLED").inputs["Base Color"])
    for mat in (stone,floorstone,counter):
        nodes=mat.node_tree.nodes; links=mat.node_tree.links
        noise=nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value=95
        bump=nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=.12; bump.inputs["Distance"].default_value=.002
        links.new(noise.outputs["Fac"],bump.inputs["Height"])
        links.new(bump.outputs["Normal"],next(n for n in nodes if n.type=="BSDF_PRINCIPLED").inputs["Normal"])
    glass=material("Finish · clear shower glass",(.86,.94,.94),.08)
    shader=next(n for n in glass.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    shader.inputs["Transmission Weight"].default_value=1
    shader.inputs["IOR"].default_value=1.45
    mirror=material("Finish · silver mirror",(.92,.94,.95),.025,1)
    def mesh(name,vertices,faces,mat):
        data=bpy.data.meshes.new(name); data.from_pydata(vertices,[],faces); data.update()
        obj=bpy.data.objects.new(name,data); collection.objects.link(obj)
        if mat: data.materials.append(mat)
        return obj
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    def box(name,lo,hi,mat,bevel=.001):
        x,y,z=lo; a,b,c=hi
        obj=mesh(name,[(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)],faces,mat)
        if bevel:
            mod=obj.modifiers.new("Soft edges","BEVEL"); mod.width=bevel; mod.segments=3
        return obj
    def copy(name,newname,mat):
        src=bpy.data.objects[name]
        obj=src.copy()
        obj.data=src.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().copy()
        obj.modifiers.clear()
        obj.name=newname
        collection.objects.link(obj)
        obj.hide_set(False); obj.hide_render=False
        obj.data.materials.clear(); obj.data.materials.append(mat)
        return obj
    def tube(name,points,r,mat):
        d=bpy.data.curves.new(name,"CURVE"); d.dimensions="3D"; d.bevel_depth=r; d.bevel_resolution=5; d.use_fill_caps=True
        s=d.splines.new("POLY"); s.points.add(len(points)-1)
        for point,xyz in zip(s.points,points): point.co=(*xyz,1)
        o=bpy.data.objects.new(name,d); collection.objects.link(o); d.materials.append(mat)
        return o
    def cylinder(name,center,radius,depth,mat,axis="Y"):
        verts=[]
        for side in (-.5,.5):
            for i in range(64):
                a=i*math.tau/64
                if axis=="Y": v=(center[0]+radius*math.cos(a),center[1]+side*depth,center[2]+radius*math.sin(a))
                else: v=(center[0]+radius*math.cos(a),center[1]+radius*math.sin(a),center[2]+side*depth)
                verts.append(v)
        fs=[tuple(range(63,-1,-1)),tuple(range(64,128))]
        fs += [(i,(i+1)%64,(i+1)%64+64,i+64) for i in range(64)]
        return mesh(name,verts,fs,mat)
    back=2.139
    # Thin finish layers are illustrative. Tile seams are explicitly visible.
    box("Floor grout bed",(-.07,0,.109),(3.879,back,.119),grout)
    for i in range(7):
        for j in range(4):
            xa=max(-.07,-.07+i*.600)+.001
            xb=min(3.879,-.07+(i+1)*.600)-.001
            ya=j*.600+.001; yb=min(back,(j+1)*.600)-.001
            if xb>xa and yb>ya: box("Floor tile 600 nominal",(xa,ya,.119),(xb,yb,.120),floorstone,0)
    box("Wall B grout",(-.07,back-.002,.12),(3.879,back,2.371),grout,0)
    for i in range(4):
        for j in range(4):
            xa=-.07+i*1.2+.001
            xb=min(3.879,-.07+(i+1)*1.2)-.001
            za=.12+j*.6+.001; zb=min(2.371,.12+(j+1)*.6)-.001
            if xb>xa and zb>za: box("Wall B tile 1200 x 600",(xa,back-.012,za),(xb,back-.002,zb),stone,0)
    # Side surfaces follow surveyed slope.
    for name in ("Wall D from A to boiler doorway","Wall D over boiler doorway","Wall D from boiler doorway to B"):
        copy(name,"Finished "+name,stone)
    right=mesh("Finished kitchen-side wall",[(3.879,.046,.12),(3.879,back,.12),(3.879,back,2.371),(3.879,.046,2.565)],[(0,1,2,3)],stone)
    ceiling=mesh("Sloping ceiling - cutaway",[(0,0,2.565),(3.879,.046,2.565),(3.879,back,2.371),(-.07,back,2.371)],[(0,1,2,3)],plaster)
    ceiling.hide_render=True
    ceiling["Display"]="Ceiling removed in cutaway camera"
    copy("Rough shower partition","Finished shower partition",stone)
    if "Rough shower curb" in source.objects:
        copy("Rough shower curb","Finished shower curb",stone)
    else:
        for obj in source.objects:
            if obj.name.startswith("AAC C"):copy(obj.name,"Finished "+obj.name,stone)
    for name,mat in (("Bathroom countertop",counter),("Bathroom countertop end panel",counter),
                     ("Vessel basin 600 × 400 × 150 · fit study",ceramic),
                     ("Duravit factory IFC bowl and seat",ceramic),
                     ("Duravit 092700 cistern envelope",ceramic)):
        copy(name,"Finished "+name,mat)
    # 600 + 600 + 400 + 38 are confirmed. Front details are illustrative.
    box("Vanity recessed plinth",(.53,1.66,.12),(1.53,2.125,.22),dark)
    box("Vanity cabinet shadow",(.53,1.56,.22),(1.53,2.126,.951),dark)
    for name,xa,xb in (("Sink left",.532,.828),("Sink right",.832,1.128)):
        box(name,(xa,1.542,.225),(xb,1.560,.946),oak,.002)
    for index in range(3):
        z=.225+index*.241
        box("Drawer front "+str(index+1),(1.133,1.542,z),(1.527,1.560,z+.235),oak,.002)
    for xa,xb in ((.55,1.11),(1.15,1.51)):
        tube("Recessed cabinet pull",[(xa,1.537,.925),(xb,1.537,.925)],.004,dark)
    # LG F0J5NN4W overall selected envelope: 600 x 450 x 850 mm.
    # The front details project 61 mm beyond the cabinet body; their union with
    # the body therefore stays within the selected overall envelope.
    box("LG F0J5NN4W | washing machine",(-.070,1.631,.120),(.530,2.020,.970),white,.008)
    box("LG F0J5NN4W | control fascia",(-.057,1.618,.845),(.517,1.633,.930),white,.004)
    cylinder("LG F0J5NN4W | dial",(.10,1.608,.889),.028,.020,chrome)
    box("LG F0J5NN4W | display",(.235,1.606,.870),(.440,1.616,.910),dark,.003)
    cylinder("LG F0J5NN4W | door outer",(.230,1.611,.535),.222,.035,chrome)
    cylinder("LG F0J5NN4W | door seal",(.230,1.588,.535),.196,.017,rubber)
    cylinder("LG F0J5NN4W | door glass",(.230,1.576,.535),.169,.012,dark)
    # Mirror lower edge leaves the established socket band exposed.
    box("Mirror dark backing",(-.070,back-.032,1.170),(1.568,back-.015,2.150),dark,.003)
    box("Full length mirror",(-.066,back-.034,1.174),(1.564,back-.032,2.146),mirror,.002)
    # Mixer study on the sink centreline.
    cylinder("Basin mixer body",(.830,2.065,1.105),.023,.230,chrome,axis="Z")
    tube("Basin mixer spout",[(.830,2.065,1.210),(.830,2.065,1.270),(.830,1.905,1.270),(.830,1.905,1.235)],.014,chrome)
    box("Basin mixer lever",(.813,2.045,1.272),(.847,2.125,1.284),chrome,.004)
    for i in range(3):
        x=.230+(i-1)*.071
        box("Socket plate "+str(i+1),(x-.034,back-.030,1.046),(x+.034,back-.015,1.114),white,.004)
        cylinder("Socket inset "+str(i+1),(x,back-.032,1.080),.022,.004,white)
        for offset in (-.008,.008):
            cylinder("Socket contact",(x+offset,back-.035,1.080),.0028,.002,dark)
    # Confirmed 200 fixed + 759 nominal door across the 940 mm rough opening.
    # Nominal glass widths await hardware selection and finish deductions.
    box("Shower fixed glass - proposal",(3.669,1.276,.210),(3.869,1.284,2.320),glass,0)
    box("Shower door glass - fit pending",(2.951,1.276,.215),(3.659,1.284,2.320),glass,0)
    for z in (.47,1.90):
        box("Shower glass hinge",(2.932,1.267,z),(2.975,1.293,z+.045),chrome,.002)
    tube("Shower door handle",[(3.589,1.247,1.18),(3.589,1.247,1.38)],.008,chrome)
    tube("Shower mixer",[(3.000,1.830,1.220),(3.000,2.000,1.220)],.027,chrome)
    tube("Shower rail",[(2.975,1.920,1.28),(2.975,1.920,2.12),(3.070,1.920,2.15)],.012,chrome)
    cylinder("Shower head",(3.070,1.920,2.140),.065,.014,chrome,axis="Z")
    tube("Hygiene mixer",[(2.818,1.800,.820),(2.818,1.960,.820)],.024,chrome)
    tube("Hygiene hose",[(2.807,1.88,.80),(2.760,1.90,.45),(2.760,1.70,.42),(2.805,1.65,.90)],.006,chrome)
    # Cistern details added to the surveyed fit envelope.
    cylinder("Cistern flush button",(2.179,2.045,.901),.025,.008,chrome,axis="Z")
    # Proposed mirror light and soft architectural lighting.
    emission=material("Finish · warm LED",(.95,.82,.60),.3)
    node=next(n for n in emission.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    node.inputs["Emission Color"].default_value=(1,.82,.60,1)
    node.inputs["Emission Strength"].default_value=4
    box("Mirror light",(-.04,back-.040,2.155),(1.54,back-.026,2.170),emission,.002)
    def light(name,location,power,size,target):
        d=bpy.data.lights.new(name,"AREA"); d.energy=power; d.shape="DISK"; d.size=size
        o=bpy.data.objects.new(name,d); collection.objects.link(o); o.location=location
        o.visible_glossy=False
        o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
    light("Daylight from yard",(2,-1.2,3.2),450,3,(1.8,1.4,.8))
    light("Vanity soft light",(.7,.9,2.20),110,1.3,(.7,2,1))
    light("Shower soft light",(3.45,.9,2.20),90,.8,(3.45,1.8,.9))
    box("Boiler room door - finish proposal",(-.055,.586,.120),(-.020,1.469,2.170),plaster)
    for ya,yb in ((.570,.592),(1.463,1.485)):
        box("Boiler door casing",(-.014,ya,.120),(.006,yb,2.190),oak)
    box("Boiler door casing head",(-.014,.570,2.165),(.006,1.485,2.190),oak)
    box("Boiler door lever",(.006,.665,1.070),(.035,.805,1.085),chrome)
    ceiling.hide_render=False
    ceiling.visible_camera=False
    for name in ("Wall A - full height","Wall A continuation face","Wall A above yard doorway","Single wall A step toward boiler room"):
        obj=source.objects[name].copy()
        obj.data=obj.data.copy()
        collection.objects.link(obj)
        obj.name="Finish reflected "+name
        obj.data.materials.clear()
        obj.data.materials.append(plaster)
        obj.hide_render=False
        obj.hide_set(False)
        obj.visible_camera=False
    yard=box("Yard door - reflected proposal",(2.883,.035,.120),(3.869,.055,2.170),plaster)
    yard.visible_camera=False
    world=bpy.data.worlds.new("Bathroom soft studio"); world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.65,.71,.78,1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.25
    scene.world=world
    def camera(name,location,target,lens):
        d=bpy.data.cameras.new(name); d.lens=lens
        o=bpy.data.objects.new(name,d); collection.objects.link(o); o.location=location
        o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
        return o
    scene.camera=camera("Bathroom finish overview",(4.5,-3.1,3.0),(1.85,1.40,1.05),47)
    camera("Bathroom finish vanity detail",(2.80,.25,1.85),(.65,1.95,1.04),32)
    for name,location,target,lens in (
        ("Bathroom entrance overview",(.15,1.85,1.75),(2.8,.05,1.20),23),
        ("Bathroom entrance from shower side",(2.20,1.88,1.65),(3.32,.045,1.20),24)):
        camera(name,location,target,lens)
    for x in (2.872,3.855):
        obj=box("Yard door frame - proposal",(x,.055,.120),(x+.026,.074,2.178),white)
        obj.visible_camera=False
    box("Yard door frame head - proposal",(2.872,.055,2.152),(3.881,.074,2.178),white)
    box("Yard door lever - proposal",(3.650,.057,1.070),(3.780,.095,1.085),chrome)
    box("Yard door threshold - proposal",(2.883,-.010,.115),(3.869,.080,.120),oak)

    try: scene.render.engine="CYCLES"
    except TypeError: scene.render.engine="BLENDER_EEVEE"
    scene.cycles.samples=20
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1100; scene.render.resolution_y=820
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.filepath=str(project/"exports/bathroom_finish_overview.png")
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene["Status"]="Finish design proposal; materials, furniture details and equipment illustrations pending approval"
    group=pset.add_pset(model,product=room,name="Bathroom_FinishDesignProposal")
    pset.edit_pset(model,pset=group,properties={
        "Status":"visual_proposal_pending_user_review",
        "Palette":"warm limestone porcelain; natural oak; ivory countertop; chrome",
        "BlenderScene":"Bathroom - finish design",
        "TileSizesIllustrative":"floor 600x600; wall B 1200x600",
        "FurnitureAndMirrorDetails":"illustrative_pending_selected_products",
        "CeilingDisplay":"cutaway_for_overview",
        "GlazingStatus":"opening_fit_and_hardware_pending_selected_system"})
    log=ifcopenshell.validate.json_logger(); ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(project/"models/house.ifc"))
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    entrance=bpy.data.scenes.new("Bathroom - entrance views")
    entrance.world=scene.world
    cameras={}
    for obj in scene.objects:
        duplicate=obj.copy()
        entrance.collection.objects.link(duplicate)
        if obj.type=="CAMERA":
            cameras[obj.name]=duplicate
        if obj.name.startswith("Finish reflected ") or obj.name in ("Yard door - reflected proposal","Sloping ceiling - cutaway") or obj.name.startswith("Yard door frame -"):
            duplicate.visible_camera=True
    for key in ("engine","resolution_x","resolution_y","resolution_percentage"):
        setattr(entrance.render,key,getattr(scene.render,key))
    entrance.cycles.samples=16
    entrance.cycles.use_denoising=True
    entrance.render.image_settings.file_format="PNG"
    entrance.view_settings.view_transform=scene.view_settings.view_transform
    entrance.view_settings.look=scene.view_settings.look
    import runpy
    pvc=runpy.run_path(str(project/"scripts/generators/bathroom_pvc_entrance.py"))
    pvc["build"](project)
    mirror_design=runpy.run_path(str(project/"scripts/generators/bathroom_mirror_design.py"))
    mirror_design["build"](project)
    basin_design=runpy.run_path(str(project/"scripts/generators/bathroom_basin_design.py"))
    basin_design["build"](project)
    bpy.context.window.scene=scene
    for name,filename in (("Bathroom finish overview","bathroom_finish_overview.png"),("Bathroom finish vanity detail","bathroom_finish_vanity.png")):
        scene.camera=scene.objects[name]
        scene.render.filepath=str(project/"exports"/filename)
        bpy.ops.render.render(write_still=True)
    scene.camera=scene.objects["Bathroom finish overview"]
    scene.render.filepath=str(project/"exports/bathroom_finish_overview.png")
    bpy.context.window.scene=entrance
    for camera_name,filename in (("Bathroom entrance overview","bathroom_finish_entrance_overview.png"),("Bathroom entrance from shower side","bathroom_finish_entrance_shower_side.png")):
        entrance.camera=cameras[camera_name]
        entrance.render.filepath=str(project/"exports"/filename)
        bpy.ops.render.render(write_still=True)
    entrance.camera=cameras["Bathroom entrance overview"]
    entrance.render.filepath=str(project/"exports/bathroom_finish_entrance_overview.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(project/"models/house_preview.blend"))
    return scene
