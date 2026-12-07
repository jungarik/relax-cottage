"""Persist user-confirmed PEX branch diameter and provisional trunk alternatives in IFC."""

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
import ifcopenshell
import ifcopenshell.validate
from ifcopenshell.api import root,pset,group
from ifcopenshell.util.element import get_psets

def update(project):
    project=Path(project);model=ifcopenshell.open(str(project/"models/house.ifc"))
    ids={o.GlobalId for o in model.by_type("IfcProduct")}
    owner=next((o for o in model.by_type("IfcGroup") if o.Name=="Water supply sizing requirements"),None)
    if owner is None:
        owner=root.create_entity(model,ifc_class="IfcGroup",name="Water supply sizing requirements")
        owner.ObjectType="PEX sizing requirements; pending hydraulic verification"
    data=get_psets(owner).get("WaterSupply_PEXDiameterRequirements")
    record=model.by_id(data["id"]) if data else pset.add_pset(model,product=owner,name="WaterSupply_PEXDiameterRequirements")
    pset.edit_pset(model,pset=record,properties={
        "Source":"user_requirement","Material":"PEX","DiameterReference":"pipe_outer_diameter_mm",
        "TerminalBranchOuterDiameterMm":16,
        "TerminalBranchDiameterStatus":"confirmed_by_user",
        "TerminalBranchScope":"shower_washbasin_kitchen_sink_washing_machine",
        "MainPreferredOuterDiameterMm":25,
        "MainAlternativeOuterDiameterMm":20,
        "MainSelectedOuterDiameterMm":None,
        "MainDiameterStatus":"25_preferred_20_alternative_final_selection_pending",
        "Manufacturer":None,"PEXSubtype":None,"PipeWallThicknessMm":None,
        "ProductSelectionStatus":"unselected",
        "HydraulicVerificationStatus":"pending_route_lengths_available_dynamic_pressure_and_simultaneous_flows",
        "RouteStatus":"unset; no_trunk_geometry_created",
        "PipeToThreadMapping":"separate_parameters; no_automatic_inch_equivalence",
        "ExistingPreviewWallThicknessStatus":"candidate_only_not_confirmed_by_diameter_choice"})
    rooms=[o for o in model.by_type("IfcSpace") if (o.Name or "").lower() in ("bathroom","kitchen","boiler room")]
    if rooms:group.assign_group(model,products=rooms,group=owner)
    for room in model.by_type("IfcSpace"):
        if room.Name=="Bathroom":
            for name in ("Bathroom_BasinWaterConnections","Bathroom_WasherWaterConnection","Bathroom_ShowerPEXDesign"):
                data=get_psets(room).get(name)
                if data:
                    pset.edit_pset(model,pset=model.by_id(data["id"]),properties={
                        "RequiredPEXBranchOuterDiameterMm":16,
                        "BranchDiameterStatus":"confirmed_by_user",
                        "WaterSupplySizingReference":owner.GlobalId})
    assert ids=={o.GlobalId for o in model.by_type("IfcProduct")}
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log)
    assert not log.statements,log.statements[:3]
    model.write(str(project/"models/house.ifc"))
    (project/"exports/water_supply_sizing_requirements.md").write_text(
        "# PEX water supply diameter requirements\n\n"
        "User-confirmed terminal branch outer diameter:16 mm for shower, washbasin, kitchen sink and washer. "
        "Preferred trunk outer diameter25 mm; alternative20 mm. Final trunk diameter remains unset. "
        "Manufacturer, PEX subtype, wall thickness and exact service routes remain unset; existing "
        "candidate16x2.2 preview does not become a selected pipe specification.\n\n"
        "Hydraulic verification requires actual route lengths, available dynamic pressure and simultaneous "
        "fixture flows. Thread sizes remain separate from pipe outer diameters. No trunk geometry added.\n",
        encoding="utf-8")
    return {"branch_mm":16,"preferred_trunk_mm":25,"alternative_trunk_mm":20,
            "selected_trunk_mm":None,"validation_errors":len(log.statements),"requirement_group":owner.GlobalId}
