"""Raise the countertop assembly 15 mm for a 5 mm washer clearance and remove its supports per user request."""

# Resolve the project root and expose the four script packages to local imports.
from pathlib import Path as _KitchenPath
import sys as _KitchenSys
_KITCHEN_FILE = globals().get("__file__")
_KITCHEN_SEARCH = _KitchenPath(_KITCHEN_FILE).resolve().parents if _KITCHEN_FILE else (_KitchenPath.cwd(), *_KitchenPath.cwd().parents)
_KITCHEN_PROJECT_ROOT = next(p for p in _KITCHEN_SEARCH if (p / "models").is_dir() and (p / "scripts").is_dir())
if str(_KITCHEN_PROJECT_ROOT) not in _KitchenSys.path:
    _KitchenSys.path.insert(0, str(_KITCHEN_PROJECT_ROOT))
from scripts._bootstrap import configure_import_paths as _configure_kitchen_imports
_configure_kitchen_imports(_KITCHEN_PROJECT_ROOT)

from pathlib import Path
import importlib
import bpy
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.validate
import ifcopenshell.util.unit as ifc_unit
import numpy as np
from ifcopenshell.api import geometry, pset, root
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.placement import get_local_placement
from mathutils import Vector

RAISE_M = 0.015
RAISE_MM = 15
TARGET_GAP_MM = 5
WASHER_TOP_AFF_MM = 850
FINISHED_FLOOR_ABOVE_ROUGH_MM = 120
MOVE_GUIDS = {
    '1AdK5o3Mf6cQFjYvSnS_Fz': 'countertop',
    '1uQJpaxojCIQLdFQCUhKP2': 'countertop opening',
    '3JtC8qZLT8huU$5vlKl3vo': 'undermount basin',
    '1OKlsIS992JQirU0xG$yW_': 'countertop mixer',
    '2rqCC5AZT5Yu_whZT5ECb5': 'basin waste tailpiece',
}
SUPPORT_NAMES = {
    'Bathroom countertop support | front rail',
    'Bathroom countertop support | rear rail',
    'Bathroom countertop support | rear rail 2',
    'Bathroom countertop support | wall-side rail',
    'Bathroom countertop support | brick-side rail',
    'Bathroom countertop support | washer-side cross rail',
    'Bathroom countertop support | left cross rail',
    'Bathroom vanity end panel',
}
SUPPORT_GUIDS = {
    '2Mvm2X$MPNqgMjkePwojSH', '3lP5HrtZrJnvh7848kZi8d',
    '3i7m1I5LvM3QInfHJhSRWU', '1pYXAzuFHIsw$_VXVutmZ0',
    '154fdAWzPRIABN71tVO45L', '1I1tNwVSHVH9HECO8Ibvpo',
    '0QzccLq05GXO0PsQhex2A5', '3Da8wql7r6AO70Cs5$GFWa',
}

def _edit_pset(model, product, name, values):
    old = get_psets(product, should_inherit=False).get(name)
    group = model.by_id(old['id']) if old else pset.add_pset(model, product=product, name=name)
    pset.edit_pset(model, pset=group, properties=values)

def _bounds_z(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return min(p.z for p in pts), max(p.z for p in pts)

def _delete_object(obj):
    data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if data and data.users == 0:
        if isinstance(data, bpy.types.Mesh): bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Curve): bpy.data.curves.remove(data)

def apply(project):
    project = Path(project)
    path = project / 'models/house.ifc'
    model = ifcopenshell.open(str(path))
    slab = model.by_guid('1AdK5o3Mf6cQFjYvSnS_Fz')
    washer = model.by_guid('3wNZJ7KGn8PeNswo7CLDqm')
    basin = model.by_guid('3JtC8qZLT8huU$5vlKl3vo')
    assert slab and washer and basin
    slab_ps = get_psets(slab, should_inherit=False).get('Bathroom_AcrylicCountertop', {})
    washer_ps = get_psets(washer, should_inherit=False).get('Bathroom_WasherSpecification', {})
    if slab_ps.get('CountertopWasherClearanceRevision') == 'lift15mm_clearance5mm_supports_removed':
        raise RuntimeError('This coordination revision is already applied; refusing a second lift.')
    assert slab_ps.get('CurrentFrontOverhangBottomAboveRoughScreedMm') == 960, slab_ps
    assert washer_ps.get('WasherTopAboveRoughScreedMm') == 970, washer_ps
    assert slab_ps.get('TargetFrontOverhangBottomAboveRoughScreedMm') == 975, slab_ps

    # Align affected IFC bodies to their post-raise Bathroom source bounds in the project frame.
    # Matrices from get_local_placement use project units here; pass is_si=False after adding
    # a project-unit translation. The fixed target boxes are sourced from the coordinated
    # Blender objects, washer specification, basin cutout and the saved bathroom frame.
    target_min_m = {
        '1AdK5o3Mf6cQFjYvSnS_Fz': (-4.253, 1.273, .875),       # countertop
        '3wNZJ7KGn8PeNswo7CLDqm': (-4.247, 1.324, .020),       # washer envelope
        '1uQJpaxojCIQLdFQCUhKP2': (-3.501, 1.348, .892),       # basin cutout
        '3JtC8qZLT8huU$5vlKl3vo': (-3.516, 1.303, .715),       # undermount basin
        '1OKlsIS992JQirU0xG$yW_': (-3.275, 1.411, .805),       # countertop mixer
        '2rqCC5AZT5Yu_whZT5ECb5': (-3.171, 1.503, .8335),      # basin tailpiece
    }
    scale = ifc_unit.calculate_unit_scale(model)
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    for gid, label in MOVE_GUIDS.items():
        product = model.by_guid(gid)
        assert product and gid in target_min_m, (label, gid)
        shape = ifcopenshell.geom.create_shape(settings, product)
        vertices = np.asarray(shape.geometry.verts, dtype=float).reshape((-1, 3))
        delta_si = np.asarray(target_min_m[gid], dtype=float) - vertices.min(axis=0)
        matrix = get_local_placement(product.ObjectPlacement).copy()
        matrix[:3, 3] += delta_si / scale
        geometry.edit_object_placement(model, product=product, matrix=matrix,
                                       is_si=False, should_transform_children=False)
        updated = ifcopenshell.geom.create_shape(settings, product)
        updated_vertices = np.asarray(updated.geometry.verts, dtype=float).reshape((-1, 3))
        assert np.allclose(updated_vertices.min(axis=0), target_min_m[gid], atol=1e-6), label

    # Remove the complete modeled support assembly, preserving the slab and fixtures.
    supports = [p for p in model.by_type('IfcProduct')
                if (p.Name or '') in SUPPORT_NAMES or p.GlobalId in SUPPORT_GUIDS]
    removed = []
    for product in supports:
        removed.append((product.Name, product.GlobalId))
        root.remove_product(model, product=product)
    assert len(removed) == 8, removed

    new_bottom_rough = 960 + RAISE_MM
    new_bottom_aff = new_bottom_rough - FINISHED_FLOOR_ABOVE_ROUGH_MM
    new_top_aff = 870 + RAISE_MM
    clearance = new_bottom_aff - WASHER_TOP_AFF_MM
    assert clearance == TARGET_GAP_MM
    _edit_pset(model, slab, 'Bathroom_AcrylicCountertop', {
        'CountertopWasherClearanceRevision': 'lift15mm_clearance5mm_supports_removed',
        'ClearanceReferenceDatum': 'Lower face of front overhang; controlling underside datum across full countertop plane',
        'FinishedFloorAboveRoughScreedMm': FINISHED_FLOOR_ABOVE_ROUGH_MM,
        'WasherTopAboveRoughScreedMm': 970,
        'WasherTopAboveFinishedFloorMm': WASHER_TOP_AFF_MM,
        'CurrentFrontOverhangBottomAboveRoughScreedMm': new_bottom_rough,
        'CurrentFrontOverhangBottomAboveFinishedFloorMm': new_bottom_aff,
        'TargetFrontOverhangBottomAboveRoughScreedMm': new_bottom_rough,
        'TargetFrontOverhangBottomAboveFinishedFloorMm': new_bottom_aff,
        'CurrentClearanceToWasherMm': clearance,
        'TargetClearanceToWasherMm': TARGET_GAP_MM,
        'CountertopRaiseAppliedMm': RAISE_MM,
        'ClearanceCoordinationStatus': 'Target achieved; all countertop supports removed at user request',
        'CountertopSupportStatus': 'Removed from IFC and Blender at user request; support design not modeled',
        'TopAboveFinishedFloorMm': new_top_aff,
    })
    _edit_pset(model, washer, 'Bathroom_WasherSpecification', {
        'FinishedFloorAboveRoughScreedMm': FINISHED_FLOOR_ABOVE_ROUGH_MM,
        'WasherTopAboveRoughScreedMm': 970,
        'WasherTopAboveFinishedFloorMm': WASHER_TOP_AFF_MM,
        'CurrentFrontOverhangBottomAboveRoughScreedMm': new_bottom_rough,
        'CurrentFrontOverhangBottomAboveFinishedFloorMm': new_bottom_aff,
        'CurrentVerticalOverlapWithCountertopMm': 0,
        'VerticalOverlapWithCountertopMm': 0,
        'CurrentClearanceToCountertopMm': clearance,
        'TargetClearanceToCountertopMm': TARGET_GAP_MM,
        'RequiredCountertopRaiseMm': RAISE_MM,
        'CountertopRaiseAppliedMm': RAISE_MM,
        'PositionFitStatus': '5 mm clearance achieved to front-overhang underside datum; countertop raised 15 mm',
    })
    _edit_pset(model, basin, 'Bathroom_UndermountBasin', {
        'CountertopRaiseAppliedMm': RAISE_MM,
        'WasteCoordination': 'Basin and attached tailpiece raised 15 mm with countertop; downstream wall outlet remains unconnected pending coordination',
    })
    mixer = model.by_guid('1OKlsIS992JQirU0xG$yW_')
    _edit_pset(model, mixer, 'Bathroom_CountertopMixer', {'CountertopRaiseAppliedMm': RAISE_MM})

    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, log)
    if log.statements: raise RuntimeError('IFC validation failed: ' + str(log.statements[:5]))
    tmp = path.with_suffix('.ifc.tmp')
    model.write(str(tmp))
    check = ifcopenshell.open(str(tmp))
    log = ifcopenshell.validate.json_logger(); ifcopenshell.validate.validate(check, log)
    if log.statements:
        tmp.unlink(missing_ok=True)
        raise RuntimeError('Reopened IFC invalid: ' + str(log.statements[:5]))
    tmp.replace(path)

    # Move matching authoring-source objects; constrained scene views follow their sources.
    moved_objects = []
    for obj in list(bpy.data.objects):
        gid = obj.get('IFC GlobalId') or obj.get('IFC_GlobalId')
        if gid not in MOVE_GUIDS or obj.get('SceneViewSource') or obj.get('SceneViewRoot'):
            continue
        ancestor = obj.parent
        inherited = False
        while ancestor:
            if (ancestor.get('IFC GlobalId') or ancestor.get('IFC_GlobalId')) in MOVE_GUIDS:
                inherited = True; break
            ancestor = ancestor.parent
        if inherited: continue
        if obj.get('CountertopWasherClearanceLiftMm') == RAISE_MM: continue
        mw = obj.matrix_world.copy(); mw.translation.z += RAISE_M; obj.matrix_world = mw
        obj['CountertopWasherClearanceLiftMm'] = RAISE_MM
        moved_objects.append(obj.name)

    deleted_objects = []
    for obj in list(bpy.data.objects):
        gid = obj.get('IFC GlobalId') or obj.get('IFC_GlobalId')
        if gid in SUPPORT_GUIDS or obj.name in SUPPORT_NAMES or 'countertop support' in obj.name.lower():
            deleted_objects.append(obj.name); _delete_object(obj)
    for name in ('Bathroom countertop plywood support sources', 'Bathroom brick countertop support'):
        col = bpy.data.collections.get(name)
        if col and len(col.objects) == 0 and len(col.children) == 0:
            bpy.data.collections.remove(col)

    import house_scene_views
    importlib.reload(house_scene_views)
    scene_report = house_scene_views.build(project)
    counter_obj = bpy.data.objects.get('Bathroom countertop')
    washer_obj = bpy.data.objects.get('LG F0J5NN4W | washing machine')
    assert counter_obj and washer_obj
    cmin, cmax = _bounds_z(counter_obj); wmin, wmax = _bounds_z(washer_obj)
    clearance_blender_mm = round((cmin - wmax) * 1000, 3)
    assert clearance_blender_mm == TARGET_GAP_MM, (clearance_blender_mm, cmin, wmax)
    assert len(bpy.data.scenes) == 3, [s.name for s in bpy.data.scenes]
    remaining = [o.name for o in bpy.data.objects if 'countertop support' in o.name.lower() or o.name == 'Bathroom countertop end panel']
    assert not remaining, remaining
    return {'counter_raise_mm': RAISE_MM, 'front_overhang_bottom_rough_mm': new_bottom_rough,
            'front_overhang_bottom_AFF_mm': new_bottom_aff, 'countertop_top_AFF_mm': new_top_aff,
            'washer_top_AFF_mm': WASHER_TOP_AFF_MM, 'clearance_IFC_mm': clearance,
            'clearance_Blender_bbox_mm': clearance_blender_mm,
            'removed_IFC_support_products': removed, 'removed_Blender_support_objects': deleted_objects,
            'moved_authoring_objects': moved_objects, 'scenes': [s.name for s in bpy.data.scenes],
            'IFC_validation_errors': 0, 'scene_refresh': scene_report}
