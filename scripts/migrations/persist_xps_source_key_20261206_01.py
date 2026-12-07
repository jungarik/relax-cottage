"""Persist the reviewed stable source key on the Bathroom XPS covering."""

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
REQUEST = ROOT / "requests" / "ifc-xps-source-key-20261206-01.json"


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
    raise RuntimeError("Stale SourceKey request: IFC hash mismatch")
model = ifcopenshell.open(str(source))
target = request["operations"][0]["target"]
covering = model.by_guid(target["identity"]["global_id"])
if not covering.is_a("IfcCovering") or covering.Name != target["name"]:
    raise RuntimeError("Bathroom XPS covering precondition failed")
psets = ifcopenshell.util.element.get_psets(covering)
layer = psets.get("Bathroom_XPSFloorLayer")
if not layer or layer.get("ThicknessMm") != 50.0:
    raise RuntimeError("XPS layer properties changed unexpectedly")
source_key = request["operations"][0]["parameters"][0]["value"]
pset = model.by_id(layer["id"])
ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"SourceKey": source_key})

fd, temp_name = tempfile.mkstemp(prefix="house-xps-source-key-", suffix=".ifc", dir=source.parent)
os.close(fd)
temp = Path(temp_name)
try:
    model.write(str(temp))
    check = ifcopenshell.open(str(temp))
    verified = ifcopenshell.util.element.get_psets(
        check.by_guid(covering.GlobalId)
    )["Bathroom_XPSFloorLayer"]
    if verified.get("SourceKey") != source_key:
        raise RuntimeError("XPS SourceKey did not persist")
    os.replace(temp, source)
finally:
    if temp.exists():
        temp.unlink()

print(json.dumps({
    "request_id": request["request_id"],
    "input_sha256": expected,
    "output_sha256": digest(source),
    "product_global_id": covering.GlobalId,
    "source_key": source_key,
}, ensure_ascii=False, sort_keys=True))
