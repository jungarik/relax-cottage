"""User-supplied HT fitting tables. IFC is authoritative after migration.
Symbols z1,z2,z3,l1,L are retained exactly; no guessed interpretation as cut lengths.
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

import csv,json
from pathlib import Path
from ifcopenshell.api import root,pset
from ifcopenshell.util.element import get_psets

BENDS30=[
("110110","559310",32,6,10,42),("111110",None,40,7,11,44),
("112110","559410",50,9,13,46),("113110",None,75,12,16,51),
("114110",None,90,13,18,54),("115110",None,110,17,24,58),
("116110",None,125,19,25,64),("117110",None,160,24,32,73)]
BENDS45=[
("110120","559320",32,9,12,42),("111120",None,40,10,14,44),
("112120","559420",50,12,16,46),("113120",None,75,16,12,51),
("114120",None,90,20,25,54),("115120",None,110,17,24,58),
("116120",None,125,28,34,64),("117120",None,160,36,46,73)]
BRANCHES=[
("110200","559500",32,32,9,40,40,95),("111200",None,40,40,10,50,50,104),
("112210",None,50,40,5,57,55,106),("112200","559620",50,50,12,62,62,125),
("113210",None,75,50,1,79,74,128),("113200",None,75,75,18,92,92,164),
("114220",None,90,50,9,90,82,127),("114210",None,90,75,9,103,100,163),
("114200",None,90,90,20,110,110,184),("115220",None,110,50,17,104,94,152),
("115210",None,110,75,1,120,115,175),("115230",None,110,90,1,130,130,220),
("115200",None,110,110,25,135,135,218),("116210",None,125,110,18,144,142,224),
("116200",None,125,125,28,152,152,249),("117210",None,160,110,1,228,158,242),
("117200",None,160,160,36,194,194,309)]

def records():
    result=[]
    for angle,rows,source in [(30,BENDS30,"user_bend30.webp"),(45,BENDS45,"user_bend45.webp")]:
        for grey,white,dn,z1,z2,l1 in rows:
            result.append(dict(kind="bend",article_grey=grey,article_white=white,
                white_availability="listed" if white else "X_in_source",
                dn_main=dn,dn_branch=None,angle_deg=angle,z1_mm=z1,z2_mm=z2,z3_mm=None,l1_mm=l1,L_mm=None,
                source=source,review_note="DN75 z2=12 transcribed as printed; verify before fabrication" if grey=="113120" else ""))
    for grey,white,dn,branch,z1,z2,z3,L in BRANCHES:
        result.append(dict(kind="branch",article_grey=grey,article_white=white,
            white_availability="listed" if white else "X_in_source",dn_main=dn,dn_branch=branch,
            angle_deg=45,z1_mm=z1,z2_mm=z2,z3_mm=z3,l1_mm=None,L_mm=L,
            source="user_branch45.webp",review_note=""))
    return result

def import_catalog(model,project):
    out=Path(project)/"exports/fittings"
    result=[]
    for row in records():
        name="User HT "+row["kind"]+" "+row["article_grey"]
        entity=next((o for o in model.by_type("IfcPipeFittingType") if o.Name==name),None)
        if entity is None:
            entity=root.create_entity(model,ifc_class="IfcPipeFittingType",name=name,
                                      predefined_type="BEND" if row["kind"]=="bend" else "JUNCTION")
            entity.Tag=row["article_grey"]
            properties=pset.add_pset(model,product=entity,name="UserFittingTable")
            pset.edit_pset(model,pset=properties,properties={
                **row,"Units":"mm; angle in degrees","ParameterMeaning":"symbols retained from source drawing",
                "CurveRadiusMm":None,"SocketInsertionDepthMm":None,
                "GeometryStatus":"type_parameters_only_no_invented_full_geometry"})
        result.append(entity)
    # Export from IFC so subsequent accepted revisions remain authoritative.
    parsed=[get_psets(o)["UserFittingTable"] for o in result]
    clean=[{k:v for k,v in r.items() if k!="id"} for r in parsed]
    (out/"user_fitting_dimensions.json").write_text(json.dumps({"units":"mm","rows":clean,
        "source_of_truth":"models/house.ifc / IfcPipeFittingType / UserFittingTable"},ensure_ascii=False,indent=2),encoding="utf-8")
    keys=list(records()[0])
    with (out/"user_fitting_dimensions.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=keys,extrasaction="ignore");writer.writeheader();writer.writerows(clean)
    for kind,angle,filename in [("bend",30,"bend30"),("bend",45,"bend45"),("branch",45,"branch45")]:
        rows=[r for r in clean if r["kind"]==kind and r["angle_deg"]==angle]
        with (out/("user_"+filename+"_dimensions.csv")).open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=keys,extrasaction="ignore");writer.writeheader();writer.writerows(rows)
    return result

def get_type(model,article):
    return next(o for o in model.by_type("IfcPipeFittingType") if o.Tag==article and o.Name.startswith("User HT "))
