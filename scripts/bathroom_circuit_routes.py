"""Author bathroom circuit route proposals and a shower heating-zone reference."""
import csv
import json
from pathlib import Path

import bpy
import ifcopenshell
import numpy as np
from ifcopenshell.api import geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from ifcopenshell.util.representation import get_context
from mathutils import Matrix, Vector

from bathroom_cable_routes import tube
from bathroom_tile_layout import bounds, points as world_points
from bathroom_lighting_and_shelves import prism
from room_coordination import bathroom_offset

LIGHT = 'ВВГнг 3×1,5 мм²'
POWER = 'ВВГнг 3×2,5 мм²'
SWITCH = 'ВВГнг 2×1,5 мм²'


def build(project):
    project = Path(project)
    path = project/'models/house.ifc'
    model = ifcopenshell.open(str(path))
    room = next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset = Vector(bathroom_offset(room))
    context = get_context(model,'Model','Body','MODEL_VIEW')
    src = bpy.data.collections['Bathroom cable routes']
    obj = bpy.data.objects
    schem = bpy.data.collections['VIEW | schematic | Bathroom | Services']
    furniture = bpy.data.collections['VIEW | furniture | Bathroom | Services']
    cable_by_tag = {e.Tag:e for e in model.by_type('IfcCableSegment') if e.Tag}

    def props(product,key,values):
        old = get_psets(product).get(key)
        group = model.by_id(old['id']) if old else pset.add_pset(model,product=product,name=key)
        pset.edit_pset(model,pset=group,properties=values)

    def centre(name):
        a,b=bounds(obj[name])
        return Vector(tuple((i+j)/2 for i,j in zip(a,b)))

    def box_axis(name):
        return centre(name)

    # All coordinates below use the saved bathroom rough-screed frame.
    def local(project_point):
        return Vector(project_point)-offset

    board_obj = obj['Kitchen distribution board K-DB-01']
    board_guid = board_obj['IFC GlobalId']
    board_back = board_obj.location
    board = local((board_back.x+.050,board_back.y+.150,board_back.z+.185))
    entry = Vector((3.879,.175,2.3675))
    common = [board,Vector((board.x,entry.y,entry.z)),entry]
    d_level = 2.3675
    b_level = 2.185
    corner_b = (3.879,2.139,b_level)
    corner_a = (3.879,.046,2.360)
    step_near = (2.608,.046,2.360)
    step_far = (2.608,0,2.360)
    corner_c = (.002,0,2.360)
    upper_a = [*common,corner_a,step_near,step_far]
    b_run = [*common,(3.879,.343,d_level),corner_b]
    jb1 = obj['Bathroom wall C existing junction box 1'].location.copy()
    jb2 = obj['Bathroom wall C existing junction box 2'].location.copy()
    mirror = centre('Bathroom wall B junction box above left mirror light')
    mirror = Vector((mirror.x,2.1455,2.161))
    a = [box_axis(f'Bathroom wall A backbox {i}') for i in (1,2,3)]
    b = [box_axis(f'Bathroom washer socket box {i}') for i in (1,2,3)]
    d = [box_axis(f'Entrance hollow backbox {i}') for i in (1,2,3,4)]
    main = obj['Bathroom central ceiling light · Ø400'].location.copy()
    grille = obj['Bathroom wall A ventilation grille Ø125'].location.copy()
    shower = [obj['Bathroom shower ceiling light · '+name].location.copy() for name in
              ('entrance / wall D','wall B / wall D','wall B / partition','entrance / partition')]
    curb = max(bounds(obj[name])[1][1] for name in ('AAC C01-1','AAC C01-2'))
    partition = bounds(obj['Finished shower partition'])[1][0]
    far_x = bounds(obj['Finished kitchen-side wall'])[1][0]
    far_y = bounds(obj['Wall B concrete ring beam'])[0][1]
    tile_z = bounds(obj['Floor tile 600 nominal'])[1][2]
    heat_point = (far_x,curb,tile_z)
    d4_floor = (3.89,d[3].y,tile_z)
    boiler_entry = local((-4.65,float(jb2.y+offset.y),2.10))

    ceiling = world_points(obj['Sloping ceiling - cutaway'])
    wall_d = 3.879
    d_axis_x = wall_d + .006
    d_axis_z = 2.3675
    d2_y = d[1].y
    row_b_depth = 2.1515
    row_b_z = b[1].z

    def ceiling_riser(y):
        branch = Vector((d_axis_x, y, d_axis_z+(b_level-d_axis_z)*(y-.343)/(2.139-.343)))
        front = ceiling[1]
        rear = ceiling[2]
        top = front[2]+(rear[2]-front[2])*(y+.0125-front[1])/(rear[1]-front[1])
        return branch, Vector((d_axis_x,y,top-.003)), top

    main_branch, main_top, main_soffit = ceiling_riser(main.y)
    shower_branch, shower_top, shower_soffit = ceiling_riser(shower[0].y)
    d2_row = (d_axis_x,d2_y,d[1].z)
    d2_upper = (d_axis_x,d2_y,d_axis_z)
    d4_upper = (d_axis_x,.343,d_axis_z)
    mirror_b2 = (b[1].x,row_b_depth,row_b_z)
    mirror_upper = (b[1].x,2.146,b_level)
    mirror_jb_upper = (mirror.x,2.146,b_level)
    main_ceiling = [main_branch,main_top,(main.x,main.y,main_top.z),main]
    shower_ceiling = [shower_branch,shower_top,(shower[0].x,shower[0].y,shower_top.z),shower[0]]
    recesses = [
        ('Bathroom wall D ceiling chase to main light - proposed recess','D',
         (wall_d,main.y-.0125,main_branch.z-.010),(wall_d+.025,main.y+.0125,main_soffit)),
        ('Bathroom wall D ceiling chase to shower lights - proposed recess','D',
         (wall_d,shower[0].y-.0125,shower_branch.z-.010),(wall_d+.025,shower[0].y+.0125,shower_soffit)),
        ('Bathroom wall B backboxes B-02 to B-03 chase link - proposed recess','B',
         (bounds(obj['Bathroom washer socket box 2'])[1][0]-.001,2.139,row_b_z-.0125),
         (bounds(obj['Bathroom washer socket box 3'])[0][0]+.001,2.164,row_b_z+.0125)),
        ('Bathroom wall D backboxes D-01 to D-02 chase link - proposed recess','D',
         (wall_d,bounds(obj['Entrance hollow backbox 1'])[1][1]-.001,d[1].z-.0125),
         (wall_d+.025,bounds(obj['Entrance hollow backbox 2'])[0][1]+.001,d[1].z+.0125)),
        ('Bathroom wall D backboxes D-02 to D-03 chase link - proposed recess','D',
         (wall_d,bounds(obj['Entrance hollow backbox 2'])[1][1]-.001,d[1].z-.0125),
         (wall_d+.025,bounds(obj['Entrance hollow backbox 3'])[0][1]+.001,d[1].z+.0125)),
    ]
    assert main_top.z>main_branch.z and shower_top.z>shower_branch.z

    proposed = [
        ('SO-A01',POWER,'K-DB-01 → A-02', [*upper_a,(a[1].x,0,2.360),a[1]], 'socket'),
        ('SO-A02',POWER,'A-02 → A-01', [a[1],a[0]], 'socket'),
        ('SO-A03',POWER,'A-02 → A-03', [a[1],a[2]], 'socket'),
        ('SO-B01',POWER,'K-DB-01 → B-02', [*b_run,(b[1].x,2.139,b_level),b[1]], 'socket'),
        ('SO-B02',POWER,'B-02 → B-01', [b[1],b[0]], 'socket'),
        ('LT-M01',LIGHT,'K-DB-01 → JB-B', [*b_run,(mirror.x,2.139,b_level),mirror], 'light'),
        ('SW-M01',SWITCH,'B-03 → JB-B', [b[2],(b[2].x,row_b_depth,row_b_z),mirror_b2,mirror_upper,mirror_jb_upper,mirror], 'switch'),
        ('LT-P01',LIGHT,'K-DB-01 → плафон', [*common,d4_upper,*main_ceiling], 'light'),
        ('SW-P01',SWITCH,'D-01 → точка підключення плафона', [d[0],(d_axis_x,d[0].y,d[0].z),d2_row,d2_upper,d4_upper,*main_ceiling], 'switch'),
        ('VE-01',None,'K-DB-01 → зона вентиляційного виводу A', [*common,corner_a,(grille.x,.046,2.360),grille], 'light'),
        ('SW-V01',SWITCH,'D-02 → зона вентиляційного виводу A', [d[1],(3.879,d[1].y,d_level),corner_a,(grille.x,.046,2.360),grille], 'switch'),
        ('SW-S01',SWITCH,'D-03 → K-DB-01 / керування БЖ', [d[2],(d_axis_x,d[2].y,d[2].z),d2_row,d2_upper,*reversed(common)], 'switch'),
        ('LV-S01',None,'K-DB-01 / БЖ 12 В → душовий світильник біля D', [*common,d4_upper,*shower_ceiling], 'low voltage'),
        ('LV-S02',None,'Душ, D / вхід → D / B', [shower[0],shower[1]], 'low voltage'),
        ('LV-S03',None,'Душ, D / B → перегородка / B', [shower[1],shower[2]], 'low voltage'),
        ('LV-S04',None,'Душ, перегородка / B → перегородка / вхід', [shower[2],shower[3]], 'low voltage'),
        ('FH-P01',POWER,'K-DB-01 → D-04', [*common,(3.879,d[3].y,d_level),d[3]], 'heat'),
        ('FH-L01',None,'Кінець FH-01 → край зони обігріву душу', [d4_floor,heat_point], 'heat'),
        ('SO-C01',POWER,'K-DB-01 → JB1; групу уточнити', [*upper_a,corner_c,jb1], 'socket'),
        ('LT-C01',LIGHT,'K-DB-01 → JB2; групу уточнити', [*upper_a,corner_c,jb1,jb2], 'light'),
        ('BL-C01','4 мм² · тип і жили відкриті','K-DB-01 → вхід у котельню через зону JB2', [*upper_a,corner_c,jb1,jb2,boiler_entry], 'boiler'),
    ]
    palette = {'socket':(.10,.46,.89),'light':(.98,.62,.10),'switch':(.84,.37,.12),
               'low voltage':(.08,.62,.61),'heat':(.65,.27,.82),'boiler':(.42,.36,.29)}
    statuses = {
        'VE-01':'Вентилятор і тип живлення не вибрані',
        'SW-V01':'Кінцевий вивід біля вентиляційної втулки; клеми відкриті',
        'SW-S01':'Роль жил і схема блока живлення відкриті',
        'FH-L01':'Резерв траси до краю зони; підвід системи не вибрано',
        'SO-C01':'JB1 і відповідність окремим колам попередні',
        'LT-C01':'JB2 і відповідність окремим колам попередні',
        'BL-C01':'До входу в котельню; довжина до клем ТЕНів не визначена',
    }

    def link_view(source,style,target):
        name=f'VIEW {style} Bathroom | '+source.name
        view=obj.get(name)
        if view is None:
            view=source.copy()
            view.name=name
            target.objects.link(view)
            view.parent=obj[f'VIEW frame | {style} | Bathroom']
            view.matrix_parent_inverse=Matrix.Identity(4)
            follow=view.constraints.new('COPY_TRANSFORMS')
            follow.target=source
            follow.target_space='WORLD'
            follow.owner_space='LOCAL'
        view.data=source.data
        view['SceneViewSource']=source.name
        view['SceneViewStyle']=style
        view['SceneViewRoom']='Bathroom'

    def author(name, entity, verts, faces, color):
        if entity.Representation:
            for old in list(entity.Representation.Representations):
                geometry.unassign_representation(model,product=entity,representation=old)
                geometry.remove_representation(model,representation=old)
        rep=geometry.add_mesh_representation(model,context=context,vertices=[verts],faces=[faces])
        geometry.assign_representation(model,product=entity,representation=rep)
        matrix=np.eye(4)
        matrix[:3,3]=offset
        geometry.edit_object_placement(model,product=entity,matrix=matrix,is_si=True)
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        material=bpy.data.materials.get('Electrical route '+color) or bpy.data.materials.new('Electrical route '+color)
        material.diffuse_color=(*palette[color],1)
        mesh.materials.append(material)
        source=obj.get(name)
        if source is None:
            source=obj.new(name,mesh)
            src.objects.link(source)
        else:
            source.data=mesh
        source['IFC GlobalId']=entity.GlobalId
        source['EngineeringCategory']='Services'
        source['EngineeringRoom']='Bathroom'
        return source

    rows=[]
    for mark,spec,endpoints,vertices,color in proposed:
        points=[Vector(v) for v in vertices]
        assert all((a-b).length>.001 for a,b in zip(points,points[1:])),mark
        name='Bathroom cable '+mark
        entity=cable_by_tag.get(mark)
        if entity is None:
            entity=root.create_entity(model,ifc_class='IfcCableSegment',predefined_type='CABLESEGMENT',
                                      name=mark+' · '+endpoints)
            entity.Tag=mark
            spatial.assign_container(model,products=[entity],relating_structure=room)
        source=author(name,entity,*tube(points),color)
        source['CableMark']=mark
        source['CablePurpose']=endpoints
        source['CableRouteRevision']='proposed circuit routes'
        length=round(sum((a-b).length for a,b in zip(points,points[1:]))*1000)
        status=statuses.get(mark,'Проєктний маршрут; проходи, клеми й укладання погодити')
        dimension = 4 if mark=='BL-C01' else None
        props(entity,'Bathroom_CableRoute',{'Mark':mark,'Purpose':endpoints,'Endpoints':endpoints,
              'BoardGlobalId':board_guid,'RouteLengthMm':length,'UserCableSpecification':spec or 'Open',
              'ConductorCrossSectionMm2':dimension,'Status':status,'RouteRevision':'Proposed'})
        for style,target in [('schematic',schem),('furniture',furniture)]:
            link_view(source,style,target)
        rows.append((mark,spec or 'Уточнити',endpoints,length,status))

    for name,wall,lo,hi in recesses:
        entity=next((e for e in model.by_type('IfcBuildingElementProxy') if e.Name==name),None)
        if entity is None:
            entity=root.create_entity(model,ifc_class='IfcBuildingElementProxy',name=name)
            spatial.assign_container(model,products=[entity],relating_structure=room)
        source=author(name,entity,*prism(lo,hi),'switch')
        props(entity,'Bathroom_EntranceElectricalCoordination',{
            'Wall':wall,'NominalSectionMm':'25 × 25',
            'Purpose':'Electrical chase envelope for cable coordination; substrate remains uncut'})
        for style,target in [('schematic',schem),('furniture',furniture)]:
            link_view(source,style,target)

    # Keep the old marks in the record while excluding them from the active takeoff.
    for mark in ('SO-01','LT-01'):
        entity=cable_by_tag[mark]
        props(entity,'Bathroom_CableRoute',{'RouteRevision':'Superseded by dedicated circuit; exclude from takeoff'})
        source=obj['Bathroom cable '+mark]
        source['Status']='superseded provisional routing'
        source.hide_render=True
        source.hide_viewport=True
        for view in obj:
            if view.get('SceneViewSource')==source.name:
                view.hide_render=True
                view.hide_viewport=True

    # The perimeter is a coordination reference for the heated area.
    perimeter=[(partition,curb,tile_z),(far_x,curb,tile_z),
               (far_x,far_y,tile_z),(partition,far_y,tile_z)]
    name='Bathroom shower heating perimeter reference'
    area=next((e for e in model.by_type('IfcAnnotation') if e.Name==name),None)
    if area is None:
        area=root.create_entity(model,ifc_class='IfcAnnotation',name=name)
        spatial.assign_container(model,products=[area],relating_structure=room)
    verts,faces=[],[]
    for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):
        p,f=tube([Vector(a),Vector(b)])
        faces.extend(tuple(len(verts)+i for i in face) for face in f)
        verts.extend(p)
    source=author(name,area,verts,faces,'heat')
    source['ElectricalHeatingZone']=True
    source['ElectricalZoneWidthMm']=round((far_x-partition)*1000)
    source['ElectricalZoneLengthMm']=round((far_y-curb)*1000)
    props(area,'Bathroom_HeatingZoneCoordination',{'Purpose':'Heating perimeter reference; heating element not selected',
        'ZoneWidthMm':round((far_x-partition)*1000),'ZoneDepthMm':round((far_y-curb)*1000),
        'Location':'Inside shower curb, at finish reference elevation'})
    for style,target in [('schematic',schem),('furniture',furniture)]:
        link_view(source,style,target)

    for mark,spec in [('LT-02',LIGHT),('LT-03',LIGHT),('LT-04',SWITCH)]:
        e=cable_by_tag[mark]
        record=get_psets(e)['Bathroom_CableRoute']
        props(e,'Bathroom_CableRoute',{'UserCableSpecification':spec})
        rows.append((mark,spec,record['Purpose'],record['RouteLengthMm'],'Наявна траса'))
    for mark in ('FH-01','RS-01'):
        e=cable_by_tag[mark]
        record=get_psets(e)['Bathroom_CableRoute']
        rows.append((mark,'Уточнити',record['Purpose'],record['RouteLengthMm'],
                     'Спуск до підлоги; тип підводу системи уточнити' if mark=='FH-01' else 'Резерв; призначення відкрите'))

    temp=path.with_suffix('.ifc.tmp')
    model.write(str(temp))
    check=ifcopenshell.open(str(temp))
    assert len([e for e in check.by_type('IfcCableSegment') if e.Tag in {v[0] for v in proposed}])==len(proposed)
    temp.replace(path)

    q=project/'models/bathroom_electrical_connections.json'
    data=json.loads(q.read_text(encoding='utf8'))
    data['proposed_routes']=[{'mark':mark,'cable':spec if spec!='Уточнити' else None,
                              'endpoints':endpoints,'length_mm':length,'status':status}
                             for mark,spec,endpoints,length,status in rows]
    q.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    report=project/'exports/bathroom_electrical_cable_takeoff.csv'
    with report.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream,delimiter=';')
        writer.writerow(['Марка траси','Кабель','Ділянка','Довжина, м','Статус'])
        for mark,spec,ends,length,status in rows:
            writer.writerow([mark,spec,ends,format(length/1000,'.3f').replace('.',','),status])
    return rows
