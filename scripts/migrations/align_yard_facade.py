"""Kitchen -200 mm Y; bathroom A masonry200, omit reported100 insulation.

Coordinate the measured bathroom frame so its stepped A face at the kitchen
joint shares kitchen A's outside plane. Retain the surveyed46 mm local step.
This replaces the inconsistent old bootstrap bathroom A representation.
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
import sys,importlib,json
import numpy as np,bpy
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import geometry,pset
from ifcopenshell.util.element import get_psets,get_container
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector


def build(project):
    project=Path(project);sys.path.insert(0,str(project/'scripts'))
    import two_scene_workspace
    two_scene_workspace.restore_sources(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    kitchen=next(e for e in m.by_type('IfcSpace') if e.Name=='Kitchen')
    bath=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
    boiler=next(e for e in m.by_type('IfcSpace') if e.Name=='Boiler room')
    assert not get_psets(kitchen).get('Kitchen_CoordinationFrame'),'Facade migration already applied'
    ids={e.GlobalId for e in m.by_type('IfcProduct')}
    old_survey=get_psets(bath)['Bathroom_ConstructionSurvey'].copy()
    kitchen_dy=-200
    step=old_survey['WallAStepDepthMm']
    frame_y=kitchen_dy-step  # -.246m, so local near-A plane +.046 maps to -.200
    bathroom_dy=frame_y-(-139)
    frame=np.array([-4.179,frame_y/1000,-.100])
    def record(e,title,values):
        old=get_psets(e).get(title);group=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=title)
        pset.edit_pset(m,pset=group,properties=values)
    def expand(items):
        result=set(items);queue=list(items)
        while queue:
            e=queue.pop();children=[]
            for r in getattr(e,'IsDecomposedBy',[]):children.extend(r.RelatedObjects)
            for r in getattr(e,'IsNestedBy',[]):children.extend(r.RelatedObjects)
            for r in getattr(e,'HasOpenings',[]):children.append(r.RelatedOpeningElement)
            for r in getattr(e,'HasFillings',[]):children.append(r.RelatedBuildingElement)
            for child in children:
                if child.is_a('IfcProduct') and child not in result:result.add(child);queue.append(child)
        return result
    k=set([kitchen]);b=set([bath,boiler])
    for e in m.by_type('IfcProduct'):
        c=get_container(e)
        if c==kitchen:k.add(e)
        elif c in (bath,boiler):b.add(e)
        if e.is_a('IfcWall'):
            if e.Name in ['A','B','C','D']:k.add(e)
            elif (e.Name or '').lower().startswith(('bathroom','boiler room')):b.add(e)
    k=expand(k);b=expand(b)-k
    transforms={e:get_local_placement(e.ObjectPlacement).copy() for e in k|b if e.ObjectPlacement}
    for e,matrix in transforms.items():
        matrix[1,3]+=kitchen_dy if e in k else bathroom_dy
        geometry.edit_object_placement(m,product=e,matrix=matrix,is_si=False)
    record(kitchen,'Kitchen_CoordinationFrame',{'InsideWallAProjectYMm':-200,'UserTranslationTowardYardMm':200,
        'KitchenAOutsideProjectYMm':-400,'Reference':'bathroom_A_outside_at_shared_joint',
        'LocalSurveyAndInternalOffsetsUnchanged':True})
    record(bath,'Bathroom_CoordinationFrame',{'LocalToProjectXMm':-4179,'LocalToProjectYMm':frame_y,
        'LocalToProjectZMm':-100,'PlanFrameCorrectionYMm':bathroom_dy,
        'AtKitchenJointInsideAYMm':-200,'AtKitchenJointOutsideAYMm':-400,
        'Reference':'user_confirmed_common_external_A_face_at_joint; surveyed46mm_step_retained'})
    record(boiler,'BoilerRoom_CoordinationFrame',{'ProjectYCorrectionMm':bathroom_dy,
        'Reference':'follow_bathroom_shared_C_wall_and_door; local_room_dimensions_unchanged'})
    record(bath,'Bathroom_WallAConstruction',{'MasonryThicknessMm':200,'ExteriorInsulationReportedMm':100,
        'ExteriorInsulationModeledMm':0,'ExteriorInsulationStatus':'temporarily_omitted_at_user_request',
        'MasonryMaterial':'unselected','KitchenJointOutsideProjectYMm':-400,'LocalStepPreservedMm':step})
    wall_a=next(e for e in m.by_type('IfcWall') if e.Name=='Bathroom Wall A')
    record(wall_a,'Bathroom_WallAConstruction',{'MasonryThicknessMm':200,'ExteriorInsulationReportedMm':100,
        'ExteriorInsulationModeledMm':0,'InsulationTemporarilyOmitted':True,'JointOutsideProjectYMm':-400})
    # Update source project-coordinate objects; local bathroom authoring objects stay local.
    kitchen_names={o['SceneViewSource'] for o in bpy.data.objects if o.get('SceneViewRoom')=='Kitchen' and o.get('SceneViewSource')}
    kitchen_sources={bpy.data.objects[n] for n in kitchen_names if n in bpy.data.objects}
    kitchen_sources.update(bpy.data.scenes['Kitchen'].objects)
    generated_shell={'A','B','C','D','Kitchen floor reference','Floor_Reference','Ceiling_Reference','Wall_Left','Wall_Right','Wall_Back','Kitchen rough wall A','Kitchen rough ceiling outline'}
    kitchen_sources={o for o in kitchen_sources if o.type in ('MESH','CURVE','FONT') and o.name not in generated_shell and not any(c.name=='Kitchen rough survey annotations' for c in o.users_collection)}
    global_sources=set()
    for name in ['Kitchen and Bathroom - IFC preview','House - kitchen bathroom boiler room','Bathroom cutaway render','Kitchen and Bathroom - survey preview']:
        global_sources.update(bpy.data.scenes[name].objects)
    bath_guids={e.GlobalId for e in b}
    b_sources=set()
    for o in global_sources:
        if o.type not in ('MESH','CURVE','FONT') or o in kitchen_sources or o.name in generated_shell:continue
        guid=o.get('IFC GlobalId') or o.get('IFC_GlobalId') or o.get('IFC_SourceGlobalId')
        n=o.name.lower()
        if guid in bath_guids or any(word in n for word in ['bathroom','boiler room','hygiene','regular shower','mirror','vanity','vessel basin','schematic basin','parva','duravit','concept | washer']):b_sources.add(o)
    # Capture before parenting updates; apply exactly one translation per object.
    moves={o:(o.matrix_world.copy(),kitchen_dy/1000) for o in kitchen_sources}
    moves.update({o:(o.matrix_world.copy(),bathroom_dy/1000) for o in b_sources})
    for o,(matrix,dy) in moves.items():matrix.translation.y+=dy;o.matrix_world=matrix
    bpy.context.view_layer.update()
    context=next(c for c in m.by_type('IfcGeometricRepresentationSubContext') if c.ContextIdentifier=='Body')
    rough=bpy.data.scenes['Bathroom - rough survey']
    vertices=[];faces=[]
    for name in ['Wall A - full height','Wall A continuation face','Wall A above yard doorway']:
        src=rough.objects[name];points=[np.array(tuple(src.matrix_world@v.co))+frame for v in src.data.vertices]
        start=len(vertices);vertices.extend(points);vertices.extend(p+[0,-.200,0] for p in points)
        faces.extend(tuple(start+i for i in f) for f in [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    inv=np.linalg.inv(get_local_placement(wall_a.ObjectPlacement))
    local=[tuple((inv@np.array([*(v*1000),1.]))[:3]/1000) for v in vertices]
    for rep in list(wall_a.Representation.Representations):
        geometry.unassign_representation(m,product=wall_a,representation=rep);geometry.remove_representation(m,representation=rep)
    rep=geometry.add_mesh_representation(m,context=context,vertices=[local],faces=[faces]);geometry.assign_representation(m,product=wall_a,representation=rep)
    # Use the measured stepped plan for the space instead of its bootstrap rectangle.
    floor=rough.objects['Rough screed - local Z0'];inv=np.linalg.inv(get_local_placement(bath.ObjectPlacement))
    local_xy=[]
    for v in floor.data.vertices:
        world=(np.array(tuple(floor.matrix_world@v.co))+frame)*1000
        local_xy.append(tuple((inv@np.array([*world,1.]))[:2]))
    body=bath.Representation.Representations[0].Items[0]
    if body.is_a('IfcExtrudedAreaSolid'):body.SweptArea.OuterCurve.Points.CoordList=local_xy+[local_xy[0]]
    assert get_psets(bath)['Bathroom_ConstructionSurvey']==old_survey
    m.write(str(project/'models/house.ifc'))
    import kitchen_rough_survey,house_scene_views
    importlib.reload(kitchen_rough_survey);importlib.reload(house_scene_views)
    kitchen_rough_survey.build(project);house_scene_views.build(project)
    m=ifcopenshell.open(str(project/'models/house.ifc'))
    assert ids=={e.GlobalId for e in m.by_type('IfcProduct')}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(m,log);assert not log.statements,log.statements[:3]
    # Exact common exterior at the shared joint; no Z/size changes to service runs.
    ka=next(e for e in m.by_type('IfcWall') if e.Name=='A');mat=get_local_placement(ka.ObjectPlacement)
    coords=ka.Representation.Representations[0].Items[0].SweptArea.OuterCurve.Points.CoordList
    outer=min((mat@np.array([*p,0,1]))[1] for p in coords)
    bath_joint=step+frame_y-200
    assert abs(outer-bath_joint)<1e-6 and abs(outer+400)<1e-6
    report={'schema_errors':0,'kitchen_project_translation_Y_mm':-200,
        'bathroom_wall_A_masonry_mm':200,'bathroom_external_insulation_reported_mm':100,
        'bathroom_external_insulation_modeled_mm':0,'common_exterior_Y_at_joint_mm':outer,
        'bathroom_local_to_project_Y_mm':frame_y,'bathroom_boiler_coordination_correction_Y_mm':bathroom_dy,
        'existing_local_A_step_retained_mm':step,'inside_survey_dimensions_preserved':True,
        'original_product_ids_preserved':True,'scene_count':len(bpy.data.scenes)}
    (project/'exports/yard_facade_alignment.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report
