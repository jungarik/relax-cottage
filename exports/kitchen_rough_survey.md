# Kitchen rough-shell survey

| Measurement | mm |
|---|---:|
| A, rough inside length | 8306 |
| B, rough inside length | 8317 |
| C, rough inside length | 2996 |
| D, rough inside length | 2996 |
| Rough screed to rough ceiling | 2884 |

Kitchen C is bathroom D: one retained IFC wall, 200 mm thick. Both faces stay at their accepted coordinates (kitchen X=-100 mm, bathroom X=-300 mm). The kitchen A wall continues along the same yard-facing run as bathroom A. Separate wall GlobalIds and the bathroom's local step are retained.

Subsequent material survey confirms **all four kitchen walls A/B/C/D are200 mm gas-concrete masonry, excluding external insulation**. The outside masonry extents of A/B/D were reduced from the historical300 mm assumption; inside dimensions and opening/outlet coordinates are unchanged. See kitchen_wall_construction.md. Insulation/finish thicknesses and block grade remain unselected.

The four side lengths are exact in the generated model. Angles and diagonals are unknown. To coordinate the plan, A is assumed perpendicular to fixed C, and the far B/D corner is solved as the intersection of circles with radii8317 and2996 mm. This assumption is labelled in IFC and the dedicated Blender scene **Kitchen - rough survey**; it is not an angle survey.

Kitchen local rough-screed datum is Z=0. The relative rough-floor level between kitchen and bathroom and the future kitchen floor build-up are unmeasured. Existing transforms are retained; no new cross-room level relationship is asserted.

Opening sizes, offsets and bottom elevations have subsequently been surveyed; see kitchen_opening_survey.md and the IFC Kitchen_RoughOpeningSurvey records. They are anchored to the kitchen C face and rough-screed datum. Existing furniture/equipment is retained as illustrative design, not resized or certified to fit the corrected shell. The nominal3000 mm row requires coordination against the measured2996 mm C wall.

IFC4 schema, original product GlobalIds and the unchanged bathroom requirements are checked by the generator. The JSON contains exact derived coordinates and length checks.
