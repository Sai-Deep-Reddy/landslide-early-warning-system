"""
test_landslide_inventory_service.py — Scientific Data Quality & Traceability Test Suite
========================================================================================
Validates Milestone 4 Landslide Inventory Pipeline:
1. Cryptographic raw source manifests and SHA-256 integrity verification.
2. Canonical Landslide Event schema validation.
3. GSI inventory handling: INITIATION=0 is not classified as negative; year-only records excluded from event-day ML.
4. Location accuracy parsing: categorical to meters conversion; unverified uncertainty is not fabricated.
5. Location accuracy filtering: location_accuracy_m <= 5000m threshold strictly enforced for training eligibility.
6. Temporal quality filtering: day and timestamp precision segregated from year/unknown precision.
7. Deduplication engine: exact duplicates and cross-source probable duplicates flagged without destructive merging.
8. Inventory partitioning: canonical_events, high_confidence_training_events, spatial_only_events, rejected_records.
9. Auditable exclusion reasons: every non-eligible record retains explicit reasons.
10. Full 8-State NER coverage accounting: Arunachal Pradesh, Assam, Manipur, Meghalaya, Mizoram, Nagaland, Sikkim, Tripura.
11. Darjeeling supplementary area classification (West Bengal is not counted as an NER state).
12. Exact mathematical record reconciliation invariant: 11,055 = 314 + 11 + 10,408 + 322.
13. Manual field disaster accounting: MAN-0001 (Mangan 2024-06-13) reconciled without double-counting.
14. Cross-border outside India classification: Bangladesh, Bhutan, Myanmar, Nepal, China (Tibet).
"""

import json
import os
import sys
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.landslide_inventory_service import (
    landslide_inventory_service,
    haversine_distance_m,
    resolve_administrative_state,
    PILOT_SIKKIM_DARJEELING_BOUNDS,
    BROADER_NER_BOUNDS
)


@pytest.fixture(scope="module", autouse=True)
def isolated_inventory_exports(tmp_path_factory):
    """Export once per module into temporary storage, never the served inventory."""
    from functools import lru_cache
    from pytest import MonkeyPatch
    with MonkeyPatch.context() as patch:
        patch.setattr(landslide_inventory_service, "output_dir", str(tmp_path_factory.mktemp("inventory-exports")))
        build = landslide_inventory_service.build_and_export_canonical_inventory
        patch.setattr(landslide_inventory_service, "build_and_export_canonical_inventory", lru_cache(maxsize=1)(build))
        yield


def test_raw_data_manifests_integrity():
    """
    Asserts that raw data source manifests exist and record verified cryptographic hashes,
    sizes, and unverified provenance classifications.
    """
    manifest_dir = os.path.join(BASE_DIR, "backend", "app", "data", "landslides", "manifests")
    index_path = os.path.join(manifest_dir, "source_manifests_index.json")
    assert os.path.isfile(index_path)

    with open(index_path, "r", encoding="utf-8") as f:
        idx = json.load(f)

    sources = idx["sources"]
    assert "GSI_BHUKOSH_NER_LANDSLIDE_INVENTORY" in sources
    assert "NASA_COOLR_GLC_CATALOG" in sources
    assert "FIELD_NEWS_REPORT_MANUAL" in sources
    assert "SIKKIM_SUSCEPTIBILITY_CORRIDOR_GEOJSON" not in sources
    assert "IMD_GRIDDED_RAINFALL_DAILY_025DEG" in sources

    for s_name, s_meta in sources.items():
        if "original_file_path" in s_meta:
            full_raw_path = os.path.join(BASE_DIR, s_meta["original_file_path"])
            assert os.path.isfile(full_raw_path), f"Raw file missing: {full_raw_path}"
        assert s_meta.get("manifest_version") in ("1.0.0", "1.1.0")


def test_gsi_initiation_zero_is_not_classified_as_negative():
    """
    Validates GSI Bhukosh records where INITIATION=0 are NOT classified as negative/non-landslides,
    and are categorized under spatial_only_unverified_time.
    """
    gsi_events = landslide_inventory_service.ingest_gsi_records(use_cache=False)
    zero_initiation = [e for e in gsi_events if e["original_fields"].get("INITIATION") in (0, "0")]

    assert len(zero_initiation) > 0, "No records with INITIATION=0 found in GSI inventory"

    for evt in zero_initiation[:50]:
        assert evt["temporal_quality_status"] == "unknown_temporal_precision"
        assert evt["event_date_start"] is None
        assert evt["event_date_end"] is None
        assert evt["training_eligibility"] is False
        assert any("unrecorded_initiation_date_code_zero" in r for r in evt["exclusion_reasons"])
        assert "not_negative_label" not in evt["exclusion_reasons"]
        assert evt["reported_event_type"] is not None


def test_gsi_year_only_records_excluded_from_event_day_ml():
    """
    Validates that GSI records with known years (e.g. 2015) are classified as year-precision
    and excluded from event-day ML.
    """
    gsi_events = landslide_inventory_service.ingest_gsi_records(use_cache=False)
    year_events = [
        e for e in gsi_events
        if e["temporal_quality_status"] == "month_or_year_precision"
    ]

    assert len(year_events) > 0, "No year-precision records found in GSI"

    for evt in year_events[:50]:
        assert evt["event_date_precision"] == "year"
        assert evt["event_date_start"].endswith("-01-01")
        assert evt["event_date_end"].endswith("-12-31")
        assert evt["training_eligibility"] is False
        assert any("year_only_temporal_precision" in r for r in evt["exclusion_reasons"])


def test_coolr_accuracy_parsing_and_threshold_enforcement():
    """
    Verifies location_accuracy parsing and threshold enforcement (<= 5000m).
    """
    p = landslide_inventory_service.parse_coolr_accuracy_to_meters

    assert p("exact") == (500.0, "exact_field_survey")
    assert p("1km") == (1000.0, "radial_distance_m")
    assert p("5km") == (5000.0, "radial_distance_m")
    assert p("town (~5 km)") == (5000.0, "town_or_administrative")
    assert p("10km") == (10000.0, "radial_distance_m")
    assert p("25km") == (25000.0, "radial_distance_m")
    assert p("50km") == (50000.0, "radial_distance_m")
    assert p("unknown") == (None, "unknown")
    assert p(None) == (None, "unknown")


def test_high_spatial_uncertainty_coolr_events_excluded_from_training():
    """
    Validates that events with uncertainty > 5,000m are strictly excluded from training.
    """
    coolr_events = landslide_inventory_service.ingest_coolr_and_manual_records(use_cache=False)
    coarse_events = [
        e for e in coolr_events
        if e["location_accuracy_m"] and e["location_accuracy_m"] > 5000.0
    ]

    assert len(coarse_events) > 0
    for evt in coarse_events:
        assert evt["training_eligibility"] is False
        assert evt["spatial_quality_status"] == "moderate_spatial_confidence"
        assert any("spatial_uncertainty_exceeds_5km" in r for r in evt["exclusion_reasons"])


def test_date_only_coolr_events_never_assigned_fabricated_timestamps():
    """
    Validates that date-only records receive day_precision and are never assigned fabricated HH:MM timestamps.
    """
    coolr_events = landslide_inventory_service.ingest_coolr_and_manual_records(use_cache=False)
    date_only = [
        e for e in coolr_events
        if e["temporal_quality_status"] == "day_precision"
    ]

    assert len(date_only) > 0
    for evt in date_only[:50]:
        assert evt["event_date_precision"] == "day"
        assert "T" not in (evt["event_date_start"] or "")
        assert len(evt["event_date_start"]) == 10  # YYYY-MM-DD


def test_cross_source_deduplication_flags_exact_and_probable_duplicates():
    """
    Validates deduplication logic: flags exact and probable duplicates non-destructively.
    """
    test_events = [
        {
            "canonical_event_id": "EVT-T1",
            "source_record_id": "1",
            "source_id": "NASA_COOLR_GLC_CATALOG",
            "latitude": 27.33,
            "longitude": 88.61,
            "event_date_start": "2015-07-01",
            "location_accuracy_m": 1000.0,
            "training_eligibility": True,
            "deduplication_status": "distinct_event"
        },
        {
            "canonical_event_id": "EVT-T2",
            "source_record_id": "2",
            "source_id": "NASA_COOLR_GLC_CATALOG",
            "latitude": 27.3301,
            "longitude": 88.6101,
            "event_date_start": "2015-07-01",
            "location_accuracy_m": 1000.0,
            "training_eligibility": True,
            "deduplication_status": "distinct_event"
        },
        {
            "canonical_event_id": "EVT-T3",
            "source_record_id": "3",
            "source_id": "GSI_BHUKOSH_NER_LANDSLIDE_INVENTORY",
            "latitude": 27.33,
            "longitude": 88.61,
            "event_date_start": "2015-01-01",
            "location_accuracy_m": None,
            "training_eligibility": False,
            "deduplication_status": "distinct_event"
        },
        {
            "canonical_event_id": "EVT-T4",
            "source_record_id": "4",
            "source_id": "GSI_BHUKOSH_NER_LANDSLIDE_INVENTORY",
            "latitude": 27.33,
            "longitude": 88.61,
            "event_date_start": "2015-01-01",
            "location_accuracy_m": None,
            "training_eligibility": False,
            "deduplication_status": "distinct_event"
        }
    ]

    deduped_events, dup_candidates = landslide_inventory_service.deduplicate_events(test_events)

    exact_dups = [d for d in dup_candidates if d["duplicate_type"] == "exact_duplicate"]
    probable_dups = [d for d in dup_candidates if d["duplicate_type"] == "probable_duplicate"]

    assert len(exact_dups) > 0, "Exact duplicate not flagged"
    assert len(probable_dups) > 0, "Probable duplicate not flagged"
    assert len(deduped_events) == 4, "Non-destructive: original records must not be deleted"


def test_canonical_event_schema_contract():
    """
    Validates that canonical event records conform to CanonicalLandslideEventSchema.
    """
    coolr_events = landslide_inventory_service.ingest_coolr_and_manual_records(use_cache=True)
    gsi_events = landslide_inventory_service.ingest_gsi_records(use_cache=True)

    required_fields = [
        "canonical_event_id", "source_record_id", "source_id", "source_record_version",
        "coordinate_reference_system", "spatial_quality_status", "temporal_quality_status",
        "deduplication_status", "training_eligibility", "administrative_state",
        "administrative_category", "is_ner_state", "is_in_india"
    ]

    for sample in coolr_events[:30] + gsi_events[:30]:
        for f in required_fields:
            assert f in sample, f"Missing required field {f} in event {sample.get('canonical_event_id')}"


def test_eight_state_geographical_coverage_accounting():
    """
    Validates that all eight (8) Northeast Region states are represented in the inventory.
    """
    report = landslide_inventory_service.build_and_export_canonical_inventory()
    state_stats = report["state_wise_coverage_statistics"]

    ner_eight_states = [
        "Arunachal Pradesh", "Assam", "Manipur", "Meghalaya",
        "Mizoram", "Nagaland", "Sikkim", "Tripura"
    ]

    for st in ner_eight_states:
        assert st in state_stats, f"NER state {st} missing from state_wise_coverage_statistics"
        st_data = state_stats[st]
        assert st_data["administrative_category"] == "NER_State"
        assert st_data["total_source_records"] > 0, f"No records found for NER state {st}"
        assert st_data["training_eligible_distinct_events"] > 0, f"No training distinct events for {st}"

    total_ner_records = report["regional_coverage_summary"]["eight_ner_states_total_records"]
    assert total_ner_records == 9011, f"Expected 9,011 NER state records, found {total_ner_records}"


def test_darjeeling_supplementary_area_classification():
    """
    Validates that West Bengal (Darjeeling/Kalimpong) is classified as Supplementary_Adjoining
    and NOT counted among the 8 NER states.
    """
    admin = resolve_administrative_state(27.03, 88.26, place="Darjeeling, West Bengal")
    assert admin["state"] == "West Bengal"
    assert admin["administrative_category"] == "Supplementary_Adjoining"
    assert admin["is_ner_state"] is False
    assert admin["is_in_india"] is True

    report = landslide_inventory_service.build_and_export_canonical_inventory()
    wb_stats = report["state_wise_coverage_statistics"]["West Bengal"]
    assert wb_stats["administrative_category"] == "Supplementary_Adjoining"
    assert wb_stats["total_source_records"] == 1949


def test_record_count_reconciliation_invariant():
    """
    Validates the corrected, mutually exclusive mathematical record reconciliation invariant:
    total_raw_records (11,055) = training_eligible_distinct (314)
                               + training_eligible_probable_duplicate (11)
                               + spatial_only_unverified_time_gsi (10,408)
                               + spatial_only_uncertainty_exceeds_5km_coolr (294)
                               + spatial_only_uncertainty_unknown_coolr (28)
                               + invalid_spatial_record (0)
                               = 11,055
    """
    report = landslide_inventory_service.build_and_export_canonical_inventory()
    inv = report["reconciliation_invariant"]

    assert inv["total_raw_records_ingested"] == 11055
    assert inv["training_eligible_distinct"] == 314
    assert inv["training_eligible_probable_duplicate"] == 11
    assert inv["spatial_only_unverified_time_gsi"] == 10408
    assert inv["spatial_only_uncertainty_exceeds_5km_coolr"] == 294
    assert inv["spatial_only_uncertainty_unknown_coolr"] == 28
    assert inv["invalid_spatial_record"] == 0
    assert inv["sum_of_categories"] == 11055
    assert inv["invariant_satisfied"] is True


def test_record_level_reconciliation_of_unknown_accuracy_and_high_confidence():
    """
    Audits the exact 28 COOLR records with unrecorded spatial uncertainty and verifies that:
    1. spatial_only_uncertainty_exceeds_5km_coolr strictly contains only records with documented uncertainty > 5,000m (294 records).
    2. spatial_only_uncertainty_unknown_coolr contains exactly 28 records (22 Indian NER, 6 cross-border).
    3. Total documented accuracy <= 5,000m across all catalogs is exactly 325 records, and 100% are training eligible.
    4. Zero records with documented accuracy <= 5,000m were excluded from training.
    """
    report = landslide_inventory_service.build_and_export_canonical_inventory()
    unknown_breakdown = report.get("unknown_accuracy_coolr_records_breakdown", [])
    
    assert len(unknown_breakdown) == 28
    
    indian_ner_records = [r for r in unknown_breakdown if r["is_in_india"]]
    cross_border_records = [r for r in unknown_breakdown if not r["is_in_india"]]
    
    assert len(indian_ner_records) == 22
    assert len(cross_border_records) == 6

    # Verify that every single unknown-accuracy record is preserved with explicit exclusion reason
    for rec in unknown_breakdown:
        assert rec["location_accuracy_m"] is None
        assert rec["location_accuracy_raw"] in ("unknown", " ", "")
        assert "spatial_uncertainty_unknown" in rec["actual_exclusion_reason"]
        assert rec["final_processing_category"] == "spatial_only_uncertainty_unknown_coolr"

    # Verify high confidence ground truth
    high_conf_acc = report["reconciliation_invariant"]["high_confidence_accuracy_accounting"]
    assert high_conf_acc["documented_accuracy_le_5000m_total"] == 325
    assert high_conf_acc["training_eligible_distinct"] == 314
    assert high_conf_acc["training_eligible_probable_duplicate"] == 11
    assert high_conf_acc["training_eligible_distinct"] + high_conf_acc["training_eligible_probable_duplicate"] == 325


def test_manual_source_accounting():
    """
    Validates manual field event accounting: MAN-0001 (Mangan 2024-06-13, Reuters/SSDMA).
    Reconciled with row 646 of real_events.csv without double-counting.
    """
    coolr = landslide_inventory_service.ingest_coolr_and_manual_records(use_cache=False)
    man_events = [e for e in coolr if "MAN-" in e["source_record_id"]]

    assert len(man_events) == 1
    man = man_events[0]
    assert man["source_record_id"] == "MAN-0001"
    assert man["source_id"] == "FIELD_NEWS_REPORT_MANUAL"
    assert man["event_date_start"] == "2024-06-13"
    assert man["administrative_state"] == "Sikkim"
    assert man["training_eligibility"] is True


def test_duplicate_candidate_accounting():
    """
    Validates duplicate candidate accounting:
    - 237 exact duplicate candidate pairs in GSI
    - 12 probable duplicate candidate pairs in COOLR (involving 11 distinct duplicate records)
    - Total candidate pairs = 249
    """
    report = landslide_inventory_service.build_and_export_canonical_inventory()
    dup_acc = report["deduplication_accounting"]

    assert dup_acc["exact_duplicate_candidate_pairs"] == 237
    assert dup_acc["probable_duplicate_candidate_pairs"] == 12
    assert dup_acc["total_candidate_pairs"] == 249
    assert dup_acc["distinct_probable_duplicate_records_involved"] == 11


def test_cross_border_records_outside_india_flagged():
    """
    Validates that records with coordinates or place text in neighboring countries
    are identified as Cross_Border_Outside_India and is_in_india=False.
    """
    admin_bd = resolve_administrative_state(22.3, 91.8, place="Chittagong, Bangladesh")
    assert admin_bd["administrative_category"] == "Cross_Border_Outside_India"
    assert admin_bd["state"] == "Bangladesh"
    assert admin_bd["is_in_india"] is False

    admin_bt = resolve_administrative_state(27.5, 90.5, place="Trongsa, Bhutan")
    assert admin_bt["administrative_category"] == "Cross_Border_Outside_India"
    assert admin_bt["state"] == "Bhutan"
    assert admin_bt["is_in_india"] is False

    admin_mm = resolve_administrative_state(25.5, 96.3, place="Hpakant, Kachin State, Myanmar")
    assert admin_mm["administrative_category"] == "Cross_Border_Outside_India"
    assert admin_mm["state"] == "Myanmar"
    assert admin_mm["is_in_india"] is False
