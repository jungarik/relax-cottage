"""Rebuild bathroom manifold branches as single continuous IFC pipe segments.

The seven supply paths retain their own IfcPipeSegment identity. Local tail pipe
products are retired after their geometry is incorporated into the manifold-to-
terminal run. Outlet fittings and the WC tee remain separate products.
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
from math import acos, tan, ceil, cos
import bpy
import ifcopenshell
import ifcopenshell.validate
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from ifcopenshell.api import geometry, pset, root, spatial, system
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from bathroom_manifold_routes import shell
from room_coordination import bathroom_offset

RADIUS=.048
BRANCHES=(
 ('cold washer','cold',1,'PEX16 cold supply · axis 7 mm into rough wall',
  'Washer PEX wall elbow - REHAU candidate','cold_supply_inlet',None,.42),
 ('cold basin and existing WC tee','cold',3,'Basin cold · PEX16 proposed descent',
  'Bathroom basin cold tee to toilet - proposed','basin_supply_inlet',None,1.19),
 ('cold hygiene shower','cold',5,'Hygiene cold · PEX16 descent to XPS',
  'Bathroom hygiene shower cold wall outlet - candidate','cold_supply_inlet',2.470,.72),
 ('cold main shower','cold',7,'Shower cold · PEX16 descent to XPS',
  'Bathroom shower cold wall outlet - candidate','cold_supply_inlet',2.830,.42),
 ('hot basin','hot',2,'Basin hot · PEX16 proposed descent',
  'Bathroom basin hot PEX wall elbow - candidate','hot_supply_inlet',None,1.13),
 ('hot hygiene shower','hot',4,'Hygiene hot · PEX16 descent to XPS',
  'Bathroom hygiene shower hot wall outlet - candidate','hot_supply_inlet',2.525,.86),
 ('hot main shower','hot',6,'Shower hot · PEX16 descent to XPS',
  'Bathroom shower hot wall outlet - candidate','hot_supply_inlet',2.890,.54),
)

def rounded_bends(points):
    p=[Vector(v) for v in points]
    before=[0.0]*len(p);arcs={}
    for i,(a,b,c) in enumerate(zip(p,p[1:],p[2:]),1):
        u=(b-a).normalized();v=(c-b).normalized()
        angle=acos(max(-1,min(1,u.dot(v))))
        if angle<1e-5:continue
        distance=RADIUS*tan(angle/2)
        before[i]=distance
        begin=b-u*distance
        center=begin+RADIUS*(v-u*cos(angle)).normalized()
        axis=u.cross(v).normalized()
        steps=max(8,ceil(angle/.08))
        arcs[i]=[center+Quaternion(axis,angle*k/steps)@(begin-center) for k in range(steps+1)]
    for i,(a,b) in enumerate(zip(p,p[1:])):
        assert (b-a).length+1e-6>=before[i]+before[i+1],(tuple(a),tuple(b),before[i]+before[i+1])
    result=[p[0]]
    for i in range(1,len(p)-1):result.extend(arcs.get(i,[p[i]]))
    result.append(p[-1])
    unique=[result[0]]
    for q in result[1:]:
        if (q-unique[-1]).length>1e-6:unique.append(q)
    return unique

def _port_for(element, suffix):
    for rel in element.IsNestedBy or []:
        for port in rel.RelatedObjects or []:
            if (port.Name or '').endswith(' / '+suffix):return port
    return None

def _port_point(port, offset):
    world=get_local_placement(port.ObjectPlacement)[:3,3]
    return Vector(world)*.001-offset

def _source_curve_points(obj):
    values=[]
    for spline in obj.data.splines:
        points=spline.points if spline.type=='POLY' else spline.bezier_points
        for point in points:
            co=point.co if spline.type=='POLY' else point.co
            values.append(obj.matrix_world @ (Vector(co[:3]) if spline.type=='POLY' else co))
    return values

def _plans(model, room, offset, check_collisions=True):
    """Resolve current valve ports, saved floor branches and outlet-tail paths."""
    from bathroom_manifold_screed_routes import CONFIG as old_config, plan as old_plan, bends
    objects=bpy.data.objects
    prior={row[0]:row for row in old_plan()} if all(objects.get(c[3]) for c in old_config) else {}
    result=[]
    for name,service,index,tail_name,terminal_name,terminal_key,approach,turn in BRANCHES:
        valve_obj=objects[f'Bathroom {service} potable-water manifold branch shutoff {index}']
        valve=model.by_guid(valve_obj['IFC GlobalId'])
        valve_port=_port_for(valve,'branch outlet')
        assert valve_port, f'Missing stable manifold branch port: {valve.Name}'
        start=_port_point(valve_port,offset)
        terminal=next(e for e in model.by_type('IfcProduct') if e.Name==terminal_name)
        terminal_port=_port_for(terminal,terminal_key)
        route_obj=objects[f'Bathroom manifold route · {name}']
        route_entity=model.by_guid(route_obj['IFC GlobalId'])
        route_pset=get_psets(route_entity).get('Bathroom_WaterRouteCoordination',{})
        if terminal_port and route_pset.get('TailPolylineBathroomLocalMm'):
            raw=route_pset['TailPolylineBathroomLocalMm'].split(';')
            saved=[Vector(tuple(float(v)/1000 for v in item.split(','))) for item in raw]
            end_port=_port_point(terminal_port,offset)
            terminal_end=end_port
            delta=end_port-saved[-1]
            tail=[p+delta for p in saved]
            floor_end=tail[0]
            if approach is not None:
                route_exit_x=start.x+(.035 if service=='hot' else -.035)
            else:route_exit_x=start.x
            level=.080;x,y,_=start;lane_y=.157 if service=='hot' else .075
            points=[start]
            if service=='hot':points.extend(((x,y,start.z-.042),(x,lane_y,start.z-.100)))
            points.append((x,lane_y,level))
            if approach is not None:
                points.extend(((route_exit_x,turn,level),(approach,turn,level),(approach,floor_end.y,level)))
            elif name=='cold washer':points.extend(((x,.255,level),(floor_end.x,.420,level)))
            elif service=='hot':points.extend(((x,1.19,level),(floor_end.x,1.79,level)))
            else:points.extend(((x,1.13,level),(floor_end.x,1.75,level)))
            points.extend(((floor_end.x,floor_end.y,level),floor_end))
            floor_centers=bends(points)
        else:
            assert name in prior, f'No saved tail geometry for {route_obj.name}'
            old_name,target,floor_end,floor_centers,tail,level=prior[name]
            tail=list(tail)
            if (tail[0]-floor_end).length>1e-6:
                assert (tail[-1]-floor_end).length<1e-6, f'Tail reference does not meet floor route: {name}'
                tail.reverse()
            terminal_end=tail[-1]
            if terminal_port:
                terminal_end=_port_point(terminal_port,offset)
                delta=terminal_end-tail[-1]
                tail=[p+delta for p in tail]
            else:
                # First migration: the existing tail centerline gives the outlet/tee endpoint.
                terminal_end=tail[-1]
        full=floor_centers+tail[1:]
        assert (full[0]-start).length<1e-5 and (full[-1]-terminal_end).length<1e-5
        result.append((name,service,index,tail_name,terminal,terminal_key,valve,valve_port,
                       start,floor_end,terminal_end,floor_centers,tail,full,level))
    # Check the entire continuous PEX16 runs, including the local rises, before authoring.
    if check_collisions:
        shapes={}
        for row in result:
            verts,faces=shell(row[13],.016)
            shapes[row[0]]=BVHTree.FromPolygons(verts,faces)
        names=list(shapes)
        collisions=[(a,b) for i,a in enumerate(names) for b in names[i+1:] if shapes[a].overlap(shapes[b])]
        assert not collisions, f'PEX16 continuous-branch intersections: {collisions}'
    return result

def _props(model, product, name, values):
    old=get_psets(product).get(name)
    pset_obj=model.by_id(old['id']) if old else pset.add_pset(model,product=product,name=name)
    pset.edit_pset(model,pset=pset_obj,properties=values)

def _rotation_matrix(axis):
    axis=Vector(axis).normalized()
    rot=axis.to_track_quat('Z','Y').to_matrix().to_4x4()
    return np.array(rot,dtype=float)

def _pose(point_world, axis):
    matrix=_rotation_matrix(axis)
    matrix[:3,3]=tuple(point_world)
    return matrix

def _write_mesh(model, product, vertices, faces, offset, context):
    if product.Representation:
        for old in list(product.Representation.Representations):
            geometry.unassign_representation(model,product=product,representation=old)
            geometry.remove_representation(model,representation=old)
    rep=geometry.add_mesh_representation(model,context=context,vertices=[vertices],faces=[faces])
    geometry.assign_representation(model,product=product,representation=rep)
    matrix=np.eye(4);matrix[:3,3]=tuple(offset)
    geometry.edit_object_placement(model,product=product,matrix=matrix,is_si=True)

def _write_outlet_from_authoring(model, product, offset, context):
    parts=[o for o in bpy.data.objects if o.type=='MESH' and o.get('IFC GlobalId')==product.GlobalId
           and not o.name.startswith('VIEW ')]
    assert parts, f'No Blender authoring geometry mapped to outlet {product.Name}'
    vertices=[];faces=[]
    for part in parts:
        vertices.append([tuple(part.matrix_world@v.co) for v in part.data.vertices])
        faces.append([tuple(poly.vertices) for poly in part.data.polygons])
    if product.Representation:
        for old in list(product.Representation.Representations):
            geometry.unassign_representation(model,product=product,representation=old)
            geometry.remove_representation(model,representation=old)
    rep=geometry.add_mesh_representation(model,context=context,vertices=vertices,faces=faces)
    geometry.assign_representation(model,product=product,representation=rep)
    matrix=np.eye(4);matrix[:3,3]=tuple(offset)
    geometry.edit_object_placement(model,product=product,matrix=matrix,is_si=True)

def _upsert_port(model, owner, key, point, offset, direction, orientation):
    port=_port_for(owner,key)
    if port is None:
        port=system.add_port(model,element=owner)
        port.Name=f'{owner.Name} / {key}'
    port.FlowDirection=direction
    port.SystemType='WATERSUPPLY'
    port.PredefinedType='PIPE'
    pose=_pose(Vector(point)+offset,orientation)
    geometry.edit_object_placement(model,product=port,matrix=pose,is_si=True)
    _props(model,port,'Bathroom_PortContract',{
        'PortKey':key,'OwnerGlobalId':owner.GlobalId,'Domain':'Water supply',
        'SystemType':'WATERSUPPLY; no IfcDistributionSystem assignment made',
        'FlowDirection':direction,'InterfaceNominalSize':'PEX16 route interface; fitting selection/engagement not verified',
        'ConnectionStatus':'Proposed geometric interface; verify selected fitting before installation',
        'PositionSource':'Existing authoring centerline endpoint, reconciled to bathroom coordination frame'})
    return port

def _disconnect_and_remove_tail(model, tail):
    ports=[]
    for rel in list(tail.IsNestedBy or []):
        ports.extend(list(rel.RelatedObjects or []))
    for port in ports:
        system.disconnect_port(model,port=port)
        system.unassign_port(model,element=tail,port=port)
        if port.ObjectPlacement and model.get_total_inverses(port.ObjectPlacement)==1:
            placement=port.ObjectPlacement;port.ObjectPlacement=None
            if model.get_total_inverses(placement)==0:
                ifcopenshell.util.element.remove_deep2(model,placement)
        model.remove(port)
    root.remove_product(model,product=tail)

def _remove_tail_objects(tail_object_name):
    obj=bpy.data.objects.get(tail_object_name)
    if obj is None:return
    linked=[o for o in bpy.data.objects if o.get('SceneViewSource')==obj.name]
    for item in linked:bpy.data.objects.remove(item,do_unlink=True)
    bpy.data.objects.remove(obj,do_unlink=True)

def _update_blender_pipe(source, vertices, faces, material=None):
    mesh=bpy.data.meshes.new(source.name+' · continuous manifold branch')
    mesh.from_pydata(vertices,[],faces);mesh.update()
    for oldmat in source.data.materials:mesh.materials.append(oldmat)
    if material and not mesh.materials:mesh.materials.append(material)
    source.data=mesh
    source.location=(0,0,0);source.rotation_euler=(0,0,0);source.scale=(1,1,1)
    for view in bpy.data.objects:
        if view.get('SceneViewSource')==source.name:
            view.data=mesh
            for con in view.constraints:
                if con.type=='COPY_TRANSFORMS':con.target=source

def _mutate(model, project, write_blender=True):
    path=Path(project)/'models/house.ifc'
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=Vector(bathroom_offset(room))
    context=get_context(model,'Model','Body','MODEL_VIEW')
    plans=_plans(model,room,offset)
    existing_relations=list(model.by_type('IfcRelConnectsPorts'))
    for row in plans:
        (name,service,index,tail_name,terminal,terminal_key,valve,valve_port,
         start,floor_end,end,floor_centers,tail_path,centers,level)=row
        route_obj=bpy.data.objects[f'Bathroom manifold route · {name}']
        route=model.by_guid(route_obj['IFC GlobalId'])
        route_ports=[]
        for rel in route.IsNestedBy or []:route_ports.extend(rel.RelatedObjects or [])
        route_start=next((p for p in route_ports if (p.Name or '').endswith(' / manifold end')),None)
        route_end=next((p for p in route_ports if (p.Name or '').endswith(' / fixture end')),None)
        assert route_start and route_end, f'Missing stable pipe ports on {route.Name}'
        route_data=get_psets(route).get('Bathroom_WaterRouteCoordination',{})
        tail_guid=route_data.get('ExistingTailGlobalId') or route_data.get('RetiredLocalTailGlobalId')
        tail=model.by_guid(tail_guid) if tail_guid else None
        tail_obj=bpy.data.objects.get(tail_name)
        existing_terminal_port=_port_for(terminal,terminal_key)
        if not existing_terminal_port:
            assert tail_obj is not None and tail is not None, f'No terminal reference for {route.Name}'
        tangent=(centers[-1]-centers[-2]).normalized()
        vertices,faces=shell(centers,.016)
        _write_mesh(model,route,vertices,faces,offset,context)
        _update_blender_pipe(route_obj,vertices,faces)
        route_obj['TailPolylineBathroomLocalMm']=';'.join(
            ','.join(f'{v*1000:.3f}' for v in p) for p in tail_path)
        route_start.FlowDirection='SINK';route_start.SystemType='WATERSUPPLY';route_start.PredefinedType='PIPE'
        route_end.FlowDirection='SOURCE';route_end.SystemType='WATERSUPPLY';route_end.PredefinedType='PIPE'
        geometry.edit_object_placement(model,product=route_start,matrix=_pose(Vector(start)+offset,-(centers[1]-centers[0])),is_si=True)
        geometry.edit_object_placement(model,product=route_end,matrix=_pose(Vector(end)+offset,tangent),is_si=True)
        _write_outlet_from_authoring(model,terminal,offset,context)
        terminal_port=_upsert_port(model,terminal,terminal_key,end,offset,'SINK',-tangent)
        # The previous local tail is no longer a separate pipe product.
        if tail is not None:
            for rel in list(model.by_type('IfcRelConnectsElements')):
                if rel.RelatingElement==tail or rel.RelatedElement==tail:model.remove(rel)
            # Transfer design metadata from the retired segment to the continuous branch product.
            for pset_name,values in get_psets(tail).items():
                if pset_name=='Bathroom_WaterRouteCoordination':continue
                props={k:v for k,v in values.items() if k!='id'}
                if props:_props(model,route,pset_name,props)
            _disconnect_and_remove_tail(model,tail)
            _remove_tail_objects(tail_name)
        # Replace any former branch-to-tail relation with a direct manifold-to-terminal port link.
        if route_end.ConnectedTo or route_end.ConnectedFrom:
            system.disconnect_port(model,port=route_end)
        if terminal_port.ConnectedTo or terminal_port.ConnectedFrom:
            system.disconnect_port(model,port=terminal_port)
        system.connect_port(model,port1=route_end,port2=terminal_port,direction='SOURCE')
        # Keep the manifold branch connection and update its endpoint placement from the live valve.
        geometry.edit_object_placement(model,product=valve_port,
             matrix=_pose(Vector(start)+offset,(centers[1]-centers[0])),is_si=True)
        if not (route_start.ConnectedTo or route_start.ConnectedFrom):
            system.connect_port(model,port1=valve_port,port2=route_start,direction='SOURCE')
        values={
          'Service':service,'Material':'PEX','OutsideDiameterMm':16,
          'ManifoldOutletIndex':index,'ManifoldValveGlobalId':valve.GlobalId,
          'TerminalGlobalId':terminal.GlobalId,'TerminalPortKey':terminal_key,
          'TerminalPortCoordinatesBathroomLocalMm':';'.join(f'{v*1000:.1f}' for v in end),
          'StartPortCoordinatesBathroomLocalMm':';'.join(f'{v*1000:.1f}' for v in start),
          'FloorAxisAboveRoughScreedMm':round(level*1000),
          'AssumedProtectiveEnvelopeODMm':25,'MinimumAxisBendRadiusMm':48,
          'FloorCrossings':False,'ContinuousPipeProduct':True,
          'SystemMembershipStatus':'Unassigned; branch service hot/cold is recorded, no IfcDistributionSystem inferred',
          'PhysicalConnectionStatus':'IfcRelConnectsPorts connects manifold branch port to terminal port; fitting interface remains candidate',
          'RetiredLocalTailGlobalId':tail_guid or route_data.get('RetiredLocalTailGlobalId'),
          'TailPolylineBathroomLocalMm':';'.join(','.join(f'{v*1000:.3f}' for v in p) for p in tail_path),
          'RouteRevision':'Continuous manifold-to-terminal branch',
          'Status':'Coordination geometry; rated bend brackets, fit, protection and cover to verify'}
        _props(model,route,'Bathroom_WaterRouteCoordination',values)
        _props(model,route,'Bathroom_RouteDependency',{
          'StartOwnerGlobalId':valve.GlobalId,'StartPortKey':valve_port.Name.split(' / ')[-1],
          'EndOwnerGlobalId':terminal.GlobalId,'EndPortKey':terminal_key,
          'GeometryDependencyGlobalIds':valve.GlobalId+';'+terminal.GlobalId,
          'GeometryDependencyNames':valve.Name+';'+terminal.Name,
          'GeometryDependencyType':'Continuous pipe path derived from stable manifold and terminal ports',
          'SystemMembershipStatus':'Unassigned; service is identified as hot/cold only',
          'PhysicalConnectionStatus':'Confirmed for this modeled layout by direct IfcRelConnectsPorts; terminal hardware remains candidate',
          'Provenance':'Existing route layout and tail endpoint reconciled to current Blender terminal geometry'})
        _props(model,route,'Bathroom_PortContract',{
          'StartOwnerGlobalId':valve.GlobalId,'StartPortKey':valve_port.Name.split(' / ')[-1],
          'EndOwnerGlobalId':terminal.GlobalId,'EndPortKey':terminal_key,
          'StartDomain':'water supply','EndDomain':'water supply',
          'FlowDirection':'manifold SOURCE → pipe → outlet/tee SINK',
          'NominalInterface':'PEX16 route; terminal fitting candidate and engagement unverified',
          'ConnectionStatus':'Geometric port coincidence; fitting selection/installation detail pending'})
        # Store route color and source identity on the matching authoring product.
        route_obj['TerminalGlobalId']=terminal.GlobalId
        route_obj['TerminalPortKey']=terminal_key
    # Keep the toilet water record attached to the continuous basin supply-to-tee pipe.
    cold_tee=next((r for r in plans if r[0]=='cold basin and existing WC tee'),None)
    if cold_tee:
        room_pset=get_psets(room).get('Bathroom_ToiletWaterConnection')
        if room_pset:
            group=model.by_id(room_pset['id'])
            pset.edit_pset(model,pset=group,properties={'SourcePipeGlobalId':model.by_guid(
                bpy.data.objects['Bathroom manifold route · cold basin and existing WC tee']['IFC GlobalId']).GlobalId,
                'TeeGlobalId':cold_tee[4].GlobalId,
                'SupplyRouteStatus':'continuous manifold-to-tee IfcPipeSegment; tee remains independent'})
    return {'branches':len(plans),'terminal_ids':[r[4].GlobalId for r in plans]}

def apply(project, reload_in_bonsai=True):
    project=Path(project);path=project/'models/house.ifc'
    from bonsai.bim.ifc import IfcStore
    live=IfcStore.file
    live_path=Path(IfcStore.path).resolve() if IfcStore.path else None
    use_live=bool(live and live_path==path.resolve())
    if use_live:
        model=live
        class Transaction:
            transaction_key=''
        tx=Transaction()
        IfcStore.begin_transaction(tx)
        model.begin_transaction()
        try:
            result=_mutate(model,project)
            model.end_transaction()
            IfcStore.add_transaction_operation(tx,
                rollback=IfcStore.get_ifc_file_undo_callback('UNDO'),
                commit=IfcStore.get_ifc_file_undo_callback('REDO'))
            IfcStore.end_transaction(tx)
            try:
                import bonsai.tool as tool
                for obj in bpy.data.objects:
                    gid=obj.get('IFC GlobalId')
                    if gid and model.by_guid(gid):tool.Ifc.link(model.by_guid(gid),obj)
                tool.Blender.get_bim_props().is_dirty=True
            except Exception as exc:print('Bonsai object-map sync warning:',exc)
            bpy.ops.bim.save_project(filepath=str(path))
        except Exception:
            try:model.discard_transaction()
            except Exception:pass
            try:IfcStore.end_transaction(tx)
            except Exception:pass
            raise
    else:
        model=ifcopenshell.open(str(path))
        result=_mutate(model,project)
        logger=ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(model,logger)
        if logger.statements:
            raise RuntimeError('IFC validation failed; not writing: '+str(logger.statements[:5]))
        tmp=path.with_suffix('.ifc.tmp');model.write(str(tmp))
        checked=ifcopenshell.open(str(tmp))
        logger2=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(checked,logger2)
        if logger2.statements:
            tmp.unlink(missing_ok=True)
            raise RuntimeError('Reopened IFC validation failed; not replacing source: '+str(logger2.statements[:5]))
        tmp.replace(path)
    # Synchronize derived views only after authoritative IFC and source objects agree.
    import sys,importlib
    scripts=str(project/'scripts')
    if scripts not in sys.path:sys.path.insert(0,scripts)
    import house_scene_views;importlib.reload(house_scene_views)
    result['scene_refresh']=house_scene_views.build(project)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    if not use_live and reload_in_bonsai:
        # Reopen the just-written IFC in Bonsai so its session is based on the authoritative file.
        bpy.ops.bim.load_project(filepath=str(path),should_start_fresh_session=True,
                                 skip_autosave_recovery=True,skip_recent=True)
    return result
