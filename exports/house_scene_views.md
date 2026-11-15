# Blender scene guide

All views are saved in **models/house_preview.blend**. Choose a scene from the Scene selector at the top of Blender.

Each scene has its own fitted orthographic camera. The saved viewport is in camera mode, so changing scenes changes the room view automatically. If you orbit away, **Numpad 0** returns to that scene's camera. You can still zoom/orbit to inspect a particular node.

| Scene | Purpose |
|---|---|
| 01 House - schematic | Kitchen, bathroom and boiler room; wire walls/furniture expose service nodes |
| 02 House - furniture | All three rooms; approximate furniture/equipment assessment |
| 03 Kitchen - schematic | Kitchen shell, dimensions and furniture envelopes |
| 04 Kitchen - furniture | Kitchen furniture and equipment layout |
| 05 Bathroom - schematic | Detailed active drainage, PEX, junction boxes, backboxes and chase proposals |
| 06 Bathroom - furniture | Bathroom finish/furniture arrangement |
| 07 Boiler room - schematic | Existing modeled boiler-room shell; no invented equipment |
| 08 Boiler room - furniture | Boiler-room spatial assessment with currently defined objects |

Each room has **Structure, Equipment, Services, Notes** collections. Schematic views keep XPS/walls/furniture as wire envelopes so service components remain visible without In Front or X-ray. The furniture scenes exclude service/chase drawings and notes. House schematic notes are initially excluded to prevent overlapping labels; the room schematic views retain them. Toggle a collection in the Outliner for a particular scene as needed.

Original scenes and their objects are preserved. New scene instances share the original geometry and material datablocks. Transform constraints follow the source objects; the bathroom's established local-to-project transform is applied as a view frame. No IFC geometry, dimensions, equipment or engineering requirement is changed by the scene generator.

Edits to shared geometry/materials and source transforms propagate. Re-run **scripts/house_scene_views.py** after model changes to refresh memberships, derived contours, architectural display bodies and camera framing; this is essential when a generator replaces objects/datablocks or adds elements. This is a presentation workflow, not an additional independent BIM model.

The IFC file hash and source object transforms/data are checked before and after generation. Unknown equipment, final product choices and unmeasured cross-room floor levels remain unknown. Furniture views remain illustrative; no new fit or installation approval is implied.
