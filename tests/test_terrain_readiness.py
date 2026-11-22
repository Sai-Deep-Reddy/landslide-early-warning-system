"""Artifact-readiness regressions; generated DEMs are synthetic test fixtures only."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.services.terrain_service import TerrainService


class TerrainReadinessTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="ts-terrain-readiness-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.npz = self.root / "test_dem.npz"
        self.manifest = self.root / "test_dem.manifest.json"
        self.elev = np.arange(144, dtype=np.int16).reshape(12, 12)
        self.left, self.top, self.res = 88.0, 27.5, 1 / 3600
        np.savez_compressed(self.npz, elev=self.elev, left=np.float64(self.left),
                            top=np.float64(self.top), res=np.float64(self.res))
        self.metadata = {
            "manifest_version": "1.0.0", "filename": self.npz.name,
            "file_sha256": hashlib.sha256(self.npz.read_bytes()).hexdigest(),
            "file_size_bytes": self.npz.stat().st_size, "format": "numpy_npz",
            "source_id": "TEST_SYNTHETIC_DEM", "source_url": "https://example.invalid/test-fixture",
            "license": "Synthetic test fixture", "retrieved_at": "2025-01-01T00:00:00Z",
            "provenance_status": "research_archive_unverified_source", "operational_eligible": False,
            "crs": "EPSG:4326", "horizontal_datum": "WGS84", "vertical_datum": "EGM96",
            "vertical_units": "m", "nodata": -32768, "pixel_reference": "corner",
            "transform_units": "degrees", "grid_dimensions": {"rows": 12, "cols": 12},
            "spatial_resolution": {"arcsec": 1.0, "degrees": self.res},
            "bounds": {"left": self.left, "top": self.top, "right": self.left + 12 * self.res,
                       "bottom": self.top - 12 * self.res, "res": self.res},
            "array_schema": {"elev": {"dtype": "int16", "min": 0, "max": 143}},
        }
        self.write_manifest()
        self.service = TerrainService(str(self.npz), str(self.manifest))

    def write_manifest(self):
        self.manifest.write_text(json.dumps(self.metadata), encoding="utf-8")

    def test_valid_artifacts_are_research_only_not_ready(self):
        result = self.service.get_validation_status()
        self.assertEqual(result["status"], "RESEARCH_ONLY")
        self.assertEqual(result["data_integrity_status"], "verified")
        self.assertEqual(result["metadata_validation_status"], "verified")
        self.assertEqual(result["source_provenance_status"], "research_archive_unverified_source")
        self.assertIs(result["operational_eligible"], False)
        self.assertIn("do not establish source authenticity", result["reason"])

    def test_missing_file_or_manifest_is_not_ready(self):
        for path in (self.npz, self.manifest):
            contents = path.read_bytes()
            path.unlink()
            result = self.service.get_validation_status()
            self.assertEqual(result["status"], "NOT_READY")
            self.assertIs(result["operational_eligible"], False)
            path.write_bytes(contents)

    def test_hash_mismatch_is_not_ready(self):
        self.metadata["file_sha256"] = "0" * 64
        self.write_manifest()
        result = self.service.get_validation_status()
        self.assertEqual(result["status"], "NOT_READY")
        self.assertEqual(result["data_integrity_status"], "failed")
        self.assertIn("SHA-256", result["reason"])

    def test_invalid_metadata_is_not_ready_even_when_hash_matches(self):
        self.metadata["crs"] = "EPSG:3857"
        self.write_manifest()
        result = self.service.get_validation_status()
        self.assertEqual(result["status"], "NOT_READY")
        self.assertEqual(result["data_integrity_status"], "verified")
        self.assertEqual(result["metadata_validation_status"], "failed")

    def test_invalid_array_structure_is_not_ready(self):
        np.savez_compressed(self.npz, not_elevation=np.zeros((12, 12)))
        self.metadata["file_sha256"] = hashlib.sha256(self.npz.read_bytes()).hexdigest()
        self.metadata["file_size_bytes"] = self.npz.stat().st_size
        self.write_manifest()
        self.assertEqual(self.service.get_validation_status()["status"], "NOT_READY")

    def test_bad_manifest_json_and_shape_are_not_ready(self):
        for text in ("invalid JSON", "[]", '{"filename": "test_dem.npz"}'):
            with self.subTest(text=text):
                self.manifest.write_text(text)
                self.assertEqual(self.service.get_validation_status()["status"], "NOT_READY")

    def test_unchanged_files_reuse_validation_report_but_recheck_content(self):
        original_load = TerrainService._load_and_validate
        calls = []
        def load(instance):
            calls.append(True)
            return original_load(instance)
        with patch.object(TerrainService, "_load_and_validate", load):
            self.assertEqual(self.service.get_validation_status()["status"], "RESEARCH_ONLY")
            self.assertEqual(self.service.get_validation_status()["status"], "RESEARCH_ONLY")
            self.assertEqual(len(calls), 1)
        report = self.service.get_validation_status()
        report["status"] = "READY"
        self.assertEqual(self.service.get_validation_status()["status"], "RESEARCH_ONLY")

    def test_manifest_change_invalidates_readiness_cache(self):
        self.assertEqual(self.service.get_validation_status()["status"], "RESEARCH_ONLY")
        self.metadata["crs"] = "EPSG:3857"
        self.write_manifest()
        self.assertEqual(self.service.get_validation_status()["status"], "NOT_READY")
        self.metadata["crs"] = "EPSG:4326"
        self.write_manifest()
        self.assertEqual(self.service.get_validation_status()["status"], "RESEARCH_ONLY")

    def test_array_change_and_deletion_invalidate_readiness(self):
        self.assertEqual(self.service.get_validation_status()["status"], "RESEARCH_ONLY")
        original = self.npz.read_bytes()
        # Same size, different bytes: validation must not rely on existence/size alone.
        changed = bytearray(original)
        changed[-1] ^= 1
        self.npz.write_bytes(changed)
        self.assertEqual(self.service.get_validation_status()["status"], "NOT_READY")
        self.npz.unlink()
        self.assertEqual(self.service.get_validation_status()["status"], "NOT_READY")

    def test_readiness_does_not_change_loaded_calculation_arrays(self):
        self.service._load_and_validate()
        original = self.service._data
        self.assertIsNotNone(original)
        self.service.get_validation_status()
        self.assertIs(self.service._data, original)
        np.testing.assert_array_equal(self.service._data["elev"], self.elev)

    def test_unexpected_validation_error_is_not_ready(self):
        with patch.object(TerrainService, "_load_and_validate", side_effect=OSError("test failure")):
            result = self.service.get_validation_status()
        self.assertEqual(result["status"], "NOT_READY")
        self.assertFalse(result["operational_eligible"])

    def test_changes_during_validation_do_not_publish_valid_status(self):
        original_digest = TerrainService._calculate_file_sha256
        def changed_during_hash(path):
            digest = original_digest(path)
            self.manifest.write_text(self.manifest.read_text() + " ")
            return digest
        with patch.object(TerrainService, "_calculate_file_sha256", side_effect=changed_during_hash):
            result = self.service.get_validation_status()
        self.assertEqual(result["status"], "NOT_READY")
        self.assertIn("changed during validation", result["reason"])


if __name__ == "__main__":
    unittest.main()
