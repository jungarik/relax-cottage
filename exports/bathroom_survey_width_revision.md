# Corrected bathroom width survey

User measurements: C–D = **3877 mm at A** and **3953 mm at B**. D, the kitchen-side wall, is held fixed. Only boiler-side C changes: 2 mm inward at A, 4 mm outward at B.

The existing Blender rough-scene origin is retained, so D is still at X=3879 mm; C is now X=2 mm at A and X=-74 mm at B. Width is the difference between those planes, not the D coordinate alone. IFC D is X=-300 mm; C is X=-4177 mm at A and X=-4253 mm at B. The C wall and its boiler-door opening keep their GlobalIds; A/B wall ends meet the new C plane.

The 1438 mm countertop and C-side fittings follow C at B without changing dimensions, heights, socket engagement or slopes. Shower outside dimension remains 1260 mm from D. The toilet bay is now 1255 mm and the toilet axis 1887.5 mm from D. The original 1700 mm surveyed toilet floor outlet is retained; the target offset becomes 187.5 mm and still requires a selected toilet/adapter study.

The water tee branch is regenerated because its ends move different amounts. XPS floor coverage is refreshed against the new perimeter; no new service cuts are introduced. Final measurements and schema checks are recorded in the accompanying JSON.
