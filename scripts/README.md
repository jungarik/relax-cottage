# Script layout

- generators/ contains reusable geometry and IFC/model authoring operations. A generator may update the authoritative IFC and corresponding Blender source objects.
- views/ contains saved-scene refresh, display rules, presentation proxies, and derived drawings. The approved saved scene set is exactly 01 House - schematic and 02 House - furniture. Do not regenerate a deleted third scene.
- migrations/ contains one-time or historical model transitions. Never run this folder as a batch; inspect a migration's preconditions and the current IFC state before invoking it. migrations/archive/ holds frozen .before_* snapshots.
- validations/ is intended for read-only checks and pure calculations. It must not mutate IFC/Blender state or save model files. The current legacy tree has several IFC-writing geometry/audit helpers here; keep their behavior unchanged for now, but split or reclassify them when their callers are migrated to the runner.

The active modules configure cross-folder imports through _bootstrap.py. Treat generators as parameterized source definitions. The model proposes a change to those definitions; a deterministic runner performs the build, validates IFC and geometry, and refreshes the two approved scenes only after validation passes. Do not edit generated view geometry as an authoring source. A repeatable result depends on identical IFC input, parameterized sources, manifest, assets, script versions, and tool versions.
