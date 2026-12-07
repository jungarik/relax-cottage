"""Measured kitchen shell; shared C and common yard-facing A are the anchors.

Four side lengths do not determine angles: A perpendicular to C is an explicit
coordination assumption. The other corner is the intersection of two circles.
Opening survey data is read from IFC; unknown levels are kept separate from display proposals.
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
import json,math
import numpy as np,bpy
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector


def build(project):
    project=Path(project)
    from two_scene_workspace import restore_sources
    restore_sources(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    original={e.GlobalId for e in m.by_type('IfcProduct')}
    room=next(e for e in m.by_type('IfcSpace') if e.Name=='Kitchen')
    bathroom=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    bathroom_signature=get_psets(bathroom)
    walls={e.Name:e for e in m.by_type('IfcWall') if e.Name in ['A','B','C','D']}
    assert walls['C'].GlobalId==get_psets(bathroom)['Bathroom_Survey']['SharedWallGlobalId']
    height=2.884
    from room_coordination import kitchen_y,kitchen_z
    origin_z=kitchen_z(room)
    origin_y=kitchen_y(room)
    ca=np.array([-.100,origin_y]);cb=ca+[0,2.996];da=ca+[8.306,0]
    delta=da-cb;distance=np.linalg.norm(delta);u=delta/distance
    along=(8.317**2-2.996**2+distance**2)/(2*distance)
    cross=math.sqrt(8.317**2-along**2)
    db=cb+along*u+cross*np.array([-u[1],u[0]])
    inside=[ca,da,db,cb]
    lengths=[float(np.linalg.norm(inside[(i+1)%4]-inside[i])) for i in range(4)]
    assert np.max(np.abs(np.array(lengths)-[8.306,2.996,8.317,2.996]))<1e-9
    # Offset lines outward, then intersect to form mitred exterior corners.
    construction=get_psets(room).get('Kitchen_WallConstruction',{})
    measured_thickness=construction.get('MasonryThicknessMm')
    wall_thickness={name:(measured_thickness if measured_thickness is not None else (200 if name=='C' else 300)) for name in ['A','B','C','D']}
    thickness=[wall_thickness[name]/1000 for name in ['A','D','B','C']]
    directions=[inside[(i+1)%4]-inside[i] for i in range(4)]
    outside_lines=[]
    for i,d in enumerate(directions):
        n=np.array([d[1],-d[0]])/np.linalg.norm(d)
        outside_lines.append(inside[i]+n*thickness[i])
    outside=[]
    for i in range(4):
        previous=(i-1)%4
        t=np.linalg.solve(np.column_stack([directions[previous],-directions[i]]),outside_lines[i]-outside_lines[previous])[0]
        outside.append(outside_lines[previous]+t*directions[previous])
    footprints={name:[inside[i],inside[(i+1)%4],outside[(i+1)%4],outside[i]] for i,name in enumerate(['A','D','B','C'])}
    def record(e,title,values):
        old=get_psets(e).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    opening_dimensions_measured=all(get_psets(r.RelatedOpeningElement).get('Kitchen_RoughOpeningSurvey',{}).get('WidthHeightAndOffsetConfirmed',False) for r in walls['A'].HasOpenings)
    opening_bottoms_measured=all(get_psets(r.RelatedOpeningElement).get('Kitchen_RoughOpeningSurvey',{}).get('BottomAboveRoughScreedMm') is not None for r in walls['A'].HasOpenings)
    record(room,'Kitchen_ConstructionSurvey',{
        'WallALengthMm':8306,'WallBLengthMm':8317,'WallCLengthMm':2996,'WallDLengthMm':2996,
        'RoughScreedToRoughCeilingMm':2884,'DimensionReference':'rough_inside_wall_faces',
        'HeightReference':'top_of_rough_screed_to_underside_of_rough_ceiling',
        'SharedWallCGlobalId':walls['C'].GlobalId,'SharedWallOtherRoom':'Bathroom wall D',
        'WallAContinuity':'common_yard_facing_run_with_bathroom_wall_A; local_bathroom_step_retained',
        'PlanAssumption':'A_perpendicular_to_fixed_C; four_lengths_exact; angles_and_diagonals_not_surveyed',
        'SurveyedAnglesDegrees':None,'SurveyedDiagonalMm':None,
        'FinishedFloorBuildUpMm':None,'KitchenToBathroomRoughFloorLevelDifferenceMm':get_psets(room).get('Kitchen_VerticalCoordination',{}).get('KitchenMinusBathroomRoughFloorMm'),
        'OpeningSurveyStatus':('all_rough_opening_sizes_offsets_and_bottom_levels_measured' if opening_bottoms_measured else 'rough_widths_heights_and_offsets_measured; window_sill_and_door_bottom_levels_pending') if opening_dimensions_measured else 'historical_dimensions_retained; rough_opening_dimensions_and_levels_pending',
        'FurnitureStatus':'existing_illustrative_layout_not_refitted_to_new_rough_shell'})
    record(room,'Kitchen_Survey',{'Data.Room.dimension_reference':'rough_inside_wall_faces',
        'Data.Room.width':None,'Data.Room.width_at_A':8306,'Data.Room.width_at_B':8317,
        'Data.Room.depth':2996,'Data.Room.height':2884,'Data.Room.wall_thickness':measured_thickness,
        'Data.Room.wall_thickness_reference':'masonry_without_external_insulation' if measured_thickness is not None else None,
        'Data.Axes.z':'above kitchen local rough-screed datum',
        'Data.FloorReferenceZ':0,'Data.CeilingReferenceZ':2884,
        'Data.DatumStatus':'local_rough_screed_reference; project_Z_from_Kitchen_CoordinationFrame; finish_build_up_unknown'})
    for name,wall in walls.items():
        solid=wall.Representation.Representations[0].Items[0]
        assert solid.is_a('IfcExtrudedAreaSolid')
        assert tuple(solid.Position.Location.Coordinates)==(0.,0.,0.)
        matrix=get_local_placement(wall.ObjectPlacement);inverse=np.linalg.inv(matrix)
        poly=footprints[name]
        local=[tuple((inverse@np.array([p[0]*1000,p[1]*1000,0,1]))[:2]) for p in poly+[poly[0]]]
        solid.SweptArea.OuterCurve.Points.CoordList=local;solid.Depth=2884.
        record(wall,'Kitchen_RoughWallSurvey',{'InsideLengthMm':{'A':8306,'B':8317,'C':2996,'D':2996}[name],
            'HeightAboveRoughScreedMm':2884,'ThicknessMm':wall_thickness[name],
            'ThicknessStatus':'confirmed_masonry_excluding_external_insulation' if measured_thickness is not None else ('confirmed_shared_C' if name=='C' else 'retained_historical_assumption_not_new_measurement'),
            'AnglesStatus':'coordination_geometry; not_surveyed'})
    record(walls['C'],'Bathroom_SharedWallD',{'FullSharedWallHeightPreservedMm':2884.,
        'HeightReference':'kitchen_rough_screed_to_rough_ceiling; local_cross_room_floor_levelling_pending'})
    record(walls['D'],'Kitchen_WallReference',{'Data.coordinate':None,
        'Data.description':'right wall; coordinated sloped plan from four measured side lengths'})
    record(walls['A'],'Kitchen_WallReference',{'Data.coordinate':origin_y*1000,
        'Data.description':'yard-facing wall; inside plane follows kitchen coordination frame'})
    record(walls['B'],'Kitchen_WallReference',{'Data.coordinate':origin_y*1000+2996,
        'Data.description':'rear wall; 8317 mm measured; angle derived under A/C right-angle assumption'})
    # Retain opening identities and offsets from C; their vertical survey is pending.
    openings=[]
    for rel in walls['A'].HasOpenings:
        opening=rel.RelatedOpeningElement;p=get_psets(opening)['Kitchen_OpeningSurvey']
        matrix=get_local_placement(opening.ObjectPlacement).copy();matrix[0,3]=-100+p['Data.offset_from_left']
        # Opening void spans masonry plus a 1 mm numerical allowance per face.
        opening_solid=opening.Representation.Representations[0].Items[0]
        opening_points=opening_solid.SweptArea.OuterCurve.Points
        previous_depth=max(v[1] for v in opening_points.CoordList)-min(v[1] for v in opening_points.CoordList)
        matrix[1,3]=origin_y*1000-(wall_thickness['A']+1)
        opening_points.CoordList=[(float(x),float(y*(wall_thickness['A']+2)/previous_depth)) for x,y in opening_points.CoordList]
        geometry.edit_object_placement(m,product=opening,matrix=matrix,is_si=False)
        for filling in opening.HasFillings:
            e=filling.RelatedBuildingElement;matrix=get_local_placement(e.ObjectPlacement).copy();matrix[0,3]=-100+p['Data.offset_from_left']
            matrix[1,3]=origin_y*1000
            geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=False)
        record(opening,'Kitchen_RoughSurveyCoordination',{'OffsetReference':'C_kitchen_face_at_A',
            'VerticalDimensionsStatus':('height_and_bottom_above_rough_screed_measured' if opening_bottoms_measured else 'rough_aperture_height_measured; bottom_level_unmeasured_display_only') if opening_dimensions_measured else 'inherited_historical_preview; rough_screed_sill_and_head_not_resurveyed'})
        openings.append((- .100+p['Data.offset_from_left']/1000,p['Data.width']/1000,p.get('Data.sill_height',p.get('DisplaySillHeightMm',0))/1000,p['Data.height']/1000))
    space_solid=room.Representation.Representations[0].Items[0]
    inverse=np.linalg.inv(get_local_placement(room.ObjectPlacement))
    space_solid.SweptArea.OuterCurve.Points.CoordList=[tuple((inverse@np.array([p[0]*1000,p[1]*1000,0,1]))[:2]) for p in inside+[inside[0]]]
    space_solid.Depth=2884.
    bath_a=next(e for e in m.by_type('IfcWall') if e.Name=='Bathroom Wall A')
    if not any(r.RelatingElement==walls['A'] and r.RelatedElement==bath_a for r in m.by_type('IfcRelConnectsElements')):
        m.create_entity('IfcRelConnectsElements',GlobalId=ifcopenshell.guid.new(),Name='Common yard-facing A wall run',RelatingElement=walls['A'],RelatedElement=bath_a)
    # Build light-weight display meshes, including the three retained A openings.
    def clip(poly,x,keep):
        result=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            aa=keep*(a[0]-x)>=-1e-10;bb=keep*(b[0]-x)>=-1e-10
            if aa:result.append(a)
            if aa!=bb:result.append(a+(b-a)*(x-a[0])/(b[0]-a[0]))
        return result
    def prism(poly,za,zb):
        n=len(poly);vv=[(float(p[0]),float(p[1]),z) for z in (za,zb) for p in poly]
        ff=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        return vv,ff
    shapes={}
    for name,poly in footprints.items():
        if name!='A':shapes[name]=prism(poly,0,height);continue
        pieces=[];cursor=min(p[0] for p in poly)
        for x,w,sill,h in sorted(openings):
            for lo,hi,za,zb in [(cursor,x,0,height),(x,x+w,0,sill),(x,x+w,sill+h,height)]:
                if hi-lo>1e-9 and zb-za>1e-9:
                    pp=clip(clip(poly,lo,1),hi,-1)
                    if len(pp)>2:pieces.append(prism(pp,za,zb))
            cursor=x+w
        pp=clip(poly,cursor,1)
        if len(pp)>2:pieces.append(prism(pp,0,height))
        vv=[];ff=[]
        for v,f in pieces:
            count=len(vv);vv.extend(v);ff.extend(tuple(i+count for i in face) for face in f)
        shapes[name]=vv,ff
    def mesh_update(obj,vertices,faces):
        materials=list(obj.data.materials)
        mesh=bpy.data.meshes.new(obj.name+' measured shell');mesh.from_pydata([(x,y,z+origin_z) for x,y,z in vertices],[],faces);mesh.update()
        for material in materials:mesh.materials.append(material)
        obj.data=mesh;obj.matrix_world=np.eye(4).tolist()
    for name,wall in walls.items():
        for obj in list(bpy.data.objects):
            if obj.type!='MESH' or obj.get('RepresentationNote'):continue
            if obj.get('IFC GlobalId')==wall.GlobalId or obj.name=='IFC Kitchen Wall '+name:
                mesh_update(obj,*shapes[name]);obj['IFC GlobalId']=wall.GlobalId
    floor=[tuple(p)+(0.,) for p in inside]
    for obj in list(bpy.data.objects):
        if obj.name in ['Kitchen floor reference','Floor_Reference'] and obj.type=='MESH':mesh_update(obj,floor,[(0,1,2,3)])
        if obj.name=='Ceiling_Reference':mesh_update(obj,[(p[0],p[1],height) for p in inside],[(0,1,2,3)])
    legacy=bpy.data.scenes['Kitchen']
    for name,key in [('Wall_Left','C'),('Wall_Right','D'),('Wall_Back','B')]:
        if name in legacy.objects:mesh_update(legacy.objects[name],*shapes[key])
    old_a=[o for o in legacy.objects if o.name.startswith('Wall_A_')]
    if old_a:
        first=old_a[0];mesh_update(first,*shapes['A']);first.name='Kitchen rough wall A'
        for obj in old_a[1:]:bpy.data.objects.remove(obj,do_unlink=True)
    elif 'Kitchen rough wall A' in legacy.objects:mesh_update(legacy.objects['Kitchen rough wall A'],*shapes['A'])
    # A dedicated survey scene keeps measured shell and legacy furniture distinct.
    sn='Kitchen - rough survey';scene=bpy.data.scenes.get(sn) or bpy.data.scenes.new(sn)
    col=bpy.data.collections.get('Kitchen rough survey annotations') or bpy.data.collections.new('Kitchen rough survey annotations')
    if col.name not in scene.collection.children:scene.collection.children.link(col)
    for obj in list(col.objects):bpy.data.objects.remove(obj,do_unlink=True)
    for name in ['A','B','C','D','Kitchen floor reference']:
        obj=bpy.data.objects.get(name)
        if obj and obj.name not in scene.objects:scene.collection.objects.link(obj)
    mat=bpy.data.materials.get('Kitchen survey dimensions') or bpy.data.materials.new('Kitchen survey dimensions');mat.diffuse_color=(1,.65,.12,1)
    def text(body,position,size=.16):
        data=bpy.data.curves.new(body,'FONT');data.body=body;data.size=size;data.align_x='CENTER'
        obj=bpy.data.objects.new(body,data);col.objects.link(obj);obj.location=(position[0],position[1]+origin_y,position[2]+origin_z);data.materials.append(mat)
    text('A · 8306 mm',(4.05,-.60,.01));text('B · 8317 mm',(4.05,3.55,.01))
    text('C · 2996 mm\nshared with bathroom D',(-1.05,1.50,.01),.12)
    text('D · 2996 mm',(9.15,1.50,.01),.12)
    text('ROUGH HEIGHT 2884 mm\nA/C right angle assumed; diagonals pending',(4.05,1.25,.02),.14)
    curve=bpy.data.curves.new('Kitchen rough ceiling outline','CURVE');curve.dimensions='3D';curve.bevel_depth=.005
    spline=curve.splines.new('POLY');spline.points.add(4)
    for p,v in zip(spline.points,inside+[inside[0]]):p.co=(float(v[0]),float(v[1]),height+origin_z,1)
    obj=bpy.data.objects.new('Kitchen rough ceiling outline',curve);col.objects.link(obj);curve.materials.append(mat)
    obj['IFC_SourceGlobalId']=room.GlobalId
    scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
    scene['Datum']='Kitchen local rough screed Z=0; project elevation follows Kitchen_CoordinationFrame'
    scene['Survey']='A8306 B8317 C2996 D2996 H2884 mm; A/C perpendicular is a coordination assumption'
    # No bathroom fitting, marker or surveyed room size is altered.
    assert get_psets(bathroom)==bathroom_signature
    assert original=={e.GlobalId for e in m.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    m.write(str(project/'models/house.ifc'))
    report={'schema_errors':0,'original_product_ids_retained':True,'inside_lengths_mm':dict(zip(['A','D','B','C'],[v*1000 for v in lengths])),
        'rough_height_mm':2884,'wall_masonry_thickness_mm':wall_thickness,'wall_material':construction.get('Material'),
        'external_insulation_included_in_thickness':False if measured_thickness is not None else None,
        'shared_C_thickness_mm':wall_thickness['C'],'shared_C_kitchen_x_mm':-100,'shared_C_bathroom_x_mm':-300,
        'inside_corners_project_mm':[(v*1000).tolist() for v in inside],
        'plan_assumption':'A perpendicular to fixed C; angles and diagonals unmeasured',
        'rough_floor_level_relation_to_bathroom':get_psets(room).get('Kitchen_VerticalCoordination',{}),
        'openings':('measured_rough_widths_heights_offsets_and_bottom_levels' if opening_bottoms_measured else 'measured rough widths/heights/offsets; sill/bottom levels display proposals') if opening_dimensions_measured else 'legacy sizes and vertical levels, not newly surveyed','furniture':'legacy illustrative layout not refitted',
        'wall_A':'common yard-facing continuation with bathroom A; original wall identities retained'}
    (project/'exports/kitchen_rough_survey.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.context.window.scene=scene
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
            space.region_3d.view_location=(4.05,1.50,1.10);space.region_3d.view_distance=12
            space.region_3d.view_rotation=Vector((3,-5,7)).to_track_quat('Z','Y');space.region_3d.view_perspective='ORTHO'
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(project/'models/house_preview.blend'))
    return report
