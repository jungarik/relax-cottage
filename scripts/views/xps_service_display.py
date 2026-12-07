"""Local XPS viewing windows around physical services; never edit IFC or source boards."""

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
from mathutils import Vector
from bathroom_xps_geometry import subtract_rectangle, area


def hull(points):
    pts=sorted(set((round(p[0],5),round(p[1],5)) for p in points))
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    lower=[];upper=[]
    for p in pts:
        while len(lower)>1 and cross(lower[-2],lower[-1],p)<=0:lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper)>1 and cross(upper[-2],upper[-1],p)<=0:upper.pop()
        upper.append(p)
    return lower[:-1]+upper[:-1]


def apply(scene):
    layer=scene.view_layers[0];bpy.context.view_layer.update()
    services=[]
    levels=set()
    for obj in scene.objects:
        if obj.type!='MESH' or 'xps' not in str(obj.get('SceneViewSource','')).lower():continue
        source=bpy.data.objects.get(obj['SceneViewSource'])
        if source:
            levels.update(round((obj.matrix_world@v.co).z,6) for v in source.data.vertices)
    for o in scene.objects:
        if not o.get('SceneViewSource') or not o.visible_get(view_layer=layer):continue
        if not any(c.name.endswith(' | Services') for c in o.users_collection):continue
        n=o['SceneViewSource'].lower()
        if any(w in n for w in ('recess','pocket','chase','dimensions','label')):continue
        src=bpy.data.objects.get(o['SceneViewSource'])
        if not src:continue
        if src.type=='MESH':points=[o.matrix_world@v.co for v in src.data.vertices];pad=.010
        elif src.type=='CURVE':
            points=[o.matrix_world@Vector(p.co[:3]) for s in src.data.splines for p in s.points]
            pad=.010+src.data.bevel_depth
            # Include crossings for straight pipe segments through the XPS band.
            for s in src.data.splines:
                pp=[o.matrix_world@Vector(p.co[:3]) for p in s.points]
                for a,b in zip(pp,pp[1:]):
                    if abs(a.z-b.z)>1e-8:
                        for z in levels:
                            t=(z-a.z)/(b.z-a.z)
                            if 0<=t<=1:points.append(a+(b-a)*t)
        else:continue
        if points:services.append((points,pad,'existing sewer outlet' in n))
    opened=0;removed_area=0.
    for o in list(scene.objects):
        if not o.get('SceneViewSource') or o.type!='MESH' or 'xps' not in o['SceneViewSource'].lower():continue
        src=bpy.data.objects.get(o['SceneViewSource'])
        if not src or src.type!='MESH':continue
        points=[o.matrix_world@v.co for v in src.data.vertices]
        z0,z1=min(p.z for p in points),max(p.z for p in points)
        if z1-z0<.001:continue
        polygon=hull([(p.x*1000,p.y*1000) for p in points]);parts=[polygon]
        for cloud,pad,project in services:
            # Apply the viewing margin in plan only. Pipes above the board do not cut its display.
            near=cloud if project else [p for p in cloud if z0-.0001<=p.z<=z1+.0001]
            if not near:continue
            rect=(min(p.x for p in near)*1000-pad*1000,max(p.x for p in near)*1000+pad*1000,
                  min(p.y for p in near)*1000-pad*1000,max(p.y for p in near)*1000+pad*1000)
            parts=[piece for part in parts for piece in subtract_rectangle(part,rect)]
        old=o.data
        if abs(sum(area(p) for p in parts)-area(polygon))<.1:
            if o.get('XPSDisplayCutaway'):o.data=src.data;o.pop('XPSDisplayCutaway',None)
            continue
        removed_area+=(area(polygon)-sum(area(p) for p in parts))/1e6;opened+=1
        vertices=[];faces=[];inv=o.matrix_world.inverted()
        for poly in parts:
            n=len(poly);start=len(vertices)
            vertices.extend(tuple(inv@Vector((x/1000,y/1000,z))) for z in (z0,z1) for x,y in poly)
            faces.extend(tuple(start+i for i in f) for f in [tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
        mesh=bpy.data.meshes.new('VIEW CUTAWAY XPS | '+src.name);mesh.from_pydata(vertices,[],faces);mesh.update()
        for slot in o.material_slots:mesh.materials.append(slot.material)
        o.data=mesh;o['XPSDisplayCutaway']='local viewing windows only; original XPS/IFC and cut schedule unchanged'
        if old.name.startswith('VIEW CUTAWAY XPS | ') and old.users==0:bpy.data.meshes.remove(old)
    return {'boards_with_local_viewing_windows':opened,'display_opening_area_sum_over_layers_m2':removed_area,'clearance_mm':10,'physical_XPS_unchanged':True}
