"""User reducer library. IFC holds accepted dimensions; original concentric types retained.
Eccentric172710 offset5.1 mm verified from manufacturerSTEP cylinder axes.
Seal details and blend contour are simplified; dimensioned endpoints are enforced.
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
import json,csv
import numpy as np
from ifcopenshell.api import root,pset
from ifcopenshell.util.element import get_psets
from pipe_socket_geometry import _mesh
DEFAULT_50_40="172710"
ROWS=[
 {"article":"112715","dn_large":50,"dn_small":40,"d1_mm":50,"d2_mm":41.2,"d3_mm":59.5,"h_mm":61.5,"ReducerKind":"concentric"},
 {"article":"115705","dn_large":110,"dn_small":90,"d1_mm":110,"d2_mm":90.8,"d3_mm":118,"h_mm":76,"ReducerKind":"concentric"},
 {"article":"172710","dn_large":50,"dn_small":40,"d1_mm":50,"d2_mm":41.1,"d3_mm":None,"h_mm":104.5,
  "ReducerKind":"eccentric","SocketAxialLengthMm":46,"LargePlainLegMm":46,
  "SocketCollarODMm":53.9,"SocketCollarUpperToleranceMm":2,
  "LateralOverallEnvelopeApproxMm":59,"LargeFlangeODMm":54,
  "AxisOffsetMm":5.1,"OffsetSource":"manufacturer172710.stp cylinders35/43 axisX0/5.1 mm",
  "Source":"user_eccentric_172710.jpg","NominalODStatus":"drawing50mm; CAD50.2mm tolerance variant"},
 {"article":"172720","dn_large":50,"dn_small":32,"d1_mm":50,"d2_mm":33.0,"d3_mm":None,"h_mm":75.2,
  "ReducerKind":"eccentric","SocketAxialLengthMm":39.5,"LargePlainLegMm":46,
  "SocketCollarODMm":42,"SocketCollarUpperToleranceMm":2,
  "LateralOverallEnvelopeApproxMm":55.3,"AxisOffsetMm":7.2,
  "OffsetSource":"manufacturer172720z.stp cylinder axes X=-7.2 and0",
  "Source":"manufacturer172720z.pdf_and_STEP","GeometrySource":"exports/fittings/172720_mesh.json",
  "NominalODStatus":"drawing50mm; nativeCAD50.2 variant"}]
SOURCE="user_reducer_50_40_110_90.webp"
def preferred_article(model):
    group=next((g for g in model.by_type("IfcGroup") if g.Name=="Drainage component defaults"),None)
    if group:
        return get_psets(group).get("DefaultReducerSelection",{}).get("PreferredDN50_40ReducerArticle",DEFAULT_50_40)
    return DEFAULT_50_40
def import_types(model,project):
    preferred=preferred_article(model)
    types=[]
    for row in ROWS:
        name="User HTR reducer "+row["article"]
        obj=next((o for o in model.by_type("IfcPipeFittingType") if o.Name==name),None)
        if obj is None:
            obj=root.create_entity(model,ifc_class="IfcPipeFittingType",name=name,predefined_type="TRANSITION")
            obj.Tag=row["article"]
            group=pset.add_pset(model,product=obj,name="UserReducerTable")
            pset.edit_pset(model,pset=group,properties={**row,"Units":"mm","Source":row.get("Source",SOURCE),
                "EndConfiguration":"small_female_socket_large_male_spigot",
                "InsertionDepthStatus":"unset","WallThicknessStatus":"unset",
                "d2Interpretation":"socket_bore_from_CAD" if row["article"] in ("172710","172720") else "socket_bore_in_preview_verify_section"})
        data=get_psets(obj)["UserReducerTable"]
        pset.edit_pset(model,pset=model.by_id(data["id"]),properties={
            "ReducerKind":row["ReducerKind"],
            "DefaultForDN50_40":row["article"]==preferred,
            "DefaultRoll":"DN50_axis_below_DN40_when_horizontal" if row["article"]==preferred else "not_default"})
        types.append(obj)
    rows=[{k:v for k,v in get_psets(t)["UserReducerTable"].items() if k!="id"} for t in types]
    out=Path(project)/"exports/fittings"
    (out/"user_reducer_dimensions.json").write_text(json.dumps({"units":"mm","default_50_40":preferred,
        "rows":rows,"source_of_truth":"models/house.ifc"},indent=2),encoding="utf-8")
    columns=list(dict.fromkeys(k for row in rows for k in row))
    with (out/"user_reducer_dimensions.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader();writer.writerows(rows)
    return types
def get_type(model,article=None):
    if article is None:article=preferred_article(model)
    return next(o for o in model.by_type("IfcPipeFittingType") if o.Name=="User HTR reducer "+article)
def axis_shift(direction,properties):
    u=np.array(direction,float);u/=np.linalg.norm(u)
    down=np.array([0.,0.,-1.]);v=down-u*np.dot(down,u)
    if np.linalg.norm(v)<1e-9:v=np.array([1.,0.,0.])
    v/=np.linalg.norm(v)
    return v*properties.get("AxisOffsetMm",0)/1000
def outlet_point(mouth,direction,properties):
    u=np.array(direction,float);u/=np.linalg.norm(u)
    return np.array(mouth)+u*(properties["h_mm"]/1000)+axis_shift(u,properties)
def mouth_from_tip(tip,direction,properties):
    u=np.array(direction,float);u/=np.linalg.norm(u)
    return np.array(tip)-u*(properties["h_mm"]/1000)-axis_shift(u,properties)
def reducer_mesh(mouth,direction,properties,segments=64):
    a=np.array(mouth,float);u=np.array(direction,float);u/=np.linalg.norm(u)
    h=properties["h_mm"]/1000;r=properties["d1_mm"]/2000
    bore=properties["d2_mm"]/2000
    if properties['article']=='172720':
        data=json.loads((_KITCHEN_PROJECT_ROOT/'exports/fittings/172720_mesh.json').read_text())
        v=axis_shift(u,properties);v/=np.linalg.norm(v)
        w=np.cross(u,v)
        vertices=[tuple(a+u*(75.2-p[1])/1000+v*(p[0]+7.2)/1000+w*p[2]/1000) for p in data['vertices']]
        return vertices,data['faces']
    if properties.get("ReducerKind")=="eccentric":
        shift=axis_shift(u,properties)
        # Axial anchors:40 socket46; eccentric transition12.5;50 plain leg46.
        stations=[(0,.02185,.02055),(.0005,.02235,.02055),
            (.003,.02695,.02055),(.014,.02695,.02055),(.016,.0222,.02055),
            (.043,.0222,.02055),(.046,.0222,.02055),(.048,.020,.018),(.052,.020,.018),
            (.0565,.027,.021),(.0585,.027,.0231),(.058501,.025,.0231),
            (.101,.025,.0231),(.1045,.024062,.0231)]
        rings=[]
        for x,outer,inner in stations:
            fraction=float(np.clip((x-.046)/.0125,0,1))
            rings.append((a+u*x+shift*fraction,u,outer,inner))
        return _mesh(rings,segments)
    flange=properties["d3_mm"]/2000;wall=.0018
    stations=[(0,bore+wall,bore),(.06*h,bore+wall,bore),(.08*h,r+wall,bore),
        (.20*h,r+wall,bore),(.22*h,flange,bore),(.25*h,flange,bore),(.27*h,r,bore),
        (.74*h,r,bore),(.78*h,r,r-wall),(.97*h,r,r-wall),(h,r-.0005,r-wall)]
    return _mesh([(a+u*x,u,outer,inner) for x,outer,inner in stations],segments)
