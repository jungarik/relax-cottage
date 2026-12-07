"""Reconcile measured layout transforms and validate the completed revision.

Also usable after a transport timeout: does not repeat the layout migration.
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
import json
import importlib
import sys
import bpy
import numpy as np
import bmesh
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector,Matrix


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    original={e.GlobalId for e in m.by_type('IfcProduct')}
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    records=get_psets(room)
    assert records['Bathroom_ConstructionSurvey']['WallCToDAtBMm']==3949,'Historical layout finalizer; later measured-width revision must not be overwritten'
    assert records['Bathroom_FixtureRequirements']['CountertopLengthMm']==1438
    scene=bpy.data.scenes['Bathroom - rough survey']
    bpy.context.window.scene=scene
    # Excluded/hidden study objects may not be in the active depsgraph.
    for o in bpy.data.objects:
        if o.parent is None:
            o.matrix_world=Matrix.LocRotScale(o.location.copy(),o.rotation_euler.to_quaternion(),o.scale.copy())
    bpy.context.view_layer.update()
    def bounds(o):
        v=[o.matrix_world@Vector(p) for p in o.bound_box]
        return [(min(p[i] for p in v),max(p[i] for p in v)) for i in range(3)]
    for o in bpy.data.objects:
        if o.name.startswith(('PARVA 020','PREVIEW Bathroom toilet')):
            target=1.9935 if o.name in scene.objects else -2.1855
            bb=bounds(o);matrix=o.matrix_world.copy();matrix.translation.x+=target-sum(bb[0])/2
            o.matrix_world=matrix
    bpy.context.view_layer.update()
    def record(e,title,values):
        old=get_psets(e).get(title)
        group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    def shift(e,dx):
        matrix=get_local_placement(e.ObjectPlacement).copy();matrix[0,3]+=dx*1000
        geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=False)
    # The measured B corner of C is X=-4249, with D fixed at X=-300.
    for name,target in [('Bathroom countertop',-4249),('Bathroom countertop end panel',-2849)]:
        e=next(e for e in m.by_type('IfcFurniture') if e.Name==name)
        shift(e,(target-get_local_placement(e.ObjectPlacement)[0,3])/1000)
    collections=['Countertop waste - shared socket assembly','Washer recessed water connection - candidate']
    reconciled=[]
    for name in collections:
        col=bpy.data.collections.get(name)
        if not col:continue
        grouped={}
        for o in col.objects:
            guid=o.get('IFC GlobalId')
            if guid:grouped.setdefault(guid,[]).append(o)
        for guid,objects in grouped.items():
            e=m.by_guid(guid)
            if not e.Representation:continue
            item=e.Representation.Representations[0].Items[0]
            matrix=get_local_placement(e.ObjectPlacement)
            if item.is_a('IfcPolygonalFaceSet') or item.is_a('IfcTriangulatedFaceSet'):
                obj=next((o for o in objects if o.type=='MESH'),None)
                if obj is None:continue
                source=np.array(item.Coordinates.CoordList[0])
                wanted=np.array(tuple(obj.matrix_world@obj.data.vertices[0].co))-[4.179,.139,.100]
            elif item.is_a('IfcSweptDiskSolid') and item.Directrix.is_a('IfcPolyline'):
                obj=next((o for o in objects if o.type=='CURVE'),None)
                if obj is None:continue
                source=np.array(item.Directrix.Points[0].Coordinates)
                wanted=np.array(tuple(obj.matrix_world@Vector(obj.data.splines[0].points[0].co[:3])))-[4.179,.139,.100]
            else:continue
            current=(matrix@np.array([*source,1.]))[:3]/1000
            delta=wanted-current
            assert abs(delta[1])<1e-4 and abs(delta[2])<1e-4,(e.Name,delta)
            # Only the known historical 51 mm transform difference is reconciled.
            assert abs(delta[0])<1e-4 or abs(delta[0]-.051)<1e-4,(e.Name,delta)
            if abs(delta[0])>1e-5:
                shift(e,float(delta[0]));reconciled.append(e.Name)
                for rel in e.IsNestedBy:
                    for port in rel.RelatedObjects:
                        if port.is_a('IfcDistributionPort'):shift(port,float(delta[0]))
    # Correct the length of the second curb block without creating an extra joint.
    a=scene.objects['AAC C01-1'];b=scene.objects['AAC C01-2']
    start=bounds(a)[0][1]+.002
    old=bounds(b)[0][0]
    if abs(start-old)>1e-5:
        if b.data.users>1:b.data=b.data.copy()
        for v in b.data.vertices:
            w=b.matrix_world@v.co
            if abs(w.x-old)<1e-5:w.x=start
            v.co=b.matrix_world.inverted()@w
    context=next(c for c in m.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    e=m.by_guid(b['IFC GlobalId'])
    for rep in list(e.Representation.Representations):
        geometry.unassign_representation(m,product=e,representation=rep);geometry.remove_representation(m,representation=rep)
    rep=geometry.add_mesh_representation(m,context=context,
        vertices=[[tuple(b.matrix_world@v.co+Vector((-4.179,-.139,-.100))) for v in b.data.vertices]],
        faces=[[tuple(p.vertices) for p in b.data.polygons]])
    geometry.assign_representation(m,product=e,representation=rep)
    geometry.edit_object_placement(m,product=e,matrix=np.eye(4),is_si=True)
    record(e,'AAC_CutPiece',{'CutLengthMm':round((bounds(b)[0][1]-start)*1000,2)})
    axis=1885.5
    record(room,'Bathroom_VentilationRequirements',{'CenterProjectXMm':-300-axis})
    record(room,'Bathroom_ShowerEnclosure',{'PanelWidthNearPartitionMm':959,
        'LeafConfigurationStatus':'200_fixed_panel_plus959_nominal_door; hardware_and_swing_pending'})
    for o in bpy.data.objects:
        if 'extract' in o.name.lower() and ('bathroom' in o.name.lower() or 'toilet' in o.name.lower()):
            bb=bounds(o);o.location.x+=(-2.1855-sum(bb[0])/2)
    # Source and measured-frame furniture now share a consistent conversion.
    for source_name in ['Kitchen and Bathroom - IFC preview','Bathroom cutaway render']:
        other=bpy.data.scenes.get(source_name)
        if other:
            for o in other.objects:
                if o.name.startswith(('PREVIEW Bathroom countertop','PREVIEW Bathroom washer support panel')):
                    bb=bounds(o)
                    if o.name.startswith('PREVIEW Bathroom countertop') and 'support' not in o.name:
                        target=-4.249
                    else:target=-2.849
                    o.location.x+=target-bb[0][0]
    m.write(str(project/'models/house.ifc'))
    # Re-run lightweight furniture/water refreshes with current transforms.
    for name in ['bathroom_mirror_design','bathroom_basin_design','bathroom_basin_water','bathroom_water_recesses','bathroom_xps_geometry']:
        mod=importlib.import_module(name);importlib.reload(mod);print('REFRESH',name,flush=True);mod.build(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    room=m.by_guid(room.GlobalId)
    assert original<={e.GlobalId for e in m.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log)
    assert not log.statements,log.statements[:3]
    def near(a,b):assert abs(a-b)<.03,(a,b)
    near((bounds(scene.objects['Bathroom countertop'])[0][1]-bounds(scene.objects['Bathroom countertop'])[0][0])*1000,1438)
    near((3.879-bounds(scene.objects['Rough shower partition'])[0][0])*1000,1260)
    near((3.879-sum(bounds(scene.objects['PARVA 020 K27-004 visible cistern envelope'])[0])/2)*1000,axis)
    near((bounds(scene.objects['Rough shower partition'])[0][0]-bounds(scene.objects['Bathroom countertop end panel'])[0][1])*1000,1251)
    # The actual IFC assembly also matches the measured clear bay.
    panel=next(e for e in m.by_type('IfcFurniture') if e.Name=='Bathroom countertop end panel')
    partition=next(e for e in m.by_type('IfcWall') if e.Name=='Bathroom shower partition')
    item=partition.Representation.Representations[0].Items[0]
    points=np.array(item.Coordinates.CoordList)
    matrix=get_local_placement(partition.ObjectPlacement)
    pts=(matrix@np.column_stack([points,np.ones(len(points))]).T).T[:,:3]
    near(min(pts[:,0])-(get_local_placement(panel.ObjectPlacement)[0,3]+38),1251)
    countertop=json.loads((project/'exports/countertop_dn32_validation.json').read_text())
    water=json.loads((project/'exports/water_recesses_validation.json').read_text())
    report={'schema_errors':0,'original_product_ids_retained':True,'survey_unchanged':True,
        'countertop_mm':1438,'modules_mm':[600,800],'support_mm':38,
        'shower_outside_from_D_mm':1260,'shower_clear_mm':1160,
        'toilet_clear_bay_at_B_mm':1251,'toilet_axis_from_D_mm':axis,
        'basin_axis_from_C_mm':1000,'basin_hot_cold_from_C_mm':[1200,1350],
        'existing_toilet_floor_waste_from_D_mm':1700,'toilet_floor_waste_offset_required_mm':185.5,
        'countertop_floor_collar_clearance_mm':countertop['floor_seal_collar_above_rough_screed_mm'],
        'opposing_recess_remaining_mm':water['opposing_recess_min_remaining_mm'],
        'legacy_transform_reconciled_products':reconciled,
        'historical_room_envelope':'4000mm bootstrap contour retained; measured revised assembly uses3949mm atB'}
    (project/'exports/bathroom_layout_revision.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.window.scene=scene
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    present_and_validate(project)
    print(report)
    return report


def present_and_validate(project):
    """Refresh dependent symbols and audit cut AAC mesh volumes without OCC."""
    project=Path(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    rough=bpy.data.scenes['Bathroom - rough survey']
    def bb(o):
        v=[o.matrix_world@Vector(p) for p in o.bound_box]
        return [(min(p[i] for p in v),max(p[i] for p in v)) for i in range(3)]
    def remap_x(o,lo,hi):
        if o.data.users>1:o.data=o.data.copy()
        oldlo,oldhi=bb(o)[0]
        for v in o.data.vertices:
            p=o.matrix_world@v.co;p.x=lo+(p.x-oldlo)*(hi-lo)/(oldhi-oldlo)
            v.co=o.matrix_world.inverted()@p
    for sn in ['Bathroom - finish design','Bathroom - entrance views','Kitchen and Bathroom - IFC preview']:
        scene=bpy.data.scenes.get(sn)
        if scene is None:continue
        local=sn!='Kitchen and Bathroom - IFC preview'
        right=3.879 if local else -.300
        face=right-1.160
        for o in scene.objects:
            if o.type=='MESH' and o.name.startswith(('Shower fixed glass','PREVIEW shower glass 200')):
                remap_x(o,right-.203,right-.003)
            elif o.type=='MESH' and o.name.startswith(('Shower door glass','PREVIEW shower glass 759')):
                remap_x(o,face+.003,right-.206)
                o['NominalWidthMm']=959
                o['Status']='959 mm nominal bay; 951 mm display leaf with illustrative 3 mm gaps; hardware pending'
            elif o.name.startswith(('Shower glass hinge','PREVIEW shower handle')):
                target=face+.020 if o.name.startswith('Shower glass hinge') else right-.250
                matrix=o.matrix_world.copy();matrix.translation.x+=target-sum(bb(o)[0])/2;o.matrix_world=matrix
        for kind,prefixes,targetx,targetz in [
            ('hygiene',('Hygiene mixer','Hygiene hose','Hygiene |'),right-1.280,(.120 if local else .020)+.700),
            ('shower',('Shower mixer','Shower rail','Shower head','Regular shower |'),right-1.140,(.120 if local else .020)+1.150)]:
            objects=[o for o in scene.objects if o.name.startswith(prefixes)]
            anchor=next((o for o in objects if 'mixer' in o.name.lower() or 'Grohtherm' in o.name),None)
            if anchor:
                b=bb(anchor);delta=Vector((targetx-sum(b[0])/2,0,targetz-sum(b[2])/2))
                for o in objects:
                    matrix=o.matrix_world.copy();matrix.translation+=delta;o.matrix_world=matrix
    for o in rough.objects:
        if o.type=='FONT' and o.data.body.startswith('Shower:'):
            o.data.body='Shower: 1160 mm clear / 1260 mm outside / 900 mm from B'
        if o.type=='FONT' and o.data.body.startswith('Toilet Ø110:'):
            o.data.body='Existing toilet Ø110: 1700 mm from D; new WC axis 1885.5 mm'
    bpy.context.window.scene=rough
    bpy.context.view_layer.update()
    depsgraph=bpy.context.evaluated_depsgraph_get()
    rows=[]
    for o in rough.objects:
        if not o.name.startswith('AAC P'):continue
        e=m.by_guid(o['IFC GlobalId'])
        item=e.Representation.Representations[0].Items[0]
        vertices=[tuple(np.array(v)/1000) for v in item.Coordinates.CoordList]
        faces=[tuple(i-1 for i in face.CoordIndex) for face in item.Faces]
        mesh=bpy.data.meshes.new('temporary IFC audit');mesh.from_pydata(vertices,[],faces);mesh.update()
        bm=bmesh.new();bm.from_mesh(mesh);ifcvol=abs(bm.calc_volume());bm.free();bpy.data.meshes.remove(mesh)
        evaluated=o.evaluated_get(depsgraph);mesh=evaluated.to_mesh()
        bm=bmesh.new();bm.from_mesh(mesh);blendvol=abs(bm.calc_volume());bm.free();evaluated.to_mesh_clear()
        assert abs(ifcvol-blendvol)<1e-7,(o.name,ifcvol,blendvol)
        rows.append({'part':o.name,'ifc_m3':ifcvol,'blender_m3':blendvol})
    report=json.loads((project/'exports/bathroom_layout_revision.json').read_text())
    report['AAC_volume_audit']=rows
    report['AAC_volume_max_difference_m3']=max(abs(r['ifc_m3']-r['blender_m3']) for r in rows)
    report['glass_nominal_fixed_door_mm']=[200,959]
    (project/'exports/bathroom_layout_revision.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return {'AAC_parts':len(rows),'max_volume_difference_m3':report['AAC_volume_max_difference_m3']}
