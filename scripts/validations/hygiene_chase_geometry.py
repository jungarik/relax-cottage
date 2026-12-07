"""Recess geometry for hygiene supplies, separate from water equipment generation."""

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

import bpy
import numpy as np
from mathutils import Vector
from ifcopenshell.api import root, geometry, pset
from ifcopenshell.util.element import get_psets


def build(model, partition, scene, x, centers, top_z, bottom_z, offset, context, prefix='Hygiene', inward=1, route_plan=None):
    collection=bpy.data.collections.get(prefix+' supply recess cutters - proposed')
    if collection is None:
        collection=bpy.data.collections.new(prefix+' supply recess cutters - proposed')
        scene.collection.children.link(collection)
    # Retain uncut base meshes. Replace only our modifiers and cutters on refresh.
    targets=[scene.objects['Rough shower partition']]
    targets += [o for o in scene.objects if o.name.startswith('AAC P')]
    previous_targets=set()
    for obj in targets:
        for mod in list(obj.modifiers):
            if mod.name.startswith(prefix+' recess ·'):
                previous_targets.add(obj.name)
                obj.modifiers.remove(mod)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    from pex_convergence_geometry import buffer_polygon
    def rectangle(ya,yb,za,zb):return [(yb,zb),(yb,za),(ya,za),(ya,zb)]
    entries=[]
    for service,yy in centers.items():
        polygon=buffer_polygon(route_plan['routes'][service]['arm']) if route_plan else rectangle(yy-.0175,yy+.0175,bottom_z,top_z-.040)
        entries.append((prefix+' '+service+' pipe chase - proposed recess',service,
                        'convergence arm' if route_plan else 'pipe chase',.035,.025,polygon))
        entries.append((prefix+' '+service+' outlet pocket - proposed recess',service,'outlet pocket',.060,.030,
                        rectangle(yy-.030,yy+.030,top_z-.060,top_z+.020)))
    if route_plan:
        c=route_plan['common_center_y']
        entries.append((prefix+' shared pipe chase - proposed recess','hot_and_cold','shared pipe chase',.065,.025,
                        rectangle(c-.0325,c+.0325,bottom_z,route_plan['join_z']+.005)))
    reports=[]
    for name,service,kind,width,depth,polygon in entries:
            xa,xb=(x-.002,x+depth) if inward==1 else (x-depth,x+.002)
            ya,yb=min(p[0] for p in polygon),max(p[0] for p in polygon)
            za,zb=min(p[1] for p in polygon),max(p[1] for p in polygon)
            vertices=[(xx,yy,zz) for xx in (xa,xb) for yy,zz in polygon]
            n=len(polygon)
            faces=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]
            faces += [(i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n)]
            opening=next((o for o in model.by_type('IfcOpeningElement') if o.Name==name),None)
            if opening is None:
                opening=root.create_entity(model,ifc_class='IfcOpeningElement',name=name)
                model.create_entity('IfcRelVoidsElement',GlobalId=__import__('ifcopenshell').guid.new(),
                    RelatingBuildingElement=partition,RelatedOpeningElement=opening)
            opening.PredefinedType='RECESS'
            if opening.Representation:
                for rep in list(opening.Representation.Representations):
                    geometry.unassign_representation(model,product=opening,representation=rep)
                    geometry.remove_representation(model,representation=rep)
            coords=[tuple(Vector(v)+offset) for v in vertices]
            rep=geometry.add_mesh_representation(model,context=context,vertices=[coords],faces=[faces])
            geometry.assign_representation(model,product=opening,representation=rep)
            geometry.edit_object_placement(model,product=opening,matrix=np.eye(4),is_si=True)
            old=get_psets(opening).get(prefix+'RecessProposal')
            props=model.by_id(old['id']) if old else pset.add_pset(model,product=opening,name=prefix+'RecessProposal')
            pset.edit_pset(model,pset=props,properties={
                'Service':service,'Kind':kind,'WidthMm':round(width*1000),
                'EnvelopeWidthMm':round((yb-ya)*1000,3),
                'DepthFromRoughFaceMm':round(depth*1000),
                'BottomAboveRoughScreedMm':round(za*1000,3),
                'TopAboveRoughScreedMm':round(zb*1000,3),
                'Status':'user_requested_model_recess; dimensions_candidate_based',
                'StructuralStatus':'AAC_system_and_opposite_face_coordination_pending',
                'XPSCut':False,'PipeProtectionAllowanceODMm':25})
            data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update()
            cutter=bpy.data.objects.new(name,data);collection.objects.link(cutter)
            cutter.display_type='WIRE';cutter.hide_render=True;cutter.hide_set(True)
            cutter['IFC GlobalId']=opening.GlobalId
            affected=[]
            for obj in targets:
                bb=[obj.matrix_world@Vector(v) for v in obj.bound_box]
                if all(max(v[i] for v in bb)>min(v[i] for v in map(Vector,vertices))+1e-7 and
                       min(v[i] for v in bb)<max(v[i] for v in map(Vector,vertices))-1e-7 for i in range(3)):
                    mod=obj.modifiers.new(prefix+' recess · '+service+' '+kind,'BOOLEAN')
                    mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
                    affected.append(obj.name)
            reports.append({'service':service,'kind':kind,'width_mm':round(width*1000),
                'depth_mm':round(depth*1000),'height_mm':round((zb-za)*1000,3),
                'opening_global_id':opening.GlobalId,'affected_preview_objects':affected})
    bpy.context.view_layer.update()
    depsgraph=bpy.context.evaluated_depsgraph_get()
    # IFC parent wall carries its four recesses; export cut geometry for decomposed blocks too.
    for obj in targets[1:]:
        if obj.name not in previous_targets and not any(m.name.startswith(prefix+' recess ·') for m in obj.modifiers):
            continue
        item=model.by_guid(obj['IFC GlobalId'])
        evaluated=obj.evaluated_get(depsgraph); mesh=evaluated.to_mesh()
        assert mesh.vertices and mesh.polygons,(obj.name,'empty cut block')
        coords=[tuple(obj.matrix_world@v.co+offset) for v in mesh.vertices]
        polygons=[tuple(p.vertices) for p in mesh.polygons]
        for old in list(item.Representation.Representations):
            geometry.unassign_representation(model,product=item,representation=old)
            geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=context,vertices=[coords],faces=[polygons])
        geometry.assign_representation(model,product=item,representation=rep)
        geometry.edit_object_placement(model,product=item,matrix=np.eye(4),is_si=True)
        evaluated.to_mesh_clear()
    return reports
