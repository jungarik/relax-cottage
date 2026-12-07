# Presentation

> Project-specific requirements and implementation notes moved out of `AGENTS.md`. Distinguish confirmed, proposed, illustrative, unknown, and superseded details. Cross-file conflicts are tracked in `CONFLICTS.md`.

## Saved scene set - two scenes
- The current approved saved scene set in models/house_preview.blend is exactly 01 House - schematic and 02 House - furniture. The previously deleted third scene must not be recreated by a generator or runner unless the user explicitly requests it.
- Both scenes are derived views of the same authoritative IFC and parameterized Blender source objects. Keep their distinct presentation rules and update them only through the deterministic runner after its build and validation gates pass.
- Electrical components remain represented in the IFC and applicable general views according to the coverage contract; this does not authorize a separate saved electrical scene or invent circuits or terminal assignments.
- Both saved scenes keep their `Services` layer collections enabled. For a manifest `include` or `proxy`, at least one linked view representation must be visible; a hidden authoring source must not silently hide every view copy. Preserve intentionally hidden duplicate parts when another representation remains visible. Retired/superseded products remain excluded with a recorded reason. This supersedes older furniture-scene rules that excluded Services.

## Schematic scene colours and component outlines
- Use flat matte colours close to real materials: grey concrete, warm brick, light aerated concrete. Retain the native insulation colours.
- Draw thin contours at the boundaries of individual components, including pipes, couplings and bends. Colour services by function.
- Use wire outlines for front walls and furniture where their faces would obscure service nodes. Preserve normal depth occlusion, the local XPS viewing windows and the two-scene workflow.
- This presentation rule supersedes earlier all-wire or services-only colour instructions for the schematic scene.

## Local XPS viewing windows around communications
- Latest user requested removing insulation display ONLY around communications, retaining the rest fully coloured. scripts/views/xps_service_display.py creates small local viewing windows on01 view copies, based on physical service geometry intersecting the saved board elevations plus10 mm illustrative viewing margin. It does not switch entire rear strips or whole boards to wire.
- These are presentation-only windows, not authorized physical penetrations or fabrication cuts. Original XPS meshes, IFC products and cutting schedules remain intact;02 is unchanged. Kitchen existing sewer location is projected through both display layers so its position remains visible. No X-ray/In Front, extra scenes or physical routes are introduced. This supersedes the prior full-surface-only instruction specifically around services.

## Full XPS surface visibility
- User explicitly requested FULL coloured-face visibility of insulation after the partial bathroom display. Show all26 bathroom XPS pieces and kitchen XPS layers with their coloured faces and thin outlines. This supersedes the prior wire/open service-band exception for insulation. Do not cut, remove or hide insulation to expose services; keep normal depth occlusion. house_material_presentation.py no longer applies the partial XPS service band.

## Coloured insulation and AAC faces in engineering lines
- Latest user added flat-coloured faces for XPS insulation and AAC blocks to the line-based01 engineering view. Keep the other context/furniture wire and services shaded; do not restore textures or lighting effects. Retain thin piece/block contours.
- house_material_presentation.py restores native XPS/AAC colours with object-level overrides. Keep the bathroom rear XPS service band and kitchen boards over the surveyed floor-outlet marker wire so low services remain readable without X-ray. Source geometry, IFC and the two general scenes remain unchanged.

## Current engineering view — return to lines
- Latest user requested return to line presentation with only communications/engineering shown as shaded components. In01 House - schematic, walls, partitions, floors, XPS, furniture and sanitary fixture envelopes are WIRE with thin0.5mm-radius contours. Services retain shaded geometry and identification colours. Recess cutter envelopes are wire rather than opaque solids.
- This supersedes the recent coloured-block cutaway/material-style experiments for01. house_material_presentation.py enforces this after refresh. Preserve existing retired/duplicate exclusions, all source objects, IFC identities, measurements and the two-scene workspace. Do not enable shadows/X-ray/In Front or restore disabled lights. Viewport performance optimizations remain active.02 furniture scene is retained.

## Full shower-curb envelope deleted by user request
- User explicitly requested deletion, not hiding, of the duplicate Rough shower curb. Its source object, generated view copy and contour, and only their unused geometry were removed. Keep AAC C01-1 and AAC C01-2 as the independent physical blocks.
- Bathroom shower curb remains the same IFC aggregation parent/GlobalId, without its duplicate full-envelope Body. Both child products and their representations/identities are retained. Construction generator reads Bathroom_ShowerCurbRepresentation.UseAACBlocksOnly and must not recreate the envelope. XPS exclusions and AAC/finish generators now fall back to the retained blocks.
- This supersedes the earlier hide-only curb instruction. Do not rerun the obsolete bathroom_layout_revision.py migration, which references the removed envelope and outdated frames. See exports/shower_curb_display_check.json.

## Shower curb duplicate display fixed
- Rough shower curb is the full source envelope overlapping AAC C01-1 and AAC C01-2 on the same faces. In the general schematic view keep the two6-face AAC blocks visible; hide the full-envelope view copy and its contour in BOTH viewport and render to prevent Z-fighting. Preserve its source geometry and IFC identity. house_material_presentation.py reapplies this rule. See exports/shower_curb_display_check.json.

## Lightweight toilet scene representation
- User requested a simpler toilet for this scene. scripts/views/toilet_scene_proxy.py derives a524-face flat-shaded bowl/seat proxy from the8759-face manufacturer mesh for BOTH general views, retaining its exact local bounding dimensions, transforms and IFC identity. Hidden manufacturer source geometry and IFC stay intact.
- The proxy is used for scene display and rendering; it is not a new selected toilet model or altered connection design. house_viewport_performance.py reapplies the proxy after a view rebuild. Do not restore the heavy scene mesh automatically or apply additional decimation to an existing ToiletLightweightProxy object.

## Fast interactive viewport and restored open cutaway
- User rejected both the textured preview and the nearly all-wire overview. Current01 presentation restores the old rough authoring cutaway: coloured AAC blocks with actual Boolean recesses; open/wire front walls and rear service wall; a partly open floor band; wire vanity/countertop where needed to expose services. The default viewport is a close oblique bathroom view; its camera retains a general oblique house overview. Keep the kitchen and boiler in the same two general scenes.
- User explicitly requested faster orbit/pan and removal of shadows/unnecessary lighting. scripts/views/house_viewport_performance.py runs after house_material_presentation.apply in house_scene_views.build. Use SOLID material colours with shadows, cavity and specular highlights disabled. Ten existing light objects are disabled in viewport/render, retained as authoring assets rather than deleted.
- Exact evaluated Boolean results are cached only on generated view copies; original source meshes, Boolean modifiers/cutters, IFC geometry and dimensions remain unchanged. Heavy view meshes use a35percent DECIMATE modifier enabled only in viewport, never in renders. Rebuilding house_scene_views reconstructs linked views then recreates these caches. Do not edit cached view meshes as BIM products or purge source assets.
- Flat-face shading remains required. Services use normal depth occlusion without X-ray/In Front. Keep native recess backs/sides and AAC cut geometry readable. Preserve exactly01/02 saved scenes in models/house_preview.blend. See exports/house_viewport_performance.json; no navigation FPS measurement or numerical speedup has been claimed.

## Rough flat-colour presentation — no textures
- Latest user rejected the textured material-preview look. Keep a rough engineering presentation with simple flat-coloured faces, fine contours and visible services. This supersedes the earlier textured hybrid instructions.
- scripts/views/house_material_presentation.py is called after general view refresh. It removes procedural texture nodes from presentation-only materials, uses SOLID material-colour shading and0.5mm contour radii rather than thick tube-like outlines. IFC geometry, placements and material specifications are unchanged.
- In01 House - schematic, walls/floors/XPS remain wire envelopes. Equipment receives flat faces only where it does not overlap visible service geometry bounds; overlapping equipment remains wire to avoid burying communications. Do not enable X-ray or In Front. Keep service collections enabled in both scenes.
- Retain exactly the two general scenes and independent component identities. Colours identify elements only; no selected finish or manufacturer is implied. See exports/house_material_presentation.json.

## Only two saved Blender scenes — current workflow
- User removed individual room views and all legacy scene entries. Save ONLY01 House - schematic (engineering/services) and02 House - furniture in the SINGLE working file models/house_preview.blend. This supersedes the earlier8-scene and per-room-scene requests.
- Source objects/collections, materials, cameras and lights are retained under excluded SOURCE | Authoring data (hidden) collections. IFC geometry, placements, product identities and measurements remain unchanged. Do not purge these source assets or create extra .blend files.
- Before a legacy generator that expects source scene names, call two_scene_workspace.restore_sources(project). It reconstructs only known authoring scenes temporarily from the saved manifest. To save or refresh the approved views, call scene_build_runner.run(project, request_id=...); it stages the build, reopens and validates it, then promotes the saved file. house_scene_views.build(project, save=False) is an in-memory build stage, not a save entry point. Never delete an arbitrary newly created user scene automatically.
- scripts/views/two_scene_workspace.py remove_scenes(project,explicit_names) removes only explicitly listed known scene entries, preserving all object/geometry/material/camera/light datablocks. No orphan data cleanup is authorized by this workflow. See exports/house_scene_views.md and exports/two_scene_workspace.json.

## Linked schematic and furniture scene set
- User now retains only the general schematic and furniture views, preserving all objects and dimensions. scripts/views/house_scene_views.py creates scenes01/02 for the whole house. Individual room scenes03–08 were explicitly removed. See exports/house_scene_views.md.
- View instances share source geometry/materials and follow source transforms through constraints. Bathroom views apply only the existing coordination transform. Do not edit view copies as independent BIM products. Re-run this generator after adding source objects or replacing datablocks.
- Schematic walls, furniture and XPS are wire envelopes; service geometry remains ordinarily occluded, without In Front/X-ray. Both saved views keep Services enabled; furniture views exclude Notes. Source data is kept in hidden collections and IFC is unchanged by view refreshes. This supersedes the older furniture rule that excluded Services.
- After subsequent model/equipment revisions, refresh both views with scene_build_runner.run(project, request_id=...), including derived contour geometry, cameras, presentation and viewport optimization. Keep01 House - schematic as the default engineering view unless requested otherwise. Numpad0 restores camera view after orbiting.

## Coordinated overview of all three rooms
- Kitchen, bathroom and boiler room are displayed together in both saved01/02 scenes. The historical House - kitchen bathroom boiler room scene is now a hidden source collection, not a saved scene entry.
- scripts/views/house_coordinated_overview.py is a legacy source helper; do not leave its standalone scene saved. Use the current two-scene workflow above.
