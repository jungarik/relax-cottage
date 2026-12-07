"""Remove a stale curb/boxing combined finish key after curb removal."""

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
REQUEST = ROOT / "requests" / "ifc-curb-finish-property-cleanup-20261206-01.json"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


request = json.loads(REQUEST.read_text(encoding="utf-8-sig"))
source = (ROOT / request["source_ifc"]["path"]).resolve()
expected = request["source_ifc"]["sha256"]
if digest(source) != expected:
    raise RuntimeError("Stale finish-property request: IFC hash mismatch")
model = ifcopenshell.open(str(source))
room_id = request["scope"]["rooms"][0]["global_id"]
room = model.by_guid(room_id)
if not room.is_a("IfcSpace") or room.Name != "Bathroom":
    raise RuntimeError("Bathroom precondition failed")
psets = ifcopenshell.util.element.get_psets(room)
pset = psets.get("Bathroom_FinishDesignProposal")
if not pset or pset.get("ShowerCurbAndWCBoxing") != "Foggy grey 600x600 mm, centred grid on WC boxing":
    raise RuntimeError("Combined curb/boxing finish property changed unexpectedly")
pset_entity = model.by_id(pset["id"])
ifcopenshell.api.pset.edit_pset(model, pset=pset_entity, properties={
    "ShowerCurbAndWCBoxing": None,
    "WCBoxingFinish": "Foggy grey 600x600 mm, centred grid on WC boxing",
}, should_purge=True)

fd, temp_name = tempfile.mkstemp(prefix="house-finish-key-", suffix=".ifc", dir=source.parent)
os.close(fd)
temp = Path(temp_name)
try:
    model.write(str(temp))
    check = ifcopenshell.open(str(temp))
    p = ifcopenshell.util.element.get_psets(check.by_guid(room_id))["Bathroom_FinishDesignProposal"]
    if "ShowerCurbAndWCBoxing" in p or p.get("WCBoxingFinish") != "Foggy grey 600x600 mm, centred grid on WC boxing":
        raise RuntimeError("Finish property rename did not persist")
    os.replace(temp, source)
finally:
    if temp.exists():
        temp.unlink()

print(json.dumps({
    "request_id": request["request_id"],
    "input_sha256": expected,
    "output_sha256": digest(source),
    "updated_product": room_id,
}, ensure_ascii=False, sort_keys=True))
