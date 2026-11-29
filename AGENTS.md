## Bonsai-integrated scripted IFC workflow
- For every new or modified generator that creates or edits physical/BIM components, preserve the generator's parametric geometry and coordination logic, but treat Bonsai's active IFC project as the authoritative live session whenever one is loaded. Bonsai uses the IfcOpenShell authoring API; calling `ifcopenshell.api` directly is valid and is not a separate competing modeling approach.
- Before an IFC mutation, detect whether the target `models/house.ifc` is the IFC file currently loaded in Bonsai. If it is, obtain the live IFC model through Bonsai's supported session/tool API for the installed version, apply IFC changes using IfcOpenShell API calls within Bonsai's transaction/undo mechanism, and synchronize the matching Blender authoring objects and Bonsai IFC-object mapping. Save through the live project workflow; do not independently `ifcopenshell.open()` and overwrite the same file while Bonsai holds a separate in-memory copy.
- If no Bonsai IFC session is loaded, a standalone IfcOpenShell generator may open and update `models/house.ifc`; after the mutation, reload/reopen that IFC in Bonsai before review. Never leave the Blender/Bonsai session and the disk IFC on competing versions.
- Continue to preserve product GlobalIds, IFC properties, room-coordinate frames, component-level identities, and the existing IFC-first rule. Bonsai integration does not authorize inventing circuit assignments, connections, dimensions, products, or unconfirmed system relationships.
- Keep geometry construction in the existing Python generators and use Bonsai for its live IFC session, authoring transactions, IFC relationships/properties, inspection, and supported drawing workflows. Do not replace generators with UI-only operator calls merely to claim Bonsai usage; avoid depending on Bonsai internals where a stable IfcOpenShell API provides the authoring operation.
- Keep generated view geometry distinct from IFC authoring products. After model changes, synchronize source objects and refresh the saved scenes using the existing `two_scene_workspace` / `house_scene_views` workflow; preserve the currently authorized scene set and all display rules. Do not create duplicate scene copies or edit generated view objects as BIM products.
- Apply this workflow to all future additions and edits to water, drainage, electrical, and other building services. Existing one-time/legacy scripts are not to be rerun or mass-refactored automatically; when one is next changed or used for a requested mutation, inspect its IFC load/save path and adapt it to this rule before applying the change.

## Deterministic MEP dependency and regeneration workflow

Apply this procedure whenever scripts add, edit, move or delete service components, routes, terminals, chases or related display envelopes. Keep the three relationship types below distinct: system membership, physical connectivity and geometry dependency are not interchangeable.

### 1. Identify the system and component scope
- Before changing geometry, identify the confirmed discipline/system, the affected components and the intended operation. Record confirmed, proposed and unknown information separately.
- System assignment (such as IfcDistributionSystem) groups/classifies products. It does not by itself mean that products touch, connect physically or move together.
- Use aggregation, nesting, containment and hosting only for their actual assembly/ownership/spatial meanings. Do not use them as substitutes for port connectivity.
- Do not infer electrical circuits, terminal assignments, fluid connections or system membership. Keep unconfirmed endpoints open and ask a concise question when an unknown affects the requested result.

### 2. Define a stable port contract
For each modeled connection point, record where available:
- owner product GlobalId and a stable PortKey/name (for example inlet, outlet, branch_1);
- local placement and orientation, transformed to world coordinates for validation;
- domain/system type, FlowDirection and connection status;
- nominal dimensions, profile, connector/interface type and engagement/insertion data;
- source/provenance and whether each value is measured, manufacturer-sourced, user-confirmed, derived or unknown.

Preserve unknown values as unknown. Do not invent tolerances, insertion depths, connector compatibility or manufacturer properties. Give ports stable keys so regenerated geometry can find the same logical endpoint even when object names or collection order change.

### 3. Record confirmed physical topology
- Represent a physical connection only when it is confirmed. In IFC, associate ports with their owning products and use IfcRelConnectsPorts for confirmed port-to-port connections; use the appropriate distribution system assignment separately.
- Check compatible domain/system type and flow direction where specified. A port may participate in only one physical connection; model a tee, manifold or other multiway fitting as its own product with distinct ports, rather than attaching several products to one port.
- Keep open ports explicitly open. Do not silently close a route, create an electrical circuit, or connect an outlet merely because geometry is nearby.
- Preserve each independent component as a separate IFC product/GlobalId and Blender object. Geometric contact, shared materials and common system membership do not justify merging identities.

### 4. Maintain a separate geometry-dependency graph
- Derive route segments, fittings, drops, chase envelopes and service display envelopes from the relevant stable port keys/placements and confirmed design inputs.
- Store dependencies through stable product GlobalIds, port keys and generator/property metadata. A chase/display dependency is not an IFC physical connection; do not create IfcRelConnectsPorts to represent mere geometric influence.
- When an endpoint or component moves, identify fixed versus movable products, traverse only the affected dependency subgraph, and regenerate the dependent path/fittings/envelopes from current ports. Preserve unrelated branches and existing identities.
- A replacement that changes a connection interface requires coordination of adjoining components. Do not move or merge adjacent products automatically unless that behavior is explicitly part of the confirmed rule.

### 5. Apply the change as one coordinated update
- Update the authoritative IFC and matching Blender authoring objects in the same operation. When Bonsai has the live IFC session, use its session/IfcOpenShell API and synchronization path; otherwise update IFC with the established scripts and reload/refresh the session as appropriate.
- Regenerate only the affected products and their derived geometry. Preserve existing GlobalIds wherever product identity continues; assign new identities only to genuinely new products.
- Refresh the required view scenes from the authoritative sources. View copies and contours remain derived presentation objects, not independent BIM products.

### 6. Validate three separate layers
- IFC/data: check schema-valid entities, product identities, port ownership, system assignments and required properties/relationships. Use IDS or equivalent data checks for information requirements; do not treat them as geometry validation.
- Topology: traverse the confirmed connection graph; check port-to-port links, compatible domains/directions, one connection per port, and report open endpoints by stable component/port identity. Flag accidental duplicate or dangling relationships.
- Geometry: compare world-space port positions and orientations; verify route/fitting coincidence and real engagement using known manufacturer geometry/data; check gaps, crossings and clearances against the project's stated rules. Do not invent a numeric tolerance where none is specified.
- Report which products moved or were regenerated, which links were added/removed, which endpoints remain open, what assumptions were used, and any validation failures.

### 7. Ask only for information that blocks a deterministic result
If system membership, an endpoint, connection topology, fixed/movable status, interface dimensions or an applicable clearance rule is unknown and affects the requested edit, ask a concise clarification before dependent geometry is regenerated. Continue independent work that does not rely on the answer. Never rerun superseded one-time migrations or broad legacy generators when a targeted update is sufficient.
## Electrical coordination scene — three saved scenes
- User explicitly approved three saved scenes in models/house_preview.blend. Keep 01 House - schematic, 02 House - furniture and 03 House - electrical. This supersedes earlier instructions that limited the file to two scenes.
- The electrical scene derives from the same IFC and Blender source objects. Frame 1 is the installation view. Frame 2 is the connection diagram. Retain IFC cable marks across all views and identify open connections. Do not invent final circuits or terminal assignments.
- scripts/house_electrical_scene.py regenerates the electrical view after the general scene refresh.

## Bathroom wall B electrical routing below the ring beam
- User requires electrical wiring along bathroom wall B to run immediately below the underside of the ring beam. The surveyed 170 mm beam has its top at the rough ceiling, so its underside is approximately 2201–2219 mm above rough screed. Check the local underside along the actual run and keep the full chase envelope below it. Keep the 170 mm ring beam intact. Apply this to routing on wall B.

## Bathroom water branches above XPS
- Keep the seven new PEX16 manifold branches above the 50 mm XPS in the finishing build-up. Both horizontal axes are 80 mm above rough screed, with illustrative OD25 protective envelopes. Floor routes must not cross in plan. Reorder the branch drops at the manifolds above the screed, with hot drops between wall A and the cold header. The cold manifold axis is 112.5 mm from wall A; hot remains 75 mm. Use actual axis radius R48 mm only with the rated REHAU plumbing bend bracket; hand-bend radius for RAUTITAN flex 16 is 128 mm. Wall-tail tie-ins are at local Z180 mm.
- Keep both PP-R boiler feed stubs, existing outlet identities and seven branch connections. Re-coordinate the floor rises when changing local water tails. Do not rerun the superseded initial manifold routing script.

## Bathroom tile set-out and floor build-up
- Use 3 mm tile joints for the model set-out. Keep the bathroom finished tile top 120 mm above rough screed. The saved build-up is 50 mm XPS, 62 mm combined screed/adhesive reserve and 8 mm floor tile. Keep the adhesive/screed split unselected.
- Keep the same tile pieces linked to both scenes. The schematic tile layout is a toggleable contour collection. The CSV is a preliminary cutting inventory.

## Cancelled wall C vanity shift
- User explicitly cancelled the front pier beside wall C and its 92 mm coordination shift. The pier, its coverings and its IFC records have been deleted. The vanity and WC positions, previous WC boxing width and previous floor-support footprints were restored. Do not rerun bathroom_vanity_column.py or bathroom_vanity_column_restore.py.

## Brick support bears directly under the plywood frame
- Brick support rises from local rough-screed Z0 to Z960 mm, meeting the plywood frame underside. Keep seven 120 mm brick courses and eight proposed 15 mm mortar beds. The separate 20 mm packer was explicitly deleted from the IFC and both scenes; do not recreate it.

## Schematic scene colours and component outlines
- Use flat matte colours close to real materials: grey concrete, warm brick, light aerated concrete. Retain the native insulation colours.
- Draw thin contours at the boundaries of individual components, including pipes, couplings and bends. Colour services by function.
- Use wire outlines for front walls and furniture where their faces would obscure service nodes. Preserve normal depth occlusion, the local XPS viewing windows and the two-scene workflow.
- This presentation rule supersedes earlier all-wire or services-only colour instructions for the schematic scene.

## IFC-first workflow for model changes
- By default, apply confirmed changes to dimensions, placement, openings and physical components to the authoritative IFC model at models/house.ifc and the corresponding Blender authoring objects. Keep both in agreement, preserve existing product GlobalIds where identity continues, and coordinate directly affected openings and fittings using the saved room frames.
- Refresh 01 House - schematic and 02 House - furniture from those sources using scripts/house_scene_views.py and the existing two-scene workflow. Verify the requested dimensions and placement against the IFC and both view instances before reporting completion. Preserve each scene's display conventions and existing visibility rules.
- If the user asks for a change limited to one scene, always ask for explicit confirmation before applying it. In that question, remind the user of the first rule: update the authoritative IFC and matching Blender authoring objects, then refresh both saved scenes. Wait for the user to confirm the exception or choose the standard workflow. Apply the same check before propagating any existing scene-only geometry edit into IFC.
- These instructions govern the editing workflow. Manual edits to generated Blender view objects do not synchronize IFC automatically.

## Brick side support meets rough wall B
- Remove the former20 mm furniture finish setback: brick support reaches bathroom rough wall B at local Y2139 mm, giving620 mm support depth. Preserve the600 mm countertop depth. Schematic concrete countertop faces must be shaded grey, while context remains wire.

## Bathroom brick countertop support — confirmed rough-floor base
- User explicitly confirmed the brick side support starts at the ROUGH SCREED, local Z0, not finished floor +120 mm. Do not ask this again or revert it.
- Brick250x120x65 mm on edge gives65 mm wall thickness and120 mm course height. Current support65x620x960 mm includes proposed15 mm horizontal beds,10 mm vertical joints, seven courses /21 brick pieces. Mortar and structural design remain unselected.
- Keep XPS and floor-finish previews clear of the actual65x620 mm support footprint. The concrete countertop is50 mm thick with top870 mm AFF. Bricks/mortar remain independent IFC parts with preserved identities.
- scripts/bathroom_brick_support_base.py corrects the existing support; do not rerun the one-time countertop migration. Refresh only the two general scenes.

# Kitchen design

## Local XPS viewing windows around communications
- Latest user requested removing insulation display ONLY around communications, retaining the rest fully coloured. scripts/xps_service_display.py creates small local viewing windows on01 view copies, based on physical service geometry intersecting the saved board elevations plus10 mm illustrative viewing margin. It does not switch entire rear strips or whole boards to wire.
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
- User requested a simpler toilet for this scene. scripts/toilet_scene_proxy.py derives a524-face flat-shaded bowl/seat proxy from the8759-face manufacturer mesh for BOTH general views, retaining its exact local bounding dimensions, transforms and IFC identity. Hidden manufacturer source geometry and IFC stay intact.
- The proxy is used for scene display and rendering; it is not a new selected toilet model or altered connection design. house_viewport_performance.py reapplies the proxy after a view rebuild. Do not restore the heavy scene mesh automatically or apply additional decimation to an existing ToiletLightweightProxy object.

## Fast interactive viewport and restored open cutaway
- User rejected both the textured preview and the nearly all-wire overview. Current01 presentation restores the old rough authoring cutaway: coloured AAC blocks with actual Boolean recesses; open/wire front walls and rear service wall; a partly open floor band; wire vanity/countertop where needed to expose services. The default viewport is a close oblique bathroom view; its camera retains a general oblique house overview. Keep the kitchen and boiler in the same two general scenes.
- User explicitly requested faster orbit/pan and removal of shadows/unnecessary lighting. scripts/house_viewport_performance.py runs after house_material_presentation.apply in house_scene_views.build. Use SOLID material colours with shadows, cavity and specular highlights disabled. Ten existing light objects are disabled in viewport/render, retained as authoring assets rather than deleted.
- Exact evaluated Boolean results are cached only on generated view copies; original source meshes, Boolean modifiers/cutters, IFC geometry and dimensions remain unchanged. Heavy view meshes use a35percent DECIMATE modifier enabled only in viewport, never in renders. Rebuilding house_scene_views reconstructs linked views then recreates these caches. Do not edit cached view meshes as BIM products or purge source assets.
- Flat-face shading remains required. Services use normal depth occlusion without X-ray/In Front. Keep native recess backs/sides and AAC cut geometry readable. Preserve exactly01/02 saved scenes in models/house_preview.blend. See exports/house_viewport_performance.json; no navigation FPS measurement or numerical speedup has been claimed.

## Rough flat-colour presentation — no textures
- Latest user rejected the textured material-preview look. Keep a rough engineering presentation with simple flat-coloured faces, fine contours and visible services. This supersedes the earlier textured hybrid instructions.
- scripts/house_material_presentation.py is called after general view refresh. It removes procedural texture nodes from presentation-only materials, uses SOLID material-colour shading and0.5mm contour radii rather than thick tube-like outlines. IFC geometry, placements and material specifications are unchanged.
- In01 House - schematic, walls/floors/XPS remain wire envelopes. Equipment receives flat faces only where it does not overlap visible service geometry bounds; overlapping equipment remains wire to avoid burying communications. Do not enable X-ray or In Front. Keep service collections enabled in both scenes.
- Retain exactly the two general scenes and independent component identities. Colours identify elements only; no selected finish or manufacturer is implied. See exports/house_material_presentation.json.

## Kitchen finished floor and two-layer XPS
- User set kitchen finished floor10 mm above the yard-door rough aperture bottom. Door bottom remains170 mm above kitchen rough screed, so finished floor is180 mm above rough screed, project Z=-15 mm with the current-195 mm kitchen rough-floor frame. Do not move the shell/apertures/sewer marker when setting this finished datum.
- User requested two XPS layers50 mm +30 mm. Current order is50 mm lower,30 mm upper; top of XPS is80 mm above rough screed (project-115 mm). Remaining100 mm up to finished floor is a reserved build-up whose materials and individual layer thicknesses remain unselected. No screed/tile specification, strength, density or manufacturer has been invented. Finished floor is a zero-thickness reference surface, not a selected slab/finish product.
- scripts/kitchen_floor_xps.py reads the saved IFC footprint/frame. It uses the bathroom's1200×550 nominal board,530 mm working coverage and3 mm proposed cutting kerf; carries usable length offcuts forward. Upper layer longitudinal seams are shifted265 mm and installation starts from B. The preliminary plan needs40 boards/48 cut pieces at50 mm and43 boards/51 cut pieces at30 mm. It is not a minimum-stock claim. Working length, edge profile, perimeter allowances and penetrations must be confirmed before fabrication.
- Each of99 cut pieces is an independent IfcCovering INSULATION product/Blender object with its own GlobalId, layer, stock-board identity and cut polygon. Two layer groups preserve independent products. No existing service opening or XPS penetration was invented; sewer-head condition and final service routes remain unknown.
- All77 existing kitchen furniture/appliance/front/opening-envelope source objects were raised180 mm from their rough-floor-based preview placement. Dimensions and plan positions are unchanged; countertop top remains900 mm ABOVE FINISHED FLOOR. Kitchen_FurnitureFloorCoordination.AppliedLiftFromRoughScreedMm makes regeneration idempotent. Do not lift furniture twice or reset it to rough-floor Z during later edits.
- Refresh only the two general scenes. See exports/kitchen_floor_xps.json and exports/kitchen_xps_cut_plan.csv / .svg. The kitchen shell/opening measurements, bathroom model and rough-floor sewer coordinates are unchanged by this build-up.

## Kitchen vertical coordination by yard-door aperture bottoms
- User measured bathroom yard-door rough aperture bottom75 mm above bathroom rough screed. Kitchen aperture bottom remains170 mm above kitchen rough screed. Bathroom aperture is the fixed reference; align the kitchen by rigid translation only. Do not align the rough floors to one another or change kitchen dimensions to force this condition.
- Bathroom rough-screed project Z remains-100 mm; common aperture-bottom project Z is-25 mm. Kitchen rough screed is now project Z=-195 mm,95 mm below bathroom rough screed. The applied kitchen translation from the former project Z0 frame was-195 mm. Plan coordinates and the earlier-200 mm yard translation are unchanged.
- Kitchen_CoordinationFrame.RoughScreedProjectZMm is authoritative. Use room_coordination.kitchen_z(room) at SI boundaries; heights in survey properties remain LOCAL offsets above kitchen rough screed. Updated kitchen shell, opening and sewer generators preserve this frame. Do not restore project Z0 or rerun historical one-time facade migrations.
- scripts/align_kitchen_door_levels.py moves all kitchen walls (including shared C/bathroom D), space, apertures, fillings, kitchen service marker and all furniture/source previews together. Shared wall identity, full height, thickness and X/Y planes remain unchanged. Bathroom/boiler equipment and services stay fixed. Source/view workflow still saves only the two general scenes.
- The newly measured bathroom bottom is recorded in Bathroom_ConstructionSurvey.WallAYardEntranceBottomAboveRoughScreedMm. Existing measured rough head2167 mm and designed head2187 mm remain fixed; corresponding derived aperture heights are2092 /2112 mm. The old bootstrap bathroom opening void has been synchronized to the already accepted designed jambs/head and the75 mm bottom, retaining its GlobalId. This does not select a threshold construction or door product size.
- See exports/kitchen_door_level_alignment.json. This is user-directed relative coordination from the aperture measurements, not an independently surveyed site elevation. Final kitchen floor build-up remains unknown.

## Toilet DN110 direct two-bend revision — manufacturer geometry verified
- Latest user instruction supersedes the earlier two45 plus pipe layout: use two90 bends directly socket-to-plain-end, WITHOUT any intermediate pipe. Use the same Blender material as other active drainage: Shower drainage schematic.
- User explicitly withdrew187.5 mm as a required offset. Determine the minimum actual offset from the REFERENCE TABLE dimensions and valid direct engagement, then report the result and compare with the old toilet midpoint. Do not derive a bend radius or alter fitting dimensions to force187.5 mm.
- User subsequently authorized online dimension research and emphasized that socket depth AND available plain-end length limit insertion. Official Ostendorf175140 PDF and STEP are saved in exports/fittings, with native mesh and axis/intersection evidence. These near-right-angle candidates are actually87.5 degrees; do not label the geometry exact90 degrees. This is a dimensional study, not final product selection.
- scripts/bathroom_toilet_waste_offset.py now uses unmodified manufacturer STEP tessellations for both bends, preserving their GlobalIds. Native175140 dimensions: plain-tip axis takeoff115 mm, plain straight63 mm, socket mouth axis setback117.6 mm, socket length63 mm, nominal maximum socketOD127.6 mm. Bend sockets use native geometry; the saved user76 mm socket profile applies only to the unmeasured existing floor head and is not substituted into the manufacturer bends.
- CAD intersection audit gives first body interference at roughly61.7 mm insertion. At61.5 mm insertion the native rigid bodies do not intersect; model offset is170.937 mm toward C. The estimated limiting offset is170.72–170.74 mm. These are geometric results for this candidate pair only, not universal minima or manufacturer insertion instructions; seals/tolerances remain unverified. Do not insert63 mm merely because both nominal end lengths are63 mm.
- The previous187.5 mm target and invented55.5 mm bend radius are superseded. Keep the toilet at its existing midpoint pending coordination; do not move equipment automatically to the newly derived drainage axis. The intermediate pipe is retired/disconnected without representation; retain its identity. See exports/toilet_waste_offset.json and exports/fittings/175140_axis_evidence.json.
- Existing floor axis remains1700 mm from D and80 mm from B. User permits the existing socket to move vertically but its thickest collar must remain above rough screed. Saved head profile is illustrative/unmeasured; current mouth+19.5 mm and collar bottom+0.5 mm use the saved DN110 profile;0.5 mm is display clearance only. Head bore display clearance is110.5 mm to accommodate the native STEP's110.3 mm plain barrel; actual existing socket dimensions remain unknown.
- Keep independent components, authoritative room_coordination transforms and only the two general scenes. No wall/XPS cuts, underground route or final toilet connection is authorized by this revision.

## Separate logical components — required for all new modeling
- Model each functionally distinct, independently replaceable component as a separate IFC product with its own GlobalId, properties, placement and geometry, and as an independently selectable/hideable Blender object (or component-specific object set). Keep corresponding view instances linked to that component's identity. Replacing or hiding one component must not replace or hide adjacent components automatically.
- Apply this rule to all newly added elements from now on. Leave existing modeled geometry, IFC identities and scene organization unchanged solely for this rule; split existing combined components incrementally when the user and agent next work on those components. Preserve existing GlobalIds where their product identity continues, assigning new GlobalIds only to newly separated products as needed.
- Required examples: pipe separate from water outlet/wall elbow; each fitting, tee, bend, valve and connector separate from connected pipes and equipment; radiator separate from its supply/return pipes and connection fittings; basin/sink separate from mixer, siphon, countertop and cabinet; electrical backbox separate from socket outlet or switch mechanism/front assembly.
- Treat the mixer and its separate spout (gooseneck), shower head/handset, hose and other independently supplied or replaceable shower components as separate products where applicable. Do not assume these form a single mixer/shower product. Ask the user how to divide a new assembly when its component boundaries are unclear; retain any boundaries already confirmed by the user.
- Choose meaningful component granularity rather than splitting every screw or internal manufacturing detail. A component may contain several geometric pieces representing that same product. Grouping components into systems or assemblies is allowed but must preserve their separate identities and independent visibility/replacement. Geometric contact, shared materials or common system membership do not justify merging distinct products.
- Keep connections and ports associated with their respective components where modeled. A replacement that changes connection geometry requires explicit coordination of adjoining components, not automatic merging or unrelated geometry changes. Maintain the existing two-scene workflow; this rule does not authorize extra saved scenes or independent BIM products for view copies.

## Yard-facing A alignment and bathroom wall A insulation omission
- User selected an exact kitchen translation of200 mm toward the yard (project -Y). Kitchen local A inside plane is now Y=-200 mm; its uninsulated200 mm wall has outside plane Y=-400 mm. Kitchen side lengths, aperture sizes/elevations, furniture offsets and sewer-outlet offsets are unchanged.
- User clarified bathroom A consists of200 mm wall plus100 mm external insulation; omit the100 mm insulation from current geometry, retaining the reported100 mm in properties. Masonry material is not newly selected by this clarification. Floor XPS and door-reveal insulation remain unchanged.
- The prior bootstrap IFC A wall and detailed bathroom preview used inconsistent plan references. Align the measured near-A/door-side face at the kitchen joint: local bathroom Y46 mm maps to project Y=-200 mm, outside Y=-400 mm. The established46 mm A step remains; its far segment is stepped accordingly. Do not silently flatten it.
- Bathroom local-to-project frame is now[-4179,-246,-100] mm. Bathroom/boiler project-frame correction from the former frame is-107 mm Y; this coordinates the shared wall/door while retaining local survey dimensions and Z datums. Boiler dimensions remain provisional as before. See exports/yard_facade_alignment.json.
- Use scripts/room_coordination.py for transforms. Kitchen_CoordinationFrame and Bathroom_CoordinationFrame in IFC are authoritative. Do not rerun the one-time scripts/align_yard_facade.py migration or restore obsolete fixed-.139 m bathroom offsets. Kitchen and active water/drainage/box generators have been updated to read the saved frame. Continue saving only the two general scenes.

## Superseded drainage drawing deleted; active shower geometry visible
- User explicitly requested deletion, not hiding, of the old DN40 countertop/washer drawing. scripts/remove_superseded_drainage_preview.py removes the31 specifically identified superseded source objects from Countertop waste - concealed wall B, their view copies and only their now-unused geometry datablocks. Do not recreate this old route. This supersedes earlier instructions to retain these particular Blender preview curves as hidden references.
- Keep the14 current countertop DN32/DN50 components,7 current shower components and all IFC/library identities. Two removed old socket meshes reused the GlobalIds of the current active outlets; their IFC products remain active and must not be deleted.
- house_scene_views classifies IfcPipeSegment/IfcPipeFitting/IfcValve/IfcJunctionBox by IFC identity as Services, so Shower DN50 pipe/bends/socket are actual shaded geometry, not equipment wire boxes. Any remaining explicitly retired view instances are excluded from viewport and renders.
- bathroom_basin_water.py now checks protected-envelope clearance against the active socket meshes, without referencing the removed Washbasin Ø40 curve. Two saved scenes remain. See exports/removed_superseded_drainage_preview.json.

## Only two saved Blender scenes — current workflow
- User removed individual room views and all legacy scene entries. Save ONLY01 House - schematic (engineering/services) and02 House - furniture in the SINGLE working file models/house_preview.blend. This supersedes the earlier8-scene and per-room-scene requests.
- Source objects/collections, materials, cameras and lights are retained under excluded SOURCE | Authoring data (hidden) collections. IFC geometry, placements, product identities and measurements remain unchanged. Do not purge these source assets or create extra .blend files.
- Before a legacy generator that expects source scene names, call two_scene_workspace.restore_sources(project). It reconstructs only known authoring scenes temporarily from the saved manifest. After model changes call house_scene_views.build(project); it refreshes the TWO general views and removes only the temporary authoring scenes it restored/marked. Never delete an arbitrary newly created user scene automatically.
- scripts/two_scene_workspace.py remove_scenes(project,explicit_names) removes only explicitly listed known scene entries, preserving all object/geometry/material/camera/light datablocks. No orphan data cleanup is authorized by this workflow. See exports/house_scene_views.md and exports/two_scene_workspace.json.

## Kitchen wall material and thickness — confirmed gas concrete 200 mm
- User confirmed ALL kitchen walls A/B/C/D are 200 mm gas-concrete masonry, excluding external insulation. This supersedes the300 mm historical assumptions for A/B/D; shared C/bathroom D remains200 mm.
- Preserve measured inside faces, room side lengths, openings and floor sewer-outlet coordinates. Reduce only outward masonry extents. External insulation thickness/presence, finishes, gas-concrete density/strength, manufacturer and subtype remain unmeasured/unselected; do not invent extra layers.
- IFC Kitchen_WallConstruction and200 mm IfcMaterialLayerSet record this confirmation. scripts/kitchen_wall_construction.py updates the material association and invokes the parameterized kitchen shell generator, then both general views. Opening void depth follows masonry thickness plus numerical cut allowances; window/door inside reference faces remain fixed.

## Existing kitchen sewer outlet Ø50 at rough screed
- User reported an existing50 mm kitchen sewer outlet: axis1070 mm from rough inside B and160 mm from rough inside C, at the rough-screed datum Z=0 (not insulation/finished floor).
- scripts/kitchen_sewer_outlet.py derives position from the saved IFC kitchen footprint. Current project coordinates are X60 mm, Y1925.999612 mm, Z0; perpendicular distance to the coordinated B plane is1070 mm and to C is160 mm. Preserve the existing A/C plan-angle assumption rather than presenting it as surveyed.
- IfcPipeSegment USERDEFINED records the existing outlet LOCATION, not an invented standpipe length. Display is a true50 mm circle/cross; length, wall thickness, socket/head condition, invert and underground route remain unknown. No new drainage route or wall/floor cut is assigned.
- Source objects carry EngineeringRoom=Kitchen and EngineeringCategory=Services so house_scene_views includes them in schematic scenes and excludes them from clean furniture views by default. See exports/kitchen_sewer_outlet.json.

## Kitchen rough opening survey
- User measured wall A rough openings, near jamb offsets from inside kitchen C: window1 offset750, width1556, height1304 mm; door offset3341, width953, height2077 mm; window2 offset5334, width1557, height1314 mm.
- User also measured window2 far jamb to D as1414 mm. The chain5334+1557+1414=8305 differs from wall A8306 by1 mm. Keep every observation; control current geometry from C offset5334 and width1557, deriving1415 to D. Do not silently overwrite the1414 measurement.
- User subsequently measured bottoms above ROUGH SCREED: window1 1025 mm, window2 1030 mm, door170 mm. Derived heads are2329,2344,2247 mm respectively. These supersede the900 mm illustrative sills and0 mm door bottom. Do not reference XPS or finished floor for these heights. Rough aperture heights are not window/door product dimensions; frame/leaf sizes and final threshold/floor design remain unselected.
- scripts/kitchen_opening_survey.py updates the existing opening/filling GlobalIds, refreshes the kitchen shell, then both general house_scene_views. See exports/kitchen_opening_survey.json.

## Linked schematic and furniture scene set
- User now retains only the general schematic and furniture views, preserving all objects and dimensions. scripts/house_scene_views.py creates scenes01/02 for the whole house. Individual room scenes03–08 were explicitly removed. See exports/house_scene_views.md.
- View instances share source geometry/materials and follow source transforms through constraints. Bathroom views apply only the existing coordination transform. Do not edit view copies as independent BIM products. Re-run this generator after adding source objects or replacing datablocks.
- Schematic walls, furniture and XPS are wire envelopes; service geometry remains ordinarily occluded, without In Front/X-ray. Furniture views exclude Services and Notes collections. Source data is kept in hidden collections and IFC is unchanged by view refreshes.
- After subsequent model/equipment revisions, refresh both views with house_scene_views.build(project), including derived contour geometry and cameras. Keep01 House - schematic as the default engineering view unless requested otherwise. Numpad0 restores camera view after orbiting.

## Coordinated overview of all three rooms
- Kitchen, bathroom and boiler room are displayed together in both saved01/02 scenes. The historical House - kitchen bathroom boiler room scene is now a hidden source collection, not a saved scene entry.
- scripts/house_coordinated_overview.py is a legacy source helper; do not leave its standalone scene saved. Use the current two-scene workflow above.

## Exact kitchen rough-shell survey
- User supplied clear ROUGH inside side lengths: A8306 mm, B8317 mm, C2996 mm, D2996 mm. Rough screed to rough ceiling is2884 mm. These supersede the historical8000x3000 room and2900 height. Keep kitchen_data.json as the historical bootstrap snapshot.
- Kitchen C is the same physical wall/GlobalId as bathroom D,200 mm thick: kitchen face X=-100 mm, bathroom face X=-300 mm stay fixed. Wall A is the common yard-facing continuation with bathroom A; retain separate product identities and the bathroom's local step.
- Four side lengths do not define angles. Current coordination keeps A perpendicular to fixed C and solves the other corner from the exact B and D lengths. Angles/diagonals remain unmeasured; do not describe the derived corner angle as surveyed. See Kitchen_ConstructionSurvey in IFC.
- Kitchen height datum is rough screed, not finished floor. Finish build-up and kitchen-to-bathroom rough-floor level difference remain unknown. Preserve existing local reference transforms without presenting them as surveyed levelling.
- scripts/kitchen_rough_survey.py updates IFC walls/space and Blender shell views, with a dedicated Kitchen - rough survey scene. Opening sizes and bottom levels now follow the later Kitchen rough opening survey section and saved IFC properties. Furniture remains illustrative and has not been refitted to this shell; five nominal600 mm bays need coordination against2996 mm wall C.

## Bathroom wall D thickness — 200 mm
- User set bathroom D / shared kitchen C total wall thickness to 200 mm. Keep the bathroom inside plane fixed at project X=-300 mm and local rough-scene X=3879 mm. Kitchen-facing plane moves from X=0 to X=-100 mm.
- Retain shared wall GlobalId 1Z3CAslOrLfwvfSX$Qq7xa and its full 2900 mm modeled height; bathroom-local scenes show a ceiling-clipped presentation only. Bathroom clear widths remain 3877 / 3953 mm, and bathroom equipment, electrical markers and service coordinates remain unchanged.
- scripts/bathroom_wall_d_thickness.py updates the IFC profile and Blender views. Total thickness is confirmed; material/layer specifications remain unselected. See exports/bathroom_wall_d_thickness.json.

## Boiler-room lighting switch backbox on bathroom wall C
- User requested a backbox on the bathroom inside face of C: centre 470 mm from A and 1015 mm above rough screed (NOT XPS), controlling boiler-room lighting.
- A single vertical proposed chase connects its top to existing JB2 at the same 470 mm axis and 2360 mm rough-screed height. Centre separation is 1345 mm. JB2 physical dimensions remain unknown; chase currently reaches its measured centre.
- scripts/bathroom_boiler_light_backbox.py preserves IFC identities and the JB2 connection requirement. Backbox Ø68 x45 mm and chase25x25 mm are illustrative candidate envelopes matching prior electrical studies, not selected hardware or structural specifications. Source wall remains uncut; no cable/circuit type is selected.

## Existing electrical junction boxes on bathroom wall C
- User reported two existing distribution/junction boxes on the bathroom inside face of boiler-side wall C, for use in subsequent electrical design. Record as IfcJunctionBox and retain their GlobalIds.
- Both are at 2360 mm above TOP OF ROUGH SCREED, explicitly not above XPS. Offsets from the inside A plane along +Y are 220 and 470 mm. Distances are interpreted as centres; this interpretation is recorded separately from the supplied measurements.
- Physical box shape, width, height, depth, circuits and cable connections are unknown. Blender/IFC show 60 mm circle-and-cross POSITION SYMBOLS only, not assumed box sizes. No new chases or electrical routes are assigned.
- scripts/bathroom_wall_c_junction_boxes.py derives the face from the current 3877/3953 survey and fixed D frame. See exports/bathroom_wall_c_junction_boxes.json.

## Corrected bathroom survey widths — C moves, D fixed
- User corrected rough internal C–D widths to 3877 mm at A and 3953 mm at B. Supersede earlier 3879 / 3949 measurements.
- Keep kitchen-side D fixed. Existing rough-scene D coordinate stays X=3879 mm; C becomes X=2 mm at A and X=-74 mm at B. This fixed scene origin is not a room width. IFC D remains X=-300 mm; measured C inside faces are X=-4177 at A and X=-4253 at B.
- The C-side countertop assembly follows C by -4 mm at B. Countertop remains 1438 mm, shower outside face remains 1260 mm from D; toilet bay becomes 1255 mm and its centre 1887.5 mm from D. Existing toilet floor waste stays surveyed at 1700 mm from D (target lateral offset 187.5 mm).
- scripts/bathroom_survey_width_revision.py applies this migration; Bathroom_SurveySceneFrame preserves the fixed datum. Do not rerun the historical bathroom_layout_finalize.py against the later survey.

## Bathroom layout revision — 1400 mm countertop modules / 1260 mm shower outside
- User restored countertop modules to 600 mm washer + 800 mm vanity, plus the retained 38 mm floor-reaching side support: total 1438 mm. Preserve the current 870 mm countertop top and other unrelated heights.
- Basin, mixer and mirror axes are 1000 mm from boiler-side bathroom wall C. Basin hot/cold candidates shift to 1200 / 1350 mm from C; retain their 150 mm spacing, heights, straight descents and toilet cold tee.
- User clarified 1260 mm is measured from kitchen-side bathroom wall D to the toilet-facing outside face of the shower partition, NOT its projection from B. Retain 100 mm partition thickness and 900 mm projection; rough shower clear width is 1160 mm.
- In the measured rough-layout frame at wall B: 3949 - 1438 - 1260 = 1251 mm clear toilet bay. Toilet centre is 1885.5 mm from D. Existing surveyed toilet waste remains 1700 mm from D; new connection has a 185.5 mm lateral offset requiring an actual fitting/toilet study. Do not overwrite survey properties or claim a direct installed connection.
- Hygiene/regular shower outlet pairs remain halfway along the 900 mm partition, 450 mm from B, on their respective faces; move their fittings, pipes and shared chases with the partition. Preserve hot-right viewing conventions.
- scripts/bathroom_layout_revision.py is the migration. Historical coordinated project envelope is 4000 mm wide while measured wall-B width is 3949 mm; measured rough-layout checks are explicit. Do not present the historical envelope as a measured installation drawing.

## Bathroom wall A storage deferred
- User withdrew the wall A tall-storage study. Storage geometry and requirements were removed from the current IFC and Blender scene; no wall A storage is currently selected. Prior concept remains in Git history only.

## Shared shower supply chases
- User requested each hot/cold pair to converge into one chase. The regular-shower chase stays on the shower face but shifts toward wallA beyond the hygiene hot pipe. Both mixer outlet positions, heights and hot-right viewing conventions remain unchanged.
- Current proposed shared chases are65mm wide x25mm deep, pipe centres30mm apart with OD25 protective allowances (5mm gap). Hygiene shared axis450mm fromB; shower shared axis600mm fromB,150mm towardA from pair centre and75mm towardA beyond the former hygiene hot outlet vertical. These offsets and clearances are proposals, not surveyed dimensions or final insulation selections.
- scripts/pex_convergence_geometry.py creates compact continuous double45-degree S offsets, R48mm, with35mm straight tails after the wall-fitting envelope. R48 is the REHAU RAUTITAN flex16 plumbing-former3D candidate; a compatible former is required, final pipe/former remain unselected. Do not apply this radius to arbitrary PEX or unsupported hand bending (the referenced hand-bend radius is128mm).
- Each face now has two short35mm-wide convergence arms, one65mm-wide common descent and the two existing fitting pockets. Original opening/pipe GlobalIds retained; only two shared-recess elements added. Source geometry helpers update both Blender AAC booleans and IFC part representations, including blocks that lose an old cut.
- Shared chases and opposite-face recess projections are laterally separated; current minimum remaining wall thickness70mm is geometric only, not structural approval. XPS and drainage unchanged. Verify containment of OD25 allowances, minimum30mm axis distance and IFC/Blender volume agreement after revisions. See exports/shower_and_toilet_water_recesses.md.

## Shower-side outlets and toilet-water recess revision
- User requested a modeled chase for the straight toilet cold-water branch and outlets/pipes/recesses centered on the shower-facing partition face. This supersedes earlier no-wall-cut preview instructions for these specific water-supply recesses; XPS remains uncut and structural approval is not implied.
- scripts/bathroom_water_recesses.py coordinates the work. bathroom_hygiene_water.py now supports side='shower' while preserving the original hygiene side by default; hygiene_chase_geometry.py keeps both sets of Boolean cuts and updates affected AAC representations together.
- Shower outlet pair is centered450mm fromB, proposed1150mm AFF and150mm centres.1150mm is an ergonomic project proposal based on GROHE's general1050–1300mm shower-control guidance, not a mandatory height or product-specific mounting instruction. PEX16 descents terminate at top of XPS, sceneZ50mm.
- Hot is on the viewer's right on BOTH partition faces: from inside shower looking-X, right is+Y (hot375mm fromB, cold525mm). This is opposite in projectY to the toilet-facing pair. Keep final GROHE reverse-supply thermostat solution pending; do not claim the standard hot-left thermostat compatible.
- Shower upper convergence arms35mm wide, common chase65x25mm and pockets60x80x30mm are candidate-based dimensions. With the common chase shifted towardA, opposing recess projections are separated and the minimum remaining thickness is70mm; this is not a structural capacity check.
- toilet_water_chase_geometry.py creates three IFC recesses in Bathroom WallB for the existing branch: horizontal549x35x25mm, tee60x80x30mm and side-inlet outlet80x60x30mm. It retains the wire cutaway wall presentation with stepped recess geometry and shaded recess backs/sides. Equipment coordinates and no-service-cover requirement remain unchanged. See exports/shower_and_toilet_water_recesses.md.

## DN32 basin and washer drainage revision
- User confirmed the ENTIRE basin/washer route, including the common run and collector, is DN32 until the transition to DN50. This supersedes earlier DN40 countertop route requirements below. Shower drainage remains unchanged.
- Subsequent user revision: washer branch is a straight vertical drop under its outlet (300 mm from boiler-side wall C). Move the wye to that same X and lower it directly into the DN32 foot-bend socket. Former two washer45-degree offset bends are retired/disconnected with GlobalIds retained; reuse the old diagonal-pipe GlobalId for the straight drop and collector-pipe GlobalId for the straight floor link. Keep the basin upper bend height and3percent run; refit its last turn/diagonal to the lowered wye. Rotate the foot bend toward the unchanged surveyedDN50 riser and connect with a straightDN32 socket pipe before172720. Recompute all engagements and collar clearance.
- scripts/bathroom_countertop_socket_waste.py reads UserSocketProfile_DN32 (s1.8, D44, t40) and saved user110120/110200 dimensions. DN32 right-angle studies use170140 body anchors with the shared user40mm socket; modified angles remain pending actual product selection and are not unmodified manufacturer CAD.
- Countertop transition is now eccentric Ostendorf172720 50/32, h75.2, drawing small-socket anchor39.5, large plain leg46 and axis offset7.2mm verified from native STEP cylinder axes. Its actual STEP tessellation is saved in exports/fittings/172720_mesh.json and used by reducer_geometry.py. Source PDF/STEP and axis evidence are retained. scripts/tessellate_drainage_step.py reproduces the mesh using project-local gmsh; the normal generator only needs the saved mesh.
- This is a countertop-specific selection; preserve172710 as the default for50/40 and retain all previous reducer types. Keep32-to50 horizontal before theDN50 downbend, DN50 lower thanDN32. Retain original product and port GlobalIds, confirmed outlet X/heights,3percent basin fall and surveyed riser. Recalculate engagement and floor-collar clearance after each change; do not reuse earlier DN40 clearances.
- DN32 geometric engagement proposals are33.9mm for fitting plain legs and32.4mm for ordinary pipes, based on the modeled0.86*t cylindrical reference with0.5/2mm allowances. They are not manufacturer insertion instructions. Hydraulic capacity, washer instructions and final trap/adapters toDN32 remain pending. No drainage wall/XPS cuts are authorized by this diameter revision.

## Hygiene shower water outlets
- User requested hot and cold wall outlets centered on the toilet-facing side of the shower partition, with hot on the viewer's right when facing the hygiene shower. In project/rough-preview axes the viewer faces +X, so right is -Y toward the partition free end. Keep these sides explicit.
- scripts/bathroom_hygiene_water.py derives placement from the saved IFC partition and coordinated rough preview. Pair axis is halfway along its 900 mm projection (450 mm from B); proposed height 700 mm AFF, proposed centres 150 mm based on the existing GROHE preview. Height is an ergonomic project proposal, not a quoted mandatory standard. IFC Bathroom_HygieneWaterOutlets stores requirements and proposals.
- Standard GROHE thermostat hot-left supply conflicts with user-requested hot-right. Preserve hot-right but leave final mixer/reverse-supply solution unselected and explicitly pending compatibility verification. Do not silently swap supplies or claim the standard cartridge compatible.
- User subsequently requested both PEX16 descents to the floor insulation and actual modeled recesses, then merged descents per the Shared shower supply chases section. Descents end at XPS top (sceneZ50mm), floor supply routes unset. scripts/hygiene_chase_geometry.py creates two35mm convergence arms, one65x25mm shared chase and two60x80x30mm fitting pockets per face. These are candidate-based proposals (OD25 protective allowance), not final installation or structural specifications.
- IFC records five hygiene-side IfcOpeningElement RECESS objects and five shower-side recesses; cut AAC part representations and Blender Boolean modifiers are coordinated. Original GlobalIds and uncut Blender base meshes are retained. XPS remains intact, ordinary occlusion retained. Fitting and20mm finish envelopes remain illustrative; final hardware and AAC system checks pending. See exports/hygiene_water_outlets.md and exports/shower_and_toilet_water_recesses.md.

## Toilet cold-water branch
- User requested a bottom-inlet cistern supplied through a tee from the washbasin cold-water pipe. Record in IFC Bathroom_ToiletWaterConnection. This is an explicit exception to individual home-run lines.
- scripts/bathroom_toilet_water.py runs after bathroom_basin_water.py. User requested tee at the same level as the outlet with a straight horizontal branch, without a pipe bend. Current level 300 mm AFF and outlet 250 mm toward basin from toilet axis remain proposals; final toilet model, mounting coordinates and hose remain unset.
- User explicitly requests the tee plastered into the wall without a service cover, superseding the access-cover proposal. Select a non-demountable system fitting approved by its manufacturer for concealment and verify/test before covering; system selection remains pending. Keep the branch above finished floor without water-pipe crossings. The user subsequently requested modeled branch/tee/outlet recesses in wallB; these are now created, with structural verification still pending and XPS intact. Existing PARVA K27-004 envelope is not evidence of bottom-inlet compatibility. See exports/toilet_water_recommendations.md.

Use Blender with Bonsai and IfcOpenShell Python to author and validate the IFC4 model.
Use models/house.ifc as the source of truth for BIM geometry, placements, equipment and engineering systems. IFC length units are millimeters. Convert to meters only at Blender or SI API boundaries. kitchen_data.json is the historical bootstrap input and still feeds the legacy Blender preview.
Room width and depth are confirmed clear internal dimensions measured between the inner wall surfaces. Wall thickness extends outward from this interior footprint. Room height is measured from the finished floor to the ceiling.
Wall A contains, from left to right: window_left, door, window_right.
X runs along Wall A from left to right, Y into the room, Z above finished floor.
Unknown measurements are null. Never replace missing measurements with invented values without clearly labeling a separate demonstration.
Keep geometry, furniture, electrical, plumbing and rendering in their corresponding scripts.
Generated Blender scenes belong in models/ and exported images and drawings in exports/.
Preserve existing user files. Validate measurements before generating geometry.

## Confirmed layout requirements
- This is a detached summer kitchen/studio, entirely within the existing 8000 x 3000 mm clear interior; no adjoining room is being incorporated.
- Wall A windows and its door face the outdoor yard. This door is the only entrance.
- The peninsula footprint is 2000 x 1200 mm. Its 1200 mm edge attaches to a blank wall, so it projects 2000 mm into the room perpendicular to that wall.
- The peninsula attaches to wall B (opposite the windows). Its exact offset along B remains unknown; keep it null. Countertop top height is confirmed at 900 mm above the finished floor. Its left edge is constrained to the installed depth of wall C tall units plus a 1200 mm clear aisle. The nominal clearance from its free end to wall A is 1000 mm, before any protrusions or door swing.
- The user requests a hob and sink on the peninsula, with seating on the opposite side. The dishwasher is confirmed in the wall C cabinetry, not on the peninsula; its exact module position and mounting height remain unknown. The electric oven has been moved to the wall C tall units, along with a microwave, for convenient mounting height. Equipment fit and service routes remain to be resolved. Seating count is confirmed as three.
- Record newly confirmed project requirements in models/house.ifc. Treat the requirements below as the migration baseline and defer to the IFC if later revisions differ.

## Wall identification
- A: yard-facing wall with windows and entrance, interior plane Y=0.
- B: blank wall opposite A, interior plane Y=room.depth (3000 mm).
- C: left short wall, interior plane X=0.
- D: right short wall, interior plane X=room.width (8000 mm).
- Left and right refer to the project coordinate system; identifiers do not change with the viewing direction.

## Wall C tall units and aisle
- Provide a refrigerator and storage tall units along the full 3000 mm length of wall C; include the electric oven, microwave and dishwasher. Module widths, appliance models and mounting heights are unknown.
- The user confirmed a 600-630 mm depth range for wall C cabinetry/appliances. Keep the exact depth null until selected. Installed depth must account for the selected refrigerator, fronts and installation clearances.
- Maintain 1200 mm clear from the tall-unit fronts to the nearest peninsula edge. This gives a provisional peninsula X start of 1800-1830 mm and X end of 3000-3030 mm. These are derived ranges, not confirmed placement coordinates.

- Dishwasher placement in wall C cabinetry is confirmed. Leave its dimensions, exact module position and mounting height unset in IFC until selected; coordinate water supply and drainage with this location.

## Confirmed equipment and seating details
- Peninsula seating: 3 people on the side opposite the working side. The working side faces wall C.
- Hob: gas, 4 burners, sized for a 600 mm cabinet module. Actual appliance dimensions, cutout and model remain unknown; 600 mm is not an assumed cutout dimension.
- Working-side module order from wall B towards the free peninsula end (negative Y): a 200 mm cabinet module, followed by a 600 mm hob cabinet module. The 200 mm offset is to the hob cabinet module edge, not the appliance or cutout. The next module is a 600 mm drawer cabinet / preparation zone (offset 800 mm), followed by a 600 mm sink cabinet at the free end (offset 1400 mm). The confirmed module sequence is 200 + 600 + 600 + 600 = 2000 mm; no length remains unallocated. Actual sink dimensions and cutout remain unknown. Module depths, cabinet carcass heights, countertop thickness and exact hob/cutout placement remain unknown; this module offset is not a validated gas hob installation clearance.
- Refrigerator: built-in, in wall C cabinetry; model and dimensions remain unknown.
- Yard entrance door swings outward. Retain the existing right opening_direction value; its hinge/viewing convention has not been clarified.

- Peninsula countertop height is 900 mm from finished floor to the top surface. This includes plinth, cabinet and countertop; do not use 900 mm as the cabinet carcass height. Countertop thickness and component heights remain unknown.

## Preliminary furniture preview
- User approved a 630 mm wall C block depth for preliminary layout, producing peninsula X=1830..3030 mm with a 1200 mm aisle. Final installed depth is still subject to appliance selection.
- Use layout_preview in kitchen_data.json for explicitly illustrative dimensions only. These are not fabrication specifications and must not replace unknown final dimensions.
- Preview wall C from A to B: five nominal 600 mm bays for fridge, storage, oven/microwave, dishwasher, storage. Fillers and appliance installation details are unresolved.
- Preview working cabinet depth 600 mm, rear storage 300 mm and knee space 300 mm; these remain proposals. Three seat blocks are illustrative.

## Illustrative appliance-front study
- furniture.py adds flush fronts and wire opening envelopes using layout_preview.appliance_fronts. Projections (fridge 600, oven 500, dishwasher 650 mm) and installation heights are assumptions, not selected appliance specifications.
- The reported remaining aisle is a simple 1200 mm minus assumed projection, not full door-sweep, body-space or collision validation. Leave unknown appliance dimensions unset in IFC.

## BIM workflow
- scripts/bootstrap_ifc.py reads the historical JSON once and writes a verified IFC4 model. It refuses to overwrite an existing house.ifc. Continue editing the accepted IFC through Bonsai or IfcOpenShell and retain product GlobalIds across revisions.
- Keep the detached summer kitchen as its own IfcBuilding on the site. Kitchen axes are local and its surveyed position on the site is unknown. Add the main house as a separate building when its survey is available.
- The IFC records measured space, walls and openings. Door and window fillings carry identity and placement while frame and leaf geometry are unresolved. The floor and ceiling elevations describe reference levels. Structural layers and thicknesses remain unset.
- Preserve confirmed furniture and equipment requirements in IFC property sets. Leave unknown parameters unset. Keep illustrative furniture, seat blocks and door opening envelopes in the legacy Blender previews until mounting dimensions are confirmed.
- Model future electrical, plumbing, heating and structural elements in IFC using suitable classes and relationships. Derive drawings, quantities and checks from the saved IFC revision and write outputs under exports/.
- Use one working Blender file: models/house_preview.blend, including EEVEE/Cycles presentation. Refresh derived geometry from IFC by GlobalId and retain render materials, lights, cameras and textures in this file. Use Blender MCP for visual checks and Blender automation. Do not create backup copies or per-change .blend files; set Blender save_version=0 while working on this project. Use Git history and branches for revisions and concepts. Existing historical user files are preserved unless cleanup is requested.
- Keep bathroom survey input in bathroom_data.json in millimeters. The bathroom adjoins the kitchen on side C. Leave unknown measurements unset and use models/house.ifc for the coordinated BIM model after import.
- The bathroom has its own entrance from the yard on its yard-facing wall A. The opening is 900 x 2100 mm at zero offset from the right inside corner beside kitchen wall C, viewed from the yard. Swing remains unknown.
- Bathroom clear dimensions are 2000 mm along C and 4000 mm away from C, with a sloped ceiling, 2700 mm at A and 2200 mm at B. The finished floor is 20 mm above the kitchen floor and the exterior walls are 300 mm thick. The bathroom starts at Y=0 and shares existing kitchen wall C. The coordinated geometry is in house.ifc.
- Center the toilet along wall B between the toilet-facing shower partition face and the outer face of the countertop support panel. Countertop depth is 600 mm and its top is 900 mm above the bathroom finished floor. Actual toilet dimensions remain unknown. Bathroom countertop thickness is 38 mm, giving 862 mm to its underside.
- Under the bathroom countertop provide a 600 mm washer bay and an 800 mm sink cabinet. A mirror runs along the full countertop length on wall B. Mirror height/level remains open; preview choices are illustrative.
- Bathroom countertop spans the 600 mm washer and 800 mm sink cabinet, plus a floor-reaching support panel at the exposed washer end. Fit the countertop and mirror flush to bathroom end wall C. Derive the toilet-to-panel gap from the selected toilet width and panel thickness. Mirror length follows countertop. Panel thickness is unknown; preview uses 18 mm.
- Floor-level bathroom shower: 100 mm partition, 900 mm projection from wall B and a top following the sloped ceiling from 2200 mm at B to 2425 mm at its free end. Its shower-facing face is 1200 mm from the bathroom face of the shared kitchen wall C, giving a 1200 mm clear shower width. Drain and floor build-up remain unspecified.
- Bathroom vessel basin: 600 mm wide, 400 mm deep and 150 mm high, centered on the sink cabinet and seated on the countertop. The bowl shape is illustrative until a model is selected.
- Partition fittings: GROHE Grohtherm 800 for hygiene spray on the toilet side and regular shower on the opposite side. Preview uses article 34558000 and illustrative mounting heights of 700 and 1100 mm above bathroom finished floor. Final article, spray heads, heights and plumbing connections remain to be confirmed.
- Shower curb: 100 mm high and 100 mm wide across the full 1200 mm clear span between partition and shared kitchen wall C. Align its approach face with the partition free end and extend its width into the shower.
- Bathroom ceiling slopes linearly from 2700 mm at A to 2200 mm at B across the 2000 mm clear depth along Y. Fit the exterior side wall and shower partition to the ceiling plane. Retain the full shared kitchen wall C.
- Bathroom toilet requires a cistern. Show a visible rear cistern in the Blender preview with illustrative dimensions until a model is selected.
- Boiler room is planned on the bathroom C side and will supply hot and cold water. See boiler_room_data.json for survey input. The bathroom-to-boiler door is through the shared wall (bathroom C / boiler room D), 800 x 2000 mm, offset 500 mm along +Y from inside wall A to the near opening edge. Existing sewer location and elevations await field measurements.
- Boiler room clear plan is 4000 x 2000 mm, same floor level as the bathroom, with the same ceiling slope from 2700 mm at A to 2200 mm at B. Exterior walls use 300 mm, assumed to match the bathroom.
- Bathroom basin mixer is a countertop-mounted GROHE BauLoop New XL, reference article 23764001, behind the vessel basin on its centerline. Preview uses a 50 mm wall B offset. Final mounting and drill coordinates remain open.
- Bathroom services: three outlets centered above the washer bay between countertop and mirror; final mounting and electrical design pending. Radiator 600 x 100 x 500 mm near the entrance, on the bathroom face of shared kitchen wall C. Its near edge is 200 mm from the inside plane of yard entrance wall A. Final mounting height remains open; preview floor clearance is 100 mm.
- Bathroom radiator rear face is 30 mm clear of the shared wall. With its 100 mm body depth the front projects 130 mm into the room.

## Kitchen variant 01
- Applies to branch kitchen/variant-01. This layout supersedes the historical kitchen module sequence above. Keep kitchen_data.json as the baseline survey and bootstrap snapshot.
- Center the 600 mm gas hob module lengthwise on the peninsula, with its axis 1000 mm from B, on the working side facing C.
- Wall C combines the refrigerator and an adjacent oven/microwave tower with three 600 mm base modules. Center the sink on the middle base module. Upper cabinet depth is 400 mm.
- The preview places the refrigerator and tower near A and the dishwasher in the base bay nearest the tower. Cabinet heights, exact appliance dimensions and service points are illustrative or pending.

## Revision history and working files
- Keep models/house.ifc as the only working IFC; do not create house_before_* or other IFC backup copies.
- Keep models/house_preview.blend as the only working Blender scene.
- Use Git history for rollback and Git branches for separate concepts. After each completed change, validate the affected files and create a descriptive Git commit including the relevant IFC, Blender scene, scripts and documentation. Do not commit unrelated changes or create automatic file backups.


## Drain outlet and user fitting tables
- Shower drain longitudinal axis is X; its outlet is confirmed perpendicular to its length, towards negative Y. Use separate fittings for the plan turn; do not rotate the FALA outlet diagonally towards the sewer riser.
- User-supplied 30-degree bends, 45-degree bends and 45-degree branches are retained as 33 IfcPipeFittingType definitions in models/house.ifc with UserFittingTable properties. Use those saved IFC parameters for subsequent revisions; scripts/fitting_catalog.py is the import/export helper.
- Tables and source images are under exports/fittings/user_*; CSV/JSON exports are derived from IFC. Retain source symbols z1, z2, z3, l1 and L. Do not interpret them as insertion or cut lengths without the matching drawing conventions. Unknown radii, socket and seal details stay unset; any separate preview assumptions must be labeled.
- The source 45-degree DN75 bend lists z2=12 mm. It is transcribed unchanged and flagged for verification, not silently corrected.
- Current shower route: perpendicularFALA40 spigot, immediate horizontal eccentric172710 40/50 reducer, thenDN50 pipe and two87.5-degreeDN50 bends using shared socket63/56. The earlierDN40 plan elbow route is superseded. PreserveXPS visibility and avoidIn Front.

- Pipe and elbow sockets must use the same socket_stations profile from scripts/pipe_socket_geometry.py. For DN40 use s=1.8, D=53, t=55 mm. The45-degree111120 elbow uses z1=10,z2=14,l1=44 mm; socket-mouth axis setback is69 and plain-tip takeoff is54 mm. Its circular interpolation is derived from the dimension anchors, not an arbitrary radius. Undimensioned seal-groove details remain schematic. TheDN40 87.5-degree variant keeps its prior body anchors but explicitly overrides its socket to this shared user profile; it is not unmodified171140 CAD.

## Required drainage component library
- For all subsequent gravity drainage design, use the saved IFC pipe profiles and fitting/reducer types, together with scripts/pipe_socket_geometry.py, scripts/fitting_catalog.py and scripts/reducer_geometry.py. Do not revert to solid bevel curves, arbitrary socket collars, smooth cones, or invented fitting sizes where a supplied library component exists.
- Reuse the same socket profile on straight pipes and bends. Maintain all supplied DN tables and source image references under exports/fittings; derive CSV/JSON tables from models/house.ifc after revisions.
- User HTR reducers are now part of the library:112715 (DN50/40: d1=50,d2=41.2,d3=59.5,h=61.5 mm) and115705 (DN110/90: d1=110,d2=90.8,d3=118,h=76 mm). Socket insertion depths, seal profiles and reducer wall thickness are not supplied; keep those parameters unset and clearly label any display interpolation.
- Use eccentric172710 by default for active40-to50 transitions, rolled withDN50 lower thanDN40. Retain concentric112715 for explicit alternative selection. The110/90 type is available for future use; do not add an unrequested110/90 instance.
- The washer and basin common40-to50 transition is horizontal in the floor run BEFORE theDN50 downbend to the existing floor outlet, not vertical or on wallB. Keep both waste outlet axes: washer300 mm from boiler-side wall C and650 mm AFF; basin1100 mm from C and720 mm AFF, pending the existing A43 fitting study.
- scripts/bathroom_countertop_socket_waste.py generates the current shared-socket basin/washer drainage. The original wall outlet GlobalIds are retained, now classified as IfcPipeFitting for integral outlet bends. Superseded legacy curves stay hidden as references.
- Current long-eccentric fit proposal places the basin/washer wall pipe axis44.57 mm behind roughB, with an approximately72 mm chase envelope; outlet sockets project13.63 mm beyond the proposed20 mm wall finish. These Y positions are proposals, not surveyed values. This is an unapproved proposal: do not cut the wall orXPS, or claim structural approval. Preserve existing surveyed riser heights and clearly separate proposed trim levels. The3percent common basin fall is retained; modified non-catalogue bend angles remain pending actual fitting selection.

## Confirmed floor seal limit — supersedes earlier vertical reducer and double-socket proposals
- No rubber seal or the collared socket portion containing it may extend below top of rough screed (sceneZ=0). Only the lower smooth barrel/expansion may enter below that level.
- Keep the full enlarged collar above the datum as a conservative check while exact rubber-seat dimensions are unknown. Do not label an inferred seal-seat position as measured.
- Basin/washer: horizontal eccentric172710 40/50 transition beforeDN50 downbend. Shower:eccentric172710 transition immediately on the perpendicularFALA40 nozzle, thenDN50 throughout.
- Use a single upward-facingDN50 floor socket in each proposed riser head. The previous106mm double sockets are superseded. Their lower seals must not be buried below rough screed.
- Existing riser head/socket condition is unknown: verify it or design the replacement head before claiming an installed connection. A displayed lower barrel is proposed geometry, not a surveyed underground joint. Old riser cut estimates are withdrawn.
- Current conservative collar clearances above rough screed: basin/washer34.6mm and shower23.7mm. Recompute from generated geometry after any layout change; do not hardcode these as future measurement constraints.

## Socket engagement audit
- Audit insertion depth as the axial distance from socket mouth to male tip, and compare it with the actual available plain leg. Do not make every connection the same depth or equate drawing t with manufacturer insertion depth.
- scripts/socket_engagement_audit.py records20 active drainage joints in IFC groups Socket engagement audit - countertop/shower and exports/socket_engagement_*.csv/json. PreviousNominalMm is the baseline before the engagement revision; current distances come from generated component coordinates.
- Use the end of the modeled cylindrical socket section as the geometry reference (currently0.86*t). It is a schematic profile parameter, not a supplied manufacturer's stop dimension. The pipe-end2mm allowance and fitting shoulder clearance are display proposals pending the selected products' mounting/thermal instructions.
- Current DN40 fitting engagement is43.5–45.5mm, ordinary pipe-to-socket engagement45.3mm; DN50 floor bends47.7mm. The FALA illustrative40mm spigot enters its reducer39.5mm. The directDN50 bend pair already engages48.6mm; its end chamfer enters the start of the modeled cone without radial interference. Never force insertion past the available smooth shaft or put a seal below rough screed.
- Receiving socket positions and connecting pipe lengths may change to improve engagement, while preserving confirmed wall outlet axes, modeled slopes, and existing product GlobalIds.

## Default eccentric reducer172710
- Default50/40 transition is now Ostendorf172710, h104.5mm, small socket46mm, large plain leg46mm, small socket collar53.9mm (+2 tolerance), combined lateral envelope approximately59mm. The59mm reference dimension is an overall eccentric envelope, not a concentric flange diameter.
- Its5.1mm axis offset is verified from manufacturerSTEP172710.stp cylinder axes, with evidence in exports/fittings/172710_axis_evidence.json. OrientDN50 belowDN40 for horizontal floor runs. Blend and seal contours remain schematic; do not invent undimensioned fabrication details.
- Keep112715 concentric50/40 (h61.5) and115705 concentric110/90 (h76) in IFC and the geometry library. They remain selectable explicitly, but never substitute one without rechecking route length, socket overlap and floor-seal constraints. Current generators stop for a fresh fit if a different default is selected.
- Read preferred50/40 article from IFC group Drainage component defaults / DefaultReducerSelection; scripts/reducer_geometry.py implements this library preference.
- Current shower fit proposal moves the drain15mm towardB: axis60mm from roughB, channel rear5mm from proposed finishedB, flange underlap15mm into the20mm wall finish. This is a proposed placement/waterproofing detail, not a confirmed mounting dimension. Preserve the perpendicular outlet,940mm flange length and original product GlobalIds.
- Current basin/washer fit uses the longer eccentric directly on the wall-foot bend; the old short floor socket pipe is retired. ConfirmedX and outlet heights remain unchanged. Verify the proposed14mm finished-wall projection before installation.

## PEX water supply sizing requirements
- User confirmed16mm outer diameter for terminal PEX supplies to the shower, washbasin, kitchen sink and washing machine.
- Main PEX trunk:25mm outer diameter is preferred;20mm remains an alternative. Keep the final selected trunk diameter unset until hydraulic verification using route lengths, available dynamic pressure and simultaneous demand. Do not record25mm as a final approved selection.
- These are outer pipe diameters, not thread sizes. Manufacturer, PEX subtype and wall thickness are not selected. Existing16x2.2 candidate preview geometry remains illustrative as to wall thickness and fittings.
- Record in IFC group Water supply sizing requirements / WaterSupply_PEXDiameterRequirements. scripts/update_water_supply_requirements.py is the current requirement migration; models/house.ifc remains authoritative. Do not invent trunk routes or service-point coordinates from the diameter preference.

## Entrance control backboxes and Ukrainian positioning basis
- User requests3 backboxes near the bathroom entrance on bathroom wallD/shared kitchen wallC:light switch, fan switch, underfloor-heating controller. The user clarified the BATHROOM INSIDE face of this shared wall. Do not place this block on the kitchen face. Exact offsets and selected box/device dimensions remain unset.
- Preserve existing confirmed900mm centre height referenced to bathroom finished floor. The height reference remains bathroom finished floor. Exact jamb/trim offset, frame arrangement, backbox diameter/depth/pitch and thermostat remain unselected.
- Use current DBN V.2.5-23:2025 (7.72,7.67,14.12 and informative appendixE) and DBN V.2.5-24:2012 (13.17–13.24,12.20) as researched in exports/entrance_controls_norms.md. Verify device instructions and wet zones where applicable. A100–300mm door-adjacent wiring zone is not a universal box-centre offset; typical71mm pitch must not be claimed as a DBN requirement.
- Outside-room thermostat placement requires appropriate remote sensing; its kitchen air sensor must not be treated as the bathroom air sensor. Thermostat/frame compatibility and structural recesses require the selected hardware. IFC Bathroom_EntranceControls and Bathroom_EntranceControlsNormativeBasis hold the requirements; script update_entrance_controls_requirements.py is the migration.

## Entrance control marks at reveal insulation
- User requests 50 mm clearance from the door reveal XPS. Current schematic interpretation is edge-to-edge along the wall: XPS max-Y edge to nearest backbox circle/block edge, not to its centre. Preserve this requirement in Bathroom_EntranceControls.
- scripts/bathroom_entrance_controls.py creates three surface marks on bathroom inside wall D at 900 mm above bathroom finished floor. The 68 mm circles and 71 mm pitch are explicitly illustrative until a compatible device series is selected. Recompute centres if selected dimensions differ while retaining the 50 mm edge clearance.
- Preserve reveal/floor insulation; do not cut final recesses from illustrative circles. Marks use normal depth occlusion, without show-in-front or X-ray. See exports/entrance_control_marks.md. electrical.py delegates to this current generator rather than restoring the superseded entrance preview.

- Entrance electrical study, superseding the earlier three-tail layout: one vertical chase from the CENTRAL backbox to the existing sloping ceiling. Match the countertop socket study: hollow box envelopes Ø68 x 45 mm, 71 mm pitch and chase 25 x 25 mm, all proposed dimensions until products are selected. Remove the former side upper tails. In addition to the central rise, user confirmed a separate floor-heating descent from thermostat backbox3 to the finished-floor plane (120 mm above rough screed in current floor build-up), not to rough screed. Keep the same proposed25x25mm envelope. Preserve 900 mm AFF and 50 mm reveal-XPS edge clearance. IFC EntranceControlChaseProposal records the ceiling reference and the single central route. Source walls and insulation remain uncut.
