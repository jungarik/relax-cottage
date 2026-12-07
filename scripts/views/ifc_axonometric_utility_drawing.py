"""Reusable IFC-to-axonometric utility drawing generator.
Reads IFC geometry only; the SVG is a derivative visualization and never edits the IFC.
Run inside Bonsai/Blender Python (IfcOpenShell required). Change the JSON configuration for another wall.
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

import json, math, os
from pathlib import Path
from html import escape
import ifcopenshell, ifcopenshell.geom, ifcopenshell.util.element

SCRIPT_DIR=Path(__file__).resolve().parent
ROOT=SCRIPT_DIR.parent
CONFIG_PATH=SCRIPT_DIR/os.environ.get("IFC_AXONOMETRIC_CONFIG","axonometric_wall_B.json")
cfg=json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
ifc_path=(ROOT/cfg["ifc"]).resolve()
out_path=(ROOT/cfg["output"]).resolve()
model=ifcopenshell.open(str(ifc_path))
settings=ifcopenshell.geom.settings(); settings.set("use-world-coords",True)
products={e.Name:e for e in model.by_type("IfcProduct") if e.Name}

def vertices(e):
    raw=ifcopenshell.geom.create_shape(settings,e).geometry.verts
    pts=[list(raw[i:i+3]) for i in range(0,len(raw),3)]
    # IfcOpenShell returns SI coordinates. Do not infer units from coordinate magnitude:
    # some IFC placements can be far from origin while their geometry remains correctly scaled.
    return pts
def bounds(e):
    ps=vertices(e)
    return [min(p[i] for p in ps) for i in range(3)],[max(p[i] for p in ps) for i in range(3)]
def require(name):
    if name not in products: raise KeyError("IFC product not found: "+name)
    return products[name]
def convex_hull(points2):
    pts=sorted(set(points2))
    if len(pts)<=2:return pts
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    low=[]
    for p in pts:
        while len(low)>=2 and cross(low[-2],low[-1],p)<=0: low.pop()
        low.append(p)
    high=[]
    for p in reversed(pts):
        while len(high)>=2 and cross(high[-2],high[-1],p)<=0: high.pop()
        high.append(p)
    return low[:-1]+high[:-1]

wall=require(cfg["wall_name"]); wlo,whi=bounds(wall)
datum_wall=require(cfg["datum_wall_name"]); dlo,dhi=bounds(datum_wall)
c_wall=require(cfg.get("c_wall_name",cfg["datum_wall_name"]))
axis=0 if cfg.get("axis","x")=="x" else 1
normal=1-axis
direction=cfg.get("direction",1)
datum_side=cfg.get("datum_side","max")
datum_world=(dhi if datum_side=="max" else dlo)[axis]
zbase=wlo[2]
view_side=cfg.get("view_side","min")
wall_face=(wlo if view_side=="min" else whi)[normal]
depth_sign=cfg.get("depth_sign",1)
def local(v):
    return (direction*(v[axis]-datum_world),v[2]-zbase,depth_sign*(wall_face-v[normal]))
wlocal=[local(p) for p in vertices(wall)]
c_local=[local(p) for p in vertices(c_wall)]
umin=max(0.0,min(p[0] for p in wlocal)) # display starts at the C/B junction, cropping IFC overlap for a clean view
if cfg.get("wall_end_reference"):
    end_ref=cfg["wall_end_reference"]
    end_lo,end_hi=bounds(require(end_ref["product_name"]))
    end_coord=(end_hi if end_ref.get("side","max")=="max" else end_lo)[axis]
    umax=direction*(end_coord-datum_world)
else:
    umax=cfg.get("wall_length_m",max(p[0] for p in wlocal))
height=cfg.get("wall_height_m",max(p[1] for p in wlocal))
ceiling_profile=cfg.get("ceiling_profile")
ceiling_profile_source=cfg.get("ceiling_profile_source")
ceiling_source_values=None
if ceiling_profile_source:
    source_product=require(ceiling_profile_source["product_name"])
    source_psets=ifcopenshell.util.element.get_psets(source_product)
    pset_name=ceiling_profile_source["pset_name"]
    if pset_name not in source_psets:
        raise ValueError(f"Missing IFC property set {pset_name!r} on {source_product.Name!r}")
    source_pset=source_psets[pset_name]
    start_key=ceiling_profile_source["start_property"]
    end_key=ceiling_profile_source["end_property"]
    missing=[key for key in (start_key,end_key) if key not in source_pset or source_pset[key] is None]
    if missing:
        raise ValueError(f"Missing ceiling height property/properties in IFC {pset_name}: {missing}")
    z_start=float(source_pset[start_key])/1000.0
    z_end=float(source_pset[end_key])/1000.0
    interpolation=source_pset.get(ceiling_profile_source.get("slope_property","CeilingSlope"),"linear")
    if interpolation not in ("linear", "linear_from_A_to_B"):
        raise ValueError(f"Unsupported/ambiguous ceiling profile {interpolation!r}; expected a linear profile")
    start_ref=ceiling_profile_source.get("start_reference")
    end_ref=ceiling_profile_source.get("end_reference")
    if not start_ref or not end_ref:
        raise ValueError("Ceiling profile must identify its start and end physical references")
    ceiling_profile={"u_start_m":0.0,"z_start_m":z_start,"u_end_m":umax,"z_end_m":z_end}
    ceiling_source_values={"product_name":source_product.Name,"global_id":source_product.GlobalId,
        "property_set":pset_name,
        "start_property":start_key,"start_height_mm":round(z_start*1000),
        "end_property":end_key,"end_height_mm":round(z_end*1000),
        "interpolation":interpolation,
        "height_reference":source_psets.get(ceiling_profile_source.get("height_reference_pset","Bathroom_ConstructionSurvey"),{}).get("HeightReference","unspecified"),
        "start_reference":start_ref,"end_reference":end_ref}
if cfg.get("dimension_datum","ceiling")=="ceiling" and not ceiling_profile:
    raise ValueError("Ceiling-referenced dimensions require an explicit ceiling profile in IFC; wall height will not be used as a fallback")
def ceiling_z(u):
    if not ceiling_profile:
        return height
    u0=ceiling_profile["u_start_m"]; u1=ceiling_profile["u_end_m"]
    z0=ceiling_profile["z_start_m"]; z1=ceiling_profile["z_end_m"]
    t=max(0.0,min(1.0,(u-u0)/(u1-u0)))
    return z0+(z1-z0)*t
if ceiling_profile:
    height=max(height,ceiling_z(umin),ceiling_z(umax))
# True isometric projection (equal projected axes, 120° apart).
S=cfg.get("scale",190.0)
OX=cfg.get("origin_x",560.0); OY=cfg.get("origin_y",540.0)
def sx(u,d=0): return OX+S*(0.8660254*u-0.8660254*d)
def sy(u,z,d=0): return OY+S*(0.5*u+0.5*d-z)
def f(v): return f"{v:.2f}"
def P(u,z,d=0): return f"{f(sx(u,d))},{f(sy(u,z,d))}"
def text(x,y,s,size=11,cls="small",anchor="start"):
    return f'<text class="{cls}" x="{f(x)}" y="{f(y)}" font-size="{size}" text-anchor="{anchor}">{escape(str(s))}</text>'
def path3(pts,cls,close=False,extra=""):
    d="M "+" L ".join(P(*p) for p in pts)+(" Z" if close else "")
    return f'<path class="{cls}" d="{d}" {extra}/>'
def bbox_local(name):
    ps=[local(p) for p in vertices(require(name))]
    return [min(p[i] for p in ps) for i in range(3)],[max(p[i] for p in ps) for i in range(3)]

def chase_axis(c):
    du=c["u1"]-c["u0"]; dz=c["z1"]-c["z0"]
    if du>.05 and dz>.05:
        ps=[local(p) for p in vertices(require(c["name"]))]
        eps=max(.001,min(.005,du*.01))
        low=[p[1] for p in ps if p[0]<=c["u0"]+eps]
        high=[p[1] for p in ps if p[0]>=c["u1"]-eps]
        if low and high:
            return [(c["u0"],sum(low)/len(low)),(c["u1"],sum(high)/len(high))]
    if du>=dz:
        z=(c["z0"]+c["z1"])/2
        return [(c["u0"],z),(c["u1"],z)]
    u=(c["u0"]+c["u1"])/2
    return [(u,c["z0"]),(u,c["z1"])]

parts=[]
# The C wall face is the actual IFC face at the rough datum plane; render it perpendicular to wall B.
# Extract the actual room-facing side of wall C from IFC triangle normals.
# A fixed-X vertex slice collapses this slanted wall to a line, so use its face mesh.
c_shape=ifcopenshell.geom.create_shape(settings,c_wall).geometry
raw_c=c_shape.verts
c_pts=[tuple(raw_c[i:i+3]) for i in range(0,len(raw_c),3)]
face_pts=[]
for k in range(0,len(c_shape.faces),3):
    a,b,c=[c_pts[c_shape.faces[k+j]] for j in range(3)]
    ab=[b[i]-a[i] for i in range(3)]; ac=[c[i]-a[i] for i in range(3)]
    n=(ab[1]*ac[2]-ab[2]*ac[1],ab[2]*ac[0]-ab[0]*ac[2],ab[0]*ac[1]-ab[1]*ac[0])
    mag=math.sqrt(sum(v*v for v in n)) or 1.0
    if direction*n[axis]/mag > .95:
        face_pts.extend((a,b,c))
c_outline=convex_hull([(round(local(p)[2],6),round(local(p)[1],6)) for p in face_pts])
# Clip the rendered C face to the rough wall B floor datum; retain the IFC face profile above it.
if c_outline:
    clipped=[]
    prev=c_outline[-1]
    for cur in c_outline:
        pin=prev[1]>=0; cin=cur[1]>=0
        if pin != cin:
            t=(0-prev[1])/(cur[1]-prev[1])
            clipped.append((prev[0]+t*(cur[0]-prev[0]),0.0))
        if cin: clipped.append(cur)
        prev=cur
    c_outline=clipped
if len(c_outline)<3:
    c_depth=max(p[2] for p in c_local); c_top=max(p[1] for p in c_local)
    c_outline=[(0,0),(c_depth,0),(c_depth,c_top),(0,c_top)]
# Floor plane and perpendicular C wall first, then the B wall face.
floor_depth=cfg.get("floor_depth",.9)
parts.append(path3([(umin,0,0),(umax,0,0),(umax,0,floor_depth),(umin,0,floor_depth)],"floor",True))
# Show the surveyed ceiling as an actual sloped plane, not a flat wall-height cap.
if ceiling_profile:
    ceiling_depth=max(d for d,z in c_outline)
    parts.append(path3([(umin,ceiling_z(umin),0),(umax,ceiling_z(umax),0),
                        (umax,ceiling_z(umax),ceiling_depth),(umin,ceiling_z(umin),ceiling_depth)],"ceiling",True))
parts.append(path3([(0,z,d) for d,z in c_outline],"wallc",True))
wall_top_a=ceiling_z(umin); wall_top_b=ceiling_z(umax)
parts.append(path3([(umin,0,0),(umax,0,0),(umax,wall_top_b,0),(umin,wall_top_a,0)],"wallb",True))
parts.append(path3([(umin,0,0),(umax,0,0),(umax,wall_top_b,0),(umin,wall_top_a,0),(umin,0,0)],"edge"))
# The C reference is placed on the visible C/B joint; there is no datum stripe over wall B.

chases=[]
zone_subpaths=[]
route_parts=[]
for item in cfg["chases"]:
    lo,hi=bbox_local(item["ifc_name"])
    c=dict(code=item["code"],name=item["ifc_name"],section=item["section"],
           continuation_of=item.get("continuation_of"),dimension=item.get("dimension",True),
           u0=lo[0],u1=hi[0],z0=lo[1],z1=hi[1],d=0.0)
    chases.append(c)
    pad=cfg.get("zone_half_width",.055)
    axis_pts=chase_axis(c)
    (au0,az0),(au1,az1)=axis_pts
    du=au1-au0; dz=az1-az0; length=math.hypot(du,dz)
    if length>1e-9:
        nu=-dz/length*pad; nz=du/length*pad
    else:
        nu,nz=pad,0.0
    zonepts=[(au0+nu,az0+nz,0),(au1+nu,az1+nz,0),
             (au1-nu,az1-nz,0),(au0-nu,az0-nz,0)]
    if cfg.get("show_zones",True):
        zone_subpaths.append("M "+" L ".join(P(*pt) for pt in zonepts)+" Z")
if zone_subpaths:
    parts.append(f'<path class="zone" fill-rule="nonzero" d="{" ".join(zone_subpaths)}"/>')
# A light-link element marked as a continuation extends its parent centerline. This keeps
# a continuous vertical route instead of drawing a separate short stub at the light.
for c in chases:
    if c.get("continuation_of"):
        continue
    axis_pts=chase_axis(c)
    if len(axis_pts)==2 and abs(axis_pts[0][0]-axis_pts[1][0])<.001:
        zlo,zhi=sorted((axis_pts[0][1],axis_pts[1][1]))
        for child in chases:
            if child.get("continuation_of")==c["code"]:
                zlo=min(zlo,child["z0"]); zhi=max(zhi,child["z1"])
        axis_pts=[(axis_pts[0][0],zlo),(axis_pts[0][0],zhi)]
    route_parts.append(path3([(u,z,0) for u,z in axis_pts],"route"))
parts.extend(route_parts)

# Compute clearances against the actual ceiling profile at both ends of every enabled chase.
extra='marker-start="url(#arrow)" marker-end="url(#arrow)"'
datum=cfg.get("dimension_datum","ceiling")
endpoint_tol=cfg.get("dimension_endpoint_tolerance_mm",5)/1000
dimension_rows=[]
for i,c in enumerate(chases):
    if c.get("dimension",True) is False or c.get("continuation_of"):
        continue
    axis_pts=chase_axis(c)
    if len(axis_pts)!=2:
        continue
    (u0,z0),(u1,z1)=axis_pts
    h0=(ceiling_z(u0)-z0) if datum=="ceiling" else z0
    h1=(ceiling_z(u1)-z1) if datum=="ceiling" else z1
    if abs(h0-h1)<=endpoint_tol:
        values=[round(((h0+h1)/2)*1000),None]
    else:
        values=[round(h0*1000),round(h1*1000)]
    dimension_rows.append(dict(code=c["code"],a=values[0],b=values[1]))
    if cfg.get("dimension_layout","lines")=="lines":
        endpoints=[((u0+u1)/2,(z0+z1)/2)] if values[1] is None else [(u0,z0),(u1,z1)]
        for j,(uaxis,zaxis) in enumerate(endpoints):
            depth=.18+i*.022+j*.055
            datum_z=ceiling_z(uaxis) if datum=="ceiling" else 0.0
            parts.append(path3([(uaxis,zaxis,depth),(uaxis,datum_z,depth)],"dim",False,extra))
            parts.append(path3([(uaxis,zaxis,0),(uaxis,zaxis,depth)],"witness"))
            parts.append(path3([(uaxis,datum_z,0),(uaxis,datum_z,depth)],"witness"))

# Wall length: X axis with Z-axis witnesses. Wall height: Z axis with X-axis witnesses.
parts.append(path3([(0,-.18,0),(umax,-.18,0)],"dim",False,extra))
parts.append(path3([(0,0,0),(0,-.18,0)],"witness"))
parts.append(path3([(umax,0,0),(umax,-.18,0)],"witness"))
parts.append(text((sx(0)+sx(umax))/2,(sy(0,-.18)+sy(umax,-.18))/2+13,
                  f"{round(umax*1000)} mm",10,"dimlabel","middle"))
if cfg.get("show_wall_height_dimension",True):
    xh=umin-.16
    parts.append(path3([(xh,0,0),(xh,height,0)],"dim",False,extra))
    parts.append(path3([(0,0,0),(xh,0,0)],"witness"))
    parts.append(path3([(0,height,0),(xh,height,0)],"witness"))
    parts.append(text(sx(xh)-7,(sy(xh,0)+sy(xh,height))/2,
                      f"{round(height*1000)} mm",10,"dimlabel","end"))

devices=[]
for item in cfg["devices"]:
    lo,hi=bbox_local(item["ifc_name"])
    if item.get("anchor_backbox"):
        blo,bhi=bbox_local(item["anchor_backbox"])
        au=(blo[0]+bhi[0])/2; az=(blo[1]+bhi[1])/2
        du=hi[0]-lo[0]; dz=hi[1]-lo[1]
        lo[0],hi[0]=au-du/2,au+du/2
        lo[1],hi[1]=az-dz/2,az+dz/2
    obj=dict(code=item["code"],name=item["ifc_name"],kind=item["kind"],lo=lo,hi=hi)
    devices.append(obj)
    u0,z0,d0=lo; u1,z1,d1=hi
    u=(u0+u1)/2; z=(z0+z1)/2; d=0.0
    if item.get("anchor_chase"):
        linked=next(c for c in chases if c["code"]==item["anchor_chase"])
        if item["kind"]=="exit":
            if linked["u1"]-linked["u0"] >= linked["z1"]-linked["z0"]:
                endpoints=[(linked["u0"],(linked["z0"]+linked["z1"])/2),
                           (linked["u1"],(linked["z0"]+linked["z1"])/2)]
            else:
                endpoints=[((linked["u0"]+linked["u1"])/2,linked["z0"]),
                           ((linked["u0"]+linked["u1"])/2,linked["z1"])]
            # Place the 2D light-output glyph at the IFC chase endpoint nearest the fixture.
            u,z=min(endpoints,key=lambda pt:(pt[0]-u)**2+(pt[1]-z)**2)
        else:
            # Keep a box marker on its referenced chase axis; its height remains IFC-driven.
            if linked["z1"]-linked["z0"] >= linked["u1"]-linked["u0"]:
                u=(linked["u0"]+linked["u1"])/2
            else:
                z=(linked["z0"]+linked["z1"])/2
    if item["kind"]=="subrozetnik":
        # Flatten the IFC location to the visible wall-B face and mask the gray zone
        # beneath the symbol so it reads as a flush 2D mark, not a floating object.
        radius=.034
        ring=[(u+radius*math.cos(2*math.pi*k/20),
               z+radius*math.sin(2*math.pi*k/20),0.0) for k in range(20)]
        parts.append(path3(ring,"subrozetnik",True))
    elif item["kind"]=="exit":
        # Small 2D exit marker, fully projected in the wall plane.
        radius=.012
        ring=[(u+radius*math.cos(2*math.pi*k/12),
               z+radius*math.sin(2*math.pi*k/12),0) for k in range(12)]
        parts.append(path3(ring,"exit",True))
        parts.append(path3([(u-.018,z,0),(u+.018,z,0)],"glyph"))
        parts.append(path3([(u,z-.018,0),(u,z+.018,0)],"glyph"))
    else:
        pts=[(u0,z0,0),(u1,z0,0),(u1,z1,0),(u0,z1,0)]
        parts.append(path3(pts,"device",True))
    # 2D text tag beside the 2D wall symbol.
    parts.append(text(sx(u,0)+11,sy(u,z,0)-8,item["code"],10,"small"))

# Optional single anchor dimension for a selected device.
anchor_code=cfg.get("anchor_dimension_device")
if anchor_code:
    anchor=next(o for o in devices if o["code"]==anchor_code)
    au=(anchor["lo"][0]+anchor["hi"][0])/2
    az=(anchor["lo"][1]+anchor["hi"][1])/2
    ad=.30
    parts.append(path3([(0,az,ad),(au,az,ad)],"dim",False,extra))
    parts.append(path3([(0,az,0),(0,az,ad)],"witness"))
    parts.append(path3([(au,az,0),(au,az,ad)],"witness"))
    parts.append(text((sx(0,ad)+sx(au,ad))/2,(sy(0,az,ad)+sy(au,az,ad))/2-7,
                      f"{round(au*1000)} mm",10,"dimlabel","middle"))

# Dimension values are separated into a compact schedule when the view would otherwise become crowded.
tx=cfg.get("legend_x",1260); ty=155
if cfg.get("dimension_layout")=="schedule":
    parts.append(text(tx,ty,"ВІДСТАНЬ ДО СТЕЛІ · мм",14,"title"))
    profile_label=cfg.get("ceiling_profile_label")
    if profile_label: parts.append(text(tx,ty+20,profile_label,10,"note"))
    parts.append(text(tx,ty+47,"Штроба",10,"title")); parts.append(text(tx+105,ty+47,"Край 1",10,"title")); parts.append(text(tx+190,ty+47,"Край 2",10,"title"))
    for i,row in enumerate(dimension_rows):
        yy=ty+72+i*31
        parts.append(text(tx,yy,row["code"],10))
        parts.append(text(tx+105,yy,str(row["a"]),10))
        parts.append(text(tx+190,yy,"—" if row["b"] is None else str(row["b"]),10))
    note_y=ty+82+len(dimension_rows)*31
else:
    note_y=ty+24
for i,note in enumerate(cfg.get("legend_notes",["Пунктир показує лише вісь штроби.","Кабелі будуть показані окремим генератором."])):
    parts.append(text(tx,note_y+i*20,note,10,"note"))

page_w=cfg.get("page_width",1900); page_h=cfg.get("page_height",1250)
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="{page_w}" height="{page_h}" viewBox="0 0 {page_w} {page_h}">
<title>{escape(cfg["title"])}</title>
<desc>{escape(cfg.get("description","IFC-derived electrical chase axis drawing."))}</desc>
<defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="3.5" refY="3.5" orient="auto-start-reverse"><path d="M 0 0 L 7 3.5 L 0 7 z" fill="#222"/></marker></defs>
<style>
text{{font-family:Arial,'DejaVu Sans',sans-serif;fill:#222}}
.wallb{{fill:#fff;stroke:#111;stroke-width:2}} .wallc{{fill:#ededed;stroke:#111;stroke-width:1.8}}
.floor{{fill:#f7f7f7;stroke:#777;stroke-width:1.1}} .ceiling{{fill:#e7e7e7;stroke:#666;stroke-width:1.1}} .edge{{fill:none;stroke:#111;stroke-width:1.2}}
.zone{{fill:#d9dadd;fill-opacity:.75;stroke:none}} .route{{fill:none;stroke:#222;stroke-width:.75;stroke-dasharray:3 3}}
.device{{fill:#fff;stroke:#111;stroke-width:1.15}} .subrozetnik{{fill:none;stroke:#111;stroke-width:1.15}} .glyph{{fill:none;stroke:#111;stroke-width:1.1}} .exit{{fill:#fff;stroke:#111;stroke-width:1.4}}
.dim{{fill:none;stroke:#333;stroke-width:.9}} .witness{{fill:none;stroke:#555;stroke-width:.75}}
.dimlabel{{fill:#222}} .dimtag{{fill:#444;font-weight:bold}} .small{{fill:#222}} .walltag{{font-weight:bold;fill:#444}} .title{{font-weight:bold}} .note{{fill:#555}}
</style>
<rect width="{page_w}" height="{page_h}" fill="#fff"/>
{''.join(parts)}
<text class="title" x="55" y="50" font-size="22">{escape(cfg["title"])}</text>
<text class="note" x="55" y="76" font-size="12">{escape(cfg.get("subtitle","IFC-derived schematic"))}; джерело — {escape(ifc_path.name)}</text>
<text class="note" x="55" y="{page_h-28}" font-size="11">{escape(cfg.get("footer","Координати осей і точок — з IFC."))}</text>
</svg>'''
out_path.parent.mkdir(parents=True,exist_ok=True)
out_path.write_text(svg,encoding="utf-8")
measurement_path=None
if cfg.get("measurement_output"):
    measurement_path=(ROOT/cfg["measurement_output"]).resolve()
    trace_rows=[]
    for c in chases:
        ent=require(c["name"]); endpoints=[]
        for u,z in chase_axis(c):
            ceiling=ceiling_z(u) if datum=="ceiling" else None
            endpoints.append({"u_from_datum_mm":round(u*1000,1),"height_from_floor_datum_mm":round(z*1000,1),
                "ceiling_height_from_floor_datum_mm":round(ceiling*1000,1) if ceiling is not None else None,
                "clearance_to_ceiling_mm":round((ceiling-z)*1000,1) if ceiling is not None else None})
        trace_rows.append({"code":c["code"],"ifc_global_id":ent.GlobalId,"ifc_name":ent.Name,
            "section":c["section"],"dimension_in_schedule":c.get("dimension",True),"axis_endpoints":endpoints})
    device_rows=[]
    for o in devices:
        ent=require(o["name"]); device_rows.append({"code":o["code"],"ifc_global_id":ent.GlobalId,"ifc_name":ent.Name,
            "centre_u_mm":round(((o["lo"][0]+o["hi"][0])/2)*1000,1),
            "centre_height_mm":round(((o["lo"][1]+o["hi"][1])/2)*1000,1)})
    manifest={"schema":"ifc-electrical-chase-measurements/2","source_ifc":str(ifc_path),"wall":{
        "name":wall.Name,"global_id":wall.GlobalId,"type":wall.is_a(),"length_mm":round(umax*1000,1),
        "local_axis":cfg.get("axis","x"),"direction":direction,"datum_product":datum_wall.Name,
        "datum_global_id":datum_wall.GlobalId,"datum_world_coordinate_mm":round(datum_world*1000,1),
        "floor_datum_world_z_mm":round(zbase*1000,1),"ceiling_source":ceiling_source_values,
        "ceiling_profile_local":[{"u_from_datum_mm":round(umin*1000,1),"height_from_floor_datum_mm":round(ceiling_z(umin)*1000,1),"reference":ceiling_source_values["start_reference"]},
                                  {"u_from_datum_mm":round(umax*1000,1),"height_from_floor_datum_mm":round(ceiling_z(umax)*1000,1),"reference":ceiling_source_values["end_reference"]}] if ceiling_profile else None},
        "measurement_rules":{"datum":datum,"endpoint_tolerance_mm":round(endpoint_tol*1000,1),"dimension_rounding_mm":"nearest integer","clearance":"ceiling_profile_height - chase_axis_height"},
        "chases":trace_rows,"devices":device_rows,
        "warnings":["Separate IfcWall D geometry is missing; wall outline uses the IFC space boundary."] if wall.is_a("IfcSpace") and "D" in cfg.get("title","") else []}
    measurement_path.parent.mkdir(parents=True,exist_ok=True)
    measurement_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print("SVG",out_path,"bytes",out_path.stat().st_size)
if measurement_path: print("Measurements",measurement_path,"bytes",measurement_path.stat().st_size)
print("Datum:",datum_wall.Name,"length:",round(umax*1000),"mm; chases:",len(chases),"2D devices:",len(devices))
