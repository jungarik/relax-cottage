# Model overview

> Project structure and source-file roles migrated from `AGENTS.md`. These notes describe the model boundary; check the current IFC before relying on implementation status.

## Authoritative model and survey inputs

- `models/house.ifc` is the coordinated IFC4 model and sole working IFC. IFC length values are millimetres; convert to metres only at Blender or SI API boundaries.
- The detached summer kitchen is its own `IfcBuilding` on the site. Its local axes are known, but its surveyed site position is not. Add the main house as another building only when its survey is available.
- The IFC records measured spaces, walls and openings. Door/window fillings have identity and placement; frame/leaf geometry, structural layers and material thicknesses remain unset unless a more specific confirmed record says otherwise. Floor and ceiling elevations are reference levels.
- `kitchen_data.json` is a historical bootstrap snapshot/legacy preview input, not the accepted current model. `bathroom_data.json` stores bathroom survey inputs in millimetres. The current coordinated BIM model is `models/house.ifc`.
- Preserve confirmed furniture/equipment requirements as IFC properties. Keep illustrative furniture, seat blocks and opening envelopes clearly labeled until exact products and installation dimensions are selected.

## Generation and deliverables

- The historical bootstrap migration creates an IFC4 model only when no accepted model exists; it must not overwrite or replace the working `models/house.ifc`.
- Model electrical, plumbing, heating and structural elements with suitable IFC classes and relationships. Derive drawings, quantities and consistency reports from a pinned saved IFC revision; write derived outputs under `exports/`.
- The working Blender presentation file is `models/house_preview.blend`. Its scenes and display copies are derived views; see `presentation.md`. Do not create backup scene files automatically or purge preserved historical user files.
