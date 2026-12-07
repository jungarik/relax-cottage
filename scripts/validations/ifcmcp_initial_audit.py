"""Run the first house audit over the official IfcMCP stdio transport."""
import asyncio
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

from jsonschema import validate
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
REQUEST = "ifcmcp-initial-audit-20261207"


async def main():
    req = json.loads((ROOT / "requests" / f"{REQUEST}.json").read_text())
    validate(req, json.loads((ROOT / "schemas/ifc_change_request.schema.json").read_text()))
    source = ROOT / req["source_ifc"]["path"]
    server = Path(sys.executable).with_name("ifcmcp.exe")
    with tempfile.TemporaryDirectory(dir=ROOT / ".runtime") as folder:
        staged = Path(folder) / source.name
        shutil.copyfile(source, staged)
        digest = hashlib.sha256(staged.read_bytes()).hexdigest()
        if digest != req["source_ifc"]["sha256"]:
            raise ValueError("Model revision differs from the approved audit request")
        async with stdio_client(StdioServerParameters(command=str(server), args=[], cwd=folder)) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                available = {tool.name for tool in (await session.list_tools()).tools}
                required = {"ifc_load", "ifc_summary", "ifc_validate", "ifc_edit", "ifc_clash"}
                if required - available:
                    raise RuntimeError(f"Missing MCP tools: {sorted(required - available)}")
                report = {"request_id": REQUEST, "ifc_sha256": digest}
                for tool, args in [("ifc_load", {"path": str(staged)}), ("ifc_summary", {}),
                                   ("ifc_validate", {"express_rules": True})]:
                    result = await session.call_tool(tool, args)
                    if result.model_dump(by_alias=True)["isError"]:
                        raise RuntimeError(f"{tool}: {result.content}")
                    report[tool] = [block.model_dump(mode="json") for block in result.content]
                out = ROOT / "exports" / f"{REQUEST}.json"
                out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"MCP audit finished. Validation findings: {out}")


if __name__ == "__main__":
    asyncio.run(main())
