"""Stage schema-validated IFC description changes through the IfcOpenShell API."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import ifcopenshell
import ifcopenshell.api.attribute
import ifcopenshell.validate
import jsonschema

ROOT = Path(__file__).resolve().parents[2]


def stage(request_path, output):
    request = json.loads(request_path.read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schemas/ifc_change_request.schema.json").read_text())
    jsonschema.validate(request, schema)
    source = ROOT / "models/house.ifc"
    data = source.read_bytes()
    if request["source_ifc"] != {"path": "models/house.ifc", "sha256": hashlib.sha256(data).hexdigest()}:
        raise ValueError("Request is not pinned to the current house IFC")
    if request["request_type"] != "change":
        raise ValueError("Expected a change request")
    if output.exists() or output.suffix.lower() != ".ifc":
        raise ValueError("Choose a new IFC staging file")
    with TemporaryDirectory(dir=ROOT / ".runtime") as temp:
        staged = Path(temp) / "model.ifc"
        staged.write_bytes(data)
        model = ifcopenshell.open(str(staged))
        before = {e.id(): str(e) for e in model}
        expected = {}
        for op in request["operations"]:
            if op["action"] != "update" or len(op["parameters"]) != 1:
                raise ValueError("No registered handler for this operation")
            param = op["parameters"][0]
            if param["key"] != "Description" or param["status"] != "confirmed" or not isinstance(param["value"], str):
                raise ValueError("This handler supports confirmed IFC Description edits only")
            guid = op["target"]["identity"]["global_id"]
            element = model.by_guid(guid)
            if element.is_a() != op["target"]["ifc_class"] or guid in expected:
                raise ValueError(f"Ambiguous target {guid}")
            ifcopenshell.api.attribute.edit_attributes(model, product=element, attributes={"Description": param["value"]})
            expected[guid] = param["value"]
        model.write(str(staged))
        reopened = ifcopenshell.open(str(staged))
        for guid, desired in expected.items():
            element = reopened.by_guid(guid)
            if element.Description != desired:
                raise ValueError(f"Saved description differs for {guid}")
        log = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(reopened, log, express_rules=True)
        if log.statements:
            raise ValueError(f"IFC validation findings: {log.statements[:3]}")
        # Undo just the approved fields in memory. Every other entity and field
        # (including containment, connections and geometry) must match baseline.
        baseline = ifcopenshell.open(str(source))
        if hashlib.sha256(source.read_bytes()).hexdigest() != request["source_ifc"]["sha256"]:
            raise ValueError("Source IFC changed during staging")
        for guid in expected:
            reopened.by_guid(guid).Description = baseline.by_guid(guid).Description
        if {e.id(): str(e) for e in reopened} != before:
            raise ValueError("Unexpected IFC changes outside the approved attributes")
        with output.open("xb") as dest:
            dest.write(staged.read_bytes())
        return {"request_id": request["request_id"], "source_sha256": request["source_ifc"]["sha256"],
                "staged_ifc": str(output), "verified_targets": sorted(expected)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(stage(args.request, args.output), indent=2))
