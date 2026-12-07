"""Remove the bathroom shower curb and its six finish tiles from IFC.

This is a narrowly scoped, hash-pinned IFC operation. It does not read or
write Blender scene data. Run in an IfcOpenShell-enabled Python environment.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile

import ifcopenshell
import ifcopenshell.api.root


ROOT = Path(__file__).resolve().parents[2]
REQUEST = ROOT / "requests" / "ifc-shower-curb-removal-20261206-01.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def apply() -> dict[str, object]:
    request = json.loads(REQUEST.read_text(encoding="utf-8-sig"))
    source = (ROOT / request["source_ifc"]["path"]).resolve()
    expected = request["source_ifc"]["sha256"]
    if sha256(source) != expected:
        raise RuntimeError("Stale curb-removal request: IFC hash does not match")

    targets = {
        "3GXxKrJ$1CzBOQ4kr$b$xw": ("IfcBuildingElementPart", "AAC C01-1"),
        "1JjWEJDcDErvmnE2nBSTic": ("IfcBuildingElementPart", "AAC C01-2"),
        "3WDeTwTNv1gAN_b_OkkEBE": ("IfcWall", "Bathroom shower curb"),
        "2qnqnSRH5TlfhDZIJuCpNH": ("IfcCovering", "Bathroom tile | Shower curb top 01-01.1"),
        "23iZZaOpvRlAE4rN3JMAVU": ("IfcCovering", "Bathroom tile | Shower curb top 01-02.1"),
        "3nevMWH1LRWx_jmpZ4aw50": ("IfcCovering", "Bathroom tile | Shower curb bathroom face 01-01.1"),
        "1F0C1MEDXMzB4Gg67EYmIq": ("IfcCovering", "Bathroom tile | Shower curb bathroom face 01-02.1"),
        "2jeGozannMPPzJv5JxnJTo": ("IfcCovering", "Bathroom tile | Shower curb shower face 01-01.1"),
        "3aCHpNoMXS28_GdtJ7Ky2B": ("IfcCovering", "Bathroom tile | Shower curb shower face 01-02.1"),
    }
    operations = request["operations"]
    if {op["target"]["identity"]["global_id"] for op in operations} != set(targets):
        raise RuntimeError("Request target set differs from the reviewed removal set")

    model = ifcopenshell.open(str(source))
    products = {}
    for guid, (ifc_class, name) in targets.items():
        try:
            product = model.by_guid(guid)
        except RuntimeError as exc:
            raise RuntimeError(f"Missing requested product {guid}") from exc
        if not product.is_a(ifc_class) or product.Name != name:
            raise RuntimeError(f"Class/name precondition failed for {guid}")
        products[guid] = product

    curb = products["3WDeTwTNv1gAN_b_OkkEBE"]
    children = {
        child.GlobalId
        for rel in (curb.IsDecomposedBy or [])
        for child in rel.RelatedObjects
    }
    if children != {"3GXxKrJ$1CzBOQ4kr$b$xw", "1JjWEJDcDErvmnE2nBSTic"}:
        raise RuntimeError("Curb aggregation children differ from the reviewed IFC")
    for gid in children:
        if products[gid].Decomposes[0].RelatingObject != curb:
            raise RuntimeError(f"AAC aggregate parent mismatch for {gid}")

    before = {p.GlobalId for p in model.by_type("IfcProduct") if p.GlobalId}
    temp_fd, temp_name = tempfile.mkstemp(prefix="house-curb-removal-", suffix=".ifc", dir=source.parent)
    os.close(temp_fd)
    temp = Path(temp_name)
    try:
        # Remove hosted finish elements and aggregate parts first, then parent.
        order = [gid for gid in targets if gid != "3WDeTwTNv1gAN_b_OkkEBE"]
        order.append("3WDeTwTNv1gAN_b_OkkEBE")
        for gid in order:
            ifcopenshell.api.root.remove_product(model, product=products[gid])
        model.write(str(temp))

        check = ifcopenshell.open(str(temp))
        after = {p.GlobalId for p in check.by_type("IfcProduct") if p.GlobalId}
        if before - after != set(targets):
            raise RuntimeError("Unexpected product identity delta after IFC write")
        for gid in targets:
            try:
                check.by_guid(gid)
            except RuntimeError:
                continue
            raise RuntimeError(f"Removed product remains after reopen: {gid}")
        if any("shower curb" in (p.Name or "").casefold() or "aac c01-" in (p.Name or "").casefold()
               for p in check.by_type("IfcProduct")):
            raise RuntimeError("Curb/AAC product remains under another identity")
        os.replace(temp, source)
    finally:
        if temp.exists():
            temp.unlink()

    return {
        "request_id": request["request_id"],
        "source_ifc": str(source),
        "input_sha256": expected,
        "output_sha256": sha256(source),
        "removed_products": sorted(targets),
        "product_count_before": len(before),
        "product_count_after": len(before) - len(targets),
    }


print(json.dumps(apply(), ensure_ascii=False, sort_keys=True))
