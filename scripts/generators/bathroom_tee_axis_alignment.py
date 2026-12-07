"""Align bathroom tee, sink outlet, cold branches and their proposed wall chase."""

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
import bpy, ifcopenshell, ifcopenshell.validate, numpy as np
from math import acos, cos, sin
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from ifcopenshell.api import pset, system
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
import bathroom_water_branch_continuity as base
from bathroom_manifold_routes import shell
from room_coordination import bathroom_offset

TEE='Bathroom basin cold tee to toilet - proposed'
MANIFOLD='Bathroom manifold route · cold basin and existing WC tee'
SINK_PIPE='Bathroom basin cold PEX above toilet tee - proposed'
SINK_OUTLET='Bathroom basin cold PEX wall elbow - candidate'
WC_PIPE='Bathroom toilet PEX branch from basin cold tee - proposed'
WC_OUTLET='Bathroom toilet PEX wall elbow - candidate'

def _entity(model,name):
    return next(e for e in model.by_type('IfcProduct') if e.Name==name)

def _set_curve_points(obj,points):
    data=obj.data.copy();data.splines.clear()
    spline=data.splines.new('POLY');spline.points.add(len(points)-1)
    inv=obj.matrix_world.inverted()
    for p,v in zip(spline.points,points):p.co=(*(inv@Vector(v)),1)
    obj.data=data

def _world_curve(obj):
    sp=obj.data.splines[0]
    assert sp.type=='POLY'
    return [obj.matrix_world@Vector(p.co[:3]) for p in sp.points]

def _s_offset(start,end,radius=.128,steps=16):
    start,end=Vector(start),Vector(end);dx=end.x-start.x
    if abs(dx)<1e-7:return [start,end]
    theta=acos(1-abs(dx)/(2*radius))
    direction=1 if dx>0 else -1
    z0=end.z-2*radius*sin(theta)
    assert z0>start.z, 'Not enough vertical room for the proposed R128 transition'
    pts=[start,Vector((start.x,start.y,z0))]
    for i in range(1,steps+1):
        t=theta*i/steps
        pts.append(Vector((start.x+direction*radius*(1-cos(t)),start.y,z0+radius*sin(t))))
    xm=start.x+direction*radius*(1-cos(theta));zm=z0+radius*sin(theta)
    for i in range(1,steps+1):
        t=theta*i/steps
        pts.append(Vector((xm+direction*radius*(cos(theta-t)-cos(theta)),start.y,
                           zm+radius*(sin(theta)-sin(theta-t)))))
    pts[-1]=end.copy()
    return pts

def _mutate(model,project):
    root=Path(project);room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=Vector(bathroom_offset(room));ctx=get_context(model,'Model','Body','MODEL_VIEW')
    tee=_entity(model,TEE);manifold=_entity(model,MANIFOLD)
    sink_pipe=_entity(model,SINK_PIPE);sink_outlet=_entity(model,SINK_OUTLET)
    wc_pipe=_entity(model,WC_PIPE);wc_outlet=_entity(model,WC_OUTLET)
    sink_terminal=base._port_for(sink_outlet,'cold_supply_inlet')
    tee_upper=base._port_for(tee,'basin_upper_outlet')
    tee_supply=base._port_for(tee,'basin_supply_inlet')
    tee_wc=base._port_for(tee,'wc_branch_outlet')
    assert sink_terminal and tee_upper and tee_supply and tee_wc
    old_upper=base._port_point(tee_upper,offset);outlet_axis=base._port_point(sink_terminal,offset)
    delta=Vector((outlet_axis.x-old_upper.x,0,0))
    assert abs(outlet_axis.y-old_upper.y)<1e-6 and abs(outlet_axis.z-old_upper.z)>.1
    if delta.length>1e-7:
        # Move the tee as one separate physical product, keeping its identity.
        for obj in bpy.data.objects:
            if obj.get('IFC GlobalId')==tee.GlobalId and not obj.name.startswith('VIEW ') and obj.type=='MESH':
                mat=obj.matrix_world.copy();mat.translation+=delta;obj.matrix_world=mat
    wtee=base._write_outlet_from_authoring(model,tee,offset,ctx)
    # Move the tee's three stable interfaces with the product.
    old_supply_point=base._port_point(tee_supply,offset)
    upper_point=base._port_point(tee_upper,offset)+delta
    # Keep the tee's lower supply inlet on the same vertical bore axis as its upper outlet.
    supply_point=Vector((upper_point.x,upper_point.y,old_supply_point.z))
    wc_point=base._port_point(tee_wc,offset)+delta
    for port,point,axis in ((tee_supply,supply_point,(0,0,-1)),
                            (tee_upper,upper_point,(0,0,1)),
                            (tee_wc,wc_point,(1,0,0))):
        base.geometry.edit_object_placement(model,product=port,
             matrix=base._pose(point+offset,axis),is_si=True)

    # The manifold-to-tee run stays in the existing shaft, then offsets into the aligned tee pocket.
    route_obj=bpy.data.objects[MANIFOLD];route=manifold
    route_end=base._port_for(route,'fixture end')
    assert route_end
    floor_start=Vector((1.316,2.146,.180))
    supply_tail=_s_offset(floor_start,supply_point,radius=.128)
    route_data=get_psets(route).get('Bathroom_WaterRouteCoordination',{})
    old_tail=route_data.get('TailPolylineBathroomLocalMm')
    assert old_tail,'Continuous manifold branch must have a stable tail path'
    route_data['TailPolylineBathroomLocalMm']=';'.join(
        ','.join(f'{q*1000:.3f}' for q in v) for v in supply_tail)
    _props=base._props
    _props(model,route,'Bathroom_WaterRouteCoordination',{k:v for k,v in route_data.items() if k!='id'})
    route_obj['TailPolylineBathroomLocalMm']=route_data['TailPolylineBathroomLocalMm']
    # Refresh all route plans as a collision preflight, then author only the affected branch.
    plans=base._plans(model,room,offset,check_collisions=False)
    row=next(r for r in plans if r[0]=='cold basin and existing WC tee')
    tv,tf=shell(row[13],.016);target_bvh=BVHTree.FromPolygons(tv,tf)
    unaffected=[]
    for other in plans:
        if other[0]==row[0]:continue
        ov,of=shell(other[13],.016)
        if target_bvh.overlap(BVHTree.FromPolygons(ov,of)):unaffected.append(other[0])
    assert not unaffected,'Updated manifold branch intersects unaffected routes: '+str(unaffected)
    verts,faces=tv,tf
    base._write_mesh(model,route,verts,faces,offset,ctx)
    base._update_blender_pipe(route_obj,verts,faces)
    tangent=(row[13][-1]-row[13][-2]).normalized()
    base.geometry.edit_object_placement(model,product=route_end,
        matrix=base._pose(row[10]+offset,tangent),is_si=True)
    vals=get_psets(route).get('Bathroom_WaterRouteCoordination',{})
    vals.update({'TerminalPortCoordinatesBathroomLocalMm':';'.join(f'{v*1000:.1f}' for v in row[10]),
                 'TailPolylineBathroomLocalMm':route_data['TailPolylineBathroomLocalMm'],
                 'RouteRevision':'Tee moved onto basin outlet axis; shaft expansion and branch regenerated'})
    _props(model,route,'Bathroom_WaterRouteCoordination',vals)
    _props(model,route,'Bathroom_RouteDependency',{
        'StartOwnerGlobalId':_entity(model,'Bathroom cold potable-water manifold branch shutoff 3').GlobalId,
        'StartPortKey':'branch outlet','EndOwnerGlobalId':tee.GlobalId,'EndPortKey':'basin_supply_inlet',
        'GeometryDependencyGlobalIds':_entity(model,'Bathroom cold potable-water manifold branch shutoff 3').GlobalId+';'+tee.GlobalId,
        'GeometryDependencyNames':'Bathroom cold potable-water manifold branch shutoff 3;'+tee.Name,
        'GeometryDependencyType':'Manifold branch rises vertically on the tee lower-inlet axis',
        'SystemMembershipStatus':'Unassigned; cold service recorded only',
        'PhysicalConnectionStatus':'Existing connected manifold and tee ports retained',
        'Provenance':'User-directed tee alignment and regenerated tail from stable ports'})

    # Tee-to-sink branch is now straight and vertical on the water outlet axis.
    sink_start=upper_point;sink_end=outlet_axis
    assert abs(sink_start.x-sink_end.x)<1e-6 and abs(sink_start.y-sink_end.y)<1e-6
    sink_obj=bpy.data.objects[SINK_PIPE]
    sink_points=[sink_start,sink_end]
    _set_curve_points(sink_obj,sink_points)
    sv,sf=shell(sink_points,.008)
    base._write_mesh(model,sink_pipe,sv,sf,offset,ctx)
    pipe_start=base._port_for(sink_pipe,'cold_sink_tee_inlet')
    pipe_end=base._port_for(sink_pipe,'cold_sink_outlet_end')
    assert pipe_start and pipe_end
    for port,point,axis in ((pipe_start,sink_start,(0,0,-1)),(tee_upper,sink_start,(0,0,1)),
                            (pipe_end,sink_end,(0,0,1)),(sink_terminal,sink_end,(0,0,-1))):
        base.geometry.edit_object_placement(model,product=port,
             matrix=base._pose(point+offset,axis),is_si=True)
    _props(model,sink_pipe,'Bathroom_RouteDependency',{
        'StartOwnerGlobalId':tee.GlobalId,'StartPortKey':'basin_upper_outlet',
        'EndOwnerGlobalId':sink_outlet.GlobalId,'EndPortKey':'cold_supply_inlet',
        'GeometryDependencyGlobalIds':tee.GlobalId+';'+sink_outlet.GlobalId,
        'GeometryDependencyNames':tee.Name+';'+sink_outlet.Name,
        'GeometryDependencyType':'Straight cold-water pipe follows the common vertical axis through tee and sink outlet',
        'SystemMembershipStatus':'Unassigned; cold service recorded only',
        'PhysicalConnectionStatus':'IfcRelConnectsPorts at both ends; candidate fitting interfaces remain subject to product verification',
        'RouteGeometryStatus':'Straight vertical centerline aligned to tee upper outlet and wall outlet',
        'ProposedBendRadiusMm':None,'BendRadiusBasis':'No bend on this aligned vertical segment',
        'Provenance':'User-directed common-axis alignment'})
    _props(model,tee,'ToiletWaterProposal',{
        'AxisAlignedWithGlobalId':sink_outlet.GlobalId,'AxisCoordinateBathroomLocalXmm':round(sink_end.x*1000,3),
        'TeePocketStatus':'Expanded in the same vertical chase below and around the tee'})
    
    # Keep the toilet installation branch connected to the moved tee.
    wc_obj=bpy.data.objects[WC_PIPE]
    wc_points=_world_curve(wc_obj)
    wc_end=base._port_point(base._port_for(wc_outlet,'cold_supply_inlet'),offset)
    wc_start=Vector((wc_point.x,wc_point.y,wc_points[0].z))
    wc_points=[wc_start,wc_end]
    _set_curve_points(wc_obj,wc_points)
    wv,wf=shell(wc_points,.008);base._write_mesh(model,wc_pipe,wv,wf,offset,ctx)
    wc_in=base._port_for(wc_pipe,'tee_branch_inlet');wc_out=base._port_for(wc_pipe,'toilet_outlet_end')
    wc_term=base._port_for(wc_outlet,'cold_supply_inlet')
    assert wc_in and wc_out and wc_term
    for port,point,axis in ((tee_wc,wc_start,(1,0,0)),(wc_in,wc_start,(-1,0,0)),
                            (wc_out,wc_end,(1,0,0)),(wc_term,wc_end,(-1,0,0))):
        base.geometry.edit_object_placement(model,product=port,
             matrix=base._pose(point+offset,axis),is_si=True)
    _props(model,wc_pipe,'Bathroom_RouteDependency',{
        'StartOwnerGlobalId':tee.GlobalId,'StartPortKey':'wc_branch_outlet',
        'EndOwnerGlobalId':wc_outlet.GlobalId,'EndPortKey':'cold_supply_inlet',
        'GeometryDependencyGlobalIds':tee.GlobalId+';'+wc_outlet.GlobalId,
        'GeometryDependencyNames':tee.Name+';'+wc_outlet.Name,
        'GeometryDependencyType':'Toilet installation cold branch regenerated from moved tee port to fixed outlet port',
        'SystemMembershipStatus':'Unassigned; cold service recorded only',
        'PhysicalConnectionStatus':'IfcRelConnectsPorts at both ends; terminal remains candidate',
        'Provenance':'Tee moved by user-directed common-axis coordination'})
    
    # Rebuild IFC tee pocket and horizontal recess from current stable pipe/outlet geometry.
    import toilet_water_chase_geometry as chase
    from types import SimpleNamespace
    import importlib
    importlib.reload(chase)
    source=bpy.data.collections['SOURCE | Bathroom - rough survey']
    chase.build(model,SimpleNamespace(objects=bpy.data.objects,collection=source))
    return {'axis_x_mm':round(sink_end.x*1000,3),'tee_delta_x_mm':round(delta.x*1000,3),
            'sink_pipe_points_mm':[tuple(round(v*1000,1) for v in p) for p in sink_points],
            'tee_pocket':'60 x 80 x 30 mm coordination recess',
            'wc_branch_endpoints_mm':[tuple(round(v*1000,1) for v in p) for p in wc_points]}

def apply(project):
    project=Path(project);path=project/'models/house.ifc'
    from bonsai.bim.ifc import IfcStore
    live=IfcStore.file
    live_path=Path(IfcStore.path).resolve() if IfcStore.path else None
    use_live=bool(live and live_path==path.resolve())
    if use_live:
        model=live
        class Transaction: transaction_key=''
        tx=Transaction();IfcStore.begin_transaction(tx);model.begin_transaction()
        try:
            report=_mutate(model,project)
            log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log)
            if log.statements:raise RuntimeError('IFC validation failed: '+str(log.statements[:5]))
            model.end_transaction()
            IfcStore.add_transaction_operation(tx,
                rollback=IfcStore.get_ifc_file_undo_callback('UNDO'),
                commit=IfcStore.get_ifc_file_undo_callback('REDO'))
            IfcStore.end_transaction(tx)
            import bonsai.tool as tool
            for obj in bpy.data.objects:
                gid=obj.get('IFC GlobalId')
                if gid and model.by_guid(gid):tool.Ifc.link(model.by_guid(gid),obj)
            tool.Blender.get_bim_props().is_dirty=True
            bpy.ops.bim.save_project(filepath=str(path))
        except Exception:
            try:model.discard_transaction()
            except Exception:pass
            try:IfcStore.end_transaction(tx)
            except Exception:pass
            raise
    else:
        model=ifcopenshell.open(str(path));report=_mutate(model,project)
        log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log)
        if log.statements:raise RuntimeError('IFC validation failed: '+str(log.statements[:5]))
        tmp=path.with_suffix('.ifc.tmp');model.write(str(tmp))
        check=ifcopenshell.open(str(tmp));log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(check,log)
        if log.statements:
            tmp.unlink(missing_ok=True);raise RuntimeError('Reopened IFC invalid: '+str(log.statements[:5]))
        tmp.replace(path)
    import house_scene_views,importlib
    importlib.reload(house_scene_views);report['scene_refresh']=house_scene_views.build(project)
    bpy.context.preferences.filepaths.save_version=0
    preview=project/'models/house_preview.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(preview))
    if not use_live:
        bpy.ops.bim.load_project(filepath=str(path),should_start_fresh_session=True,
                                 skip_autosave_recovery=True,skip_recent=True)
        assert IfcStore.file and Path(IfcStore.path).resolve()==path.resolve()
        bpy.ops.wm.open_mainfile(filepath=str(preview))
    return report
