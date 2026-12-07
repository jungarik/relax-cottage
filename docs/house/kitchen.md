# Kitchen

> Project-specific requirements and implementation notes moved out of `AGENTS.md`. Distinguish confirmed, proposed, illustrative, unknown, and superseded details. Cross-file conflicts are tracked in `CONFLICTS.md`.

## Kitchen finished floor and two-layer XPS
- User set kitchen finished floor10 mm above the yard-door rough aperture bottom. Door bottom remains170 mm above kitchen rough screed, so finished floor is180 mm above rough screed, project Z=-15 mm with the current-195 mm kitchen rough-floor frame. Do not move the shell/apertures/sewer marker when setting this finished datum.
- User requested two XPS layers50 mm +30 mm. Current order is50 mm lower,30 mm upper; top of XPS is80 mm above rough screed (project-115 mm). Remaining100 mm up to finished floor is a reserved build-up whose materials and individual layer thicknesses remain unselected. No screed/tile specification, strength, density or manufacturer has been invented. Finished floor is a zero-thickness reference surface, not a selected slab/finish product.
- scripts/generators/kitchen_floor_xps.py reads the saved IFC footprint/frame. It uses the bathroom's1200×550 nominal board,530 mm working coverage and3 mm proposed cutting kerf; carries usable length offcuts forward. Upper layer longitudinal seams are shifted265 mm and installation starts from B. The preliminary plan needs40 boards/48 cut pieces at50 mm and43 boards/51 cut pieces at30 mm. It is not a minimum-stock claim. Working length, edge profile, perimeter allowances and penetrations must be confirmed before fabrication.
- Each of99 cut pieces is an independent IfcCovering INSULATION product/Blender object with its own GlobalId, layer, stock-board identity and cut polygon. Two layer groups preserve independent products. No existing service opening or XPS penetration was invented; sewer-head condition and final service routes remain unknown.
- All77 existing kitchen furniture/appliance/front/opening-envelope source objects were raised180 mm from their rough-floor-based preview placement. Dimensions and plan positions are unchanged; countertop top remains900 mm ABOVE FINISHED FLOOR. Kitchen_FurnitureFloorCoordination.AppliedLiftFromRoughScreedMm makes regeneration idempotent. Do not lift furniture twice or reset it to rough-floor Z during later edits.
- Refresh only the two general scenes. See exports/kitchen_floor_xps.json and exports/kitchen_xps_cut_plan.csv / .svg. The kitchen shell/opening measurements, bathroom model and rough-floor sewer coordinates are unchanged by this build-up.

## Kitchen vertical coordination by yard-door aperture bottoms
- User measured bathroom yard-door rough aperture bottom75 mm above bathroom rough screed. Kitchen aperture bottom remains170 mm above kitchen rough screed. Bathroom aperture is the fixed reference; align the kitchen by rigid translation only. Do not align the rough floors to one another or change kitchen dimensions to force this condition.
- Bathroom rough-screed project Z remains-100 mm; common aperture-bottom project Z is-25 mm. Kitchen rough screed is now project Z=-195 mm,95 mm below bathroom rough screed. The applied kitchen translation from the former project Z0 frame was-195 mm. Plan coordinates and the earlier-200 mm yard translation are unchanged.
- Kitchen_CoordinationFrame.RoughScreedProjectZMm is authoritative. Use room_coordination.kitchen_z(room) at SI boundaries; heights in survey properties remain LOCAL offsets above kitchen rough screed. Updated kitchen shell, opening and sewer generators preserve this frame. Do not restore project Z0 or rerun historical one-time facade migrations.
- scripts/migrations/align_kitchen_door_levels.py moves all kitchen walls (including shared C/bathroom D), space, apertures, fillings, kitchen service marker and all furniture/source previews together. Shared wall identity, full height, thickness and X/Y planes remain unchanged. Bathroom/boiler equipment and services stay fixed. Source/view workflow still saves only the two general scenes.
- The newly measured bathroom bottom is recorded in Bathroom_ConstructionSurvey.WallAYardEntranceBottomAboveRoughScreedMm. Existing measured rough head2167 mm and designed head2187 mm remain fixed; corresponding derived aperture heights are2092 /2112 mm. The old bootstrap bathroom opening void has been synchronized to the already accepted designed jambs/head and the75 mm bottom, retaining its GlobalId. This does not select a threshold construction or door product size.
- See exports/kitchen_door_level_alignment.json. This is user-directed relative coordination from the aperture measurements, not an independently surveyed site elevation. Final kitchen floor build-up remains unknown.

## Kitchen wall material and thickness — confirmed gas concrete 200 mm
- User confirmed ALL kitchen walls A/B/C/D are 200 mm gas-concrete masonry, excluding external insulation. This supersedes the300 mm historical assumptions for A/B/D; shared C/bathroom D remains200 mm.
- Preserve measured inside faces, room side lengths, openings and floor sewer-outlet coordinates. Reduce only outward masonry extents. External insulation thickness/presence, finishes, gas-concrete density/strength, manufacturer and subtype remain unmeasured/unselected; do not invent extra layers.
- IFC Kitchen_WallConstruction and200 mm IfcMaterialLayerSet record this confirmation. scripts/generators/kitchen_wall_construction.py updates the material association and invokes the parameterized kitchen shell generator, then both general views. Opening void depth follows masonry thickness plus numerical cut allowances; window/door inside reference faces remain fixed.

## Kitchen rough opening survey
- User measured wall A rough openings, near jamb offsets from inside kitchen C: window1 offset750, width1556, height1304 mm; door offset3341, width953, height2077 mm; window2 offset5334, width1557, height1314 mm.
- User also measured window2 far jamb to D as1414 mm. The chain5334+1557+1414=8305 differs from wall A8306 by1 mm. Keep every observation; control current geometry from C offset5334 and width1557, deriving1415 to D. Do not silently overwrite the1414 measurement.
- User subsequently measured bottoms above ROUGH SCREED: window1 1025 mm, window2 1030 mm, door170 mm. Derived heads are2329,2344,2247 mm respectively. These supersede the900 mm illustrative sills and0 mm door bottom. Do not reference XPS or finished floor for these heights. Rough aperture heights are not window/door product dimensions; frame/leaf sizes and final threshold/floor design remain unselected.
- scripts/generators/kitchen_opening_survey.py updates the existing opening/filling GlobalIds, refreshes the kitchen shell, then both general house_scene_views. See exports/kitchen_opening_survey.json.

## Exact kitchen rough-shell survey
- User supplied clear ROUGH inside side lengths: A8306 mm, B8317 mm, C2996 mm, D2996 mm. Rough screed to rough ceiling is2884 mm. These supersede the historical8000x3000 room and2900 height. Keep kitchen_data.json as the historical bootstrap snapshot.
- Kitchen C is the same physical wall/GlobalId as bathroom D,200 mm thick: kitchen face X=-100 mm, bathroom face X=-300 mm stay fixed. Wall A is the common yard-facing continuation with bathroom A; retain separate product identities and the bathroom's local step.
- Four side lengths do not define angles. Current coordination keeps A perpendicular to fixed C and solves the other corner from the exact B and D lengths. Angles/diagonals remain unmeasured; do not describe the derived corner angle as surveyed. See Kitchen_ConstructionSurvey in IFC.
- Kitchen height datum is rough screed, not finished floor. Finish build-up and kitchen-to-bathroom rough-floor level difference remain unknown. Preserve existing local reference transforms without presenting them as surveyed levelling.
- scripts/generators/kitchen_rough_survey.py updates IFC walls/space and Blender shell views, with a dedicated Kitchen - rough survey scene. Opening sizes and bottom levels now follow the later Kitchen rough opening survey section and saved IFC properties. Furniture remains illustrative and has not been refitted to this shell; five nominal600 mm bays need coordination against2996 mm wall C.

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

## Kitchen variant 01
- Applies to branch kitchen/variant-01. This layout supersedes the historical kitchen module sequence above. Keep kitchen_data.json as the baseline survey and bootstrap snapshot.
- Center the 600 mm gas hob module lengthwise on the peninsula, with its axis 1000 mm from B, on the working side facing C.
- Wall C combines the refrigerator and an adjacent oven/microwave tower with three 600 mm base modules. Center the sink on the middle base module. Upper cabinet depth is 400 mm.
- The preview places the refrigerator and tower near A and the dishwasher in the base bay nearest the tower. Cabinet heights, exact appliance dimensions and service points are illustrative or pending.
