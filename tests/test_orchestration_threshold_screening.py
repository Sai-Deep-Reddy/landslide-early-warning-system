"""Research-only assessment threshold selection and unit safety regressions."""

import asyncio
from dataclasses import replace
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.services.orchestration_service import workflow_orchestrator
from app.services.threshold_monitor import threshold_monitor
from app.db.repository import AlertRepository, AuditRepository, ResearchAssessmentRepository


@pytest.fixture(autouse=True)
def no_persisted_outputs(monkeypatch):
    async def fake_record(**kwargs):
        return None
    monkeypatch.setattr(AuditRepository, "record", fake_record)
    def forbidden(*args, **kwargs):
        raise AssertionError("A research screening must not persist assessments or alerts")
    monkeypatch.setattr(AlertRepository, "create", forbidden)
    monkeypatch.setattr(ResearchAssessmentRepository, "create", forbidden)


def screen(duration=48.0, intensity=5.0):
    return asyncio.run(workflow_orchestrator.execute_rainfall_event_pipeline(
        latitude=28.5, longitude=95.0, duration_hours=duration, intensity_mm_h=intensity
    ))


def assert_quarantined(result):
    assert result["physics_evaluation"]["status"] == "NOT_EVALUABLE"
    assert result["physics_evaluation"]["factor_of_safety"] is None
    assert result["physics_evaluation"]["failure_probability"] is None
    assert result["fusion_evaluation"]["status"] == "NOT_EVALUABLE"
    assert result["terrain_context"] is None
    assert result["execution_id"] is None
    assert result["alert"] is None
    assert result["operational_warning_eligible"] is False


def test_unmapped_location_uses_labelled_caine_reference():
    resolved, _ = threshold_monitor.resolve_threshold_for_location(28.5, 95.0)
    assert resolved is None
    result = screen()
    t = result["threshold_evaluation"]
    assert t["equation_id"] == "caine1980_global_fallback"
    assert t["selection_basis"] == "GLOBAL_REFERENCE_FALLBACK"
    assert t["local_or_regional_match"] is False
    assert t["status"] == "EVALUATED"
    assert t["threshold_intensity_mm_h"] == pytest.approx(14.82 * 48.0 ** (-0.39))
    assert t["threshold_exceeded"] is True
    assert "global" in t["message"].lower()
    assert "not a locally calibrated" in t["scientific_disclaimer"]
    assert "not proof of safety" in t["scientific_disclaimer"]
    assert t["operational_warning_eligible"] is False
    assert_quarantined(result)
    below = screen(intensity=1.0)
    assert below["threshold_evaluation"]["threshold_exceeded"] is False
    assert "not proof of safety" in below["threshold_evaluation"]["scientific_disclaimer"]
    assert_quarantined(below)


@pytest.mark.parametrize("duration", [0.1, 241.0])
def test_global_reference_outside_registered_bounds_is_not_evaluated(duration):
    result = screen(duration=duration)
    t = result["threshold_evaluation"]
    assert t["equation_id"] == "caine1980_global_fallback"
    assert t["selection_basis"] == "GLOBAL_REFERENCE_FALLBACK"
    assert t["is_valid_duration"] is False
    assert t["status"] == "NOT_EVALUABLE"
    assert t["threshold_exceeded"] is None
    assert t["threshold_intensity_mm_h"] is None
    assert t["critical_rainfall_mm"] is None
    assert_quarantined(result)


def test_missing_global_reference_does_not_invent_equation(monkeypatch):
    monkeypatch.setattr(threshold_monitor, "resolve_threshold_for_location", lambda *a: (None, "no match"))
    monkeypatch.setattr(threshold_monitor, "get_threshold", lambda threshold_id: None)
    result = screen()
    t = result["threshold_evaluation"]
    assert t["equation_id"] is None
    assert t["selection_basis"] == "NO_THRESHOLD"
    assert t["is_valid_duration"] is None
    assert t["status"] == "NOT_EVALUABLE"
    assert t["threshold_exceeded"] is None
    assert t["threshold_intensity_mm_h"] is None
    assert "unavailable" in t["message"]
    assert_quarantined(result)


@pytest.mark.parametrize("identifier, expected_hourly", [
    ("harilal2019_gangtok_local", (100.0 * 2.0 ** (-0.92)) / 24.0),
    ("monga2026_gangtok_at_site", None),
])
def test_local_matches_precede_global_reference_and_use_hourly_units(monkeypatch, identifier, expected_hourly):
    equation = threshold_monitor.get_threshold(identifier)
    if expected_hourly is None:
        native, _ = equation.evaluate_threshold_value(48.0)
        expected_hourly = native
    monkeypatch.setattr(threshold_monitor, "resolve_threshold_for_location", lambda *a: (equation, "test local match"))
    result = screen(intensity=expected_hourly * 1.1)
    t = result["threshold_evaluation"]
    assert t["equation_id"] == identifier
    assert t["selection_basis"] == "LOCAL_OR_REGIONAL_MATCH"
    assert t["local_or_regional_match"] is True
    assert t["threshold_intensity_mm_h"] == pytest.approx(expected_hourly)
    assert t["threshold_exceeded"] is True
    assert_quarantined(result)


def test_unsupported_unit_fails_closed(monkeypatch):
    equation = replace(threshold_monitor.get_threshold("harilal2019_gangtok_local"), native_intensity_unit="unsupported-unit")
    monkeypatch.setattr(threshold_monitor, "resolve_threshold_for_location", lambda *a: (equation, "local"))
    t = screen()["threshold_evaluation"]
    assert t["status"] == "NOT_EVALUABLE"
    assert t["threshold_exceeded"] is None
    assert t["threshold_intensity_mm_h"] is None
    assert t["critical_rainfall_mm"] is None
    assert "unsupported native intensity unit" in t["message"]
