# Bathroom

> Project-specific requirements and implementation notes moved out of `AGENTS.md`. Distinguish confirmed, proposed, illustrative, unknown, and superseded details. Cross-file conflicts are tracked in `CONFLICTS.md`.

## Bathroom tile set-out and floor build-up
- Use 3 mm tile joints for the model set-out. Keep the bathroom finished tile top 120 mm above rough screed. The saved build-up is 50 mm XPS, 62 mm combined screed/adhesive reserve and 8 mm floor tile. Keep the adhesive/screed split unselected.
- Keep the same tile pieces linked to both scenes. The schematic tile layout is a toggleable contour collection. The CSV is a preliminary cutting inventory.

## Cancelled wall C vanity shift
- User explicitly cancelled the front pier beside wall C and its 92 mm coordination shift. The pier, its coverings and its IFC records have been deleted. The vanity and WC positions, previous WC boxing width and previous floor-support footprints were restored. Do not rerun bathroom_vanity_column.py or bathroom_vanity_column_restore.py.

## Bathroom countertop supports removed by user request
- On 2026-11-30 the user requested raising the countertop 15 mm and removing its supports for now. The seven countertop plywood rails and the vanity end panel were deleted from the IFC and Blender sources/views. No replacement support or brick/plywood support is currently modeled.
- Keep the controlling front-overhang underside at 855 mm above finished floor (975 mm above rough screed), the washer top at 850 mm AFF, and the verified 5 mm vertical clearance. Preserve this clearance datum and do not run `bathroom_concrete_countertop.py` or another support generator unless the user explicitly requests a new support design.
- Countertop, undermount basin, countertop mixer, basin cutout and basin tailpiece were coordinated upward 15 mm. The downstream basin waste outlet remains an independent fixed item; retain its existing open/unconfirmed connection status.

## Brick support bears directly under the plywood frame
- Brick support rises from local rough-screed Z0 to Z960 mm, meeting the plywood frame underside. Keep seven 120 mm brick courses and eight proposed 15 mm mortar beds. The separate 20 mm packer was explicitly deleted from the IFC and both scenes; do not recreate it.

## Brick side support meets rough wall B
- Remove the former20 mm furniture finish setback: brick support reaches bathroom rough wall B at local Y2139 mm, giving620 mm support depth. Preserve the600 mm countertop depth. Schematic concrete countertop faces must be shaded grey, while context remains wire.

## Bathroom brick countertop support — confirmed rough-floor base
- User explicitly confirmed the brick side support starts at the ROUGH SCREED, local Z0, not finished floor +120 mm. Do not ask this again or revert it.
- Brick250x120x65 mm on edge gives65 mm wall thickness and120 mm course height. Current support65x620x960 mm includes proposed15 mm horizontal beds,10 mm vertical joints, seven courses /21 brick pieces. Mortar and structural design remain unselected.
- User later confirmed that the bathroom's 50 mm XPS layer continues beneath the planned 65x620 mm countertop support. Coordinate the future support base at the XPS top (50 mm above rough screed); no physical support product is currently in the IFC, and bearing capacity/final support geometry remain unverified. The concrete countertop is50 mm thick with top870 mm AFF.
- scripts/generators/bathroom_brick_support_base.py corrects the existing support; do not rerun the one-time countertop migration. Refresh only the two general scenes.

## Yard-facing A alignment and bathroom wall A insulation omission
- User selected an exact kitchen translation of200 mm toward the yard (project -Y). Kitchen local A inside plane is now Y=-200 mm; its uninsulated200 mm wall has outside plane Y=-400 mm. Kitchen side lengths, aperture sizes/elevations, furniture offsets and sewer-outlet offsets are unchanged.
- User clarified bathroom A consists of200 mm wall plus100 mm external insulation; omit the100 mm insulation from current geometry, retaining the reported100 mm in properties. Masonry material is not newly selected by this clarification. Floor XPS and door-reveal insulation remain unchanged.
- The prior bootstrap IFC A wall and detailed bathroom preview used inconsistent plan references. Align the measured near-A/door-side face at the kitchen joint: local bathroom Y46 mm maps to project Y=-200 mm, outside Y=-400 mm. The established46 mm A step remains; its far segment is stepped accordingly. Do not silently flatten it.
- Bathroom local-to-project frame is now[-4179,-246,-100] mm. Bathroom/boiler project-frame correction from the former frame is-107 mm Y; this coordinates the shared wall/door while retaining local survey dimensions and Z datums. Boiler dimensions remain provisional as before. See exports/yard_facade_alignment.json.
- Use scripts/validations/room_coordination.py for transforms. Kitchen_CoordinationFrame and Bathroom_CoordinationFrame in IFC are authoritative. Do not rerun the one-time scripts/migrations/align_yard_facade.py migration or restore obsolete fixed-.139 m bathroom offsets. Kitchen and active water/drainage/box generators have been updated to read the saved frame. Continue saving only the two general scenes.

## Bathroom wall D thickness — 200 mm
- User set bathroom D / shared kitchen C total wall thickness to 200 mm. Keep the bathroom inside plane fixed at project X=-300 mm and local rough-scene X=3879 mm. Kitchen-facing plane moves from X=0 to X=-100 mm.
- Retain shared wall GlobalId 1Z3CAslOrLfwvfSX$Qq7xa and its full 2900 mm modeled height; bathroom-local scenes show a ceiling-clipped presentation only. Bathroom clear widths remain 3877 / 3953 mm, and bathroom equipment, electrical markers and service coordinates remain unchanged.
- scripts/generators/bathroom_wall_d_thickness.py updates the IFC profile and Blender views. Total thickness is confirmed; material/layer specifications remain unselected. See exports/bathroom_wall_d_thickness.json.

## Corrected bathroom survey widths — C moves, D fixed
- User corrected rough internal C–D widths to 3877 mm at A and 3953 mm at B. Supersede earlier 3879 / 3949 measurements.
- Keep kitchen-side D fixed. Existing rough-scene D coordinate stays X=3879 mm; C becomes X=2 mm at A and X=-74 mm at B. This fixed scene origin is not a room width. IFC D remains X=-300 mm; measured C inside faces are X=-4177 at A and X=-4253 at B.
- The C-side countertop assembly follows C by -4 mm at B. Countertop remains 1438 mm, shower outside face remains 1260 mm from D; toilet bay becomes 1255 mm and its centre 1887.5 mm from D. Existing toilet floor waste stays surveyed at 1700 mm from D (target lateral offset 187.5 mm).
- scripts/migrations/bathroom_survey_width_revision.py applies this migration; Bathroom_SurveySceneFrame preserves the fixed datum. Do not rerun the historical bathroom_layout_finalize.py against the later survey.

## Bathroom layout revision — 1400 mm countertop modules / 1260 mm shower outside
- User restored countertop modules to 600 mm washer + 800 mm vanity, plus the retained 38 mm floor-reaching side support: total 1438 mm. Preserve the current 870 mm countertop top and other unrelated heights.
- Basin, mixer and mirror axes are 1000 mm from boiler-side bathroom wall C. Basin hot/cold candidates shift to 1200 / 1350 mm from C; retain their 150 mm spacing, heights, straight descents and toilet cold tee.
- User clarified 1260 mm is measured from kitchen-side bathroom wall D to the toilet-facing outside face of the shower partition, NOT its projection from B. Retain 100 mm partition thickness and 900 mm projection; rough shower clear width is 1160 mm.
- In the measured rough-layout frame at wall B: 3949 - 1438 - 1260 = 1251 mm clear toilet bay. Toilet centre is 1885.5 mm from D. Existing surveyed toilet waste remains 1700 mm from D; new connection has a 185.5 mm lateral offset requiring an actual fitting/toilet study. Do not overwrite survey properties or claim a direct installed connection.
- Hygiene/regular shower outlet pairs remain halfway along the 900 mm partition, 450 mm from B, on their respective faces; move their fittings, pipes and shared chases with the partition. Preserve hot-right viewing conventions.
- scripts/migrations/bathroom_layout_revision.py is the migration. Historical coordinated project envelope is 4000 mm wide while measured wall-B width is 3949 mm; measured rough-layout checks are explicit. Do not present the historical envelope as a measured installation drawing.

## Bathroom wall A storage deferred
- User withdrew the wall A tall-storage study. Storage geometry and requirements were removed from the current IFC and Blender scene; no wall A storage is currently selected. Prior concept remains in Git history only.

## Bathroom wall tile offset from rough walls
- Keep the visible face of 600x600 mm bathroom wall tiles 25 mm into the room from the measured rough wall face. With an 8 mm tile, keep a 17 mm geometric setback behind it; do not assign a backing material unless the user selects it.
- Keep the visible face of 300x300 mm wall tiles at the existing 20 mm setback (8 mm tile plus 12 mm combined adhesive/plaster reserve on wall B). Do not move or alter the floor-tile set-out; the finished floor stays 120 mm above rough screed.
- Apply the wall rules to rough walls A, B, boiler-side and kitchen-side surfaces, and shower-partition faces/end according to the tile size used at each location. Do not shift the shower curb, countertop edges, or WC boxing under this rough-wall rule.
- Regenerate the bathroom tile layout and IFC coverings together, then verify each tile face offset against its rough-wall face. Record nominal size and setback per covering.
- Preserve 3 mm tile joints visibly in Blender with dark grout backing surfaces just behind each tile face; regenerate these display surfaces and their scene copies with the tile layout. The grout backing is a visual preview, not an IFC grout product.
- After any tile geometry change, rebuild the linked schematic contour curves from current source tiles; use dark, approximately 3 mm display strokes so joints remain legible at room-view scale.

## Bathroom room and fixture requirements (migrated from the former BIM workflow section)
- The bathroom has its own entrance from the yard on its yard-facing wall A. The opening is 900 x 2100 mm at zero offset from the right inside corner beside kitchen wall C, viewed from the yard. Swing remains unknown.
- Bathroom clear dimensions are 2000 mm along C and 4000 mm away from C, with a sloped ceiling, 2700 mm at A and 2200 mm at B. The finished floor is 20 mm above the kitchen floor and the exterior walls are 300 mm thick. The bathroom starts at Y=0 and shares existing kitchen wall C. The coordinated geometry is in house.ifc.
- Center the toilet along wall B between the toilet-facing shower partition face and the outer face of the countertop support panel. Countertop depth is 600 mm and its top is 900 mm above the bathroom finished floor. Actual toilet dimensions remain unknown. Bathroom countertop thickness is 38 mm, giving 862 mm to its underside.
- Under the bathroom countertop provide a 600 mm washer bay and an 800 mm sink cabinet. A mirror runs along the full countertop length on wall B. Mirror height/level remains open; preview choices are illustrative.
- Bathroom countertop spans the 600 mm washer and 800 mm sink cabinet, plus a floor-reaching support panel at the exposed washer end. Fit the countertop and mirror flush to bathroom end wall C. Derive the toilet-to-panel gap from the selected toilet width and panel thickness. Mirror length follows countertop. Panel thickness is unknown; preview uses 18 mm.
- Floor-level bathroom shower: 100 mm partition, 900 mm projection from wall B and a top following the sloped ceiling from 2200 mm at B to 2425 mm at its free end. Its shower-facing face is 1200 mm from the bathroom face of the shared kitchen wall C, giving a 1200 mm clear shower width. Drain and floor build-up remain unspecified.
- Bathroom vessel basin: 600 mm wide, 400 mm deep and 150 mm high, centered on the sink cabinet and seated on the countertop. The bowl shape is illustrative until a model is selected.
- Partition fittings: GROHE Grohtherm 800 for hygiene spray on the toilet side and regular shower on the opposite side. Preview uses article 34558000 and illustrative mounting heights of 700 and 1100 mm above bathroom finished floor. Final article, spray heads, heights and plumbing connections remain to be confirmed.
- Shower curb was removed from the IFC by explicit user request on 2026-12-06. Keep the shower partition free end without a curb; waterproofing and floor-seal details at the opening remain to be designed.
- Bathroom ceiling slopes linearly from 2700 mm at A to 2200 mm at B across the 2000 mm clear depth along Y. Fit the exterior side wall and shower partition to the ceiling plane. Retain the full shared kitchen wall C.
- Bathroom toilet requires a cistern. Show a visible rear cistern in the Blender preview with illustrative dimensions until a model is selected.
- Boiler room is planned on the bathroom C side and will supply hot and cold water. See boiler_room_data.json for survey input. The bathroom-to-boiler door is through the shared wall (bathroom C / boiler room D), 800 x 2000 mm, offset 500 mm along +Y from inside wall A to the near opening edge. Existing sewer location and elevations await field measurements.
- Boiler room clear plan is 4000 x 2000 mm, same floor level as the bathroom, with the same ceiling slope from 2700 mm at A to 2200 mm at B. Exterior walls use 300 mm, assumed to match the bathroom.
- Bathroom basin mixer is a countertop-mounted GROHE BauLoop New XL, reference article 23764001, behind the vessel basin on its centerline. Preview uses a 50 mm wall B offset. Final mounting and drill coordinates remain open.
- Bathroom services: three outlets centered above the washer bay between countertop and mirror; final mounting and electrical design pending. Radiator 600 x 100 x 500 mm near the entrance, on the bathroom face of shared kitchen wall C. Its near edge is 200 mm from the inside plane of yard entrance wall A. Final mounting height remains open; preview floor clearance is 100 mm.
- Bathroom radiator rear face is 30 mm clear of the shared wall. With its 100 mm body depth the front projects 130 mm into the room.
