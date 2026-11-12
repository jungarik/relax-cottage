"""Reducer table supplied by user; dimensions in mm, mesh in metres.
d2 is represented as socket bore in the schematic. Verify supplied-product section.
Unspecified axial shoulder, seal-seat and wall details are illustrative.
"""
from pathlib import Path
import json,csv
import numpy as np
from ifcopenshell.api import root,pset
from ifcopenshell.util.element import get_psets
from pipe_socket_geometry import _mesh

ROWS=[{"article":"112715","dn_large":50,"dn_small":40,"d1_mm":50,"d2_mm":41.2,"d3_mm":59.5,"h_mm":61.5},
      {"article":"115705","dn_large":110,"dn_small":90,"d1_mm":110,"d2_mm":90.8,"d3_mm":118,"h_mm":76}]
SOURCE="user_reducer_50_40_110_90.webp"

def import_types(model,project):
    types=[]
    for row in ROWS:
        name="User HTR reducer "+row["article"]
        obj=next((o for o in model.by_type("IfcPipeFittingType") if o.Name==name),None)
        if obj is None:
            obj=root.create_entity(model,ifc_class="IfcPipeFittingType",name=name,predefined_type="TRANSITION")
            obj.Tag=row["article"]
            group=pset.add_pset(model,product=obj,name="UserReducerTable")
            pset.edit_pset(model,pset=group,properties={**row,"Units":"mm","Source":SOURCE,
                "EndConfiguration":"small_female_socket_large_male_spigot",
                "InsertionDepthStatus":"unset","WallThicknessStatus":"unset",
                "d2Interpretation":"socket_bore_in_preview_verify_section"})
        types.append(obj)
    rows=[{k:v for k,v in get_psets(t)["UserReducerTable"].items() if k!="id"} for t in types]
    out=Path(project)/"exports/fittings"
    (out/"user_reducer_dimensions.json").write_text(json.dumps({"units":"mm","rows":rows,"source_of_truth":"models/house.ifc"},indent=2),encoding="utf-8")
    with (out/"user_reducer_dimensions.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    return types

def get_type(model,article="112715"):
    return next(o for o in model.by_type("IfcPipeFittingType") if o.Name=="User HTR reducer "+article)

def reducer_mesh(mouth,direction,properties,segments=64):
    a=np.array(mouth,float);u=np.array(direction,float);u/=np.linalg.norm(u)
    h=properties["h_mm"]/1000;r=properties["d1_mm"]/2000
    bore=properties["d2_mm"]/2000;flange=properties["d3_mm"]/2000
    wall=.0018 # explicitly illustrative, not a supplied reducer wall dimension.
    stations=[(0,bore+wall,bore),(.06*h,bore+wall,bore),
        (.08*h,r+wall,bore),(.20*h,r+wall,bore),
        (.22*h,flange,bore),(.25*h,flange,bore),(.27*h,r,bore),
        (.74*h,r,bore),(.78*h,r,r-wall),(.97*h,r,r-wall),(h,r-.0005,r-wall)]
    vertices,faces=_mesh([(a+u*x,u,outer,inner) for x,outer,inner in stations],segments)
    return vertices,faces
