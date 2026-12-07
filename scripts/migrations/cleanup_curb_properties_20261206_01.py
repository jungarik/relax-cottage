"""Remove stale curb design values from the current bathroom IFC properties."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.util.element


ROOT = Path(__file__).resolve().parents[2]
REQUEST = ROOT / "requests" / "ifc-curb-metadata-cleanup-20261206-01.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pset_entity(model, product, name):
    psets = ifcopenshell.util.element.get_psets(product)
    if name not in psets or "id" not in psets[name]:
        raise RuntimeError(f"Required property set missing: {name}")
    return model.by_id(psets[name]["id"])


def apply() -> dict[str, object]:
    request = json.loads(REQUEST.read_text(encoding="utf-8-sig"))
    source = (ROOT / request["source_ifc"]["path"]).resolve()
    expected = request["source_ifc"]["sha256"]
    if sha256(source) != expected:
        raise RuntimeError("Stale curb-property request: IFC hash does not match")

    model = ifcopenshell.open(str(source))
    room = model.by_guid("1ZyoEHs6r18vbMzI5PSjrJ")
    annotation = model.by_guid("2DIwL00lr0iOe4cagWgV6a")
    if not room.is_a("IfcSpace") or room.Name != "Bathroom":
        raise RuntimeError("Bathroom-space precondition failed")
    if not annotation.is_a("IfcAnnotation") or annotation.Name != "Bathroom shower heating perimeter reference":
        raise RuntimeError("Heating-annotation precondition failed")
    room_psets = ifcopenshell.util.element.get_psets(room)
    shower = room_psets.get("Bathroom_RoughShowerDesign", {})
    enclosure = room_psets.get("Bathroom_ShowerEnclosure", {})
    heating = ifcopenshell.util.element.get_psets(annotation).get("Bathroom_HeatingZoneCoordination", {})
    if shower.get("CurbHeightMm") != 200 or shower.get("CurbThicknessMm") != 100:
        raise RuntimeError("Unexpected curb dimensions in Bathroom_RoughShowerDesign")
    if shower.get("CurbPlacement") != "flush_at_partition_free_end_extending_into_shower":
        raise RuntimeError("Unexpected curb placement in Bathroom_RoughShowerDesign")
    if enclosure.get("Placement") != "shower_partition_free_end_over_curb":
        raise RuntimeError("Unexpected shower enclosure curb dependency")
    if heating.get("Location") != "Inside shower curb, at finish reference elevation":
        raise RuntimeError("Unexpected shower heating annotation text")

    before = {p.GlobalId for p in model.by_type("IfcProduct") if p.GlobalId}
    fd, temp_name = tempfile.mkstemp(prefix="house-curb-props-", suffix=".ifc", dir=source.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        ifcopenshell.api.pset.edit_pset(
            model, pset=pset_entity(model, room, "Bathroom_RoughShowerDesign"),
            properties={
                "CurbRequired": False,
                "CurbHeightMm": 0,
                "CurbThicknessMm": 0,
                "CurbPlacement": "not_applicable; curb removed by user request",
            },
        )
        ifcopenshell.api.pset.edit_pset(
            model, pset=pset_entity(model, room, "Bathroom_ShowerEnclosure"),
            properties={"Placement": "shower_partition_free_end_without_curb; floor waterproofing and seal detail pending"},
        )
        ifcopenshell.api.pset.edit_pset(
            model, pset=pset_entity(model, annotation, "Bathroom_HeatingZoneCoordination"),
            properties={"Location": "inside shower perimeter at finish reference elevation; no curb"},
        )
        model.write(str(temp))
        check = ifcopenshell.open(str(temp))
        if {p.GlobalId for p in check.by_type("IfcProduct") if p.GlobalId} != before:
            raise RuntimeError("Property update unexpectedly changed product identities")
        room2 = check.by_guid(room.GlobalId)
        annotation2 = check.by_guid(annotation.GlobalId)
        p = ifcopenshell.util.element.get_psets(room2)
        if p["Bathroom_RoughShowerDesign"].get("CurbRequired") is not False:
            raise RuntimeError("CurbRequired=false did not persist")
        if p["Bathroom_RoughShowerDesign"].get("CurbHeightMm") != 0 or p["Bathroom_RoughShowerDesign"].get("CurbThicknessMm") != 0:
            raise RuntimeError("Zero curb dimensions did not persist")
        if "over_curb" in p["Bathroom_ShowerEnclosure"].get("Placement", ""):
            raise RuntimeError("Shower enclosure still references a curb")
        loc = ifcopenshell.util.element.get_psets(annotation2)["Bathroom_HeatingZoneCoordination"].get("Location", "")
        if loc != "inside shower perimeter at finish reference elevation; no curb":
            raise RuntimeError("Heating annotation did not receive the reviewed curb-free location")
        os.replace(temp, source)
    finally:
        if temp.exists():
            temp.unlink()

    return {
        "request_id": request["request_id"],
        "input_sha256": expected,
        "output_sha256": sha256(source),
        "updated_products": [room.GlobalId, annotation.GlobalId],
        "product_count": len(before),
    }


print(json.dumps(apply(), ensure_ascii=False, sort_keys=True))
