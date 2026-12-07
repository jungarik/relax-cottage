"""IFC wall recesses and stepped cutaway surface for the straight cistern branch."""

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


def refresh_solid_display(scene):
    """Shade recess surfaces without displaying the stepped wall's subdivision grid."""
    surface=scene.objects['Wall B - cutaway surface']
    # Retain this source mesh for regeneration and checks; its wire display exposes
    # full-wall grid lines introduced by the rectangular recess decomposition.
    try:surface.hide_set(True)
    except RuntimeError:pass  # source object may not belong to the active saved view layer
    surface.hide_render=True
    face=surface['ToiletRecessBaseBounds'][2]
    name='Toilet water recess backs and sides - display'
    previous=bpy.data.objects.get(name)
    if previous:bpy.data.objects.remove(previous,do_unlink=True)
    points=[surface.matrix_world@v.co for v in surface.data.vertices]
    polygons=[tuple(p.vertices) for p in surface.data.polygons
              if any(points[i].y>face+1e-6 for i in p.vertices)]
    used=sorted({i for face in polygons for i in face});remap={v:i for i,v in enumerate(used)}
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([points[i] for i in used],[],[tuple(remap[i] for i in face) for face in polygons]);mesh.update()
    obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
    obj.show_in_front=False
    mat=bpy.data.materials.get('Water recess · masonry display') or bpy.data.materials.new('Water recess · masonry display')
    mat.diffuse_color=(.34,.35,.33,1);mat.use_nodes=True
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=(.34,.35,.33,1)
    shader.inputs['Roughness'].default_value=.9
    mesh.materials.append(mat)
    obj['Purpose']='recess surface presentation; IFC voids belong to Bathroom Wall B'
    return obj


def build(model, scene):
    wall=next(o for o in model.by_type('IfcWall') if o.Name=='Bathroom Wall B')
    room=next(o for o in model.by_type('IfcSpace') if o.Name=='Bathroom')
    branch=next(o for o in model.by_type('IfcPipeSegment') if o.Name=='Bathroom toilet PEX branch from basin cold tee - proposed')
    preview=bpy.data.objects[branch.Name]
    points=[preview.matrix_world@Vector(p.co[:3]) for p in preview.data.splines[0].points]
    from room_coordination import bathroom_offset
    offset=Vector(bathroom_offset(room))
    pipe_y=points[0].y
    # Read existing outlet and tee coordinates rather than moving the equipment.
    tee=bpy.data.objects['Toilet tee · schematic vertical bore']
    bb=[tee.matrix_world@Vector(v) for v in tee.bound_box]
    tx=(min(v.x for v in bb)+max(v.x for v in bb))/2
    z=(min(v.z for v in bb)+max(v.z for v in bb))/2
    outlet=next(o for o in model.by_type('IfcPipeFitting') if o.Name=='Bathroom toilet PEX wall elbow - candidate')
    fitting=bpy.data.objects['Toilet outlet · REHAU RX+ 14563581001 · a40 b27 c41']
    bb=[fitting.matrix_world@Vector(v) for v in fitting.bound_box]
    ox=(min(v.x for v in bb)+max(v.x for v in bb))/2
    surface=scene.objects['Wall B - cutaway surface']
    if 'ToiletRecessBaseBounds' not in surface:
        bb=[surface.matrix_world@Vector(v) for v in surface.bound_box]
        surface['ToiletRecessBaseBounds']=[min(v.x for v in bb),max(v.x for v in bb),
            min(v.y for v in bb),min(v.z for v in bb),max(v.z for v in bb)]
    xmin,xmax,face,zmin,zmax=surface['ToiletRecessBaseBounds']
    assert abs(pipe_y-face-.007)<1e-5
    assert abs(z-.420)<1e-5
    tee_pocket_bottom=z-.040  # tee pocket meets the vertical chase at the tee body
    rects=[('Toilet cold horizontal pipe chase',tx,ox,z-.0175,z+.0175,.025),
           ('Toilet cold tee pocket',tx-.030,tx+.030,tee_pocket_bottom,z+.040,.030),
           ('Toilet cold wall outlet pocket',ox-.060,ox+.020,z-.030,z+.030,.030)]
    context=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    boxfaces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    reports=[]
    for name,xa,xb,za,zb,depth in rects:
        opening=next((o for o in model.by_type('IfcOpeningElement') if o.Name==name),None)
        if opening is None:
            opening=root.create_entity(model,ifc_class='IfcOpeningElement',name=name)
            model.create_entity('IfcRelVoidsElement',GlobalId=__import__('ifcopenshell').guid.new(),
                RelatingBuildingElement=wall,RelatedOpeningElement=opening)
        opening.PredefinedType='RECESS'
        if opening.Representation:
            for rep in list(opening.Representation.Representations):
                geometry.unassign_representation(model,product=opening,representation=rep)
                geometry.remove_representation(model,representation=rep)
        ya,yb=face-.002,face+depth
        verts=[(xa,ya,za),(xb,ya,za),(xb,yb,za),(xa,yb,za),
               (xa,ya,zb),(xb,ya,zb),(xb,yb,zb),(xa,yb,zb)]
        rep=geometry.add_mesh_representation(model,context=context,
            vertices=[[tuple(Vector(v)+offset) for v in verts]],faces=[boxfaces])
        geometry.assign_representation(model,product=opening,representation=rep)
        geometry.edit_object_placement(model,product=opening,matrix=np.eye(4),is_si=True)
        old=get_psets(opening).get('ToiletWaterRecessProposal')
        props=model.by_id(old['id']) if old else pset.add_pset(model,product=opening,name='ToiletWaterRecessProposal')
        pset.edit_pset(model,pset=props,properties={
            'DepthFromRoughWallMm':round(depth*1000),'WidthAlongWallMm':round((xb-xa)*1000,3),
            'HeightMm':round((zb-za)*1000,3),'PipeProtectionAllowanceODMm':25,
            'Status':'user_requested_modeled_recess; candidate_dimensions',
            'StructuralStatus':'wall_B_structural_verification_pending; no_approval_implied',
            'XPSCut':False})
        dep=get_psets(opening).get('Bathroom_GeometryDependency')
        dep_group=model.by_id(dep['id']) if dep else pset.add_pset(model,product=opening,name='Bathroom_GeometryDependency')
        pset.edit_pset(model,pset=dep_group,properties={
            'DependencyType':'Proposed wall recess envelope derived from service route and fitting bounds',
            'InputProductGlobalIds':next(o for o in model.by_type('IfcPipeFitting') if o.Name=='Bathroom basin cold tee to toilet - proposed').GlobalId+';'+branch.GlobalId,
            'InputProductNames':'Bathroom basin cold tee to toilet - proposed;'+branch.Name,
            'GeometryDependencyType':'Keep opening centered on the tee/outlet axis and expanded around the tee offset',
            'PhysicalConnectionStatus':'Not applicable; opening is not an MEP connection',
            'StructuralStatus':'wall_B_structural_verification_pending; proposed recess only'})
        reports.append({'name':name,'depth_mm':round(depth*1000),
            'width_mm':round((xb-xa)*1000,3),'height_mm':round((zb-za)*1000,3),
            'global_id':opening.GlobalId})
    # The existing rough B preview is a single cutaway surface, not a solid wall.
    # Form the actual recess backs and sides in that surface; IFC retains the wall solid and voids.
    xs=sorted(set([xmin,xmax]+[v for _,xa,xb,_,_,_ in rects for v in (xa,xb)]))
    zs=sorted(set([zmin,zmax]+[v for _,_,_,za,zb,_ in rects for v in (za,zb)]))
    depths={}
    for i in range(len(xs)-1):
        for j in range(len(zs)-1):
            cx,cz=(xs[i]+xs[i+1])/2,(zs[j]+zs[j+1])/2
            depths[i,j]=max([d for _,xa,xb,za,zb,d in rects if xa<cx<xb and za<cz<zb] or [0.])
    vertices=[];polygons=[];lookup={}
    inverse=surface.matrix_world.inverted()
    def vertex(x,y,z):
        key=(x,y,z)
        if key not in lookup:
            lookup[key]=len(vertices);vertices.append(tuple(inverse@Vector(key)))
        return lookup[key]
    def quad(points):polygons.append(tuple(vertex(*v) for v in points))
    for (i,j),d in depths.items():
        xa,xb,za,zb=xs[i],xs[i+1],zs[j],zs[j+1];y=face+d
        quad([(xa,y,za),(xb,y,za),(xb,y,zb),(xa,y,zb)])
        if i>0 and depths[i-1,j]!=d:
            old=face+depths[i-1,j]
            quad([(xa,old,za),(xa,y,za),(xa,y,zb),(xa,old,zb)])
        if j>0 and depths[i,j-1]!=d:
            old=face+depths[i,j-1]
            quad([(xa,old,za),(xb,old,za),(xb,y,za),(xa,y,za)])
    materials=list(surface.data.materials)
    mesh=bpy.data.meshes.new('Wall B cutaway with toilet water recesses')
    mesh.from_pydata(vertices,[],polygons);mesh.update()
    surface.data=mesh
    for mat in materials:mesh.materials.append(mat)
    refresh_solid_display(scene)
    record=get_psets(room).get('ToiletWaterChaseProposal')
    props=model.by_id(record['id']) if record else pset.add_pset(model,product=room,name='ToiletWaterChaseProposal')
    pset.edit_pset(model,pset=props,properties={'RequestedByUser':True,'HorizontalChaseWidthMm':35,
        'HorizontalChaseDepthMm':25,'TeePocketMm':'60x80x30','TeePocketBottomAboveRoughScreedMm':round(tee_pocket_bottom*1000),
        'TeeAxisBathroomLocalXmm':round(tx*1000),'OutletPocketMm':'80x60x30_rotated_side_inlet',
        'PipeAndEquipmentPositions':'retained','StructuralStatus':'unverified_wall_B_recess_proposal',
        'GeometryStatus':'IFC_RECESS_and_stepped_Blender_cutaway_surface','XPSCut':False})
    for owner,title in ((room,'Bathroom_ToiletWaterConnection'),(branch,'ToiletWaterProposal')):
        props=get_psets(owner)[title]
        pset.edit_pset(model,pset=model.by_id(props['id']),properties={
            'StructuralStatus':'user_requested_recess_modeled; wall_B_structural_verification_pending; XPS_uncut',
            'RecessApprovalStatus':'modeled_proposal; structural_approval_not_claimed'})
    return reports
