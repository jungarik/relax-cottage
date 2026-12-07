"""Kitchen finished datum, independent XPS cut pieces and furniture height coordination."""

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
import csv, json, math
import bpy
import numpy as np
import ifcopenshell, ifcopenshell.validate
from ifcopenshell.api import root, spatial, geometry, pset, material, group
from ifcopenshell.util.element import get_psets, get_container
from ifcopenshell.util.placement import get_local_placement
from bathroom_xps_geometry import clip, area


def clean(poly):
    out=[]
    for p in poly:
        p=tuple(float(v) for v in p)
        if not out or math.dist(p,out[-1])>1e-6:out.append(p)
    if len(out)>1 and math.dist(out[0],out[-1])<1e-6:out.pop()
    return out


def cut_layer(floor, stagger=False):
    """Same530mm coverage/1200mm length/3mm kerf and carried tails as bathroom.

    Upper layer offsets longitudinal seams265mm and starts from B rather than A.
    This is a feasible cutting schedule, not a claim of minimum stock consumption.
    """
    x0,xmax=min(p[0] for p in floor),max(p[0] for p in floor)
    ymin,ymax=min(p[1] for p in floor),max(p[1] for p in floor)
    bounds=[x0]
    if stagger:bounds.append(x0+265)
    while bounds[-1]<xmax-1e-6:bounds.append(min(xmax,bounds[-1]+530))
    board=0;remaining=0.;result=[]
    for col,(xa,xb) in enumerate(zip(bounds,bounds[1:]),1):
        cursor=ymax if stagger else ymin
        while (cursor>ymin+1e-6 if stagger else cursor<ymax-1e-6):
            if remaining<=3:
                board+=1;remaining=1200.
            length=min(remaining,cursor-ymin if stagger else ymax-cursor)
            ya,yb=(cursor-length,cursor) if stagger else (cursor,cursor+length)
            poly=floor
            for axis,limit,sign in ((0,xa,1),(0,xb,-1),(1,ya,1),(1,yb,-1)):
                poly=clip(poly,axis,limit,sign)
            poly=clean(poly)
            if len(poly)>=3 and area(poly)>.01:
                result.append({'piece':len(result)+1,'stock':board,'strip':col,
                    'width_mm':xb-xa,'length_mm':length,'outline':poly,
                    'stock_length_start_mm':1200-remaining})
            cursor+=-length if stagger else length
            remaining=max(0.,remaining-length-3)
    assert abs(sum(area(r['outline']) for r in result)-area(floor))<1
    for stock in range(1,board+1):
        cuts=[r for r in result if r['stock']==stock]
        assert all(r['width_mm']<=530+1e-6 and r['stock_length_start_mm']+r['length_mm']<=1200+1e-6 for r in cuts)
        assert sum(r['length_mm'] for r in cuts)+3*max(0,len(cuts)-1)<=1200+1e-6
    return result,board


def write_plan(project,plans,floor):
    with (project/'exports/kitchen_xps_cut_plan.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        w=csv.writer(stream);w.writerow(['layer','thickness_mm','piece','stock_board','strip','blank_width_mm','blank_length_mm','stock_start_mm','project_outline_xy_mm'])
        for layer,thickness,rows,count in plans:
            for r in rows:
                w.writerow([layer,thickness,r['piece'],r['stock'],r['strip'],round(r['width_mm'],3),round(r['length_mm'],3),round(r['stock_length_start_mm'],3),' '.join(f'{x:.3f}:{y:.3f}' for x,y in r['outline'])])
    xmin,ymin=min(p[0] for p in floor),min(p[1] for p in floor)
    scale=.12;svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="1030" viewBox="0 0 1160 1030">','<rect width="1160" height="1030" fill="white"/>','<g font-family="Arial,sans-serif" fill="#152f3c">','<text x="55" y="32" font-size="21">Kitchen XPS cutting plan — 50 + 30 mm</text>','<text x="55" y="55" font-size="13">Stock1200×550; coverage530; kerf3 mm. Labels: piece / stock board. Dimensions in mm.</text>']
    for layer,thickness,rows,count in plans:
        top=115+(layer-1)*445
        svg.append(f'<text x="55" y="{top-22}" font-size="18">Layer {layer}: {thickness} mm — {count} stock boards, {len(rows)} pieces</text>')
        for r in rows:
            points=[(55+(x-xmin)*scale,top+(y-ymin)*scale) for x,y in r['outline']]
            colour=['#d4edf2','#b4dce5','#e0eff2'][r['stock']%3]
            svg.append('<polygon points="'+' '.join(f'{x:.2f},{y:.2f}' for x,y in points)+f'" fill="{colour}" stroke="#285a70" stroke-width=".8"/>')
            cx=sum(p[0] for p in points)/len(points);cy=sum(p[1] for p in points)/len(points)
            if max(p[0] for p in points)-min(p[0] for p in points)<28:
                right=max(p[0] for p in points)
                svg.append(f'<path d="M {right+1:.2f},{cy:.2f} H {right+9:.2f}" stroke="#285a70" fill="none"/>')
                svg.append(f'<text x="{right+12:.2f}" y="{cy:.2f}" font-size="9">{r["piece"]}/{r["stock"]}</text>')
            else:
                svg.append(f'<text x="{cx:.2f}" y="{cy:.2f}" text-anchor="middle" font-size="8">{r["piece"]}/{r["stock"]}</text>')
        svg.append(f'<text x="55" y="{top+385}" font-size="12">A:8306 / B:8317 / C,D:2996. Upper seams offset265 and reverse start. Footprint follows saved IFC.</text>')
    svg.extend(['<text x="55" y="992" font-size="12">Provisional cuts: confirm edge profile, working length, perimeter allowance and pipe penetrations before cutting.</text>','<text x="55" y="1012" font-size="12">No new service penetrations. Remaining100 mm above XPS: construction unspecified.</text>','</g></svg>'])
    (project/'exports/kitchen_xps_cut_plan.svg').write_text('\n'.join(svg),encoding='utf8')


def build(project):
    project=Path(project)
    import two_scene_workspace,house_scene_views
    from room_coordination import kitchen_z
    two_scene_workspace.restore_sources(project)
    model=ifcopenshell.open(str(project/'models/house.ifc'))
    kitchen=next(e for e in model.by_type('IfcSpace') if e.Name=='Kitchen')
    props=get_psets(kitchen)
    original_ids={e.GlobalId for e in model.by_type('IfcProduct')}
    old_shapes={e.GlobalId:e.Representation for e in model.by_type('IfcProduct')}
    opening_survey=props['Kitchen_OpeningMeasurements'].copy()
    rough=kitchen_z(kitchen)*1000
    finished_above=opening_survey['DoorBottomAboveRoughScreedMm']+10
    finished=rough+finished_above
    solid=kitchen.Representation.Representations[0].Items[0]
    matrix=get_local_placement(kitchen.ObjectPlacement)
    floor=clean([tuple((matrix@np.array([*v,0.,1.]))[:2]) for v in solid.SweptArea.OuterCurve.Points.CoordList])
    plans=[(1,50,*cut_layer(floor)),(2,30,*cut_layer(floor,True))]
    write_plan(project,plans,floor)
    def record(e,name,values):
        old=get_psets(e).get(name);data=model.by_id(old['id']) if old else pset.add_pset(model,product=e,name=name)
        pset.edit_pset(model,pset=data,properties=values)
    record(kitchen,'Kitchen_FloorBuildUp',{
        'FinishedFloorAboveRoughScreedMm':finished_above,'FinishedFloorAboveDoorOpeningBottomMm':10,
        'RoughScreedProjectZMm':rough,'FinishedFloorProjectZMm':finished,
        'LowerXPSLayerThicknessMm':50,'UpperXPSLayerThicknessMm':30,'TotalXPSThicknessMm':80,
        'UnspecifiedBuildUpAboveXPSMm':finished_above-80,
        'RemainingLayersStatus':'materials_and_individual_thicknesses_unselected',
        'BoardNominalLengthMm':1200,'BoardNominalWidthMm':550,'WorkingCoverageWidthMm':530,
        'KerfProposalMm':3,'UpperLayerSeamOffsetMm':265,
        'CutPlanStatus':'same_working_module_and_offcut_method_as_bathroom; verify_edge_profile_and_penetrations',
        'PerimeterAllowanceStatus':'unset; current_geometric_coverage_reaches_rough_inside_faces',
        'ServicePenetrations':'not_cut; existing_sewer_head_and_final_routes_unmeasured'})
    col=bpy.data.collections.get('Kitchen floor and XPS - cut plan') or bpy.data.collections.new('Kitchen floor and XPS - cut plan')
    for sn in ('House - kitchen bathroom boiler room','Kitchen - rough survey','Kitchen'):
        scene=bpy.data.scenes[sn]
        if col.name not in scene.collection.children:scene.collection.children.link(col)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    body=next(c for c in model.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    xps=next((m for m in model.by_type('IfcMaterial') if m.Name=='XPS'),None) or material.add_material(model,name='XPS')
    colours=[]
    for i,rgba in enumerate(((.18,.56,.68,1),(.38,.74,.78,1))):
        mat=bpy.data.materials.get(f'Kitchen XPS layer {i+1}') or bpy.data.materials.new(f'Kitchen XPS layer {i+1}')
        mat.diffuse_color=rgba;mat.use_nodes=True
        shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');shader.inputs['Base Color'].default_value=rgba
        colours.append(mat)
    active=[]
    def create(name,vertices,faces,kind,predefined=None,mat=None):
        e=next((e for e in model.by_type(kind) if e.Name==name),None)
        if e is None:
            args={'ifc_class':kind,'name':name}
            if predefined:args['predefined_type']=predefined
            e=root.create_entity(model,**args);spatial.assign_container(model,products=[e],relating_structure=kitchen)
        if e.Representation:
            for rep in list(e.Representation.Representations):geometry.unassign_representation(model,product=e,representation=rep);geometry.remove_representation(model,representation=rep)
        rep=geometry.add_mesh_representation(model,context=body,vertices=[[tuple(v/1000 for v in p) for p in vertices]],faces=[faces]);geometry.assign_representation(model,product=e,representation=rep)
        geometry.edit_object_placement(model,product=e,matrix=np.eye(4),is_si=True)
        mesh=bpy.data.meshes.new(name);mesh.from_pydata([tuple(v/1000 for v in p) for p in vertices],[],faces);mesh.update()
        obj=bpy.data.objects.new(name,mesh);col.objects.link(obj)
        if mat:mesh.materials.append(mat)
        obj['IFC GlobalId']=e.GlobalId;obj['EngineeringRoom']='Kitchen';obj['EngineeringCategory']='Structure';obj.show_in_front=False
        active.append(e);return e,obj
    for layer,thickness,rows,count in plans:
        zbase=rough+(0 if layer==1 else 50)
        name=f'Kitchen XPS layer {layer} - {thickness} mm'
        layer_group=next((g for g in model.by_type('IfcGroup') if g.Name==name),None) or group.add_group(model,name=name)
        for r in rows:
            polygon=r['outline'];n=len(polygon)
            vv=[(x,y,z) for z in (zbase,zbase+thickness) for x,y in polygon]
            ff=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
            e,obj=create(f'Kitchen XPS L{layer} P{r["piece"]:03d} - board {r["stock"]:03d}',vv,ff,'IfcCovering','INSULATION',colours[layer-1])
            material.assign_material(model,products=[e],type='IfcMaterial',material=xps)
            group.assign_group(model,products=[e],group=layer_group)
            record(e,'Kitchen_XPSCutPiece',{'Layer':layer,'ThicknessMm':thickness,'StockBoard':r['stock'],'Piece':r['piece'],
                'BlankWidthMm':r['width_mm'],'BlankLengthMm':r['length_mm'],'KerfProposalMm':3,
                'BottomAboveRoughScreedMm':0 if layer==1 else 50,'AreaM2':area(polygon)/1e6,
                'CutStatus':'provisional_geometry; verify_edge_profile_perimeter_and_penetrations'})
    refmat=bpy.data.materials.get('Kitchen finished floor - datum only') or bpy.data.materials.new('Kitchen finished floor - datum only')
    refmat.diffuse_color=(.46,.47,.45,1)
    e,obj=create('Kitchen finished floor - reference surface',[(x,y,finished) for x,y in floor],[tuple(range(len(floor)))],'IfcAnnotation',mat=refmat)
    e.ObjectType='FINISHED_FLOOR_LEVEL_REFERENCE'
    record(e,'Kitchen_FloorReference',{'AboveRoughScreedMm':finished_above,'ProjectZMm':finished,'ThicknessAndMaterial':'unset; reference_surface_only'})

    # Furniture and its appliance/front/envelope objects move as one set; shell and services stay fixed.
    old_lift=props.get('Kitchen_FurnitureFloorCoordination',{}).get('AppliedLiftFromRoughScreedMm',0)
    delta=(finished_above-old_lift)/1000
    furniture={o for o in bpy.data.scenes['Kitchen'].objects if o.name.startswith('PREVIEW_') and o.type in ('MESH','CURVE')}
    furniture.update(o for o in bpy.data.scenes['House - kitchen bathroom boiler room'].objects if o.name.startswith(('V01','PREVIEW_rear_storage','PREVIEW_countertop','PREVIEW_seat')) and o.type in ('MESH','CURVE'))
    before={o:o.matrix_world.copy() for o in furniture}
    for o,m in before.items():
        t=m.copy();t.translation.z+=delta;o.matrix_world=t
        o['KitchenHeightReference']='finished_floor';o['FinishedFloorProjectZMm']=finished
    for e in model.by_type('IfcFurniture'):
        if get_container(e)!=kitchen:continue
        # Requirement-only products had no geometry/placement: attach a datum placement
        # without inventing cabinetry dimensions or hardware.
        if e.ObjectPlacement:
            matrix=get_local_placement(e.ObjectPlacement).copy();matrix[2,3]+=delta*1000
        else:
            matrix=np.eye(4);matrix[2,3]=finished
        geometry.edit_object_placement(model,product=e,matrix=matrix,is_si=False)
        record(e,'Kitchen_FurnitureHeightDatum',{'Reference':'kitchen_finished_floor','FinishedFloorProjectZMm':finished,'DimensionsChanged':False})
    record(kitchen,'Kitchen_FurnitureFloorCoordination',{'AppliedLiftFromRoughScreedMm':finished_above,'FinishedFloorProjectZMm':finished,'SourceObjectsMoved':len(furniture)})
    bpy.context.view_layer.update()
    for o,m in before.items():
        t=np.array(m);t[2,3]+=delta;assert np.max(np.abs(np.array(o.matrix_world)-t))<1e-6
    assert get_psets(kitchen)['Kitchen_OpeningMeasurements']==opening_survey
    assert original_ids<={e.GlobalId for e in model.by_type('IfcProduct')}
    regenerated={e.GlobalId for e in active}
    for guid,rep in old_shapes.items():
        if guid not in regenerated:assert model.by_guid(guid).Representation==rep
    logger=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,logger);assert not logger.statements,logger.statements[:3]
    model.write(str(project/'models/house.ifc'))
    report={'rough_project_z_mm':rough,'finished_above_rough_mm':finished_above,'finished_project_z_mm':finished,
        'finished_above_door_bottom_mm':10,'xps_layers_bottom_to_top_mm':[50,30],'xps_top_above_rough_mm':80,
        'unselected_build_up_above_xps_mm':finished_above-80,'area_m2':area(floor)/1e6,
        'layers':[{'layer':l,'thickness_mm':t,'stock_boards':c,'cut_pieces':len(r)} for l,t,r,c in plans],
        'furniture_lift_mm':delta*1000,'furniture_source_objects':len(furniture),'schema_errors':0,
        'cut_plan_status':'provisional; working_length_profile_perimeter_and_penetrations_require_confirmation; not_minimum_stock_claim',
        'old_geometry_and_ids_preserved':True,'wall_and_service_changes':False}
    (project/'exports/kitchen_floor_xps.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    house_scene_views.build(project)
    return report
