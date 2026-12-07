## Mandatory structured request contract — read before every project task

- Do not edit `AGENTS.md` unless the user explicitly asks to add, change, or remove its instructions. A request to change the IFC model, scripts, or project documentation does not authorize changing `AGENTS.md`. If an instruction update seems necessary, propose it and wait for the user's explicit request before editing this file.
- For every house-model request, first normalize it to JSON validated by `schemas/ifc_change_request.schema.json`. Preserve the user's intent in `request_text`; include read-only questions/audits as well as changes.
- Pin model-specific requests to the exact IFC path and SHA-256. Resolve products by GlobalId or stable SourceKey, not display name. Preserve unknown values as null/unknown with provenance; never guess.
- Every request records all three maps separately: system membership, confirmed physical connectivity, and geometry dependencies. Explain empty/not-applicable maps in `map_review`; represent unknown links as unknown.
- Question/audit requests have no operations. Change requests fully specify scope, target, parameters, datums, provenance, ports, system membership, physical links, and affected geometry dependencies before any mutation.
- Validate JSON against the schema, inspect the pinned IFC, and calculate the affected dependency closure. Save requests as `requests/<request_id>.json`; store generated reports under `exports/` using the same ID. JSON is a proposal, not authorization to mutate.
- Before substantive work, read the relevant files under `docs/house/`, including `CONFLICTS.md`. If facts conflict, do not choose one silently; resolve from current IFC/user evidence or ask a blocking question.

## Model authority and deterministic authoring

- `models/house.ifc` is the authoritative coordinated building model. User-confirmed requirements and measured inputs define design intent; the IFC records the accepted model. Project-specific implementation details are indexed in `docs/house/README.md`.
- Keep `models/house.ifc` as the only authoritative IFC. A disposable candidate used for validation is scoped to one request. Use Git history for revisions; do not create automatic IFC/Blend backups or remove historical user files unless requested.
- Generators and scripts calculate reproducible results from explicit parameter inputs and IFC geometry/datums. They implement design rules; they are not independent sources of design truth. Blender transforms, display copies, or generator side effects must not invent or override IFC design values.
- Keep room/project coordinate frames and units explicit; convert only at API boundaries. Preserve GlobalIds when product identity continues. Model independently replaceable components as separate IFC products. Keep system membership, physical connection, spatial containment, and geometry dependency semantically distinct.
- Do not infer circuits, endpoints, dimensions, tolerances, material selections, or system relationships. Track confirmed, proposed, and unknown values separately.

## IFC authoring and live-session workflow

- Use the official IfcOpenShell MCP server registered as `ifc` for every house IFC query, audit, and change. After validating the request, explicitly load the pinned revision with `ifc_load` and inspect `ifc_summary` in the same session. Resolve affected products with `ifc_select`/`ifc_info` and inspect relationships with `ifc_relations` against the three request maps. For read-only requests, never call edit or save. If the connector is unavailable, an MCP stdio client may call the same server; if neither works, report the blocker.

- Before mutation, determine whether the target IFC is open in Bonsai. If yes, use the supported live session and IfcOpenShell authoring API/transactions and save through Bonsai; never overwrite its in-memory file with an independent copy. Synchronize authoring objects only as required by that live authoring session.
- Without a live Bonsai session, load a temporary copy of the pinned IFC. Apply only authorized JSON operations through a deterministic script using documented IfcOpenShell API calls (discover signatures with `ifc_docs`, invoke supported operations with `ifc_edit`). Save explicitly to the candidate path. For live Bonsai, use MCP on a staged snapshot and verify the live transaction produces the accepted changes before saving through Bonsai.
- Reopen the candidate independently, run `ifc_validate(express_rules=True)`, inspect the returned `valid` and `issues`, and run the required relationship and geometry checks below. Use `ifc_clash` for applicable collision checks. Diff against the pinned revision, verify the actual changes match the authorized scope and dependency closure, and record findings under the request ID. Promote the candidate atomically only after the checks pass and the authoritative revision is still the pinned one. Reopen the accepted IFC to verify the saved result. Do not batch-run historical migrations or broad legacy generators.
- Blender scenes are derived views. Refresh/review them only when explicitly requested or needed to synchronize a live authoring session. Scene review never substitutes for IFC data, topology, placement, or geometry checks.
- For a requested full rebuild, regenerate both manifest scenes from the accepted IFC. Match exact representations by GlobalId and compare final evaluated world-space geometry to IFC geometry. Mark simplified representations explicitly as proxies and report any unverified objects.
- If the user explicitly requests a presentation-only change, apply it only to the requested view; do not propagate it into IFC without a model-change request. Ask only when it is unclear whether the requested change is physical design or presentation.

## MEP relationship maps and change workflow

Keep these three maps separate in JSON and IFC review:

1. **System membership:** which products are assigned to a system. Membership does not imply contact, connectivity, or shared movement.
2. **Physical connectivity:** confirmed port-to-port connections only. Keep unconfirmed endpoints open; do not attach several products to one port. Model tees/manifolds as products with distinct ports.
3. **Geometry dependencies:** which route, fitting, chase, clearance envelope, or annotation derives from which stable product/port inputs. A dependency is not physical connectivity.

For a requested MEP edit, record affected GlobalIds/PortKeys, confirmed links, open ports, fixed/movable anchors, and dependency closure. Update only that closure in dependency order: placements/ports, routes, fittings, then chases/envelopes. Preserve continuing identities and unrelated branches.

## Required IFC acceptance checks

- Reopen the saved IFC independently. Check schema/data validity, GlobalId uniqueness, spatial containment/hosting, system assignments, port ownership, expected/unexpected connections, duplicate/dangling relationships, and open endpoints.
- Check world-space placements/orientations, duplicate or overlapping products, route continuity, fitting engagement, crossings, and clearances against explicit project rules and validated source geometry. Report measured discrepancies; do not invent tolerances. IDS checks information requirements, not geometry.
- If a required IFC check fails or cannot run, do not report completion. Give affected products/links, checks passed/failed, unresolved inputs, and the IFC revision/hash.

## Datums and project hygiene

- Keep placements in a stable surveyed project/room frame. Installation dimensions and clearances use named finished-surface datums; record conversion inputs and derive one representation from the other. Never compare rough coordinates directly with finished-datum requirements.
- Use Git history/branches for review. Do not overwrite unrelated user changes or include unrelated files in a commit. Keep generated reports/drawings in `exports/`; keep the request schema in `schemas/` and project-specific implementation records under `docs/house/`.
- After a change, validate affected files and commit only the files relevant to that change when they can be safely isolated. If existing unrelated edits prevent a clean commit, leave them untouched and report that state.
- See `scripts/DETERMINISTIC_PIPELINE.md` for the runner target, validation stages, and current implementation limits.
