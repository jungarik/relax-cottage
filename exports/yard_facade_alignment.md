# Yard facade A — coordinated kitchen/bathroom joint

User-confirmed updates:

- Kitchen translated200 mm toward the yard (project -Y).
- Bathroom A masonry is200 mm; the reported100 mm external insulation is omitted from current geometry.
- Kitchen A and bathroom A outside faces coincide at the shared joint: **project Y=-400 mm**. Their inside faces there are Y=-200 mm.

The existing46 mm local bathroom A step is retained. This is alignment at the kitchen joint, not a silent flattening of the earlier surveyed stepped wall. Floor XPS and20 mm entrance-reveal insulation are retained.

The old bootstrap bathroom A representation and detailed rough scene had inconsistent plan references. The corrected bathroom transform is[-4179,-246,-100] mm, so the detailed door-side A plane at local Y46 maps to project Y=-200. Bathroom and boiler project coordinates are corrected by-107 mm Y relative to the former coordinated frame; the kitchen's requested translation is exactly-200 mm Y. This is room coordination, not a new surveyed site location or cross-room floor-level measurement.

Local bathroom measurements, kitchen side lengths, window/door dimensions and bottom levels, service offsets, pipe engagement, floor-collar Z clearances and product GlobalIds are retained. The bathroom's IFC space footprint now follows its saved measured stepped outline instead of the historical bootstrap rectangle. Z levels are unchanged.

Both saved Blender scenes are refreshed. The furniture scene keeps ceiling surfaces out of the cutaway so the furniture remains visible. The JSON contains geometry and coordinate checks.
