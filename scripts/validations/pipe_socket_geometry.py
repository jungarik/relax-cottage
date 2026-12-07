"""Shared socket profile for drainage pipes and bends.
Dimensions in mm at input; generated mesh coordinates in metres.
Unspecified seal-groove widths, collar axial positions and bore clearance are preview assumptions.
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

import math
import numpy as np
ROWS={32:(1.8,44,40),40:(1.8,53,55),50:(1.8,63,56),75:(1.9,88,61),
90:(2.2,105,58),110:(2.7,125,76),125:(3.1,143,82),160:(3.9,181,90)}

def socket_stations(dn,properties=None):
    s,D,t=ROWS[dn]
    if properties:s,D,t=[properties[k] for k in ("WallThicknessMm","SocketMaxODMm","SocketAxialLengthMm")]
    r=dn/2000;inside=r-s/1000;bore=r+.0001;barrel=bore+s/1000;bead=D/2000;T=t/1000
    return [(0,barrel,bore),(.06*T,barrel,bore),(.07*T,bead,bore),
            (.25*T,bead,bore),(.26*T,barrel,bore),(.86*T,barrel,bore),(T,r,inside)]

def _unit(x):
    x=np.asarray(x,dtype=float);return x/np.linalg.norm(x)

def _mesh(rings,segments=64):
    vertices=[];faces=[]
    # Transport a stable frame through the bend plane.
    tangents=[_unit(r[1]) for r in rings]
    axis=np.cross(tangents[0],tangents[-1])
    if np.linalg.norm(axis)<.01:
        axis=np.cross(tangents[0],[1.,0.,0.])
        if np.linalg.norm(axis)<.01:axis=np.cross(tangents[0],[0.,1.,0.])
    axis=_unit(axis)
    for centre,tangent,outer,bore in rings:
        tangent=_unit(tangent);u=_unit(axis-tangent*np.dot(axis,tangent));v=np.cross(tangent,u)
        for radius in (outer,bore):
            for k in range(segments):
                vertices.append(tuple(np.array(centre)+(u*math.cos(k*math.tau/segments)+v*math.sin(k*math.tau/segments))*radius))
    for j in range(len(rings)-1):
        for ring in (0,1):
            for k in range(segments):
                a=j*2*segments+ring*segments;b=(j+1)*2*segments+ring*segments
                f=(a+k,a+(k+1)%segments,b+(k+1)%segments,b+k)
                faces.append(f if ring==0 else f[::-1])
    for j in (0,len(rings)-1):
        for k in range(segments):
            a=j*2*segments;f=(a+k,a+segments+k,a+segments+(k+1)%segments,a+(k+1)%segments)
            faces.append(f if j==0 else f[::-1])
    return vertices,faces

def socket_pipe_mesh(start,end,dn,properties=None,segments=64):
    start=np.array(start);end=np.array(end);length=float(np.linalg.norm(end-start));u=_unit(end-start)
    stations=socket_stations(dn,properties)
    assert length>stations[-1][0]+.001
    r,inside=stations[-1][1:]
    stations += [(length-.001,r,inside),(length,r-.0005,inside)]
    return _mesh([(start+u*x,u,outer,bore) for x,outer,bore in stations],segments)

def elbow_mesh(intersection,incoming,outgoing,dn,z1_mm,z2_mm,l1_mm,properties=None,segments=64):
    P=np.array(intersection,dtype=float);u=_unit(incoming);v=_unit(outgoing)
    angle=math.acos(float(np.clip(np.dot(u,v),-1,1)))
    z1,z2,l1=np.array([z1_mm,z2_mm,l1_mm],float)/1000
    stations=socket_stations(dn,properties);T=stations[-1][0]
    r,inside=stations[-1][1:]
    mouth=P-u*(z2+T);throat=P-u*z2
    rings=[(mouth+u*x,u,outer,bore) for x,outer,bore in stations]
    # A circular interpolation joins the two specified straight-leg anchors.
    # Its radius is derived from the anchors, not entered as an arbitrary 20 mm.
    setback=min(z1,z2)
    radius=setback/math.tan(angle/2)
    if radius<=r:
        raise ValueError("Drawing anchors cannot form this circular profile without self-intersection; verify table")
    start=P-u*setback
    if z2>setback+1e-9:rings.append((start,u,r,inside))
    w=_unit(v-u*math.cos(angle));centre=start+w*radius
    for i in range(1,49):
        theta=angle*i/48
        point=centre+radius*(-w*math.cos(theta)+u*math.sin(theta))
        tangent=u*math.cos(theta)+w*math.sin(theta)
        rings.append((point,tangent,r,inside))
    plain_start=P+v*z1
    if z1>setback+1e-9:rings.append((plain_start,v,r,inside))
    tip=P+v*(z1+l1)
    rings.extend([(tip-v*.001,v,r,inside),(tip,v,r-.0005,inside)])
    vertices,faces=_mesh(rings,segments)
    details={"AngleDegrees":math.degrees(angle),"z1Mm":z1_mm,"z2Mm":z2_mm,"PlainLegLengthMm":l1_mm,
             "SocketAxialLengthMm":T*1000,"SocketMouthAxisSetbackMm":(z2+T)*1000,
             "PlainTipAxisTakeoffMm":(z1+l1)*1000,"InterpolationRadiusMm":radius*1000,
             "SocketMouth":mouth.tolist(),"SocketThroat":throat.tolist(),"PlainTip":tip.tolist(),
             "CurveStatus":"circular_interpolation_between_dimensioned_anchors_not_mould_tooling"}
    assert abs(np.dot(throat-mouth,u)*1000-T*1000)<1e-7
    assert abs(np.dot(tip-plain_start,v)*1000-l1_mm)<1e-7
    return vertices,faces,details
