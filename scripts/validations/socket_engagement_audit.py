"""Measure proposed spigot engagement from generated component coordinates.
The cylindrical stop follows the schematic profile, NOT a manufacturer insertion specification.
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
import csv,json
import numpy as np
from ifcopenshell.api import root,pset
from ifcopenshell.util.element import get_psets

def record(model,project,network,rows):
    group=next((o for o in model.by_type("IfcGroup") if o.Name=="Socket engagement audit - "+network),None)
    if group is None:group=root.create_entity(model,ifc_class="IfcGroup",name="Socket engagement audit - "+network)
    active={row[0] for row in rows}
    for name,data in get_psets(group).items():
        if name not in active:pset.remove_pset(model,product=group,pset=model.by_id(data["id"]))
    result=[]
    for label,before,tip,mouth,direction,stop,leg in rows:
        tip=np.array(tip,float);mouth=np.array(mouth,float);u=np.array(direction,float);u/=np.linalg.norm(u)
        delta=tip-mouth
        depth=float(np.dot(delta,u))*1000
        offaxis=float(np.linalg.norm(delta-u*depth/1000))*1000
        assert offaxis<.01,(label,offaxis)
        assert depth>0
        if leg is not None:assert depth<=leg+.001,(label,depth,leg)
        gap=stop-depth
        assert gap>=-.5,(label,"beyond modeled tapered entry",gap)
        row={"Joint":label,"PreviousNominalMm":before,"EngagementMm":round(depth,3),
             "ModeledCylinderStopMm":stop,"GapToModeledCylinderMm":round(gap,3),
             "AvailablePlainLegMm":leg,"AxisMismatchMm":round(offaxis,6),
             "Basis":"generated_geometry; profile_stop_not_manufacturer_insertion_spec",
             "GapStatus":"schematic_thermal_or_assembly_allowance; verify_actual_products"}
        data=get_psets(group).get(label)
        p=model.by_id(data["id"]) if data else pset.add_pset(model,product=group,name=label)
        pset.edit_pset(model,pset=p,properties=dict(row))
        result.append(row)
    out=Path(project)/"exports"
    with (out/("socket_engagement_"+network+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in result for k in r)));writer.writeheader();writer.writerows(result)
    (out/("socket_engagement_"+network+".json")).write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result
