"""Reusable IFC-to-axonometric utility drawing generator.
Reads IFC geometry only; the SVG is a derivative visualization and never edits the IFC.
Run inside Bonsai/Blender Python (IfcOpenShell required). Change the JSON configuration for another wall.
"""
import json, math
from pathlib import Path
from html import escape
import ifcopenshell, ifcopenshell.geom

SCRIPT_DIR=Path(__file__).resolve().parent
ROOT=SCRIPT_DIR.parent
CONFIG_PATH=SCRIPT_DIR/"axonometric_wall_B.json"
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
umax=max(p[0] for p in wlocal)
height=max(p[1] for p in wlocal)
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
parts.append(path3([(0,z,d) for d,z in c_outline],"wallc",True))
parts.append(path3([(umin,0,0),(umax,0,0),(umax,height,0),(umin,height,0)],"wallb",True))
parts.append(path3([(umin,0,0),(umax,0,0),(umax,height,0),(umin,height,0),(umin,0,0)],"edge"))
# The C reference is placed on the visible C/B joint; there is no datum stripe over wall B.

chases=[]
zone_subpaths=[]
route_parts=[]
for item in cfg["chases"]:
    lo,hi=bbox_local(item["ifc_name"])
    c=dict(code=item["code"],name=item["ifc_name"],section=item["section"],
           continuation_of=item.get("continuation_of"),
           u0=lo[0],u1=hi[0],z0=lo[1],z1=hi[1],d=0.0)
    chases.append(c)
    pad=cfg.get("zone_half_width",.055)
    zonepts=[(c["u0"]-pad,c["z0"]-pad,0),(c["u1"]+pad,c["z0"]-pad,0),
             (c["u1"]+pad,c["z1"]+pad,0),(c["u0"]-pad,c["z1"]+pad,0)]
    zone_subpaths.append("M "+" L ".join(P(*pt) for pt in zonepts)+" Z")
parts.append(f'<path class="zone" fill-rule="nonzero" d="{" ".join(zone_subpaths)}"/>')
# A light-link element marked as a continuation extends its parent centerline. This keeps
# a continuous vertical route instead of drawing a separate short stub at the light.
for c in chases:
    if c.get("continuation_of"):
        continue
    xaxis=(c["u0"]+c["u1"])/2; zlo=c["z0"]; zhi=c["z1"]
    xspan=c["u1"]-c["u0"]; zspan=c["z1"]-c["z0"]
    if zspan>xspan:
        for child in chases:
            if child.get("continuation_of")==c["code"]:
                zlo=min(zlo,child["z0"]); zhi=max(zhi,child["z1"])
        route_parts.append(path3([(xaxis,zlo,0),(xaxis,zhi,0)],"route"))
    else:
        route_parts.append(path3([(c["u0"],(c["z0"]+c["z1"])/2,0),
                                  (c["u1"],(c["z0"]+c["z1"])/2,0)],"route"))
parts.extend(route_parts)

# Chase dimensions mark the route axis only, never the groove width or its edge.
extra='marker-start="url(#arrow)" marker-end="url(#arrow)"'
for i,c in enumerate(chases):
    if c["code"] in ("B5","B6","B7","B8"):
        continue
    xspan=c["u1"]-c["u0"]; zspan=c["z1"]-c["z0"]
    if xspan>=zspan:  # horizontal run: dimension its Z axis from the rough B base
        uaxis=(c["u0"]+c["u1"])/2
        zaxis=(c["z0"]+c["z1"])/2
        depth=.24
        parts.append(path3([(uaxis,0,depth),(uaxis,zaxis,depth)],"dim",False,extra))
        parts.append(path3([(uaxis,0,0),(uaxis,0,depth)],"witness"))
        parts.append(path3([(uaxis,zaxis,0),(uaxis,zaxis,depth)],"witness"))
        parts.append(text(sx(uaxis,depth)+4,sy(uaxis,zaxis,depth)-3,
                          f"{round(zaxis*1000)} mm",9,"dimlabel"))
    else:  # vertical run: dimension its X axis from the rough C face
        uaxis=(c["u0"]+c["u1"])/2
        zaxis=(c["z0"]+c["z1"])/2
        depth=.08+i*.025
        parts.append(path3([(0,zaxis,depth),(uaxis,zaxis,depth)],"dim",False,extra))
        parts.append(path3([(0,zaxis,0),(0,zaxis,depth)],"witness"))
        parts.append(path3([(uaxis,zaxis,0),(uaxis,zaxis,depth)],"witness"))
        parts.append(text(sx(uaxis,depth)+3,sy(uaxis,zaxis,depth)-3,
                          f"{round(uaxis*1000)} mm",9,"dimlabel"))

# Wall length: X axis with Z-axis witnesses. Wall height: Z axis with X-axis witnesses.
parts.append(path3([(0,-.18,0),(umax,-.18,0)],"dim",False,extra))
parts.append(path3([(0,0,0),(0,-.18,0)],"witness"))
parts.append(path3([(umax,0,0),(umax,-.18,0)],"witness"))
parts.append(text((sx(0)+sx(umax))/2,(sy(0,-.18)+sy(umax,-.18))/2+13,
                  f"{round(umax*1000)} mm",10,"dimlabel","middle"))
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
    if item["kind"]=="exit" and item.get("anchor_chase"):
        linked=next(c for c in chases if c["code"]==item["anchor_chase"])
        if linked["u1"]-linked["u0"] >= linked["z1"]-linked["z0"]:
            endpoints=[(linked["u0"],(linked["z0"]+linked["z1"])/2),
                       (linked["u1"],(linked["z0"]+linked["z1"])/2)]
        else:
            endpoints=[((linked["u0"]+linked["u1"])/2,linked["z0"]),
                       ((linked["u0"]+linked["u1"])/2,linked["z1"])]
        # Place the 2D outlet glyph at the IFC chase endpoint nearest the light fixture.
        u,z=min(endpoints,key=lambda pt:(pt[0]-u)**2+(pt[1]-z)**2)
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

# One horizontal reference only: rough B/C corner to the centre of P2.
p2=next(o for o in devices if o["code"]=="P2")
p2u=(p2["lo"][0]+p2["hi"][0])/2
p2z=(p2["lo"][1]+p2["hi"][1])/2
p2depth=.30
parts.append(path3([(0,p2z,p2depth),(p2u,p2z,p2depth)],"dim",False,extra))
parts.append(path3([(0,p2z,0),(0,p2z,p2depth)],"witness"))
parts.append(path3([(p2u,p2z,0),(p2u,p2z,p2depth)],"witness"))
parts.append(text((sx(0,p2depth)+sx(p2u,p2depth))/2,
                   (sy(0,p2z,p2depth)+sy(p2u,p2z,p2depth))/2-7,
                   f"{round(p2u*1000)} mm",10,"dimlabel","middle"))

# Schedules explicitly define each measured value, its origin, and target.
tx=cfg.get("legend_x",1260); ty=155
parts.append(text(tx,ty,"РОЗМІРИ ТРАС",14,"title"))
for i,c in enumerate(chases):
    if c["code"] in ("B5","B6","B7","B8"):
        continue
    yy=ty+32+i*24
    xspan=c["u1"]-c["u0"]; zspan=c["z1"]-c["z0"]
    value=round(((c["z0"]+c["z1"])/2 if xspan>=zspan else (c["u0"]+c["u1"])/2)*1000)
    parts.append(text(tx,yy,f"{value} mm",10))
parts.append(text(tx,ty+218,"Пунктир показує вісь штроби.",10,"note"))
parts.append(text(tx,ty+236,"Розмір до центра P2 від кута B–C, мм.",10,"note"))
parts.append(text(tx,ty+320,"Світильник: лише знак виходу.",10,"note"))
parts.append(text(tx,ty+337,"Підрозетники й розподільна коробка: плоскі знаки.",10,"note"))
parts.append(text(tx,ty+354,"Сіре — умовна зона; пунктир — штроба.",10,"note"))
parts.append(text(tx,ty+386,"ПРИВ’ЯЗКА · КУТ B–C → P2",12,"title"))
parts.append(text(tx,ty+409,f"{round(p2u*1000)} mm",10))
parts.append(text(tx,ty+430,"P1/P2 — розетки; B-03 у P3 — вимикач.",10,"note"))
parts.append(text(tx,ty+451,"JB — плоска коробка · E1/E2 — виходи світла.",10,"note"))

page_w=cfg.get("page_width",1900); page_h=cfg.get("page_height",1250)
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="{page_w}" height="{page_h}" viewBox="0 0 {page_w} {page_h}">
<title>{escape(cfg["title"])}</title>
<desc>IFC-derived axonometric utility drawing. Datum is the rough face of wall C. IFC is unchanged.</desc>
<defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="3.5" refY="3.5" orient="auto-start-reverse"><path d="M 0 0 L 7 3.5 L 0 7 z" fill="#222"/></marker></defs>
<style>
text{{font-family:Arial,'DejaVu Sans',sans-serif;fill:#222}}
.wallb{{fill:#fff;stroke:#111;stroke-width:2}} .wallc{{fill:#ededed;stroke:#111;stroke-width:1.8}}
.floor{{fill:#f7f7f7;stroke:#777;stroke-width:1.1}} .edge{{fill:none;stroke:#111;stroke-width:1.2}}
.zone{{fill:#d9dadd;fill-opacity:.75;stroke:none}} .route{{fill:none;stroke:#222;stroke-width:.75;stroke-dasharray:3 3}}
.device{{fill:#fff;stroke:#111;stroke-width:1.15}} .subrozetnik{{fill:none;stroke:#111;stroke-width:1.15}} .glyph{{fill:none;stroke:#111;stroke-width:1.1}} .exit{{fill:#fff;stroke:#111;stroke-width:1.4}}
.dim{{fill:none;stroke:#333;stroke-width:.9}} .witness{{fill:none;stroke:#555;stroke-width:.75;stroke-dasharray:3 2}}
.dimlabel{{fill:#222}} .dimtag{{fill:#444;font-weight:bold}} .small{{fill:#222}} .walltag{{font-weight:bold;fill:#444}} .title{{font-weight:bold}} .note{{fill:#555}}
</style>
<rect width="{page_w}" height="{page_h}" fill="#fff"/>
{''.join(parts)}
<text class="title" x="55" y="50" font-size="22">{escape(cfg["title"])}</text>
<text class="note" x="55" y="76" font-size="12">Дві стіни в аксонометрії; комунікаційні позначення — 2D на площині стіни B; джерело — {escape(ifc_path.name)}</text>
<text class="note" x="55" y="{page_h-28}" font-size="11">Координати з IFC; X відраховано від чорнового кута B–C уздовж стіни B.</text>
</svg>'''
out_path.parent.mkdir(parents=True,exist_ok=True)
out_path.write_text(svg,encoding="utf-8")
print("SVG",out_path,"bytes",out_path.stat().st_size)
print("Datum wall C face:",datum_world,"B crop starts at x=0; B width from C:",round(umax*1000),"mm; chases:",len(chases),"2D devices:",len(devices))
