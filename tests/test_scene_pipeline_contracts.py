"""Focused regression fixtures for the deterministic Blender scene pipeline."""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from scripts.validations.scene_pipeline_contracts import (
    audit_scene_representations,
    plan_source_availability,
    project_world_to_target,
    require_si_metre_units,
    validate_manifest_identity,
)
from scripts.validations.atomic_file_transaction import restore_files, snapshot_files


class ScenePipelineContractFixtures(unittest.TestCase):
    def setUp(self):
        self.decisions = {"gid-active": {"disposition": "include", "reason": "fixture"}}

    def test_duplicate_source_representation_fails(self):
        records = [
            {"product_id": "gid-active", "source_key": "ifc:gid-active:part:a",
             "visible": True, "name": "copy A"},
            {"product_id": "gid-active", "source_key": "ifc:gid-active:part:a",
             "visible": True, "name": "copy A duplicate"},
        ]
        report = audit_scene_representations(self.decisions, records)
        self.assertTrue(any(row["kind"] == "duplicate_representation" for row in report["errors"]))

    def test_distinct_parts_of_same_ifc_product_are_allowed(self):
        records = [
            {"product_id": "gid-active", "source_key": "part:a", "geometry_transform_key": "shape-a",
             "visible": True},
            {"product_id": "gid-active", "source_key": "part:b", "geometry_transform_key": "shape-b",
             "visible": True},
        ]
        report = audit_scene_representations(self.decisions, records)
        self.assertEqual([], report["errors"])

    def test_identical_geometry_and_transform_fails_even_with_different_keys(self):
        records = [
            {"product_id": "gid-active", "source_key": "part:a", "geometry_transform_key": "same-shape-transform",
             "visible": True},
            {"product_id": "gid-active", "source_key": "part:b", "geometry_transform_key": "same-shape-transform",
             "visible": True},
        ]
        report = audit_scene_representations(self.decisions, records)
        self.assertTrue(any(row["kind"] == "duplicate_representation" for row in report["errors"]))

    def test_removed_ifc_product_is_reported_as_stale(self):
        report = audit_scene_representations(self.decisions, [
            {"product_id": "gid-removed", "source_key": "ifc:gid-removed", "visible": True,
             "name": "retired view"}
        ])
        self.assertIn("gid-removed", report["unexpected_global_ids"])
        self.assertTrue(any(row["kind"] == "stale_or_unclassified_product" for row in report["errors"]))

    def test_retired_product_cannot_remain_in_active_view(self):
        report = audit_scene_representations(self.decisions, [
            {"product_id": "gid-active", "source_key": "ifc:gid-active", "visible": False,
             "retired": True, "name": "superseded display"}
        ])
        self.assertTrue(any(row["kind"] == "retired_product_in_view" for row in report["errors"]))

    def test_hidden_duplicate_requires_explicit_reason(self):
        records = [
            {"product_id": "gid-active", "source_key": "ifc:part", "geometry_transform_key": "same",
             "visible": True},
            {"product_id": "gid-active", "source_key": "ifc:part", "geometry_transform_key": "same",
             "visible": False, "intentional_duplicate_reason": "preserved hidden split-part authoring copy"},
        ]
        report = audit_scene_representations(self.decisions, records)
        self.assertEqual([], report["errors"])

    def test_missing_source_and_missing_ifc_geometry_is_blocked(self):
        plan = plan_source_availability(self.decisions, [], [], [])
        self.assertEqual(["gid-active"], plan["missing_source_global_ids"])

    def test_stale_manifest_hash_is_blocked(self):
        manifest = {"inputs": {"ifc_sha256": "old"}, "ifc_product_count": 1,
                    "scenes": [{"scene": "fixture", "scene_product_dispositions": [
                        {"ifc_global_id": "gid-active"}]}]}
        with self.assertRaisesRegex(ValueError, "hash is stale"):
            validate_manifest_identity(manifest, "current", {"gid-active"})

    def test_manifest_duplicate_product_row_is_blocked(self):
        manifest = {"inputs": {"ifc_sha256": "current"}, "ifc_product_count": 1,
                    "scenes": [{"scene": "fixture", "scene_product_dispositions": [
                        {"ifc_global_id": "gid-active"}, {"ifc_global_id": "gid-active"}]}]}
        with self.assertRaisesRegex(ValueError, "duplicate product rows"):
            validate_manifest_identity(manifest, "current", {"gid-active"})

    def test_room_frame_conversion_uses_si_metres(self):
        target_to_project = (
            (1, 0, 0, -4.177),
            (0, 1, 0, -0.246),
            (0, 0, 1, -0.100),
            (0, 0, 0, 1),
        )
        local = project_world_to_target([(-4.253, -0.246, -0.100)], target_to_project)
        self.assertAlmostEqual(-0.076, local[0][0], places=9)
        self.assertAlmostEqual(0.0, local[0][1], places=9)
        self.assertAlmostEqual(0.0, local[0][2], places=9)

    def test_geometry_adapter_rejects_ambiguous_units(self):
        with self.assertRaisesRegex(ValueError, "SI metres"):
            require_si_metre_units("millimetre", "metre")

    def test_failed_output_promotion_restores_files_and_removes_new_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            existing = root / "scene.blend"
            new_report = root / "build.json"
            existing.write_bytes(b"previous-scene")
            snapshot = snapshot_files([existing, new_report])
            existing.write_bytes(b"partial-scene")
            new_report.write_text("partial", encoding="utf-8")
            restore_files(snapshot)
            self.assertEqual(b"previous-scene", existing.read_bytes())
            self.assertFalse(new_report.exists())


if __name__ == "__main__":
    unittest.main()
