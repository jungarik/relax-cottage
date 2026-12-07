"""Electrical coordination views derived from the saved bathroom sources."""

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
import bpy
from mathutils import Vector
import ifcopenshell

TITLE='03 House - electrical'


def build(project, *, allow_recreate=False):
    if not allow_recreate:
        raise RuntimeError(
            'The electrical saved scene was removed from the approved two-scene set. '
            'Do not recreate it without an explicit user request.'
        )
    scene=bpy.data.scenes.get(TITLE) or bpy.data.scenes.new(TITLE)
    schematic=bpy.data.scenes['01 House - schematic']
    scene['AuthoritativeModel']='models/house.ifc'
    scene['Views']='Frame 1: installation. Frame 2: connection diagram. Frame 3: chase elevations.'
    frame=bpy.data.objects['VIEW frame | schematic | Bathroom']
    linked=bpy.data.collections.get('Electrical | Linked installation') or bpy.data.collections.new('Electrical | Linked installation')
    graphics=bpy.data.collections.get('Electrical | Views and diagram') or bpy.data.collections.new('Electrical | Views and diagram')
    for col in (linked,graphics):
        if col.name not in scene.collection.children: scene.collection.children.link(col)
    for obj in list(linked.objects): linked.objects.unlink(obj)
    for obj in list(graphics.objects):
        data=obj.data
        bpy.data.objects.remove(obj,do_unlink=True)
        if data.users==0:
            if isinstance(data,bpy.types.Camera): bpy.data.cameras.remove(data)
            elif isinstance(data,bpy.types.Mesh): bpy.data.meshes.remove(data)
            else: bpy.data.curves.remove(data)
    linked.objects.link(frame)
    terms=('wire chase','wire outlet','cable','junction box','backbox','mirror light',
           'ceiling light','upper chase','chase to a','below ring beam','level chase',
           'direct chase','ceiling chase','chase link','floor heating downward','boiler-light','boxes splice')
    for name in ('Services','Equipment','Structure'):
        source=bpy.data.collections[f'VIEW | schematic | Bathroom | {name}']
        for obj in source.objects:
            label=(obj.get('SceneViewSource') or obj.name).lower()
            if obj.type not in ('MESH','CURVE'): continue
            if name=='Structure':
                keep=label in ('wall a - full height','wall a continuation face',
                    'wall a above yard doorway','wall b concrete ring beam',
                    'bathroom wall d · 200 mm · ceiling cutaway')
            else:
                keep=bool(obj.get('ElectricalDevicePosition') or obj.get('ElectricalHeatingZone')) or any(term in label for term in terms)
            if keep and 'contour' not in obj.name and not obj.hide_viewport: linked.objects.link(obj)

    kitchen = bpy.data.collections['VIEW | schematic | Kitchen | Services']
    board_parts = [obj for obj in kitchen.objects if obj.get('ElectricalBoardTag')]
    if board_parts:
        linked.objects.link(bpy.data.objects['VIEW frame | schematic | Kitchen'])
        for obj in board_parts:
            linked.objects.link(obj)
        for source in ('C', 'V01 freestanding two-compartment refrigerator'):
            obj = bpy.data.objects.get('VIEW schematic Kitchen | ' + source)
            if obj:
                linked.objects.link(obj)

    def material(name,rgb):
        item=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        item.diffuse_color=(*rgb,1)
        return item

    ink=material('Electrical diagram ink',(.055,.11,.17))
    palette={
        'SO':material('Electrical diagram sockets',(.04,.29,.68)),
        'LT':material('Electrical diagram lighting',(.65,.31,.015)),
        'FH':material('Electrical diagram floor heating',(.43,.16,.62)),
        'RS':material('Electrical diagram reserve',(.33,.39,.44)),
    }

    font_path=Path('C:/Windows/Fonts/arial.ttf')
    font=bpy.data.fonts.load(str(font_path),check_existing=True) if font_path.exists() else None

    def text(label,x,y,size,mat=ink):
        data=bpy.data.curves.new(label,'FONT')
        data.body=label
        data.size=size
        if font: data.font=font
        data.materials.append(mat)
        obj=bpy.data.objects.new(label,data)
        graphics.objects.link(obj)
        obj.location=(x,y,.02)
        return obj

    def line(label,coords,mat):
        curve=bpy.data.curves.new(label,'CURVE')
        curve.dimensions='3D'
        curve.bevel_depth=.007
        sp=curve.splines.new('POLY')
        sp.points.add(len(coords)-1)
        for point,(x,y) in zip(sp.points,coords): point.co=(x,y,0,1)
        curve.materials.append(mat)
        obj=bpy.data.objects.new(label,curve)
        graphics.objects.link(obj)
        return obj

    def camera(name,target,direction,scale,number):
        data=bpy.data.cameras.new(name)
        data.type='ORTHO'
        data.ortho_scale=scale
        obj=bpy.data.objects.new(name,data)
        graphics.objects.link(obj)
        obj.location=Vector(target)+Vector(direction)
        if direction[0] or direction[1]:
            obj.rotation_euler=(-Vector(direction)).to_track_quat('-Z','Y').to_euler()
        marker=scene.timeline_markers.new(name,frame=number)
        marker.camera=obj
        return obj

    scene.timeline_markers.clear()
    install=camera('01 · Монтажний вигляд',(-2.24,.81,1.22),(4,-6,5),6.2,1)
    camera('02 · Електричний план санвузла',(27.1,-.51,0),(0,0,6),15.7,2)
    project = Path(project)
    model = ifcopenshell.open(str(project/'models/house.ifc'))
    cables = {e.Tag:e for e in model.by_type('IfcCableSegment') if e.Tag}
    schedule = json.loads((project/'models/bathroom_electrical_connections.json').read_text(encoding='utf8'))
    scene['ConnectionSchedule'] = 'models/bathroom_electrical_connections.json'
    from math import cos, sin, tau
    from bathroom_tile_layout import bounds, points

    wall = material('Electrical plan walls',(.30,.39,.43))
    faint = material('Electrical plan references',(.49,.57,.60))
    pending = material('Electrical diagram open connections',(.47,.20,.05))
    lighting = palette['LT']
    socket = palette['SO']
    heat = palette['FH']

    def plan(x,y):
        return 20.4+1.59*x, -1.60+1.59*y

    def circle(name,x,y,r,mat):
        line(name,[(x+r*cos(tau*i/24),y+r*sin(tau*i/24)) for i in range(25)],mat)

    def symbol(name,x,y,kind,mat):
        if kind=='box':
            line(name,[(x-.08,y-.08),(x+.08,y-.08),(x+.08,y+.08),(x-.08,y+.08),(x-.08,y-.08)],mat)
        else:
            circle(name,x,y,.081,mat)
            if kind=='switch':
                line(name+' lever',[(x,y),(x+.11,y+.11),(x+.16,y+.11)],mat)
            elif kind=='socket':
                for offset in (-.026,.026):
                    line(name+' contact '+str(offset),[(x+offset,y-.025),(x+offset,y+.025)],mat)
            elif kind=='lamp':
                line(name+' cross 1',[(x-.054,y-.054),(x+.054,y+.054)],mat)
                line(name+' cross 2',[(x+.054,y-.054),(x-.054,y+.054)],mat)
            elif kind=='thermostat':
                text('T',x-.043,y-.043,.122,mat)

    def dashed(name,a,b,mat):
        a,b=Vector(a),Vector(b)
        for i in range(8):
            line(name+str(i),[a.lerp(b,i/8),a.lerp(b,(i+.57)/8)],mat)

    def centre(name):
        lo,hi=bounds(bpy.data.objects[name])
        return tuple((a+b)/2 for a,b in zip(lo,hi))

    text('Санвузол · електричний план',19.63,3.24,.29)
    text('Вигляд зверху · марки трас відповідають IFC і монтажному кадру',19.63,2.89,.147,faint)

    # Draw surveyed inside faces with gaps at the two modeled door openings.
    for name in ('Wall A - full height','Wall A continuation face','Wall B concrete ring beam',
                 'Wall D from A to boiler doorway','Wall D from boiler doorway to B'):
        pts=points(bpy.data.objects[name])
        ends=sorted({(x,y) for x,y,z in pts})
        if len(ends)>2:
            ends=[min(ends),max(ends)]
        line(name,[plan(*end) for end in ends],wall)
    line('Wall A step',[plan(2.608,0),plan(2.608,.046)],wall)
    line('Wall D inside',[plan(3.879,.046),plan(3.879,2.139)],wall)
    for name,a,b in [('Двері у двір',(2.873,.046),(3.879,.046)),
                     ('Двері до котельні',(-.018466,.576),(-.05055,1.479))]:
        dashed(name,plan(*a),plan(*b),faint)
    text('A',22.48,-1.87,.20)
    text('B',23.83,2.41,.20)
    text('C',19.96,1.50,.20)
    text('D',26.70,1.50,.20)
    text('Двір',25.33,-1.88,.12,faint)
    text('Котельня',19.64,-.18,.12,faint)

    route_keys = {
        'SO-01': ('Пральна машина · B-02 ↔ ряд D', (23.66,2.13)),
        'LT-01': ('Коробка B ↔ старий кінець D-02', (23.66,1.63)),
        'LT-02': ('Коробка B ↔ лівий світильник', None),
        'LT-03': ('Коробка B ↔ правий світильник', (21.89,1.70)),
        'LT-04': ('Вимикач C ↔ JB2', (20.60,-.67)),
        'FH-01': ('Спуск від D-04 до підлоги', (25.50,-.91)),
        'RS-01': ('Резерв JB2 → JB1 → кут A–D', (23.11,-1.38)),
    }
    active_routes = schedule.get('proposed_routes', [])
    if active_routes:
        route_keys['SO-01']=('Архів · замінено лініями SO-B',None)
        route_keys['LT-01']=('Архів · замінено LT-M01 / SW-M01',None)
    route_colors = {'SO':socket,'SW':lighting,'LT':lighting,'LV':heat,
                    'VE':lighting,'FH':heat,'BL':palette['RS']}
    for row in active_routes:
        mark=row['mark']
        source=bpy.data.objects.get('Bathroom cable '+mark)
        if source is None or not source.get('CableRouteRevision'):
            continue
        if mark not in cables:
            continue
        vertices=[source.matrix_world@v.co for v in source.data.vertices]
        axis=[sum(vertices[i:i+8],Vector((0,0,0)))/8 for i in range(0,len(vertices),8)]
        color=route_colors[mark.split('-')[0]]
        for i,(a,b) in enumerate(zip(axis,axis[1:])):
            if (Vector((a.x,a.y))-Vector((b.x,b.y))).length<.007:
                continue
            # The drawing is clipped to the bathroom extent; the installation view shows full routes.
            if max(a.x,b.x)>4.01 or min(a.x,b.x)<-.10:
                continue
            segment=line(mark+' proposed plan '+str(i),[plan(a.x,a.y),plan(b.x,b.y)],color)
            segment['CableMark']=mark
            segment['IFC GlobalId']=cables[mark].GlobalId
    zone=bpy.data.objects.get('Bathroom shower heating perimeter reference')
    if zone:
        for i in range(4):
            vertices=zone.data.vertices[16*i:16*(i+1)]
            a=sum((v.co for v in vertices[:8]),Vector((0,0,0)))/8
            b=sum((v.co for v in vertices[8:]),Vector((0,0,0)))/8
            dashed('Shower heating perimeter '+str(i),plan(a.x,a.y),plan(b.x,b.y),heat)
        text('Зона обігріву по периметру душу',24.79,.15,.107,heat)

    # Each cable tube has an eight-vertex ring at each saved route point.
    for mark,(caption,label_xy) in route_keys.items():
        obj=bpy.data.objects.get('Bathroom cable '+mark)
        if mark not in cables or obj is None or obj.hide_viewport:
            continue
        verts=[obj.matrix_world@v.co for v in obj.data.vertices]
        assert len(verts)%8==0 and len(verts)>=16, mark
        axis=[sum(verts[i:i+8],Vector((0,0,0)))/8 for i in range(0,len(verts),8)]
        coords=[plan(v.x,v.y) for v in axis]
        color=palette[mark.split('-')[0]]
        # Separate coincident plan projections on B/D by a small graphic offset.
        shift={'SO-01':.10,'LT-01':-.12,'LT-03':-.23}.get(mark,0)
        coords=[(x+shift if x>26.45 else x,y+shift if y>1.60 else y) for x,y in coords]
        for i,(a,b) in enumerate(zip(coords,coords[1:])):
            if (Vector(a)-Vector(b)).length>.012:
                if mark=='RS-01':
                    dashed(mark+str(i),a,b,color)
                else:
                    line(mark+' plan '+str(i),[a,b],color)
        if mark in ('LT-02','LT-04','FH-01'):
            circle(mark+' vertical drop',*coords[0],.054,color)
            circle(mark+' vertical drop inner',*coords[0],.026,color)
        if mark in ('SO-01','LT-01','RS-01'):
            for index in ((0,-1) if mark=='RS-01' else (-1,) if mark=='SO-01' else (0,)):
                circle(mark+' open end '+str(index),*coords[index],.037,pending)
        if label_xy:
            label=text(mark,*label_xy,.125,color)
            label['CableMark']=mark
            label['IFC GlobalId']=cables[mark].GlobalId

    for index in range(1,4):
        x,y=plan(*centre(f'Bathroom wall A backbox {index}')[:2])
        sx=x+(2-index)*.29
        sy=y+.36
        line(f'A-{index:02d} location',[(x,y),(sx,sy-.085)],faint)
        symbol(f'A-{index:02d}',sx,sy,'socket',socket)
        text(f'A-{index:02d}',sx-.16,sy+.14,.116,socket)
        x,y=plan(*centre(f'Bathroom washer socket box {index}')[:2])
        sx=x+(index-1)*.29
        sy=y+.55
        line(f'B-{index:02d} location',[(x,y+.12),(sx,sy-.095)],faint)
        symbol(f'B-{index:02d}',sx,sy,'switch' if index==3 else 'socket',lighting if index==3 else socket)
        text(f'B-{index:02d}',sx-.16,sy+.12,.111)
    for index in range(1,5):
        x,y=plan(*centre(f'Entrance hollow backbox {index}')[:2])
        sx=x+.50
        sy=-1.70+(index-1)*.31
        line(f'D-{index:02d} location',[(x+.12,y),(sx-.085,sy)],faint)
        symbol(f'D-{index:02d}',sx,sy,'thermostat' if index==4 else 'switch',heat if index==4 else lighting)
        text(f'D-{index:02d}',sx+.21,sy-.044,.119)
    for label,x,y,kind in [('JB-B',.426,1.95,'box'),('L1',.426,1.66,'lamp'),('L2',1.426,1.66,'lamp'),
                           ('JB2',.18,.47,'box'),('JB1',.18,.22,'box')]:
        sx,sy=plan(x,y)
        symbol(label,sx,sy,kind,lighting if label in ('JB-B','L1','L2') else palette['RS'])
        text(label,sx+.13,sy-.038,.121)
    text('○  Відкритий кінець  ·  подвійне кільце — вертикальний спуск',19.63,-2.46,.125,pending)
    text('Суміщені траси B/D графічно рознесені для читання.',19.63,-2.74,.125,faint)

    # Functional branches show the confirmed control assignments, separate from routing.
    line('Plan and connections divider',[(27.92,-2.92),(27.92,2.73)],faint)
    text('Принципові зв’язки',28.18,2.48,.226)
    text('Штрихова лінія · маршрут або кінці відкриті',28.18,2.17,.127,pending)
    rows=[
        ('D-01','Плафон','switch','lamp',lighting),
        ('D-02','Вентилятор','switch','box',lighting),
        ('D-03','Світло душу','switch','lamp',lighting),
        ('D-04','Тепла підлога','thermostat','box',heat),
        ('B-03','JB-B','switch','box',lighting),
        ('K-DB-01','Дві окремі лінії розеток A і B','box','socket',socket),
    ]
    for index,(left,right,left_kind,right_kind,color) in enumerate(rows):
        y=1.83-index*.335
        symbol(left,28.29,y,left_kind,color)
        text(left,28.48,y-.047,.127)
        dashed(left+' function',(29.39,y),(30.34,y),pending)
        symbol(right,30.50,y,right_kind,color)
        text(right,30.69,y-.047,.124) 
        if left=='B-03':
            line('LT-02 functional branch',[(31.18,y),(31.38,y),(31.38,y+.10),(31.85,y+.10)],lighting)
            line('LT-03 functional branch',[(31.38,y),(31.38,y-.10),(31.85,y-.10)],lighting)
            symbol('L1 branch',31.94,y+.10,'lamp',lighting)
            symbol('L2 branch',31.94,y-.10,'lamp',lighting)
            text('L1 · LT-02',32.08,y+.06,.113,lighting)
            text('L2 · LT-03',32.08,y-.14,.113,lighting)
    text('Марки кабелів',28.18,-.34,.194)
    for index,item in enumerate(schedule['existing_routes']):
        mark=item['mark']
        y=-.62-index*.255
        label=text(mark,28.18,y,.139,palette[mark.split('-')[0]])
        label['CableMark']=mark
        label['IFC GlobalId']=cables[mark].GlobalId
        text(route_keys[mark][0],28.96,y,.125)
    text('B-03 до JB-B: проєктна траса SW-M01.' if active_routes else
         'LT-01: підвід від B-03 потребує нової траси.',28.18,-2.49,.125,pending)
    text('Клеми, номінали захисту й типи кабелів відкриті.',28.18,-2.75,.125,pending)

    line('Circuits footer rule',[(19.63,-2.98),(34.55,-2.98)],faint)
    text('Окремі лінії від K-DB-01 · окремий автомат на кожну',19.63,-3.22,.16)
    circuit_labels = {'B-SOCKETS':'B-01 + B-02','A-SOCKETS':'A-01…03','MIRROR':'Дзеркало',
                      'SHOWER':'Душ','CEILING':'Плафон','FAN':'Вентилятор'}
    branch_x = [19.94 + i*1.35 for i in range(len(schedule['circuits']))]
    line('Board supply bus',[(branch_x[0]-.20,-3.49),(branch_x[-1]+.22,-3.49)],socket)
    for x,row in zip(branch_x,schedule['circuits']):
        code=row['id']
        line(code+' breaker feed',[(x,-3.49),(x,-3.66)],socket)
        symbol(code+' dedicated breaker',x,-3.74,'box',socket)
        line(code+' breaker contact',[(x-.05,-3.78),(x+.05,-3.70)],socket)
        line(code+' breaker output',[(x,-3.82),(x,-3.95)],socket)
        text(circuit_labels[code],x-.19,-4.13,.123)
    symbol('D-03 shower circuit',19.75,-4.55,'switch',lighting)
    text('D-03',19.96,-4.59,.125)
    dashed('Shower switch to board',(20.48,-4.55),(21.45,-4.55),pending)
    symbol('Shower PSU panel',21.63,-4.55,'box',socket)
    text('K-DB-01 · БЖ 12 В',21.83,-4.59,.125)
    dashed('Shower 12 V return',(23.57,-4.55),(24.54,-4.55),heat)
    symbol('Shower lights 12 V',24.73,-4.55,'lamp',heat)
    text('Душ · 12 В',24.94,-4.59,.125)
    text('Стіна C · зона JB1 / JB2',28.18,-3.22,.16)
    for i,row in enumerate(schedule['wall_c_cables']):
        y=-3.46-i*.22
        dashed('Wall C cable '+str(i),(28.18,y+.04),(28.67,y+.04),pending)
        suffix=' · K-DB-01 → котельня · 4 мм²' if row.get('core_cross_section_mm2') else ' · прив’язку до кола уточнити'
        text(row['function']+suffix,28.77,y,.125)
    assert len(schedule['circuits'])==6 and all(c['dedicated_breaker'] for c in schedule['circuits'])
    from bathroom_chase_elevations import draw
    camera('03 · Розгортки штроб',(49.4,-.08,0),(0,0,6),18.6,3)
    draw(model,text,line,material)
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.resolution_x=1800
    scene.render.resolution_y=1040
    scene.display.shading.light='FLAT'
    scene.display.shading.color_type='MATERIAL'
    scene.display.shading.background_type='WORLD'
    if scene.world is None: scene.world=bpy.data.worlds.new('Electrical backdrop')
    scene.world.color=(.86,.89,.92)
    scene.display.shading.show_shadows=False
    scene.display.shading.show_cavity=False
    scene.frame_start=1
    scene.frame_end=3
    scene.frame_set(1)
    scene.camera=install
    return scene
