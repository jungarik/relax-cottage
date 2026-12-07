"""Two linked-data presentation scenes; IFC and source assets stay intact.

Geometry/material datablocks are shared, transforms follow the original objects
through constraints. Bathroom local coordinates use the existing coordination
transform, not an invented cross-room survey level.
Re-run after a generator replaces source objects/datablocks or adds new elements.
"""
from pathlib import Path
import hashlib,json
import bpy,bmesh
from mathutils import Matrix,Vector


SCENES=[
    ('01 House - schematic','schematic',('Kitchen','Bathroom','Boiler')),
    ('02 House - furniture','furniture',('Kitchen','Bathroom','Boiler')),
]


def build(project):
    project=Path(project)
    import two_scene_workspace
    temporary_sources=two_scene_workspace.restore_sources(project)
    temporary_sources=sorted(set(temporary_sources)|{s.name for s in bpy.data.scenes if s.get('TemporaryAuthoringSource') and s.name in two_scene_workspace.SOURCE_NAMES})
    source_objects=list(bpy.data.objects)
    signature={o.name:(o.data.as_pointer() if o.data else None,tuple(o.location),tuple(o.rotation_euler),tuple(o.scale),o.display_type) for o in source_objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot')}
    ifc_hash=hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    import ifcopenshell
    bim=ifcopenshell.open(str(project/'models/house.ifc'))
    from room_coordination import bathroom_offset
    bathroom_room=next(e for e in bim.by_type('IfcSpace') if e.Name=='Bathroom')
    bath_frame=bathroom_offset(bathroom_room)
    service_ids={e.GlobalId for kind in ('IfcPipeSegment','IfcPipeFitting','IfcValve','IfcJunctionBox') for e in bim.by_type(kind)}
    # Remove only generated view instances, never the authoritative/source objects.
    for o in list(bpy.data.objects):
        if o.get('SceneViewSource') or o.get('SceneViewRoot'):bpy.data.objects.remove(o,do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name.startswith('VIEW | '):bpy.data.collections.remove(c)
    sources={'rough':bpy.data.scenes['Bathroom - rough survey'],
             'finish':bpy.data.scenes['Bathroom - finish design'],
             'overview':bpy.data.scenes['House - kitchen bathroom boiler room'],
             'kitchen':bpy.data.scenes['Kitchen - rough survey']}
    root_col={};categories={};copies={};hidden={};frames={}
    def category(o,style,room):
        n=o.name.lower()
        if o.type=='FONT':return 'Notes'
        if style=='furniture' and n.startswith('fala · olimp grille'):return 'Structure'
        if style=='furniture' and o.get('ElectricalPartTag') and o.get('ElectricalPartTag') == o.get('ElectricalBoardTag'):
            return 'Equipment'
        if o.get('EngineeringCategory'):return o['EngineeringCategory']
        if (o.get('IFC GlobalId') or o.get('IFC_GlobalId')) in service_ids:return 'Services'
        if any(c.name in ('Shower waste connection - proposed','Countertop waste - shared socket assembly') for c in o.users_collection):return 'Services'
        if room=='Kitchen':
            if o.name in ['A','B','C','D','Kitchen floor reference'] or 'ceiling' in n:return 'Structure'
            return 'Equipment'
        if room=='Boiler':return 'Structure'
        if (n.startswith(('wall ','rough screed','rough shower','aac ','xps ','finished wall','finished kitchen-side',
                'finished shower partition','finished shower curb','floor tile','floor grout','sloping ceiling',
                'finish reflected','yard door xps','pvc entrance','boiler door casing','boiler room door'))
                or 'survey range' in n or 'cutaway display' in n or 'recess backs' in n):return 'Structure'
        if any(k in n for k in ['waste','pex','pipe','recess','chase','backbox','junction box','wire outlet','wire chase',
                               'socket box','identification ring','schell','rehau','ra utitan','rautitan','water inlet','water reference',
                               'toilet tee','toilet outlet','protective','well water','fala','electrical','heating descent']):return 'Services'
        return 'Equipment'
    def retired(o):
        status=str(o.get('Status','')).lower()
        return any(word in status for word in ('superseded','retired','obsolete','disconnected_reference'))
    def visible(o,scene):
        if retired(o):return False
        return not o.hide_viewport and not o.hide_get(view_layer=scene.view_layers[0])
    def overview_room(o):
        n=o.name
        if o.get('EngineeringRoom'):return o['EngineeringRoom']
        if n.startswith('Boiler room wall') or n=='Boiler room floor reference':return 'Boiler'
        if n in ['A','B','C','D','Kitchen floor reference'] or n.startswith(('V01','PREVIEW_rear_storage','PREVIEW_countertop','PREVIEW_seat')):return 'Kitchen'
        return None
    for style in ['schematic','furniture']:
        for room in ['Kitchen','Bathroom','Boiler']:
            key=(style,room)
            col=bpy.data.collections.new(f'VIEW | {style} | {room}');root_col[key]=col
            categories[key]={}
            for cat in ['Structure','Equipment','Services','Notes']:
                c=bpy.data.collections.new(f'VIEW | {style} | {room} | {cat}');col.children.link(c);categories[key][cat]=c
            root=bpy.data.objects.new(f'VIEW frame | {style} | {room}',None);col.objects.link(root)
            root['SceneViewRoot']=True
            translation=Vector(bath_frame) if room=='Bathroom' else Vector((0,0,0))
            root.location=translation;frames[key]=root
            entries=[]
            if room=='Bathroom':
                source=sources['rough' if style=='schematic' else 'finish']
                entries=[(o,source) for o in source.objects if o.type in ['MESH','CURVE','FONT'] or (style=='furniture' and o.get('BathroomDesignLight'))]
            else:
                source=sources['overview']
                entries=[(o,source) for o in source.objects if o.type in ['MESH','CURVE'] and overview_room(o)==room]
                if room=='Kitchen' and style=='schematic':
                    entries.extend((o,sources['kitchen']) for o in sources['kitchen'].objects if o.type=='FONT' or o.name=='Kitchen rough ceiling outline')
            mapping={};status={}
            for src,source in entries:
                if src in mapping:continue
                cp=src.copy();cp.data=src.data  # linked data; no new dimensions/materials
                cp.name=f'VIEW {style} {room} | {src.name}'
                cat=category(src,style,room);categories[key][cat].objects.link(cp)
                cp['SceneViewSource']=src.name;cp['SceneViewRoom']=room;cp['SceneViewStyle']=style
                cp.parent=root;cp.matrix_parent_inverse=Matrix.Identity(4);cp.matrix_basis=src.matrix_world.copy()
                cp.constraints.clear()
                constraint=cp.constraints.new('COPY_TRANSFORMS');constraint.name='Follow authoritative source transform'
                constraint.target=src;constraint.target_space='WORLD';constraint.owner_space='LOCAL'
                cp.show_in_front=False
                if retired(src):cp.hide_render=True
                if style=='schematic' and cat in ['Structure','Equipment'] and cp.type=='MESH':cp.display_type='WIRE'
                if style=='furniture' and cat=='Structure' and cp.type=='MESH':cp.display_type='TEXTURED'
                mapping[src]=cp;status[cp]=not visible(src,source)
                if style=='furniture' and src.type=='MESH' and 'ceiling' in src.name.lower():
                    status[cp]=True;cp.hide_render=True  # cutaway view must expose furniture
            # Boolean cutters must share the same transformed coordinate frame.
            for src,cp in mapping.items():
                for mod in cp.modifiers:
                    if mod.type=='BOOLEAN' and mod.object in mapping:mod.object=mapping[mod.object]
            copies[key]=mapping;hidden[key]=status
    summary=[]
    for title,style,rooms in SCENES:
        scene=bpy.data.scenes.get(title) or bpy.data.scenes.new(title)
        scene.world=sources['overview'].world
        for col in list(scene.collection.children):
            if col.name.startswith('VIEW | '):scene.collection.children.unlink(col)
        for room in rooms:scene.collection.children.link(root_col[(style,room)])
        scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
        scene['ViewPurpose']='Expose detailed service nodes with wire envelopes' if style=='schematic' else 'Approximate furniture and equipment arrangement'
        scene['AuthoritativeModel']='models/house.ifc; existing source scenes; linked geometry and constrained transforms'
        scene['UpdatePolicy']='Shared geometry edits and source transforms propagate; re-run house_scene_views after source replacement/new objects'
        scene['DatumNote']='Room project elevations follow saved IFC coordination frames; local rough-screed heights unchanged'
        bpy.context.window.scene=scene
        layer=scene.view_layers[0]
        for room in rooms:
            key=(style,room)
            for cp,state in hidden[key].items():cp.hide_set(state,view_layer=layer)
            parent=layer.layer_collection.children[root_col[key].name]
            # Furniture stays clean; schematic dimensions remain accessible in Notes.
            parent.children[categories[key]['Services'].name].exclude=style=='furniture'
            parent.children[categories[key]['Notes'].name].exclude=(style=='furniture' or len(rooms)>1)
        # Frame room structure rather than distant lights, cameras or annotation tails.
        for o in layer.objects:o.select_set(False)
        count=0
        for room in rooms:
            for src,cp in copies[(style,room)].items():
                if src.type=='MESH' and (src.name in ['A','B','C','D','Kitchen floor reference','Rough screed - local Z0',
                    'Floor grout bed','Boiler room floor reference'] or src.name.startswith('Boiler room wall')):
                    if cp.name in layer.objects:cp.hide_set(False,view_layer=layer);cp.select_set(True);count+=1
        for area in bpy.context.window.screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
                space.shading.show_xray=False;space.overlay.show_overlays=False;space.clip_end=200
                space.overlay.show_floor=False;space.overlay.show_axis_x=False;space.overlay.show_axis_y=False
                space.overlay.show_extras=False;space.overlay.show_relationship_lines=False;space.overlay.show_cursor=False
                region=next(r for r in area.regions if r.type=='WINDOW')
                with bpy.context.temp_override(area=area,region=region):
                    bpy.ops.view3d.view_axis(type='TOP',align_active=False)
                    if len(rooms)==1:
                        bpy.ops.view3d.view_orbit(type='ORBITDOWN',angle=.50)
                        bpy.ops.view3d.view_orbit(type='ORBITRIGHT',angle=.20)
                    if count:bpy.ops.view3d.view_selected(use_all_regions=False)
        for o in layer.objects:o.select_set(False)
        summary.append({'scene':title,'style':style,'rooms':list(rooms),'objects':len(scene.objects)})
    # Confirm preservation rather than silently modifying source equipment.
    for name,before in signature.items():
        o=bpy.data.objects[name]
        after=(o.data.as_pointer() if o.data else None,tuple(o.location),tuple(o.rotation_euler),tuple(o.scale),o.display_type)
        assert before==after,('Original changed',name)
    assert ifc_hash==hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    linked=sum(len(mapping) for mapping in copies.values())
    assert all(cp.data is src.data for mapping in copies.values() for src,cp in mapping.items())
    result={'scenes':summary,'linked_geometry_instances':linked,'IFC_sha256_unchanged':ifc_hash,
        'source_object_count_preserved':len(signature),'source_geometry_transforms_preserved':True,
        'sync':'linked geometry/materials and source transform constraints; rebuild after source replacement/new objects',
        'no_new_equipment_or_dimensions':True}
    (project/'exports/house_scene_views.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    add_schematic_outlines(project,save=False)
    add_furniture_wall_bodies(project)
    install_scene_cameras(project,save=False)
    import house_material_presentation
    house_material_presentation.apply(project)
    import house_viewport_performance
    house_viewport_performance.apply(project)
    if bpy.data.collections.get('Bathroom tile layout'):
        bpy.data.scenes['02 House - furniture'].display.shading.color_type='MATERIAL'
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    bpy.context.preferences.filepaths.save_version=0
    if temporary_sources:two_scene_workspace.remove_scenes(project,temporary_sources,save=False)
    import house_electrical_scene
    house_electrical_scene.build(project)
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return result


def group_schematic_tile_layout():
    """Put the linked bathroom tile pieces and their contours on one switch."""
    source=bpy.data.collections.get('Bathroom tile layout')
    if source is None:return
    name='VIEW | schematic | Bathroom | Tile layout'
    target=bpy.data.collections.get(name) or bpy.data.collections.new(name)
    parent=bpy.data.collections['VIEW | schematic | Bathroom']
    if name not in parent.children:parent.children.link(target)
    for tile in source.objects:
        if not tile.get('Nominal size mm'):continue
        name='VIEW schematic Bathroom | '+tile.name
        view=bpy.data.objects.get(name)
        if view is None:
            view=tile.copy();view.name=name;target.objects.link(view)
            view.parent=bpy.data.objects['VIEW frame | schematic | Bathroom']
            view.matrix_parent_inverse=Matrix.Identity(4)
            follow=view.constraints.new('COPY_TRANSFORMS')
            follow.target=tile;follow.target_space='WORLD';follow.owner_space='LOCAL'
        elif target not in view.users_collection:
            target.objects.link(view)
            for old in list(view.users_collection):
                if old!=target:old.objects.unlink(view)
        view['SceneViewSource']=tile.name
        view['SceneViewStyle']='schematic';view['SceneViewRoom']='Bathroom'
        view.display_type='WIRE'


def add_schematic_outlines(project,*,save=True):
    """Render-visible contours; Blender's WIRE display depends on overlays."""
    project=Path(project)
    group_schematic_tile_layout()
    for o in list(bpy.data.objects):
        if o.get('SchematicContour'):bpy.data.objects.remove(o,do_unlink=True)
    material=bpy.data.materials.get('Schematic view contours') or bpy.data.materials.new('Schematic view contours')
    material.diffuse_color=(.16,.18,.19,1)
    count=0
    for cp in list(bpy.data.objects):
        if cp.get('SceneViewStyle')!='schematic' or cp.type!='MESH':continue
        if not cp.get('SceneViewSource'):continue
        src=bpy.data.objects[cp['SceneViewSource']]
        col=next((c for c in cp.users_collection if c.name.startswith('VIEW | ')),None)
        if col is None:continue
        data=bpy.data.curves.new(cp.name+' contour','CURVE');data.dimensions='3D';data.bevel_depth=.0005;data.bevel_resolution=0
        segments=[]
        if src.name.startswith('Vanity drawer · '):
            if src.hide_viewport or src.hide_render:
                bpy.data.curves.remove(data)
                continue
            points=[v.co for v in src.data.vertices]
            x0,x1=min(p.x for p in points),max(p.x for p in points)
            z0,z1=min(p.z for p in points),max(p.z for p in points)
            y=min(p.y for p in points)
            v=[Vector((x0,y,z0)),Vector((x1,y,z0)),Vector((x1,y,z1)),Vector((x0,y,z1))]
            segments.extend((v[i],v[(i+1)%4]) for i in range(4))
        elif col.name.endswith('Equipment') and cp.display_type=='WIRE' and not src.get('VentilationContour'):
            v=[Vector(p) for p in src.bound_box]
            for a,b in [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)]:segments.append((v[a],v[b]))
        else:
            bm=bmesh.new();bm.from_mesh(src.data)
            for edge in bm.edges:
                if edge.is_boundary or not edge.is_manifold or edge.calc_face_angle(0)>(.48 if col.name.endswith('Services') else .18):
                    segments.append((edge.verts[0].co.copy(),edge.verts[1].co.copy()))
            bm.free()
        for a,b in segments:
            s=data.splines.new('POLY');s.points.add(1);s.points[0].co=(*a,1);s.points[1].co=(*b,1)
        data.materials.append(material)
        obj=bpy.data.objects.new(cp.name+' contour',data);col.objects.link(obj)
        obj.parent=cp;obj.matrix_parent_inverse=Matrix.Identity(4);obj.matrix_basis=Matrix.Identity(4)
        obj['SchematicContour']=True;obj['SceneViewRoot']=True
        obj['Purpose']='Derived view outline only; authoritative geometry is the linked parent'
        obj.hide_render=cp.hide_render;obj.hide_viewport=cp.hide_viewport;obj.show_in_front=False
        for title,style,rooms in SCENES:
            if style!='schematic' or cp.get('SceneViewRoom') not in rooms:continue
            scene=bpy.data.scenes[title]
            if obj.name in scene.view_layers[0].objects and cp.name in scene.view_layers[0].objects:
                obj.hide_set(cp.hide_get(view_layer=scene.view_layers[0]),view_layer=scene.view_layers[0])
        count+=1
    report_path=project/'exports/house_scene_views.json'
    report=json.loads(report_path.read_text());report['derived_schematic_contours']=count
    for row in report['scenes']:row['objects']=len(bpy.data.scenes[row['scene']].objects)
    report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return count


def install_scene_cameras(project,*,save=True):
    """A scene camera gives each scene a stable, automatically switching view."""
    project=Path(project)
    for title,style,rooms in SCENES:
        scene=bpy.data.scenes[title];bpy.context.window.scene=scene;bpy.context.view_layer.update()
        old=next((o for o in scene.objects if o.get('SceneViewCamera')),None)
        if old:bpy.data.objects.remove(old,do_unlink=True)
        dg=bpy.context.evaluated_depsgraph_get();points=[]
        for o in scene.objects:
            if not o.get('SceneViewSource') or o.type!='MESH' or not o.visible_get(view_layer=scene.view_layers[0]):continue
            if 'Structure' not in next(iter(o.users_collection)).name:continue
            evaluated=o.evaluated_get(dg)
            points.extend(evaluated.matrix_world@Vector(p) for p in evaluated.bound_box)
        assert points,title
        low=Vector(tuple(min(p[i] for p in points) for i in range(3)))
        high=Vector(tuple(max(p[i] for p in points) for i in range(3)))
        centre=(low+high)/2
        direction=Vector((0,0,1)) if len(rooms)>1 else Vector((.6,-2,1.7)).normalized()
        location=centre+direction*30
        rotation=(centre-location).to_track_quat('-Z','Y')
        horizontal=rotation@Vector((1,0,0));vertical=rotation@Vector((0,1,0))
        width=max((p-centre).dot(horizontal) for p in points)-min((p-centre).dot(horizontal) for p in points)
        height=max((p-centre).dot(vertical) for p in points)-min((p-centre).dot(vertical) for p in points)
        data=bpy.data.cameras.new(title+' camera');data.type='ORTHO';data.sensor_fit='HORIZONTAL'
        data.ortho_scale=max(width,height*1.6)*1.13;data.clip_end=200
        camera=bpy.data.objects.new(title+' camera',data);scene.collection.objects.link(camera)
        camera.location=location;camera.rotation_euler=rotation.to_euler();camera['SceneViewRoot']=True;camera['SceneViewCamera']=True
        scene.camera=camera;scene.render.resolution_x=1600;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
        if title=='02 House - furniture':
            for o in scene.objects:
                if o.get('SceneViewSource','').startswith('Finished kitchen-side wall'):o.hide_set(True,view_layer=scene.view_layers[0])
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    for a in bpy.context.window.screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.region_3d.view_perspective='CAMERA'
            a.spaces.active.region_3d.view_camera_zoom=8
            a.spaces.active.overlay.show_overlays=False
    f=project/'exports/house_scene_views.json';report=json.loads(f.read_text())
    report['per_scene_cameras']=True
    for row in report['scenes']:row['objects']=len(bpy.data.scenes[row['scene']].objects)
    f.write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.preferences.filepaths.save_version=0
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))


def add_furniture_wall_bodies(project):
    """Make the schematic/finish surface walls legible as solids in furniture views."""
    import ifcopenshell
    from ifcopenshell.util.placement import get_local_placement
    project=Path(project);model=ifcopenshell.open(str(project/'models/house.ifc'))
    col=bpy.data.collections['VIEW | furniture | Bathroom | Structure']
    for o in list(bpy.data.objects):
        if o.get('FurnitureWallBody'):bpy.data.objects.remove(o,do_unlink=True)
    material=bpy.data.materials.get('Furniture view wall bodies') or bpy.data.materials.new('Furniture view wall bodies')
    material.diffuse_color=(.57,.55,.50,1)
    def create(name,vertices,faces,guid=None):
        data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update();data.materials.append(material)
        o=bpy.data.objects.new(name,data);col.objects.link(o);o['FurnitureWallBody']=True;o['SceneViewRoot']=True
        o['Purpose']='Derived architectural display from current IFC / measured rough surfaces; refresh with view generator'
        if guid:o['SourceIfcGlobalId']=guid
    for name in ['Bathroom Wall B','Bathroom Wall Exterior side']:
        e=next(e for e in model.by_type('IfcWall') if e.Name==name)
        matrix=Matrix(get_local_placement(e.ObjectPlacement).tolist());vertices=[];faces=[]
        for rep in e.Representation.Representations:
            for item in rep.Items:
                if not item.is_a('IfcPolygonalFaceSet'):continue
                start=len(vertices)
                vertices.extend(tuple((matrix@Vector((*p,1)))[:3][i]/1000 for i in range(3)) for p in item.Coordinates.CoordList)
                faces.extend(tuple(start+i-1 for i in f.CoordIndex) for f in item.Faces)
        create('VIEW furniture Bathroom | '+name+' body',vertices,faces,e.GlobalId)
    # Measured stepped yard-facing A, leaving the accepted rough door opening.
    rough=bpy.data.scenes['Bathroom - rough survey'];vertices=[];faces=[]
    from room_coordination import bathroom_offset
    from ifcopenshell.util.element import get_psets
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    frame=Vector(bathroom_offset(room))
    wall_a_thickness=get_psets(room).get('Bathroom_WallAConstruction',{}).get('MasonryThicknessMm',300)/1000
    for name in ['Wall A - full height','Wall A continuation face','Wall A above yard doorway']:
        src=rough.objects[name];points=[src.matrix_world@v.co+frame for v in src.data.vertices]
        assert len(points)==4
        start=len(vertices);vertices.extend(tuple(p) for p in points);vertices.extend(tuple(p+Vector((0,-wall_a_thickness,0))) for p in points)
        faces.extend(tuple(start+i for i in f) for f in [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    create('VIEW furniture Bathroom | measured wall A body',vertices,faces)
    path=project/'exports/house_scene_views.json';r=json.loads(path.read_text());r['furniture_wall_bodies']='derived from current IFC B/C and measured A surfaces; source objects unchanged'
    for row in r['scenes']:row['objects']=len(bpy.data.scenes[row['scene']].objects)
    path.write_text(json.dumps(r,indent=2),encoding='utf-8')
