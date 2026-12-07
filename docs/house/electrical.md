# Electrical

> Project-specific requirements and implementation notes moved out of `AGENTS.md`. Distinguish confirmed, proposed, illustrative, unknown, and superseded details. Cross-file conflicts are tracked in `CONFLICTS.md`.

## Bathroom wall B electrical routing below the ring beam
- User requires electrical wiring along bathroom wall B to run immediately below the underside of the ring beam. The surveyed 170 mm beam has its top at the rough ceiling, so its underside is approximately 2201–2219 mm above rough screed. Check the local underside along the actual run and keep the full chase envelope below it. Keep the 170 mm ring beam intact. Apply this to routing on wall B.

## Boiler-room lighting switch backbox on bathroom wall C
- User requested a backbox on the bathroom inside face of C: centre 470 mm from A and 1015 mm above rough screed (NOT XPS), controlling boiler-room lighting.
- A single vertical proposed chase connects its top to existing JB2 at the same 470 mm axis and 2360 mm rough-screed height. Centre separation is 1345 mm. JB2 physical dimensions remain unknown; chase currently reaches its measured centre.
- scripts/generators/bathroom_boiler_light_backbox.py preserves IFC identities and the JB2 connection requirement. Backbox Ø68 x45 mm and chase25x25 mm are illustrative candidate envelopes matching prior electrical studies, not selected hardware or structural specifications. Source wall remains uncut; no cable/circuit type is selected.

## Existing electrical junction boxes on bathroom wall C
- User reported two existing distribution/junction boxes on the bathroom inside face of boiler-side wall C, for use in subsequent electrical design. Record as IfcJunctionBox and retain their GlobalIds.
- Both are at 2360 mm above TOP OF ROUGH SCREED, explicitly not above XPS. Offsets from the inside A plane along +Y are 220 and 470 mm. Distances are interpreted as centres; this interpretation is recorded separately from the supplied measurements.
- Physical box shape, width, height, depth, circuits and cable connections are unknown. Blender/IFC show 60 mm circle-and-cross POSITION SYMBOLS only, not assumed box sizes. No new chases or electrical routes are assigned.
- scripts/generators/bathroom_wall_c_junction_boxes.py derives the face from the current 3877/3953 survey and fixed D frame. See exports/bathroom_wall_c_junction_boxes.json.

## Entrance control backboxes and Ukrainian positioning basis
- User requests3 backboxes near the bathroom entrance on bathroom wallD/shared kitchen wallC:light switch, fan switch, underfloor-heating controller. The user clarified the BATHROOM INSIDE face of this shared wall. Do not place this block on the kitchen face. Exact offsets and selected box/device dimensions remain unset.
- Preserve existing confirmed900mm centre height referenced to bathroom finished floor. The height reference remains bathroom finished floor. Exact jamb/trim offset, frame arrangement, backbox diameter/depth/pitch and thermostat remain unselected.
- Use current DBN V.2.5-23:2025 (7.72,7.67,14.12 and informative appendixE) and DBN V.2.5-24:2012 (13.17–13.24,12.20) as researched in exports/entrance_controls_norms.md. Verify device instructions and wet zones where applicable. A100–300mm door-adjacent wiring zone is not a universal box-centre offset; typical71mm pitch must not be claimed as a DBN requirement.
- Outside-room thermostat placement requires appropriate remote sensing; its kitchen air sensor must not be treated as the bathroom air sensor. Thermostat/frame compatibility and structural recesses require the selected hardware. IFC Bathroom_EntranceControls and Bathroom_EntranceControlsNormativeBasis hold the requirements; script update_entrance_controls_requirements.py is the migration.

## Entrance control marks at reveal insulation
- User requests 50 mm clearance from the door reveal XPS. Current schematic interpretation is edge-to-edge along the wall: XPS max-Y edge to nearest backbox circle/block edge, not to its centre. Preserve this requirement in Bathroom_EntranceControls.
- scripts/generators/bathroom_entrance_controls.py creates three surface marks on bathroom inside wall D at 900 mm above bathroom finished floor. The 68 mm circles and 71 mm pitch are explicitly illustrative until a compatible device series is selected. Recompute centres if selected dimensions differ while retaining the 50 mm edge clearance.
- Preserve reveal/floor insulation; do not cut final recesses from illustrative circles. Marks use normal depth occlusion, without show-in-front or X-ray. See exports/entrance_control_marks.md. electrical.py delegates to this current generator rather than restoring the superseded entrance preview.

- Entrance electrical study, superseding the earlier three-tail layout: one vertical chase from the CENTRAL backbox to the existing sloping ceiling. Match the countertop socket study: hollow box envelopes Ø68 x 45 mm, 71 mm pitch and chase 25 x 25 mm, all proposed dimensions until products are selected. Remove the former side upper tails. In addition to the central rise, user confirmed a separate floor-heating descent from thermostat backbox3 to the finished-floor plane (120 mm above rough screed in current floor build-up), not to rough screed. Keep the same proposed25x25mm envelope. Preserve 900 mm AFF and 50 mm reveal-XPS edge clearance. IFC EntranceControlChaseProposal records the ceiling reference and the single central route. Source walls and insulation remain uncut.
