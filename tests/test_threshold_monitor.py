"""
tests/test_threshold_monitor.py — Verification suite for Multi-Model Rainfall Threshold Registry
Tests Milestone 2 peer-review requirements:
1. Strict duration boundaries (24 < D < 1200h for NEH; 24 < D < 504h for Gangtok; 24 < D < 264h for Kalimpong):
   - Exactly 24.0h is REJECTED.
   - 24.1h, 48.0h, and 72.0h are evaluated.
   - Upper boundary (1200h, 504h, 264h) and beyond are REJECTED.
2. Rainfall episode delineation (Monga & Ganguli 2026):
   - Rainy day threshold P > 2.5mm.
   - Dry spell separation >= 24h.
   - Delineation creates discrete episodes with IDs, duration, accumulation.
3. Cumulative Rainfall Index (CRI) chronological ordering:
   - Ascending chronological series [10, 20, 30] where 30 is yesterday evaluates to CRI = 50.49 mm.
   - Dated series sorting.
   - Incomplete history (< lag) fails closed (not_evaluable, never zero-filled).
   - Missing data (None) fails closed.
4. Geographic applicability:
   - Monga regional NEH rejects coordinates north of 27.4N.
   - Station 30km research buffer tested.
   - Corridor geometry marked approximate.
5. Caine global reference:
   - Unmapped locations return status='no_local_threshold' (no automatic fallback).
   - Caine evaluated only when explicitly requested by ID.
6. Dikshit & Satyam (2018):
   - maximum_duration is None and validity_range_status is 'not_explicitly_reported'.
7. Source-specific freshness:
   - Daily manual observations are fresh within 36 hours.
   - Hourly AWS telemetry is stale after 3 hours.
8. Candidate vs. active operational gating:
   - Candidate breach never sets operational_warning_eligible=True or trigger_active=True.
9. Backwards compatibility & latency.
"""

from datetime import datetime, timedelta, timezone
import math
import os
import sys
import time
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.threshold_monitor import (
    ThresholdMonitor,
    threshold_monitor,
    duration_to_hours,
    duration_from_hours,
    RainfallEpisodeSegmenter,
)


def _make_interval(depth_mm: float, hours: float = 48.0, age_seconds: float = 60.0):
    """Helper to generate a valid timezone-aware rainfall interval."""
    end = datetime.now(timezone.utc) - timedelta(seconds=age_seconds)
    start = end - timedelta(hours=hours)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    return [{
        "depth_mm": depth_mm,
        "valid_start": start.isoformat(),
        "valid_end": end.isoformat(),
        "source": "isolated-test-station",
    }], retrieved_at


# ---------------------------------------------------------------------------
# 1. Strict Duration Boundary Tests (Monga & Ganguli 2026)
# ---------------------------------------------------------------------------
def test_monga2026_strict_duration_boundaries_regional():
    """Regional NEH is strictly bounded to 24 < D < 1200 h. 24h and 1200h are rejected."""
    t = threshold_monitor.get_threshold("monga2026_neh_regional")
    assert t is not None
    assert t.min_duration_inclusive is False
    assert t.max_duration_inclusive is False

    # 24.0h exactly must be REJECTED
    assert t.is_duration_in_domain(24.0) is False

    # 24.1h, 48.0h, 72.0h must be EVALUATED
    assert t.is_duration_in_domain(24.1) is True
    assert t.is_duration_in_domain(48.0) is True
    assert t.is_duration_in_domain(72.0) is True

    # Upper boundary 1200.0h and beyond must be REJECTED
    assert t.is_duration_in_domain(1200.0) is False
    assert t.is_duration_in_domain(1250.0) is False

    # Mathematical calculation at 48 hours: E = -8.93 + 0.54 * 48 = 16.99 mm
    _, e_48 = t.evaluate_threshold_value(48.0)
    assert math.isclose(e_48, -8.93 + 0.54 * 48.0, abs_tol=1e-3)


def test_monga2026_strict_duration_boundaries_at_site():
    """Gangtok (24 < D < 504h) and Kalimpong (24 < D < 264h) strict boundary enforcement."""
    g = threshold_monitor.get_threshold("monga2026_gangtok_at_site")
    assert g.is_duration_in_domain(24.0) is False
    assert g.is_duration_in_domain(48.0) is True
    assert g.is_duration_in_domain(504.0) is False
    assert g.is_duration_in_domain(550.0) is False

    k = threshold_monitor.get_threshold("monga2026_kalimpong_at_site")
    assert k.is_duration_in_domain(24.0) is False
    assert k.is_duration_in_domain(48.0) is True
    assert k.is_duration_in_domain(264.0) is False
    assert k.is_duration_in_domain(300.0) is False


def test_evaluating_at_exactly_24h_is_rejected_for_monga():
    """Evaluating Monga regional at exactly 24h returns no_valid_interval_in_domain."""
    intervals_24h, ret_at = _make_interval(20.0, hours=24.0)
    res = threshold_monitor.evaluate(
        region_id="monga2026_neh_regional",
        rainfall_intervals=intervals_24h,
        retrieved_at=ret_at,
        source_type="hourly"
    )
    assert res["status"] == "no_valid_interval_in_domain"


# ---------------------------------------------------------------------------
# 2. Rainfall Episode Delineation Tests (Monga & Ganguli 2026)
# ---------------------------------------------------------------------------
def test_rainfall_episode_segmentation():
    """Segments daily records using P > 2.5mm and >= 24h dry spell separation."""
    daily_records = [
        {"date": "2026-07-01", "precipitation_mm": 1.0},   # Sub-threshold (< 2.5 mm)
        {"date": "2026-07-02", "precipitation_mm": 15.0},  # Episode 1 starts
        {"date": "2026-07-03", "precipitation_mm": 25.0},  # Episode 1 continues
        {"date": "2026-07-04", "precipitation_mm": 0.0},   # Dry day -> closes Episode 1
        {"date": "2026-07-05", "precipitation_mm": 35.0},  # Episode 2 starts
        {"date": "2026-07-06", "precipitation_mm": 0.5},   # Dry day -> closes Episode 2
    ]

    episodes = RainfallEpisodeSegmenter.segment_daily_records(daily_records)
    assert len(episodes) == 2

    # Episode 1
    ep1 = episodes[0]
    assert ep1["start_date"] == "2026-07-02"
    assert ep1["end_date"] == "2026-07-03"
    assert ep1["duration_days"] == 2
    assert ep1["duration_hours"] == 48.0
    assert ep1["accumulated_rainfall_mm"] == 40.0

    # Episode 2
    ep2 = episodes[1]
    assert ep2["start_date"] == "2026-07-05"
    assert ep2["end_date"] == "2026-07-05"
    assert ep2["duration_days"] == 1
    assert ep2["accumulated_rainfall_mm"] == 35.0


# ---------------------------------------------------------------------------
# 3. Cumulative Rainfall Index (CRI) Chronological Ordering & Calculation
# ---------------------------------------------------------------------------
def test_cri_chronological_ascending_calculation():
    """
    Input [10.0, 20.0, 30.0] in chronological ascending order (30 is yesterday).
    CRI = 0.90^1 * 30 + 0.90^2 * 20 + 0.90^3 * 10 = 27.0 + 16.2 + 7.29 = 50.49 mm.
    """
    series_chronological = [10.0, 20.0, 30.0]
    res = threshold_monitor.calculate_cri(
        series_chronological, k=0.90, lag_days=3, chronological_ascending=True
    )
    assert res["status"] == "evaluated"
    assert math.isclose(res["cri_value"], 50.49, abs_tol=1e-2)
    assert res["contributions"][0]["day_lag"] == 1
    assert res["contributions"][0]["rain_mm"] == 30.0
    assert res["contributions"][0]["weighted_contribution_mm"] == 27.0


def test_cri_dated_series_sorting():
    """Verify that a dated dictionary series is sorted chronologically before calculation."""
    dated_series = [
        {"date": "2026-07-02", "rainfall_mm": 20.0},
        {"date": "2026-07-01", "rainfall_mm": 10.0},
        {"date": "2026-07-03", "rainfall_mm": 30.0},  # Most recent
    ]
    res = threshold_monitor.calculate_cri(dated_series, k=0.90, lag_days=3)
    assert res["status"] == "evaluated"
    assert math.isclose(res["cri_value"], 50.49, abs_tol=1e-2)


def test_cri_incomplete_history_fails_closed():
    """Incomplete history (< lag_days) returns not_evaluable; never zero-fills."""
    short_series = [10.0] * 5
    res = threshold_monitor.calculate_cri(short_series, k=0.90, lag_days=21)
    assert res["status"] == "not_evaluable"
    assert res["cri_value"] is None
    assert "Incomplete daily rainfall history" in res["reason"]


def test_cri_missing_observation_fails_closed():
    """Missing or None observation in window fails closed; never zero-fills."""
    series_with_none = [5.0] * 20 + [None]
    res = threshold_monitor.calculate_cri(series_with_none, k=0.90, lag_days=21)
    assert res["status"] == "not_evaluable"
    assert "Invalid or missing precipitation" in res["reason"]


# ---------------------------------------------------------------------------
# 4. Geographic Applicability Tests
# ---------------------------------------------------------------------------
def test_monga2026_regional_latitude_domain():
    """Coordinates north of 27.4N (Mangan 27.50N) fall outside Monga published domain."""
    t_regional = threshold_monitor.get_threshold("monga2026_neh_regional")

    # Gangtok (27.33 N) -> inside published NEH domain
    is_app_s, _ = threshold_monitor.check_geographic_applicability(t_regional, 27.33, 88.62)
    assert is_app_s is True

    # Mangan (27.50 N) -> outside published NEH domain (> 27.4 N)
    is_app_n, reason_n = threshold_monitor.check_geographic_applicability(t_regional, 27.50, 88.53)
    assert is_app_n is False
    assert "exceeds published regional domain" in reason_n


def test_station_30km_research_buffer():
    """30 km research buffer allows Gangtok (distance 0 km) and rejects Namchi (distance ~32 km)."""
    t_g = threshold_monitor.get_threshold("monga2026_gangtok_at_site")
    is_app_g, _ = threshold_monitor.check_geographic_applicability(t_g, 27.33, 88.62)
    assert is_app_g is True

    is_app_far, reason_far = threshold_monitor.check_geographic_applicability(t_g, 27.17, 88.35)
    assert is_app_far is False
    assert "Outside station event-attribution buffer" in reason_far


# ---------------------------------------------------------------------------
# 5. Caine Global Reference (No Automatic Fallback)
# ---------------------------------------------------------------------------
def test_unmapped_location_returns_no_local_threshold():
    """Locations outside local/regional coverage return 'no_local_threshold' (no silent Caine fallback)."""
    # Location in Upper Siang, Arunachal (28.5 N, 95.0 E) -> outside all local/regional footprints
    res = threshold_monitor.evaluate(
        coordinates=(28.5, 95.0),
        rainfall_intervals=_make_interval(50.0, hours=48.0)[0],
        retrieved_at=datetime.now(timezone.utc).isoformat(),
        source_type="hourly"
    )

    assert res["status"] == "no_local_threshold"
    assert res["threshold_id"] is None
    assert res["operational_warning_eligible"] is False
    assert res["trigger_active"] is False
    assert "caine1980_global_fallback" in res["global_reference_candidates"]
    assert "Automatic fallback to Caine (1980) is disabled" in res["reason"]


def test_caine_evaluated_only_when_explicitly_requested():
    """Caine is evaluated only when explicitly requested by ID as a global screening baseline."""
    intervals, ret_at = _make_interval(50.0, hours=24.0)
    res = threshold_monitor.evaluate(
        region_id="caine1980_global_fallback",
        rainfall_intervals=intervals,
        retrieved_at=ret_at,
        source_type="hourly"
    )

    assert res["threshold_id"] == "caine1980_global_fallback"
    assert res["is_caine_fallback"] is True
    assert res["operational_warning_eligible"] is False  # Caine cannot trigger public warnings


# ---------------------------------------------------------------------------
# 6. Dikshit & Satyam (2018) Unreported Maximum Duration
# ---------------------------------------------------------------------------
def test_dikshit2018_kalimpong_unreported_max_duration():
    """Dikshit & Satyam (2018) has maximum_duration=None and validity_range_status='not_explicitly_reported'."""
    d = threshold_monitor.get_threshold("dikshit2018_kalimpong")
    assert d is not None
    assert d.maximum_duration_hours is None
    assert d.validity_range_status == "not_explicitly_reported"
    assert d.is_duration_in_domain(48.0) is False  # Cannot extrapolate without reported bounds


# ---------------------------------------------------------------------------
# 7. Source-Specific Freshness Policy Tests
# ---------------------------------------------------------------------------
def test_source_specific_freshness_policies():
    """Daily manual gauges allow up to 36 hours; hourly AWS telemetry expires after 3 hours."""
    # Daily gauge at age 20 hours -> FRESH
    intervals_daily, _ = _make_interval(50.0, hours=48.0, age_seconds=20 * 3600)
    ret_daily = (datetime.now(timezone.utc) - timedelta(hours=20)).isoformat()
    res_daily = threshold_monitor.evaluate(
        region_id="harilal2019_sikkim_regional",
        rainfall_intervals=intervals_daily,
        retrieved_at=ret_daily,
        source_type="imd_daily_manual"
    )
    assert res_daily["status"] != "stale"

    # Hourly AWS telemetry at age 4 hours -> STALE (> 3h limit)
    intervals_aws, _ = _make_interval(50.0, hours=48.0, age_seconds=4 * 3600)
    ret_aws = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
    res_aws = threshold_monitor.evaluate(
        region_id="harilal2019_sikkim_regional",
        rainfall_intervals=intervals_aws,
        retrieved_at=ret_aws,
        source_type="aws_hourly_telemetry"
    )
    assert res_aws["status"] == "stale"
    assert "stale" in res_aws["reason"].lower()


# ---------------------------------------------------------------------------
# 8. Candidate vs. Active Operational Status Gating
# ---------------------------------------------------------------------------
def test_candidate_breach_never_triggers_operational_warning():
    """A breach on a candidate threshold marks breach=True, but operational_warning_eligible=False."""
    # Harilal Gangtok daily threshold for 48h (2 days) is 100 * 2^-0.92 = 52.85 mm/day (105.7 mm total)
    intervals, ret_at = _make_interval(150.0, hours=48.0)
    res = threshold_monitor.evaluate(
        region_id="harilal2019_gangtok_local",
        rainfall_intervals=intervals,
        retrieved_at=ret_at,
        source_type="daily"
    )

    assert res["breach"] is True
    assert res["status"] == "candidate_threshold_breach"
    assert res["trigger_active"] is False
    assert res["operational_warning_eligible"] is False
    assert "candidate" in res["reason"].lower()


# ---------------------------------------------------------------------------
# 9. Latency and Backwards Compatibility
# ---------------------------------------------------------------------------
def test_legacy_backwards_compatibility_and_latency():
    """Verify legacy parameter calls still work and execute in sub-millisecond time."""
    res = threshold_monitor.evaluate(district="Gangtok", rain_24h_mm=45.0, rain_7d_mm=80.0)
    assert "id_ratio" in res
    assert "id_breached" in res
    assert "region_selected" in res

    # Latency check across 1000 calls
    t0 = time.perf_counter()
    for _ in range(1000):
        threshold_monitor.evaluate(district="Gangtok", rain_24h_mm=45.0)
    avg_us = ((time.perf_counter() - t0) / 1000) * 1_000_000
    assert avg_us < 100.0


def test_threshold_status_classification_keeps_unvalidated_entries_non_active():
    """Registry labels are counts, not permission to issue warnings."""
    from types import SimpleNamespace
    from app.services.threshold_monitor import summarize_threshold_statuses

    def threshold(validation, operational):
        return SimpleNamespace(validation_status=validation, operational_status=operational)

    cases = [
        threshold("validated", "active"),
        threshold("candidate", "active"),
        threshold("validated", "candidate"),
        threshold("provisional_screening", "active"),
        threshold("", "active"),
        threshold("validated", "inactive"),
    ]
    assert summarize_threshold_statuses(cases) == {
        "registered": 6, "candidate": 2, "provisional": 1, "active": 1, "other": 2,
    }
    assert summarize_threshold_statuses([]) == {
        "registered": 0, "candidate": 0, "provisional": 0, "active": 0, "other": 0,
    }
