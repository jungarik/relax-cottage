"""Record entrance control requirements and researched Ukrainian DBN positioning basis.
No box coordinates or device dimensions are fabricated while wall face/series are pending.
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
import ifcopenshell,ifcopenshell.validate
from ifcopenshell.api import pset
from ifcopenshell.util.element import get_psets
DBN23="https://e-construction.gov.ua/files-token/29ff47a56dc80952c7520b404c0add40"
DBN24="https://e-construction.gov.ua/files-token/5f120477392e76ef1e2f66b1197421fe"
REG23="https://e-construction.gov.ua/laws_detail/3874238847093048425?doc_type=2"
REG24="https://e-construction.gov.ua/laws_detail/3879642300644590661?doc_type=2"

def update(project):
    project=Path(project);model=ifcopenshell.open(str(project/"models/house.ifc"))
    ids={o.GlobalId for o in model.by_type("IfcProduct")}
    room=next(o for o in model.by_type("IfcSpace") if o.Name=="Bathroom")
    props=get_psets(room)["Bathroom_EntranceControls"]
    pset.edit_pset(model,pset=model.by_id(props["id"]),properties={
        "RequiredBackboxCount":3,"LightingControlRequired":True,"VentilationControlRequired":True,
        "UnderfloorHeatingControlRequired":True,
        "RequestedBathroomWall":"D","SharedWallKitchenIdentifier":"C",
        "RequestedSideUserWording":"з боку кухні",
        "WallFaceStatus":"confirmed_by_user_bathroom_inside_face",
        "RequiredWallFace":"bathroom_inside_face","ExactDoorOffsetMm":None,
        "BackboxDiameterMm":None,"BackboxDepthMm":None,"BackboxPitchMm":None,
        "DeviceSeriesStatus":"unselected",
        "MountingStatus":props.get("MountingStatus", "wallD_inside_face_confirmed; devices_pending"),
        "PreviewWallStatus":props.get("PreviewWallStatus", "wall_and_inside_face_confirmed"),
        "ThermostatSensorModeStatus":props.get("ThermostatSensorModeStatus", "inside_bathroom; selected_sensor_mode_pending"),
        "ElectricalDesignStatus":"normative_positioning_basis_only; circuit_and_structural_recess_design_pending"})
    data=get_psets(room).get("Bathroom_EntranceControlsNormativeBasis")
    group=model.by_id(data["id"]) if data else pset.add_pset(model,product=room,name="Bathroom_EntranceControlsNormativeBasis")
    pset.edit_pset(model,pset=group,properties={
        "ResearchDate":"2026-11-12","JurisdictionAssumption":"Ukraine",
        "DBNLighting":"DBN V.2.5-23:2025; active from2026-01-01",
        "LightingRegistry":REG23,"LightingSource":DBN23,
        "LightSwitchClause":"7.72","LightSwitchRecommendedMinHeightMm":800,
        "LightSwitchRecommendedMaxHeightMm":1700,
        "DoorHandleSideStatus":"recommended_by7.72",
        "AdverseEnvironmentClause":"14.12; adjacent_better_environment_recommended",
        "WetRoomClause":"7.67; appropriate_equipment_per_DSTU_HD60364-7-701",
        "DoorWiringZoneClause":"AppendixE_informative; concealed_wiring_not_box_centre_rule",
        "DoorWiringZoneNearEdgeMm":100,"DoorWiringZoneFarEdgeMm":300,
        "UniversalDoorToBoxCentreOffsetStatus":"not_established_by_reviewed_clauses; design_and_device_selection",
        "FloorHeatingDBN":"DBN V.2.5-24:2012",
        "FloorHeatingRegistry":REG24,"FloorHeatingSource":DBN24,
        "ThermostatHeightClause":"13.18",
        "ThermostatGeneralMinHeightMm":1200,"ThermostatGeneralMaxHeightMm":1700,
        "ThermostatResidentialPermittedMinHeightMm":800,"ThermostatResidentialPermittedMaxHeightMm":1200,
        "ThermostatLocationClause":"13.17; accessible_internal_wall",
        "RemoteSensorClause":"13.22; another_room_permitted_with_remote_sensors",
        "ReplaceableFloorSensorConduitClause":"12.20",
        "ManufacturerInstructionsClause":"13.24",
        "ThreeGangCompatibilityStatus":"verify_selected_thermostat_frame_and_box_requirements",
        "BoxPitchNormStatus":"manufacturer_series_dimension_not_a_claimed_DBN_value",
        "FinalPlacementApprovalStatus":"pending_wet_zone_exact_offset_sensor_mode_device_and_route_checks"})
    log=ifcopenshell.validate.json_logger();ifcopenshell.validate.validate(model,log);assert not log.statements,log.statements[:3]
    assert ids=={o.GlobalId for o in model.by_type("IfcProduct")}
    model.write(str(project/"models/house.ifc"))
    (project/"exports/entrance_controls_norms.md").write_text(
      "# Три підрозетники біля входу — нормативна основа\n\n"
      "Дата перевірки:12.11.2026. Припущення щодо юрисдикції:Україна. "
      "Запит:3 підрозетники для світла, вентилятора й терморегулятора; стінаD санвузла, спільна з кухнеюC. "
      "Уточнено:внутрішня грань санвузла на спільній з кухнею стіні. Поточні схематичні позначки описані в entrance_control_marks.md; остаточні розміри виробів не обрані.\n\n"
      f"[Чинна картка ДБН В.2.5-23:2025]({REG23}), [офіційний текст]({DBN23}). "
      "П.7.72 рекомендує вимикач світла з боку ручки, висота0,8–1,7м. "
      "П.14.12 радить переносити керування з несприятливого середовища до суміжного кращого. "
      "П.7.67 відсилає обладнання у ванній/душовій до зон ДСТУHD60364-7-701. "
      "Довідковий додатокЕ:100–300мм біля дверей — зона прокладання прихованої проводки, "
      "а не універсальний відступ центра підрозетника. Крок, отвір, глибина й рамка — за виробом.\n\n"
      f"[Чинна картка ДБН В.2.5-24:2012]({REG24}), [офіційний текст]({DBN24}). "
      "П.13.18:загалом1,2–1,7м; у житлових і подібних будівлях допускається0,8–1,2м. "
      "П.13.17:доступна внутрішня стіна. П.13.22 дозволяє інше приміщення з виносними датчиками. "
      "П.12.20 вимагає можливості заміни датчика у захисній трубці; п.13.24 — виконання умов виробника. "
      "Власний датчик повітря терморегулятора на кухні не вимірює повітря санвузла.\n\n"
      "Попередньо підтверджені900мм до центру, від чистої підлоги санвузла, збережені в IFC. "
      "Спільний рівень900мм можливий за умов відповідного призначення будівлі та сумісності приладу. "
      "Відступ від лиштви, положення відносно зон душу, модель терморегулятора, "
      "датчики й сумісність тримісної рамки залишаються відкритими. Цей звіт не є повним електропроєктом.\n",
      encoding="utf-8")
    return {"backboxes":3,"bathroom_wall":"D","height_retained_mm":props.get("MountingCenterHeightMm"),
            "face":"bathroom_inside_face_confirmed","validation_errors":len(log.statements)}
