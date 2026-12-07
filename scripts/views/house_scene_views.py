"""Two linked-data presentation scenes; IFC and source assets stay intact.

Geometry/material datablocks are shared, transforms follow the original objects
through constraints. Bathroom local coordinates use the existing coordination
transform, not an invented cross-room survey level.
Re-run after a generator replaces source objects/datablocks or adds new elements.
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
import hashlib,json
import bpy,bmesh
from mathutils import Matrix,Vector
from scene_manifest_contract import ensure_source_key


SCENES=[
    ('01 House - schematic','schematic',('Kitchen','Bathroom','Boiler')),
    ('02 House - furniture','furniture',('Kitchen','Bathroom','Boiler')),
]


def build(project, *, save=False, report_path=None, workspace_report_path=None):
    project=Path(project)
    report_path=Path(report_path) if report_path else project/'exports/house_scene_views.json'
    if save:
        raise RuntimeError('Direct scene saving is disabled; use scene_build_runner.run()')
    import two_scene_workspace
    if {scene.name for scene in bpy.data.scenes if not scene.get('TemporaryAuthoringSource')} != {row[0] for row in SCENES}:
        raise RuntimeError('Scene refresh requires exactly the two authorized saved scenes')
    ifc_hash=hashlib.sha256((project/'models/house.ifc').read_bytes()).hexdigest()
    import ifcopenshell
    bim=ifcopenshell.open(str(project/'models/house.ifc'))
    from scene_manifest_contract import load_manifest,ensure_source_key,product_global_id,room_for_product,validate_scene
    manifest,manifest_decisions=load_manifest(project,ifc_hash,{e.GlobalId for e in bim.by_type('IfcProduct')})
    temporary_sources=two_scene_workspace.restore_sources(project)
    temporary_sources=sorted(set(temporary_sources)|{s.name for s in bpy.data.scenes if s.get('TemporaryAuthoringSource') and s.name in two_scene_workspace.SOURCE_NAMES})
    source_objects=list(bpy.data.objects)
    signature={o.name:(o.data.as_pointer() if o.data else None,tuple(o.location),tuple(o.rotation_euler),tuple(o.scale),o.display_type) for o in source_objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot') and not o.get('GeneratedFromIFC')}
    for source_object in source_objects:
        if not source_object.get('SceneViewSource') and not source_object.get('SceneViewRoot'):
            if any(c.name=='Furniture_PRELIMINARY' for c in source_object.users_collection) and not source_object.get('GeneratorKey'):
                source_object['GeneratorKey']='kitchen:furniture-preview:'+source_object.name.removeprefix('PREVIEW_')
            ensure_source_key(source_object)
    from room_coordination import bathroom_offset
    bathroom_room=next(e for e in bim.by_type('IfcSpace') if e.Name=='Bathroom')
    bath_frame=bathroom_offset(bathroom_room)
    from source_frame_contract import legacy_signature
    legacy_frames = json.loads((project/'scripts/views/legacy_bathroom_frames.json').read_text(encoding='utf-8'))

    def coordinate_frame(source):
        declared = source.get('SceneCoordinateFrame')
        if declared in ('ROOM_LOCAL', 'PROJECT_WORLD'):
            return declared
        if declared is None:
            legacy = legacy_frames.get(ensure_source_key(source))
            if legacy and legacy[1] == legacy_signature(source):
                return legacy[0]
        raise ValueError(f'{source.name}: new or changed Bathroom source requires an explicit SceneCoordinateFrame')

    service_classes=('IfcPipeSegment','IfcPipeFitting','IfcValve','IfcJunctionBox','IfcCableSegment','IfcDuctSegment',
        'IfcProtectiveDevice','IfcSwitchingDevice','IfcUnitaryControlElement','IfcElectricDistributionBoard','IfcOutlet',
        'IfcLightFixture','IfcSpaceHeater','IfcFlowTerminal','IfcAirTerminal','IfcSanitaryTerminal','IfcWasteTerminal','IfcElectricAppliance')
    service_ids={e.GlobalId for kind in service_classes for e in bim.by_type(kind)}

    sources={'rough':bpy.data.scenes['Bathroom - rough survey'],
             'finish':bpy.data.scenes['Bathroom - finish design'],
             'overview':bpy.data.scenes['House - kitchen bathroom boiler room'],
             'kitchen':bpy.data.scenes['Kitchen - rough survey'],
             'kitchen_layout':bpy.data.scenes['Kitchen']}

    def source_scene_order(style,room):
        if room=='Bathroom':
            primary='rough' if style=='schematic' else 'finish'
            secondary='finish' if style=='schematic' else 'rough'
            return [sources[primary],sources['overview'],sources[secondary]]
        if room=='Kitchen':
            return [sources['overview'],sources['kitchen_layout'],sources['kitchen']]
        return [sources['overview']]

    def source_gid(obj):
        return product_global_id(obj)

    def retired(obj):
        status=str(obj.get('Status','')).lower()
        return any(word in status for word in ('superseded','retired','obsolete','disconnected_reference'))

    def source_visible(obj,scene):
        if retired(obj) or obj.hide_viewport:return False
        if scene and obj.name in scene.objects:
            return not obj.hide_get(view_layer=scene.view_layers[0])
        return True

    # Products migrated from illustrative sources to authoritative IFC Body meshes.
    exact_ids = {gid for rows in manifest_decisions.values() for gid, row in rows.items()
                 if row.get('geometry_source') == 'ifc_body'}
    exact_sources = {}

    def candidate_objects(gid,style,room):
        if gid in exact_ids:
            return [(exact_sources[gid], None)] if gid in exact_sources else []
        for candidate_scene in source_scene_order(style,room):
            found=[o for o in candidate_scene.objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot') and source_gid(o)==gid and not retired(o)]
            if found:return [(o,candidate_scene) for o in found]
        # IFC-adapter products live in the hidden shared source store rather
        # than a legacy authoring scene. They remain valid sources for both
        # approved views and are intentionally excluded from the authoring
        # scene search above.
        generated=[o for o in bpy.data.objects if o.get('GeneratedFromIFC')
                   and source_gid(o)==gid and not retired(o)]
        if generated:return [(o,None) for o in generated]
        # A generator-owned collection can be a current source even when legacy
        # authoring scenes do not link it. Exclude historical source snapshots.
        found=[o for o in bpy.data.objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot')
               and source_gid(o)==gid and not retired(o) and any(not c.name.startswith(('SOURCE | ','VIEW | ')) for c in o.users_collection)]
        if found:return [(o,None) for o in found]
        return []

    # If an included IFC product has no maintained Blender source, derive one
    # from its current IFC Body using an explicit metre-based room frame.
    # Proxy decisions still require their declared proxy object and never fall
    # through to physical IFC tessellation.
    from ifc_blender_geometry import create_or_update_source
    generated_col=bpy.data.collections.get('IFC | Generated view sources')
    if generated_col is None:
        generated_col=bpy.data.collections.new('IFC | Generated view sources')
    source_store=bpy.data.collections.get('SOURCE | Authoring data (hidden)')
    if source_store and generated_col.name not in source_store.children:
        source_store.children.link(generated_col)
    seen_ifc=set()
    for scene_name in ('01 House - schematic','02 House - furniture'):
        for gid,row in manifest_decisions[scene_name].items():
            if gid in seen_ifc or row['disposition']!='include':continue
            product=bim.by_guid(gid);room=room_for_product(product)
            if candidate_objects(gid,'schematic',room):
                seen_ifc.add(gid);continue
            if not getattr(product,'Representation',None):
                continue  # The preflight below will report the missing source.
            if room=='Bathroom' and gid not in exact_ids:
                target_frame=Matrix.Translation(Vector(bath_frame))
            else:
                target_frame=Matrix.Identity(4)
            source,_payload=create_or_update_source(
                bim,gid,name='IFC geometry | '+gid,
                target_to_project_world_m=target_frame,
                collection=generated_col,geometry_unit='metre',frame_unit='metre',generated_only=gid in exact_ids)
            source['GeneratedFromIFC']=True
            source['SceneCoordinateFrame']='ROOM_LOCAL' if room=='Bathroom' and gid not in exact_ids else 'PROJECT_WORLD'
            if gid in exact_ids:
                exact_sources[gid]=source
            seen_ifc.add(gid)

    def room_entries(style,room):
        entries=[]
        if room=='Bathroom':
            source=sources['rough' if style=='schematic' else 'finish']
            entries=[(o,source) for o in source.objects if o.type in ['MESH','CURVE','FONT'] or (style=='furniture' and o.get('BathroomDesignLight'))]
        else:
            source=sources['overview']
            entries=[(o,source) for o in source.objects if o.type in ['MESH','CURVE'] and overview_room(o)==room]
            if room=='Kitchen' and style=='schematic':
                entries.extend((o,sources['kitchen']) for o in sources['kitchen'].objects if o.type=='FONT' or o.name=='Kitchen rough ceiling outline')
            if room=='Kitchen' and style=='furniture':
                proxy_col=bpy.data.collections.get('Furniture_PRELIMINARY')
                if proxy_col:
                    entries.extend((o,sources['kitchen_layout']) for o in proxy_col.objects)

        decisions=manifest_decisions['01 House - schematic' if style=='schematic' else '02 House - furniture']
        filtered=[];present=set()
        for obj,source in entries:
            # Keep authored history in the source collections, but never compile
            # explicitly retired items or IFC-linked sources whose product was
            # removed from the active model.
            if retired(obj):continue
            gid=source_gid(obj)
            if gid in exact_ids:continue
            if gid and gid not in decisions:continue
            decision=decisions.get(gid) if gid else None
            if decision and decision['disposition']=='exclude':continue
            if gid:present.add(gid)
            filtered.append((obj,source))

        for gid,row in decisions.items():
            if row['disposition']=='exclude' or gid in present:continue
            product=bim.by_guid(gid)
            if room_for_product(product)!=room:continue
            for obj,source in candidate_objects(gid,style,room):
                filtered.append((obj,source));present.add(gid)

        # The two IFC furniture parents are parameter records; their existing
        # preliminary envelopes are the approved display proxies.
        if room=='Kitchen':
            proxy_ids={row['ifc_name']:gid for gid,row in decisions.items()
                       if row['disposition']=='proxy' and row['ifc_name'] in ('peninsula','tall_units_C')}
            proxy_col=bpy.data.collections.get('Furniture_PRELIMINARY')
            if proxy_col:
                for obj in proxy_col.objects:
                    parent='tall_units_C' if obj.name.startswith(('PREVIEW_C_','PREVIEW_front_','PREVIEW_OPENING_ENVELOPE_')) else 'peninsula'
                    gid=proxy_ids.get(parent)
                    if gid:
                        obj['ProxyForIfcGlobalId']=gid
                        if not obj.get('GeneratorKey'):obj['GeneratorKey']='kitchen:furniture-preview:'+obj.name.removeprefix('PREVIEW_')
                        filtered.append((obj,sources['kitchen_layout']))
        unique=[];seen=set()
        for obj,source in filtered:
            if obj.name in seen:continue
            seen.add(obj.name);unique.append((obj,source))
        return unique

    root_col={};categories={};copies={};hidden={};frames={};frame_counts={}
    def category(o,style,room):
        n=o.name.lower()
        if o.type=='FONT':return 'Notes'
        if style=='furniture' and n.startswith('fala · olimp grille'):return 'Structure'
        if style=='furniture' and o.get('ElectricalPartTag') and o.get('ElectricalPartTag') == o.get('ElectricalBoardTag'):
            return 'Equipment'
        if (o.get('IFC GlobalId') or o.get('IFC_GlobalId')) in service_ids:return 'Services'
        if any(c.name in ('Shower waste connection - proposed','Countertop waste - shared socket assembly') for c in o.users_collection):return 'Services'
        if o.get('EngineeringCategory'):return o['EngineeringCategory']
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
    def visible(o,scene):
        if retired(o):return False
        return not o.hide_viewport and not o.hide_get(view_layer=scene.view_layers[0])
    def overview_room(o):
        n=o.name
        if o.get('EngineeringRoom'):return o['EngineeringRoom']
        if n.startswith('Boiler room wall') or n=='Boiler room floor reference':return 'Boiler'
        if n in ['A','B','C','D','Kitchen floor reference'] or n.startswith(('V01','PREVIEW_rear_storage','PREVIEW_countertop','PREVIEW_seat')):return 'Kitchen'
        return None

    planned_entries={(style,room):room_entries(style,room)
                     for style in ('schematic','furniture') for room in ('Kitchen','Bathroom','Boiler')}
    # Fail before removing any existing view geometry if an expected physical
    # product has no authoring object or declared proxy source.
    from scene_pipeline_contracts import plan_source_availability
    for style,scene_name in [('schematic','01 House - schematic'),('furniture','02 House - furniture')]:
        decisions=manifest_decisions[scene_name]
        for room in ('Kitchen','Bathroom','Boiler'):
            available={source_gid(o) for o,_ in planned_entries[(style,room)] if source_gid(o)}
            proxies={o.get('ProxyForIfcGlobalId') for o,_ in planned_entries[(style,room)] if o.get('ProxyForIfcGlobalId')}
            expected={gid for gid,row in decisions.items() if row['disposition'] in ('include','proxy') and room_for_product(bim.by_guid(gid))==room}
            expected_decisions={gid:decisions[gid] for gid in expected}
            geometries={gid for gid in expected if getattr(bim.by_guid(gid),'Representation',None)}
            availability=plan_source_availability(expected_decisions,available,proxies,geometries)
            if availability['auto_import_global_ids']:
                raise RuntimeError(f'{scene_name} {room}: IFC geometry import preflight did not create sources: {availability["auto_import_global_ids"][:10]}')
            if availability['missing_source_global_ids']:
                raise RuntimeError(f'{scene_name} {room}: manifest products lack a source/proxy or IFC representation: {availability["missing_source_global_ids"][:10]}')

    # Preflight passed; replace only generated views, never authoring sources.
    for o in list(bpy.data.objects):
        if o.get('SceneViewSource') or o.get('SceneViewRoot'):bpy.data.objects.remove(o,do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name.startswith('VIEW | '):bpy.data.collections.remove(c)

    for style in ['schematic','furniture']:
        for room in ['Kitchen','Bathroom','Boiler']:
            key=(style,room)
            col=bpy.data.collections.new(f'VIEW | {style} | {room}');root_col[key]=col
            categories[key]={}
            for cat in ['Structure','Equipment','Services','Notes']:
                c=bpy.data.collections.new(f'VIEW | {style} | {room} | {cat}');col.children.link(c);categories[key][cat]=c
            root=bpy.data.objects.new(f'VIEW frame | {style} | {room}',None);col.objects.link(root)
            root['SceneViewRoot']=True
            root['SourceKey']=f'view-root:{style}:{room.casefold()}'
            translation=Vector(bath_frame) if room=='Bathroom' else Vector((0,0,0))
            root.location=translation;frames[key]=root
            world_root=None
            if room=='Bathroom':
                world_root=bpy.data.objects.new(f'VIEW frame | {style} | Bathroom | project-world',None)
                col.objects.link(world_root)
                world_root['SceneViewRoot']=True
                world_root['SourceKey']=f'view-root:{style}:bathroom:project-world'
                world_root['SceneCoordinateFrame']='PROJECT_WORLD'
            frame_counts[(style,room)]={'ROOM_LOCAL':0,'PROJECT_WORLD':0}
            entries=planned_entries[(style,room)]
            mapping={};status={}
            for src,source in entries:
                if src in mapping:continue
                cp=src.copy();cp.data=src.data  # linked data; no new dimensions/materials
                cp.name=f'VIEW {style} {room} | {src.name}'
                cat=category(src,style,room);categories[key][cat].objects.link(cp)
                source_key=ensure_source_key(src)
                cp['SceneViewSource']=src.name;cp['SceneViewSourceKey']=source_key;cp['SourceKey']=source_key
                cp['SceneViewRoom']=room;cp['SceneViewStyle']=style
                gid=source_gid(src)
                if gid and gid in manifest_decisions['01 House - schematic' if style=='schematic' else '02 House - furniture']:
                    decision=manifest_decisions['01 House - schematic' if style=='schematic' else '02 House - furniture'][gid]
                    cp['SceneManifestDisposition']=decision['disposition'];cp['SceneManifestReason']=decision['reason']
                source_frame=coordinate_frame(src) if room=='Bathroom' else 'PROJECT_WORLD'
                parent=world_root if room=='Bathroom' and source_frame=='PROJECT_WORLD' else root
                cp.parent=parent;cp.matrix_parent_inverse=Matrix.Identity(4);cp.matrix_basis=src.matrix_world.copy()
                cp['SceneCoordinateFrame']=source_frame
                frame_counts[(style,room)][source_frame]+=1
                cp.constraints.clear()
                constraint=cp.constraints.new('COPY_TRANSFORMS');constraint.name='Follow authoritative source transform'
                constraint.target=src;constraint.target_space='WORLD';constraint.owner_space='LOCAL'
                cp.show_in_front=False
                if retired(src):cp.hide_render=True
                if style=='schematic' and cat in ['Structure','Equipment'] and cp.type=='MESH':cp.display_type='WIRE'
                if style=='furniture' and cat=='Structure' and cp.type=='MESH':cp.display_type='TEXTURED'
                if src.get('SchematicFinishFace') and cp.type=='MESH':cp.display_type='TEXTURED'
                mapping[src]=cp;status[cp]=not source_visible(src,source)
                if style=='furniture' and src.type=='MESH' and 'ceiling' in src.name.lower():
                    status[cp]=True;cp.hide_render=True  # cutaway view must expose furniture
                if src.get('ProxyForIfcGlobalId'):
                    cp['ProxyForIfcGlobalId']=src['ProxyForIfcGlobalId']
                    cp['SceneManifestDisposition']='proxy'
            # Boolean cutters must share the same transformed coordinate frame.
            for src,cp in mapping.items():
                for mod in cp.modifiers:
                    if mod.type=='BOOLEAN' and mod.object in mapping:mod.object=mapping[mod.object]
            copies[key]=mapping;hidden[key]=status
    # Manifest membership is a visibility promise, not just a link promise.
    # If an active include/proxy product would be hidden in every linked view,
    # expose one deterministic representative while preserving source flags.
    for style,scene_name in [('schematic','01 House - schematic'),('furniture','02 House - furniture')]:
        decisions=manifest_decisions[scene_name]
        grouped={}
        for (copy_style,room),mapping in copies.items():
            if copy_style!=style:continue
            for src,cp in mapping.items():
                gid=source_gid(src) or cp.get('ProxyForIfcGlobalId')
                if gid and gid in decisions and decisions[gid]['disposition'] in ('include','proxy'):
                    grouped.setdefault(gid,[]).append((room,src,cp))
        for gid,representations in grouped.items():
            if retired(representations[0][1]):continue
            if all(hidden[(style,room)][cp] for room,src,cp in representations):
                room,src,cp=sorted(representations,key=lambda row:(ensure_source_key(row[1]),row[1].name))[0]
                hidden[(style,room)][cp]=False
                cp.hide_viewport=False
                cp.hide_render=False
    summary=[]
    for title,style,rooms in SCENES:
        scene=bpy.data.scenes.get(title) or bpy.data.scenes.new(title)
        scene.world=sources['overview'].world
        for col in list(scene.collection.children):
            if col.name.startswith('VIEW | '):scene.collection.children.unlink(col)
        for room in rooms:scene.collection.children.link(root_col[(style,room)])
        scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
        scene['ViewPurpose']='Expose detailed service nodes with wire envelopes' if style=='schematic' else 'Approximate furniture and equipment arrangement'
        scene['AuthoritativeModel']='models/house.ifc; active per-scene manifest; stable SourceKey references'
        scene['UpdatePolicy']='Refresh from active manifest and keyed authoring sources; fail before save on missing or unexpected IFC products'
        scene['DatumNote']='Room project elevations follow saved IFC coordination frames; local rough-screed heights unchanged'
        bpy.context.window.scene=scene
        layer=scene.view_layers[0]
        for room in rooms:
            key=(style,room)
            for cp,state in hidden[key].items():cp.hide_set(state,view_layer=layer)
            parent=layer.layer_collection.children[root_col[key].name]
            # Furniture stays clean; schematic dimensions remain accessible in Notes.
            parent.children[categories[key]['Services'].name].exclude=False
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
        'coordinate_frame_instances':{f'{style}:{room}':counts for (style,room),counts in frame_counts.items()},
        'sync':'linked geometry/materials and source transform constraints; rebuild after source replacement/new objects',
        'no_new_equipment_or_dimensions':True}
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    add_schematic_outlines(project,save=False,report_path=report_path)
    add_furniture_wall_bodies(project,report_path=report_path)
    install_scene_cameras(project,save=False,report_path=report_path)
    import house_material_presentation
    house_material_presentation.apply(project,report_path=report_path.parent/'house_material_presentation.json')
    import house_viewport_performance
    house_viewport_performance.apply(project,report_path=report_path.parent/'house_viewport_performance.json')
    # Assign stable identities to all derived display objects created by the
    # presentation passes, including contours, proxy caches, walls and cameras.
    for view_object in bpy.data.objects:
        if not any(c.name.startswith('VIEW | ') for c in view_object.users_collection):continue
        if view_object.get('SourceKey'):continue
        source_name=view_object.get('SceneViewSource')
        source=bpy.data.objects.get(source_name) if source_name else None
        if source:
            key=ensure_source_key(source)
            view_object['SourceKey']=key;view_object['SceneViewSourceKey']=key
        elif view_object.get('SourceIfcGlobalId'):
            view_object['SourceKey']='derived:ifc:'+str(view_object['SourceIfcGlobalId'])+':'+view_object.name
        elif view_object.parent and view_object.parent.get('SourceKey'):
            view_object['SourceKey']='derived:'+str(view_object.parent['SourceKey'])+':'+view_object.name
        else:
            view_object['SourceKey']='view:'+view_object.name
    if bpy.data.collections.get('Bathroom tile layout'):
        bpy.data.scenes['02 House - furniture'].display.shading.color_type='MATERIAL'
    bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
    bpy.context.preferences.filepaths.save_version=0
    if temporary_sources:
        two_scene_workspace.remove_scenes(project,temporary_sources,save=False,
            workspace_report_path=workspace_report_path,
            scene_views_report_path=report_path)
    coverage=[]
    for title,style,_rooms in SCENES:
        coverage.append(validate_scene(bpy.data.scenes[title],style,manifest_decisions[title]))
    result['manifest_state']='ACTIVE'
    result['manifest_sha256']=hashlib.sha256((project/'exports/two_scene_manifest.json').read_bytes()).hexdigest()
    result['scene_manifest_coverage']=coverage
    result['in_memory_non_view_objects_with_stable_keys_before_save']=sum(1 for o in bpy.data.objects if not o.get('SceneViewSource') and not o.get('SceneViewRoot') and o.get('SourceKey'))
    result['view_objects_without_stable_keys']=sum(1 for o in bpy.data.objects if any(c.name.startswith('VIEW | ') for c in o.users_collection) and not o.get('SourceKey'))
    assert result['view_objects_without_stable_keys']==0
    report=json.loads(report_path.read_text(encoding='utf-8'))
    report.update({k:v for k,v in result.items() if k!='scenes'})
    report_path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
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
        if any(word in str(tile.get('Status','')).lower() for word in ('superseded','retired','obsolete')):continue
        if not tile.get('Nominal size mm'):continue
        name='VIEW schematic Bathroom | '+tile.name
        view=bpy.data.objects.get(name)
        if view is None:
            view=tile.copy();view.name=name;target.objects.link(view)
            view.parent=bpy.data.objects['VIEW frame | schematic | Bathroom']
            view.matrix_parent_inverse=Matrix.Identity(4)
        elif target not in view.users_collection:
            target.objects.link(view)
            for old in list(view.users_collection):
                if old!=target:old.objects.unlink(view)
        # Geometry generators replace source meshes; refresh the linked schematic instance.
        view.data=tile.data
        follow=next((c for c in view.constraints if c.type=='COPY_TRANSFORMS'),None)
        if follow is None:follow=view.constraints.new('COPY_TRANSFORMS')
        follow.name='Follow authoritative source transform'
        follow.target=tile;follow.target_space='WORLD';follow.owner_space='LOCAL'
        view['SceneViewSource']=tile.name
        key=ensure_source_key(tile)
        view['SceneViewSourceKey']=key;view['SourceKey']=key
        view['SceneViewStyle']='schematic';view['SceneViewRoom']='Bathroom'
        view.display_type='WIRE'


def add_schematic_outlines(project,*,save=True,report_path=None):
    """Render-visible contours; Blender's WIRE display depends on overlays."""
    project=Path(project)
    group_schematic_tile_layout()
    for o in list(bpy.data.objects):
        if o.get('SchematicContour'):bpy.data.objects.remove(o,do_unlink=True)
    material=bpy.data.materials.get('Schematic view contours') or bpy.data.materials.new('Schematic view contours')
    material.diffuse_color=(.16,.18,.19,1)
    tile_material=bpy.data.materials.get('Schematic tile joint outlines') or bpy.data.materials.new('Schematic tile joint outlines')
    tile_material.diffuse_color=(.035,.035,.035,1)
    count=0
    for cp in list(bpy.data.objects):
        if cp.get('SceneViewStyle')!='schematic' or cp.type!='MESH':continue
        if not cp.get('SceneViewSource'):continue
        src=bpy.data.objects[cp['SceneViewSource']]
        col=next((c for c in cp.users_collection if c.name.startswith('VIEW | ')),None)
        if col is None:continue
        is_tile_contour=src.name.startswith('Bathroom tile | ')
        data=bpy.data.curves.new(cp.name+' contour','CURVE')
        data.dimensions='3D'
        data.bevel_depth=.0015 if is_tile_contour else .0005
        data.bevel_resolution=0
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
        data.materials.append(tile_material if is_tile_contour else material)
        obj=bpy.data.objects.new(cp.name+' contour',data);col.objects.link(obj)
        obj.parent=cp;obj.matrix_parent_inverse=Matrix.Identity(4);obj.matrix_basis=Matrix.Identity(4)
        obj['SchematicContour']=True;obj['SceneViewRoot']=True
        obj['SourceKey']='derived:'+str(ensure_source_key(cp))+':schematic-contour'
        obj['SceneViewSourceKey']=ensure_source_key(cp)
        obj['Purpose']='Derived view outline only; authoritative geometry is the linked parent'
        obj.hide_render=cp.hide_render;obj.hide_viewport=cp.hide_viewport;obj.show_in_front=False
        for title,style,rooms in SCENES:
            if style!='schematic' or cp.get('SceneViewRoom') not in rooms:continue
            scene=bpy.data.scenes[title]
            if obj.name in scene.view_layers[0].objects and cp.name in scene.view_layers[0].objects:
                obj.hide_set(cp.hide_get(view_layer=scene.view_layers[0]),view_layer=scene.view_layers[0])
        count+=1
    report_path=Path(report_path) if report_path else project/'exports/house_scene_views.json'
    report=json.loads(report_path.read_text());report['derived_schematic_contours']=count
    for row in report['scenes']:row['objects']=len(bpy.data.scenes[row['scene']].objects)
    report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return count


def install_scene_cameras(project,*,save=True,report_path=None):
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
        camera['SourceKey']='derived:camera:'+title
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
    f=Path(report_path) if report_path else project/'exports/house_scene_views.json';report=json.loads(f.read_text())
    report['per_scene_cameras']=True
    for row in report['scenes']:row['objects']=len(bpy.data.scenes[row['scene']].objects)
    f.write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.preferences.filepaths.save_version=0
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))


def add_furniture_wall_bodies(project,*,report_path=None):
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
        if guid:
            o['SourceIfcGlobalId']=guid;o['SourceKey']='derived:ifc:'+guid+':furniture-wall-body:'+name.rsplit('|',1)[-1].strip()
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
    path=Path(report_path) if report_path else project/'exports/house_scene_views.json';r=json.loads(path.read_text());r['furniture_wall_bodies']='derived from current IFC B/C and measured A surfaces; source objects unchanged'
    for row in r['scenes']:row['objects']=len(bpy.data.scenes[row['scene']].objects)
    path.write_text(json.dumps(r,indent=2),encoding='utf-8')
