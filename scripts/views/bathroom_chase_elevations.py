"""Dimensioned wall elevations of saved bathroom electrical chase envelopes."""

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

from mathutils import Vector
from shapely.geometry import MultiPoint
import bpy
import ifcopenshell.geom
from ifcopenshell.util.element import get_psets
from bathroom_tile_layout import bounds, points
from room_coordination import bathroom_offset

CHASES = {
    'A': [
        ('A1','Bathroom wall A upper chase along recessed face - proposed recess','25 × 25'),
        ('A2','Bathroom wall A upper chase at 46 mm step - proposed recess','25 × 25'),
        ('A3','Bathroom wall A upper chase over yard opening - proposed recess','25 × 25'),
        ('A4','Bathroom wall A backbox vertical chase - proposed recess','25 × 25')],
    'B': [
        ('B1','Bathroom wall B chase below ring beam - proposed recess','25 × 25'),
        ('B2','Bathroom washer cable chase - proposed recess','25 × 25'),
        ('B3','Bathroom mirror left wire chase','20 × 20'),
        ('B4','Bathroom mirror right wire chase','20 × 20'),
        ('B5','Bathroom wall B backboxes B-02 to B-03 chase link - proposed recess','25 × 25'),
        ('B6','Bathroom wall B backboxes B-01 to B-02 chase link - proposed recess','25 × 25'),
        ('B7','Bathroom wall B mirror left light link chase - proposed recess','25 × 25'),
        ('B8','Bathroom wall B mirror right light link chase - proposed recess','25 × 25')],
    'C': [
        ('C1','Bathroom wall C existing junction boxes splice - proposed recess','25 × 25'),
        ('C2','Bathroom wall C chase to A - proposed recess','25 × 25'),
        ('C3','Bathroom wall C boiler-light chase to JB2','25 × 27')],
    'D': [
        ('D1','Bathroom wall D direct chase from B to box 4 - proposed recess','25 × 25'),
        ('D2','Bathroom wall D level chase from wall B - proposed recess','25 × 25'),
        ('D3','Bathroom entrance central cable chase - proposed recess','25 × 25'),
        ('D4','Bathroom entrance floor heating downward chase - proposed recess','25 × 25'),
        ('D5','Bathroom wall D ceiling chase to main light - proposed recess','25 × 25'),
        ('D6','Bathroom wall D ceiling chase to shower lights - proposed recess','25 × 25'),
        ('D7','Bathroom wall D backboxes D-01 to D-02 chase link - proposed recess','25 × 25'),
        ('D8','Bathroom wall D backboxes D-02 to D-03 chase link - proposed recess','25 × 25')],
}


def draw(model, text, line, material):
    room = next(e for e in model.by_type('IfcSpace') if e.Name=='Bathroom')
    offset = Vector(bathroom_offset(room))
    settings = ifcopenshell.geom.settings()
    settings.set('use-world-coords', True)
    products = {e.Name:e for e in model.by_type('IfcBuildingElementProxy')}
    substrate = material('Chase elevation wall lines',(.32,.36,.39))
    datum = material('Chase elevation references',(.47,.53,.58))
    orange = material('Chase elevation paths',(.72,.29,.05))
    blue = material('Chase elevation callouts',(.07,.28,.49))
    beam = material('Chase elevation beam',(.55,.10,.08))
    objects = bpy.data.objects
    floor = bounds(objects['Floor tile 600 nominal'])[1][2]
    opening_bottom = get_psets(room)['Bathroom_ConstructionSurvey']['WallAYardEntranceBottomAboveRoughScreedMm']/1000
    ceiling = points(objects['Sloping ceiling - cutaway'])
    a_door = bounds(objects['Wall A above yard doorway'])
    c_door = bounds(objects['Wall D over boiler doorway'])
    ring = bounds(objects['Wall B concrete ring beam'])
    wall_panels = {
        'A': (41.4,1.54,0,.002,3.879,ceiling[0][2],ceiling[1][2],(a_door[0][0],a_door[1][0],a_door[0][2])),
        'B': (50.1,1.54,0,-.074,3.879,ceiling[3][2],ceiling[2][2],None),
        'C': (41.4,-3.15,1,0,2.139,ceiling[0][2],ceiling[3][2],(c_door[0][1],c_door[1][1],c_door[0][2])),
        'D': (50.1,-3.15,1,.046,2.139,ceiling[1][2],ceiling[2][2],None),
    }
    label_at = {
        'A1':(1.06,2.49),'A2':(2.59,2.65),'A3':(3.33,2.49),'A4':(2.52,1.77),
        'B1':(2.71,2.03),'B2':(.04,1.37),'B3':(.58,1.76),'B4':(1.62,1.76),'B5':(.59,.89),'B6':(1.25,.89),'B7':(.42,1.65),'B8':(1.42,1.65),
        'C1':(.50,2.44),'C2':(.07,2.44),'C3':(.56,1.54),
        'D1':(1.45,2.13),'D2':(.38,2.48),'D3':(.52,1.53),'D4':(.50,.55),
        'D5':(.89,2.61),'D6':(1.47,2.60),'D7':(.06,.77),'D8':(.53,.95),
    }
    box_sets = {
        'A': ('Bathroom wall A backbox',3),
        'B': ('Bathroom washer socket box',3),
        'D': ('Entrance hollow backbox',4),
    }
    text('Санвузол · розгортки електричних штроб',41.35,4.55,.29)
    text('мм · 0 = чорнова стяжка · чиста підлога +'+str(round(floor*1000)),
         50.10,4.62,.145,datum)

    def mm(value):
        result=f'{value*1000:.1f}'.rstrip('0').rstrip('.')
        return '0' if result=='-0' else result.replace('.',',')

    def tick(name,x,y):
        line(name,[(x-.029,y-.029),(x+.029,y+.029)],blue)

    for wall,(x0,y0,axis,lo,hi,zlo,zhi,door) in wall_panels.items():
        def xy(u,z):
            return x0+1.04*u,y0+1.04*z

        def stroke(label,coords,color):
            return line(wall+' '+label,[xy(*p) for p in coords],color)

        text('Стіна '+wall,x0,y0+2.82,.22)
        text('X від C' if axis==0 else 'Y від базової площини A',
             x0+1.20,y0+2.85,.135,datum)
        stroke('ceiling',[(lo,zlo),(hi,zhi)],substrate)
        stroke('wall left',[(lo,0),(lo,zlo)],substrate)
        stroke('wall right',[(hi,0),(hi,zhi)],substrate)
        if door:
            near,far,head=door
            bottom = opening_bottom if wall=='A' else 0
            stroke('door opening',[(near,bottom),(near,head),(far,head),(far,bottom),(near,bottom)],substrate)
            label='Двері у двір' if wall=='A' else 'Двері до котельні'
            text(label,*xy((near+far)/2-.34,.75),.13,datum)
            text(f'{mm(near)}…{mm(far)} / Z {mm(bottom)}…{mm(head)}',*xy(near+.07,.56),.115,datum)
        stroke('rough screed',[(lo,0),(hi,0)],substrate)
        stroke('finished floor',[(lo,floor),(hi,floor)],datum)
        if wall=='B':
            stroke('ring beam underside',[(lo,ring[0][2]),(hi,ring[0][2])],beam)
            text('Низ балки · Z '+mm(ring[0][2]),*xy(2.35,2.46),.137,beam)
        if wall in box_sets:
            prefix,count=box_sets[wall]
            for index in range(1,count+1):
                low,high=bounds(objects[f'{prefix} {index}'])
                u,z=(low[axis]+high[axis])/2,(low[2]+high[2])/2
                stroke(f'backbox {index}',[(u-.027,z-.027),(u+.027,z-.027),(u+.027,z+.027),
                                           (u-.027,z+.027),(u-.027,z-.027)],blue)
        for index,(code,name,section) in enumerate(CHASES[wall]):
            e=products[name]
            shape=ifcopenshell.geom.create_shape(settings,e)
            v=shape.geometry.verts
            pts=[Vector(v[i:i+3])-offset for i in range(0,len(v),3)]
            profile=MultiPoint([(p[axis],p.z) for p in pts]).convex_hull
            a,b,c,d=profile.bounds
            outline=stroke(code+' chase outline',list(profile.exterior.coords),orange)
            outline['IFC GlobalId']=e.GlobalId
            outline['ChaseID']=code
            u,z=label_at[code]
            target=profile.boundary.interpolate(profile.boundary.project(
                MultiPoint([(u,z)]).centroid))
            stroke(code+' leader',[(u+.04,z-.019),(target.x,target.y)],datum)
            text(code+' · '+section,*xy(u,z),.112,blue)

            # Horizontal setting-out dimensions share the wall datum and its projection.
            yc=y0-.25-index*(.157 if wall=='D' else .23)
            vertical=(c-a)<.06 and d-b>.10
            start=0 if vertical else a
            end=(a+c)/2 if vertical else c
            x1=xy(start,0)[0]
            x2=xy(end,0)[0]
            line(code+' horizontal dimension',[(x1,yc),(x2,yc)],blue)
            for suffix,x,ref in [('start',x1,y0),('end',x2,y0)]:
                tick(code+' horizontal tick '+suffix,x,yc)
                line(code+' horizontal witness '+suffix,[(x,ref),(x,yc-.045)],datum)
            if vertical:
                caption=f'{code}  {mm(end)} до осі'
            else:
                caption=f'{code}  {mm(a)}…{mm(c)}'
            text(caption,max(x1+.055,(x1+x2)/2-.36),yc+.042,.115,blue)

            # Elevation levels use short witness lines and individual dimension lanes.
            lane=x0+4.39+index*(.45 if wall=='D' else .66)
            project_x=xy(c,0)[0]
            axis_height=(b+d)/2
            flat=(d-b)<.050
            bottom=0 if flat else b
            top=axis_height if flat else d
            ymin=xy(0,bottom)[1]
            ymax=xy(0,top)[1]
            line(code+' vertical dimension',[(lane,ymin),(lane,ymax)],blue)
            for suffix,zp,value in [('lower',ymin,bottom),('upper',ymax,top)]:
                tick(code+' vertical tick '+suffix,lane,zp)
                ref=x0+1.04*hi if flat and suffix=='lower' else project_x
                # Keep the extensions local near the lane to avoid covering other profiles.
                near=min(lane-.19,max(ref,lane-.39))
                line(code+' vertical witness '+suffix,[(near,zp),(lane+.055,zp)],datum)
                text(mm(value),lane+.085,zp+.04,.109,blue)
            text(code,lane-.25,(ymin+ymax)/2,.115,blue)
    text('A2 · перехід між площинами стіни A на 46 мм.  D1 · похила ділянка від B до коробки D-04.',
         41.35,-4.78,.135,datum)
    text('D4 · IFC і монтажна модель розходяться на 50 мм по глибині.',
         41.35,-4.99,.135,beam)
