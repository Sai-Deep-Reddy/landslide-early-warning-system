"""Pure tests for exact threshold resolution and registry citation values."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.threshold_contracts import (
    AmbiguousThresholdAlias,
    THRESHOLD_ALIASES,
    UnknownThresholdId,
    intensity_to_mm_per_hour,
    recorded_citation,
    resolve_threshold_id,
)
from app.services.threshold_monitor import threshold_monitor


class ThresholdContractsTests(unittest.TestCase):
    def test_exact_id_for_every_registry_entry(self):
        entries = threshold_monitor.list_thresholds()
        self.assertTrue(entries)
        for entry in entries:
            with self.subTest(equation_id=entry.threshold_id):
                self.assertEqual(resolve_threshold_id(entry.threshold_id, threshold_monitor), entry.threshold_id)

    def test_harilal_gangtok_does_not_select_monga(self):
        self.assertEqual(
            resolve_threshold_id("harilal2019_gangtok_local", threshold_monitor),
            "harilal2019_gangtok_local",
        )

    def test_exact_id_precedes_conflicting_alias(self):
        identifier = "harilal2019_gangtok_local"
        with patch.dict(THRESHOLD_ALIASES, {identifier: ("monga2026_gangtok_at_site",)}):
            self.assertEqual(resolve_threshold_id(identifier, threshold_monitor), identifier)

    def test_unknown_and_incorrect_ids_do_not_match_substrings(self):
        for identifier in ("", "unregistered-gangtok", "monga2026_gangtok_at_site_typo", "invalid-neh"):
            with self.subTest(identifier=identifier), self.assertRaises(UnknownThresholdId):
                resolve_threshold_id(identifier, threshold_monitor)

    def test_ambiguous_and_explicit_aliases(self):
        for identifier in ("gangtok", "kalimpong", "regional"):
            with self.subTest(identifier=identifier), self.assertRaises(AmbiguousThresholdAlias):
                resolve_threshold_id(identifier, threshold_monitor)
        self.assertEqual(resolve_threshold_id("neh", threshold_monitor), "monga2026_neh_regional")
        with self.assertRaises(UnknownThresholdId):
            resolve_threshold_id("broken", threshold_monitor, {"broken": ("not_registered",)})

    def test_intensity_conversion_for_both_supported_native_units(self):
        self.assertAlmostEqual(intensity_to_mm_per_hour(48.0, "mm/day"), 2.0)
        self.assertAlmostEqual(intensity_to_mm_per_hour(2.0, "mm/h"), 2.0)
        with self.assertRaises(ValueError):
            intensity_to_mm_per_hour(2.0, "unknown")

    def test_harilal_registry_native_intensities_convert_at_48_hours(self):
        examples = (
            ("harilal2019_gangtok_local", 100.0 * 2.0 ** (-0.92)),
            ("harilal2019_sikkim_regional", 43.26 * 2.0 ** (-0.78)),
        )
        for identifier, expected_native in examples:
            with self.subTest(equation_id=identifier):
                equation = threshold_monitor.get_threshold(identifier)
                self.assertEqual(equation.native_intensity_unit, "mm/day")
                native, depth_mm = equation.evaluate_threshold_value(48.0)
                self.assertAlmostEqual(native, expected_native)
                self.assertAlmostEqual(intensity_to_mm_per_hour(native, equation.native_intensity_unit), expected_native / 24.0)
                self.assertAlmostEqual(depth_mm, expected_native * 2.0)

    def test_recorded_citation_and_doi_for_every_entry(self):
        for entry in threshold_monitor.list_thresholds():
            with self.subTest(equation_id=entry.threshold_id):
                self.assertEqual(recorded_citation(entry),
                                 (entry.provenance.get("citation"), entry.provenance.get("doi")))

    def test_missing_doi_is_none_and_existing_citation_unchanged(self):
        entry = SimpleNamespace(provenance={"citation": "  Recorded citation; punctuation preserved.  "})
        self.assertEqual(recorded_citation(entry), ("  Recorded citation; punctuation preserved.  ", None))
        self.assertEqual(recorded_citation(SimpleNamespace(provenance={})), (None, None))
        self.assertEqual(recorded_citation(SimpleNamespace()), (None, None))


if __name__ == "__main__":
    unittest.main()
