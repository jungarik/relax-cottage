# Two Blender scenes in one working file

All views are saved in **models/house_preview.blend**. Choose a scene from the Scene selector at the top of Blender.

Each scene has its own fitted orthographic camera. The saved viewport is in camera mode, so changing scenes changes the room view automatically. If you orbit away, **Numpad 0** returns to that scene's camera. You can still zoom/orbit to inspect a particular node.

| Scene | Purpose |
|---|---|
| 01 House - schematic | Kitchen, bathroom and boiler room; wire walls/furniture expose service nodes |
| 02 House - furniture | All three rooms; approximate furniture/equipment assessment |

Both scenes contain all three rooms. Zoom/orbit to inspect a room or node; use **Structure, Equipment, Services, Notes** collections in the Outliner to control visibility. The schematic scene keeps XPS/walls/furniture as wire envelopes so service components remain visible without In Front or X-ray. The furniture scene excludes service/chase drawings and notes. Notes are initially excluded to prevent overlapping labels; toggle them for the required room when checking dimensions.

Actual pipe/fitting/valve/junction-box objects are classified as Services by IFC identity. The shower DN50 pipe, two bends and floor socket therefore stay visible as physical geometry in the schematic view. The specifically superseded31-object DN40 countertop drawing and its view copies were deleted at the user's request; they are not retained as hidden preview objects. Current DN32 and shower DN50 objects are preserved.

The six individual-room scenes and the ten old technical scene entries have been removed. Original source objects, geometry, materials, cameras and lights are retained in the excluded **SOURCE | Authoring data (hidden)** collection, with an embedded source manifest. The two visible scenes share source geometry/materials and follow source transforms. The bathroom's established local-to-project transform is retained. No IFC geometry, dimensions, equipment or engineering requirement has changed.

For maintenance: call **two_scene_workspace.restore_sources(project)** before a legacy generator that expects the old scene names. It reconstructs those known authoring scenes temporarily. Then **house_scene_views.build(project)** refreshes the two general views and removes only these temporary authoring scenes. No arbitrary user scenes are automatically deleted and no orphan geometry/material cleanup is performed. The saved steady state contains exactly the two listed scenes, in **one .blend file**.

The IFC file hash and source object transforms/data are checked before and after generation. Unknown equipment, final product choices and unmeasured cross-room floor levels remain unknown. Furniture views remain illustrative; no new fit or installation approval is implied.
