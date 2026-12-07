"""Coordinate the two cold-water branches leaving the bathroom basin/WC tee.

Uses the saved Blender authoring curves/fittings as geometry sources and the live
Bonsai session when it is open for the same IFC file. The sink branch's small
offset at its wall elbow is modeled as a proposed R128 S-bend; pipe system and
final fitting engagement remain unselected.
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
from math import acos, cos, sin
import bpy
import ifcopenshell
import ifcopenshell.validate
from mathutils import Vector
from ifcopenshell.api import geometry, pset, system
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
from room_coordination import bathroom_offset
from bathroom_manifold_routes import shell
import bathroom_water_branch_continuity as base

TEE='Bathroom basin cold tee to toilet - proposed'
SINK_PIPE='Bathroom basin cold PEX above toilet tee - proposed'
SINK_OUTLET='Bathroom basin cold PEX wall elbow - candidate'
WC_PIPE='Bathroom toilet PEX branch from basin cold tee - proposed'
WC_OUTLET='Bathroom toilet PEX wall elbow - candidate'

def _entity(model,name):
    return next(e for e in model.by_type('IfcProduct') if e.Name==name)

def _set_pset(model, product, name, values):
    old=get_psets(product).get(name)
    group=model.by_id(old['id']) if old else pset.add_pset(model,product=product,name=name)
    pset.edit_pset(model,pset=group,properties=values)

def _link_elements(model, first, second):
    links=[r for r in model.by_type('IfcRelConnectsElements')
           if {r.RelatingElement,r.RelatedElement}=={first,second}]
    for rel in links:model.remove(rel)

def _poly_points(obj):
    assert obj.type=='CURVE' and len(obj.data.splines)==1
    spl=obj.data.splines[0]
    assert spl.type=='POLY'
    return [obj.matrix_world@Vector(p.co[:3]) for p in spl.points]

def _set_poly_points(obj, points):
    data=obj.data.copy()
    data.splines.clear()
    spline=data.splines.new('POLY')
    spline.points.add(len(points)-1)
    inverse=obj.matrix_world.inverted()
    for p,point in zip(spline.points,points):p.co=(*(inverse@point),1)
    obj.data=data

def _sink_offset_path(start,end,radius=.128,steps=12):
    # Two equal-radius, opposite-curvature arcs connect vertical axes with C1 tangency.
    dx=end.x-start.x
    assert abs(dx)<2*radius
    theta=acos(1-abs(dx)/(2*radius))
    sign=1 if dx>=0 else -1
    z0=end.z-2*radius*sin(theta)
    assert z0>start.z, 'Insufficient straight length for the proposed bend'
    pts=[Vector((start.x,start.y,z0))]
    for i in range(1,steps+1):
        t=theta*i/steps
        pts.append(Vector((start.x+sign*radius*(1-cos(t)),start.y,z0+radius*sin(t))))
    xm=start.x+sign*radius*(1-cos(theta))
    zm=z0+radius*sin(theta)
    for i in range(1,steps+1):
        t=theta*i/steps
        pts.append(Vector((xm+sign*radius*(cos(theta-t)-cos(theta)),start.y,
                           zm+radius*(sin(theta)-sin(theta-t)))))
    pts[-1]=end.copy()
    return [start.copy()]+pts

def _mutate(model, project):
    root=Path(project)
    room=next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset=Vector(bathroom_offset(room))
    ctx=get_context(model,'Model','Body','MODEL_VIEW')
    tee=_entity(model,TEE); sink_pipe=_entity(model,SINK_PIPE); sink_outlet=_entity(model,SINK_OUTLET)
    wc_pipe=_entity(model,WC_PIPE); wc_outlet=_entity(model,WC_OUTLET)

    # Sink branch: align curve to the center of the illustrative wall-elbow inlet.
    sink_obj=bpy.data.objects[SINK_PIPE]
    sink_pts=_poly_points(sink_obj)
    assert (sink_pts[0]-Vector((1.295,2.146,.445))).length<1e-5
    sink_start=Vector((1.295,2.146,.445))
    sink_end=Vector((1.316,2.146,.668))
    sink_pts=_sink_offset_path(sink_start,sink_end)
    _set_poly_points(sink_obj,sink_pts)
    verts,faces=shell(sink_pts,.008)
    base._write_mesh(model,sink_pipe,verts,faces,offset,ctx)
    base._write_outlet_from_authoring(model,sink_outlet,offset,ctx)

    # Existing upper tee outlet port is stable and already linked to the sink pipe.
    tee_sink=base._port_for(tee,'basin_upper_outlet')
    pipe_sink_start=base._port_for(sink_pipe,'cold_sink_tee_inlet')
    assert tee_sink and pipe_sink_start
    base.geometry.edit_object_placement(model,product=tee_sink,
        matrix=base._pose(sink_start+offset,(0,0,1)),is_si=True)
    base.geometry.edit_object_placement(model,product=pipe_sink_start,
        matrix=base._pose(sink_start+offset,(0,0,-1)),is_si=True)
    pipe_sink_end=base._upsert_port(model,sink_pipe,'cold_sink_outlet_end',
        sink_end,offset,'SOURCE',(0,0,1))
    outlet_sink=base._upsert_port(model,sink_outlet,'cold_supply_inlet',
        sink_end,offset,'SINK',(0,0,-1))
    if pipe_sink_end.ConnectedTo or pipe_sink_end.ConnectedFrom:
        system.disconnect_port(model,port=pipe_sink_end)
    if outlet_sink.ConnectedTo or outlet_sink.ConnectedFrom:
        system.disconnect_port(model,port=outlet_sink)
    _link_elements(model,sink_pipe,sink_outlet)
    system.connect_port(model,port1=pipe_sink_end,port2=outlet_sink,direction='SOURCE')
    _set_pset(model,sink_pipe,'Bathroom_RouteDependency',{
        'StartOwnerGlobalId':tee.GlobalId,'StartPortKey':'basin_upper_outlet',
        'EndOwnerGlobalId':sink_outlet.GlobalId,'EndPortKey':'cold_supply_inlet',
        'GeometryDependencyGlobalIds':tee.GlobalId+';'+sink_outlet.GlobalId,
        'GeometryDependencyNames':tee.Name+';'+sink_outlet.Name,
        'GeometryDependencyType':'Cold basin pipe regenerated between stable tee and outlet ports',
        'SystemMembershipStatus':'Unassigned; cold service recorded, no IfcDistributionSystem inferred',
        'PhysicalConnectionStatus':'IfcRelConnectsPorts at both ends; outlet is candidate and actual fitting engagement remains unverified',
        'RouteGeometryStatus':'Proposed tangent S-bend to align the outlet axis',
        'ProposedBendRadiusMm':128,
        'BendRadiusBasis':'Illustrative reference for RAUTITAN flex 16 hand bend only; pipe system not selected',
        'Provenance':'Existing tee and outlet Blender source geometry plus user-directed coordination'
    })

    # Toilet installation branch: preserve its straight authoring centerline and connect both ends.
    wc_obj=bpy.data.objects[WC_PIPE]
    wc_pts=_poly_points(wc_obj)
    assert (wc_pts[0]-Vector((1.320,2.146,.420))).length<1e-5
    assert (wc_pts[-1]-Vector((1.722,2.146,.420))).length<1e-5
    v,f=shell(wc_pts,.008)
    base._write_mesh(model,wc_pipe,v,f,offset,ctx)
    base._write_outlet_from_authoring(model,wc_outlet,offset,ctx)
    tee_wc=base._upsert_port(model,tee,'wc_branch_outlet',wc_pts[0],offset,'SOURCE',(1,0,0))
    pipe_wc_start=base._upsert_port(model,wc_pipe,'tee_branch_inlet',wc_pts[0],offset,'SINK',(-1,0,0))
    pipe_wc_end=base._upsert_port(model,wc_pipe,'toilet_outlet_end',wc_pts[-1],offset,'SOURCE',(1,0,0))
    outlet_wc=base._upsert_port(model,wc_outlet,'cold_supply_inlet',wc_pts[-1],offset,'SINK',(-1,0,0))
    for port in (tee_wc,pipe_wc_start,pipe_wc_end,outlet_wc):
        for rel in list(port.ConnectedTo or [])+list(port.ConnectedFrom or []):
            system.disconnect_port(model,port=port)
    _link_elements(model,tee,wc_pipe)
    _link_elements(model,wc_pipe,wc_outlet)
    system.connect_port(model,port1=tee_wc,port2=pipe_wc_start,direction='SOURCE')
    system.connect_port(model,port1=pipe_wc_end,port2=outlet_wc,direction='SOURCE')
    _set_pset(model,wc_pipe,'Bathroom_RouteDependency',{
        'StartOwnerGlobalId':tee.GlobalId,'StartPortKey':'wc_branch_outlet',
        'EndOwnerGlobalId':wc_outlet.GlobalId,'EndPortKey':'cold_supply_inlet',
        'GeometryDependencyGlobalIds':tee.GlobalId+';'+wc_outlet.GlobalId,
        'GeometryDependencyNames':tee.Name+';'+wc_outlet.Name,
        'GeometryDependencyType':'Toilet installation supply regenerated between stable tee and outlet ports',
        'SystemMembershipStatus':'Unassigned; cold service recorded, no IfcDistributionSystem inferred',
        'PhysicalConnectionStatus':'IfcRelConnectsPorts at both ends; terminal assembly remains candidate',
        'Provenance':'Existing toilet branch Blender curve and outlet source meshes reconciled to IFC'
    })
    return {'sink_pipe':sink_pipe.GlobalId,'sink_outlet':sink_outlet.GlobalId,
            'toilet_pipe':wc_pipe.GlobalId,'toilet_outlet':wc_outlet.GlobalId}

def apply(project):
    """Use the axis-aware, dependency-preserving tee branch workflow."""
    import bathroom_tee_axis_alignment as workflow
    return workflow.apply(project)
