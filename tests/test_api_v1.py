"""TerraSentinel Integration Tests - Milestone 5
Tests covering FastAPI endpoints, SQLite database persistence, CORS, data coverage,
strict research-only alert governance, and frontend static asset delivery.
"""

import asyncio
import sys
import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Ensure backend is on sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.main import app
from app.config import settings
from app.db.database import db_manager
from app.db.repository import FeedbackRepository, AlertRepository

client = TestClient(app)


def test_health_live():
    """Verify GET /api/v1/health/live liveness probe."""
    resp = client.get("/api/v1/health/live")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "alive"
    assert data["service"] == settings.PROJECT_NAME
    assert data["version"] == settings.VERSION
    assert "timestamp" in data


def test_health_ready():
    """Verify GET /api/v1/health/ready readiness probe across DB, terrain, thresholds, physics."""
    resp = client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "READY"
    assert data["database"]["connected"] is True
    component_names = [c["name"] for c in data["components"]]
    assert "database_postgres" in component_names
    assert "terrain_service" in component_names
    assert "threshold_registry" in component_names
    threshold_component = next(c for c in data["components"] if c["name"] == "threshold_registry")
    assert threshold_component["status"] == "RESEARCH_ONLY"
    assert "candidates: 7" in threshold_component["detail"]
    assert "provisional: 1" in threshold_component["detail"]
    assert "active and validated: 0" in threshold_component["detail"]
    assert "physics_engine" in component_names
    physics_component = next(c for c in data["components"] if c["name"] == "physics_engine")
    assert physics_component["status"] == "RESEARCH_ONLY"


def test_system_status_governance_invariants():
    """Verify GET /api/v1/system/status enforces operational warning eligibility = False."""
    resp = client.get("/api/v1/system/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["operational_warning_eligible"] is False
    assert data["eligibility_status"] == "RESEARCH_ONLY"
    assert data["ml_model_status"] == "QUARANTINED_PENDING_RETRAINING"
    assert data["fusion_status"] == "QUARANTINED_PENDING_RETRAINING"
    assert "records_loaded" in data
    assert data["records_loaded"]["landslide_inventory_status"] == "AVAILABLE_DERIVED_FROM_MANIFEST_VERIFIED_SOURCES"
    assert data["records_loaded"]["landslide_events_canonical"] == 11055


def test_regions_cohort_separation():
    """Verify GET /api/v1/regions cleanly partitions Cohorts A, B, and C."""
    resp = client.get("/api/v1/regions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_regions"] >= 10
    assert data["cohorts_breakdown"]["COHORT_A_PRIMARY_NER"] == 8
    assert data["cohorts_breakdown"]["COHORT_B_ADJOINING"] == 1
    assert data["cohorts_breakdown"]["COHORT_C_EXTERNAL_REFERENCE"] == 3

    cohort_a_names = [r["name"] for r in data["regions"] if r["cohort"] == "COHORT_A_PRIMARY_NER"]
    assert "Sikkim" in cohort_a_names
    assert "Arunachal Pradesh" in cohort_a_names
    assert "Assam" in cohort_a_names
    assert "Meghalaya" in cohort_a_names
    assert "Manipur" in cohort_a_names
    assert "Mizoram" in cohort_a_names
    assert "Nagaland" in cohort_a_names
    assert "Tripura" in cohort_a_names

    cohort_b = [r for r in data["regions"] if r["cohort"] == "COHORT_B_ADJOINING"][0]
    assert "Darjeeling" in cohort_b["name"]
    assert cohort_b["is_operational_target"] is True

    cohort_c = [r for r in data["regions"] if r["cohort"] == "COHORT_C_EXTERNAL_REFERENCE"]
    for c in cohort_c:
        assert c["is_operational_target"] is False


def test_landslides_events_pagination_and_filtering():
    """Verify GET /api/v1/landslides/events pagination and filtering."""
    # 1. Total canonical query
    resp = client.get("/api/v1/landslides/events?limit=25&offset=0")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 11055
    assert len(data["items"]) == 25

    # 2. Training eligible filter (should return exactly 325 events)
    resp_train = client.get("/api/v1/landslides/events?training_eligible_only=true&limit=400")
    assert resp_train.status_code == 200
    data_train = resp_train.json()
    assert data_train["total"] == 325
    assert len(data_train["items"]) == 325

    # 3. State filter
    resp_sikkim = client.get("/api/v1/landslides/events?state=Sikkim&limit=10")
    assert resp_sikkim.status_code == 200
    assert resp_sikkim.json()["total"] > 0


def test_data_coverage_zero_fabrication_policy():
    """Verify GET /api/v1/data/coverage leaves missing data as null/unavailable."""
    resp = client.get("/api/v1/data/coverage")
    assert resp.status_code == 200
    data = resp.json()
    assert "zero_fabrication_policy" in data

    states_by_code = {s["state_code"]: s for s in data["states"]}

    # Sikkim has local terrain coverage, but archived profiles are not enough
    # for a site-specific physics calculation.
    sikkim = states_by_code["SK"]
    assert sikkim["dem_coverage"]["status"] == "AVAILABLE"
    assert sikkim["geotechnical_profiles"]["status"] == "RESEARCH_PROFILES_NOT_SITE_EVALUABLE"
    assert sikkim["operational_warning_ready"] is False  # Must remain false!

    # Arunachal has no local DEM or geotechnical profiles loaded; must remain UNAVAILABLE
    arunachal = states_by_code["AR"]
    assert arunachal["dem_coverage"]["status"] == "UNAVAILABLE_PENDING_SURVEY"
    assert arunachal["dem_coverage"]["source"] is None
    assert arunachal["geotechnical_profiles"]["profiles_count"] == 0
    assert arunachal["operational_warning_ready"] is False


def test_thresholds_status_and_evaluation():
    """Verify GET /api/v1/thresholds/status and POST /api/v1/thresholds/evaluate."""
    # 1. Status
    resp = client.get("/api/v1/thresholds/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["registered_thresholds_count"] == len(data["registry"]) == 8
    assert data["candidate_thresholds_count"] == 7
    assert data["provisional_thresholds_count"] == 1
    assert data["active_thresholds_count"] == 0
    assert data["other_thresholds_count"] == 0
    assert data["operational_status"] == "RESEARCH_ONLY"
    eq_ids = [e["equation_id"].lower() for e in data["registry"]]
    assert any("gangtok" in e for e in eq_ids)
    assert any("kalimpong" in e for e in eq_ids)
    assert any("regional" in e or "neh" in e for e in eq_ids)

    # 2. Evaluate valid duration (48 hours for Gangtok: 24 < D < 504)
    eval_resp = client.post(
        "/api/v1/thresholds/evaluate",
        json={
            "equation_id": "monga2026_gangtok_at_site",
            "duration_hours": 48.0,
            "intensity_mm_per_hour": 15.0,
        },
    )
    assert eval_resp.status_code == 200
    eval_data = eval_resp.json()
    assert eval_data["is_valid_duration"] is True
    assert eval_data["threshold_exceeded"] is True  # 15.0 mm/h over 48h exceeds Gangtok threshold

    # 3. Reject invalid boundary duration (24.0 hours is OUTSIDE 24 < D < 504)
    invalid_resp = client.post(
        "/api/v1/thresholds/evaluate",
        json={
            "equation_id": "monga2026_gangtok_at_site",
            "duration_hours": 24.0,
            "intensity_mm_per_hour": 15.0,
        },
    )
    assert invalid_resp.status_code == 200
    invalid_data = invalid_resp.json()
    assert invalid_data["is_valid_duration"] is False
    assert invalid_data["threshold_exceeded"] is None


def test_alert_routes_are_disabled_until_authenticated_access():
    """Alert routes fail closed with a machine-readable reason and no writes."""
    before = asyncio.run(AlertRepository.count())
    listed = client.get("/api/v1/alerts")
    assert listed.status_code == 403
    assert listed.json()["error"]["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"
    one = client.get("/api/v1/alerts/test-alert-id")
    assert one.status_code == 403
    assert one.json()["error"]["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"
    response = client.post("/api/v1/alerts", json={"region_id": "TEST", "summary": "Test-only payload"})
    assert response.status_code == 403
    assert response.json()["error"]["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"
    assert asyncio.run(AlertRepository.count()) == before

def test_feedback_submission_remains_public_but_listing_is_locked(monkeypatch):
    """Public submission remains available; private listing returns a reason code."""
    payload = {
        "reporter_name": "Test Reporter", "contact_info": None,
        "location_name": "Test Location", "latitude": 27.2850, "longitude": 88.5520,
        "observation_type": "slope_crack", "event_timestamp": "2026-11-19T10:00:00Z",
        "description": "Test-only report fixture.", "rainfall_condition": "moderate_rain",
    }
    before = asyncio.run(FeedbackRepository.count())
    async def fake_create(**kwargs):
        return {"report_id": "rpt_test_only", **kwargs, "status": "RECEIVED", "created_at": "2026-11-19T10:00:00+00:00"}
    async def fake_record(**kwargs):
        return None
    monkeypatch.setattr("app.api.v1.endpoints.feedback.FeedbackRepository.create", fake_create)
    monkeypatch.setattr("app.api.v1.endpoints.feedback.AuditRepository.record", fake_record)
    response = client.post("/api/v1/feedback", json=payload)
    assert response.status_code == 201
    assert response.json()["report_id"] == "rpt_test_only"
    listing = client.get("/api/v1/feedback?limit=10")
    assert listing.status_code == 403
    assert listing.json()["error"]["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"
    assert asyncio.run(FeedbackRepository.count()) == before

def test_research_assessment_requires_source_backed_physics_inputs():
    """Manual rainfall summaries must not fabricate a physics assessment."""
    payload = {
        "location_name": "Mangan North Highway Slope",
        "latitude": 27.5020,
        "longitude": 88.5250,
        "slope_degrees": 34.0,
        "lithology_code": "mangan_colluvium",
        "rainfall_duration_hours": 48.0,
        "rainfall_intensity_mm_h": 14.5,
    }
    resp = client.post("/api/v1/assessments/research", json=payload)
    assert resp.status_code == 409
    data = resp.json()
    detail = data["error"]["message"]
    assert detail["status"] == "NOT_EVALUABLE"
    assert "verified_terrain_slope" in detail["missing_inputs"]


def test_providers_status_unconfigured_telemetry():
    """Verify GET /api/v1/providers/status reports live telemetry as NOT_CONFIGURED."""
    resp = client.get("/api/v1/providers/status")
    assert resp.status_code == 200
    data = resp.json()
    providers_by_name = {p["provider_name"]: p for p in data["providers"]}

    assert "IMD_GRIDDED_RAINFALL_DAILY_025DEG" in providers_by_name
    assert providers_by_name["IMD_GRIDDED_RAINFALL_DAILY_025DEG"]["category"] == "HISTORICAL_OBSERVATIONS"

    assert "OPEN_METEO_ECMWF_IFS_025" in providers_by_name
    assert providers_by_name["OPEN_METEO_ECMWF_IFS_025"]["category"] == "NUMERICAL_WEATHER_FORECAST"

    assert "IMD_AWS_LIVE_TELEMETRY" in providers_by_name
    assert providers_by_name["IMD_AWS_LIVE_TELEMETRY"]["status"] == "NOT_CONFIGURED"


def test_cors_and_custom_headers():
    """Verify custom security and governance headers on responses."""
    resp = client.get("/api/v1/health/live")
    assert resp.status_code == 200
    assert resp.headers.get("X-Operational-Eligibility") == "FALSE"
    assert resp.headers.get("X-TerraSentinel-Version") == settings.VERSION
    assert "X-Process-Time" in resp.headers


def test_frontend_static_serving():
    """Verify that root / serves index.html and static assets are delivered."""
    index_resp = client.get("/")
    assert index_resp.status_code == 200
    assert "TerraSentinel" in index_resp.text
    assert "html" in index_resp.headers.get("content-type", "").lower()

    styles_resp = client.get("/styles.css")
    assert styles_resp.status_code == 200
    assert "css" in styles_resp.headers.get("content-type", "").lower()

    api_resp = client.get("/api.js")
    assert api_resp.status_code == 200
    assert "javascript" in api_resp.headers.get("content-type", "").lower()

    app_resp = client.get("/app.js")
    assert app_resp.status_code == 200
    assert "javascript" in app_resp.headers.get("content-type", "").lower()

    assert client.get("/overview.html").status_code == 200
    assert client.get("/static/overview.html").status_code == 404


def test_fusion_assessment_endpoint_is_quarantined_pending_validation():
    """The API must not derive feature windows or emit a risk score."""
    # 1. Steep terrain test
    payload = {
        "location_name": "Gangtok Ridge Test",
        "district": "East Sikkim",
        "latitude": 27.3389,
        "longitude": 88.6065,
        "slope_degrees": 34.0,
        "elevation_m": 1650.0,
        "rainfall_24h_mm": 65.0,
        "rainfall_7d_mm": 180.0,
        "soil_moisture_m3m3": 0.38,
    }
    resp = client.post("/api/v1/assessments/fusion", json=payload)
    assert resp.status_code == 409
    data = resp.json()
    detail = data["error"]["message"]
    assert detail["status"] == "NOT_EVALUABLE"
    assert "validated_nonnegative_meta_learner" in detail["missing_inputs"]

    # 2. Flat ground veto test (slope < 15 deg)
    flat_payload = {
        "location_name": "Imphal Valley Floor",
        "district": "Imphal West",
        "latitude": 24.8170,
        "longitude": 93.9368,
        "slope_degrees": 8.0,
        "elevation_m": 786.0,
        "rainfall_24h_mm": 90.0,
        "rainfall_7d_mm": 200.0,
    }
    flat_resp = client.post("/api/v1/assessments/fusion", json=flat_payload)
    assert flat_resp.status_code == 409


def test_ingestion_trigger_is_locked_and_read_only_status_remains(monkeypatch):
    """The public trigger does not initiate a network scan."""
    metrics_resp = client.get("/api/v1/models/metrics")
    assert metrics_resp.status_code == 503
    m_data = metrics_resp.json()["error"]["message"]
    assert m_data["status"] == "QUARANTINED_PENDING_RETRAINING"
    assert "non-negative" in m_data["reason"]
    async def unexpected_scan(*args, **kwargs):
        raise AssertionError("Forecast scan must not run through the locked public trigger")
    monkeypatch.setattr("app.api.v1.endpoints.ingestion.ingestion_scheduler.trigger_batch_forecast_scan", unexpected_scan)
    response = client.post("/api/v1/ingestion/trigger")
    assert response.status_code == 403
    assert response.json()["error"]["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"
    assert client.get("/api/v1/ingestion/runs?limit=5").status_code == 200

def test_legacy_sensitive_routes_and_root_catalog():
    """The JSON status page mirrors registered routes and locked routes fail closed."""
    before_feedback = asyncio.run(FeedbackRepository.count())
    before_alerts = asyncio.run(AlertRepository.count())
    smoke_resp = client.get("/", headers={"Accept": "application/json"})
    assert smoke_resp.status_code == 200
    smoke_data = smoke_resp.json()
    assert smoke_data["status"] == "ONLINE"
    endpoints = smoke_data["endpoints"]
    reported = {(item["path"], method) for item in endpoints for method in item["methods"]}
    registered = {
        (path, method.upper())
        for path, operations in app.openapi()["paths"].items()
        if path.startswith("/api/")
        for method in operations
        if method.lower() in {"get", "post", "put", "patch", "delete"}
    }
    assert len(registered) > 0
    assert reported == registered
    locked = {(item["path"], method): item for item in endpoints if item.get("access") == "LOCKED" for method in item["methods"]}
    for route_key in (
        ("/api/v1/feedback", "GET"),
        ("/api/v1/alerts", "GET"),
        ("/api/v1/ingestion/trigger", "POST"),
        ("/api/subscribers/test-sms", "POST"),
    ):
        entry = locked[route_key]
        assert entry["http_status"] == 403
        assert entry["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"

    assert client.get("/api/ner-zones").status_code == 410
    assert client.post("/api/predict", json={"rainfall_1d": 55.0}).status_code == 410
    assert client.get("/api/evacuation-route?zone_id=ner-03").status_code == 410
    report_payload = {"reporter_name":"Test Reporter", "location_name":"Test Location", "latitude":27.502, "longitude":88.525, "observation_type":"slope_crack", "description":"Test-only payload."}
    subscriber_payload = {"name":"Test Subscriber", "phone_number":"+910000000000", "channel":"SMS"}
    locked_responses = [
        client.get("/api/community-reports"),
        client.post("/api/community-reports", json=report_payload),
        client.get("/api/subscribers"),
        client.post("/api/subscribers", json=subscriber_payload),
        client.delete("/api/subscribers?phone_number=%2B910000000000"),
        client.post("/api/subscribers/test-sms", json={"phone_number":"+910000000000"}),
        client.get("/api/alerts"),
    ]
    for response in locked_responses:
        assert response.status_code == 403
        assert response.json()["error"]["reason_code"] == "ACCESS_CONTROL_NOT_CONFIGURED"
    assert asyncio.run(FeedbackRepository.count()) == before_feedback
    assert asyncio.run(AlertRepository.count()) == before_alerts



def test_threshold_api_resolves_exact_ids_and_rejects_bad_or_ambiguous_aliases(monkeypatch):
    """The API does not silently select a different registered equation."""
    from app.services.threshold_contracts import THRESHOLD_ALIASES
    from app.services.threshold_monitor import threshold_monitor

    def evaluate(identifier):
        return client.post("/api/v1/thresholds/evaluate", json={
            "equation_id": identifier,
            "duration_hours": 48.0,
            "intensity_mm_per_hour": 15.0,
        })

    entries = threshold_monitor.list_thresholds()
    assert entries
    for entry in entries:
        response = evaluate(entry.threshold_id)
        assert response.status_code == 200, (entry.threshold_id, response.text)
        assert response.json()["equation_id"] == entry.threshold_id

    response = evaluate("harilal2019_gangtok_local")
    assert response.status_code == 200
    assert response.json()["equation_id"] == "harilal2019_gangtok_local"

    for identifier in ("unregistered-gangtok", "monga2026_gangtok_at_site_typo", "invalid-neh"):
        response = evaluate(identifier)
        assert response.status_code == 404
        assert "Unknown threshold equation ID or alias" in response.json()["error"]["message"]

    for alias in ("gangtok", "kalimpong", "regional"):
        response = evaluate(alias)
        assert response.status_code == 422
        assert "Ambiguous threshold alias" in response.json()["error"]["message"]

    response = evaluate("neh")
    assert response.status_code == 200
    assert response.json()["equation_id"] == "monga2026_neh_regional"

    monkeypatch.setitem(THRESHOLD_ALIASES, "harilal2019_gangtok_local", ("monga2026_gangtok_at_site",))
    response = evaluate("harilal2019_gangtok_local")
    assert response.status_code == 200
    assert response.json()["equation_id"] == "harilal2019_gangtok_local"


def test_threshold_status_returns_each_recorded_citation_and_doi(monkeypatch):
    """Registry values remain unmodified and missing DOIs are null."""
    from copy import deepcopy
    from app.services.threshold_monitor import threshold_monitor

    entries = threshold_monitor.list_thresholds()
    response = client.get("/api/v1/thresholds/status")
    assert response.status_code == 200
    by_id = {entry["equation_id"]: entry for entry in response.json()["registry"]}
    assert len(by_id) == len(entries)
    for threshold in entries:
        item = by_id[threshold.threshold_id]
        assert item["citation"] == threshold.provenance.get("citation")
        assert item["doi"] == threshold.provenance.get("doi")
        assert item["citation_verification_status"] == "REGISTRY_PROVIDED_NOT_INDEPENDENTLY_VERIFIED"

    without_doi = deepcopy(entries[0])
    without_doi.provenance.pop("doi", None)
    monkeypatch.setattr(threshold_monitor, "list_thresholds", lambda: [without_doi])
    response = client.get("/api/v1/thresholds/status")
    assert response.status_code == 200
    item = response.json()["registry"][0]
    assert item["citation"] == without_doi.provenance.get("citation")
    assert item["doi"] is None
    assert item["citation_verification_status"] == "REGISTRY_PROVIDED_NOT_INDEPENDENTLY_VERIFIED"


def test_harilal_evaluation_compares_in_mm_per_hour():
    """Daily-native equations must be compared and returned in the API's hourly units."""
    examples = (
        ("harilal2019_gangtok_local", 100.0 * 2.0 ** (-0.92)),
        ("harilal2019_sikkim_regional", 43.26 * 2.0 ** (-0.78)),
    )
    for identifier, expected_native in examples:
        expected_hourly = expected_native / 24.0
        for intensity, expected_exceeded in ((expected_hourly * 1.1, True), (expected_hourly * 0.9, False)):
            response = client.post("/api/v1/thresholds/evaluate", json={
                "equation_id": identifier,
                "duration_hours": 48.0,
                "intensity_mm_per_hour": intensity,
            })
            assert response.status_code == 200, (identifier, response.text)
            result = response.json()
            assert result["equation_id"] == identifier
            assert result["threshold_intensity_mm_h"] == pytest.approx(round(expected_hourly, 3))
            assert result["critical_rainfall_mm"] == pytest.approx(round(expected_native * 2.0, 2))
            assert result["threshold_exceeded"] is expected_exceeded


def test_threshold_api_rejects_unsupported_native_intensity_units(monkeypatch):
    """An unknown unit must not be silently presented as mm/hour."""
    from dataclasses import replace
    from app.services.threshold_monitor import threshold_monitor

    equation = replace(threshold_monitor.get_threshold("harilal2019_gangtok_local"), native_intensity_unit="unsupported-unit")
    monkeypatch.setattr(threshold_monitor, "get_threshold", lambda identifier: equation)
    response = client.post("/api/v1/thresholds/evaluate", json={
        "equation_id": "harilal2019_gangtok_local",
        "duration_hours": 48.0,
        "intensity_mm_per_hour": 2.0,
    })
    assert response.status_code == 503
    assert "Unsupported native threshold intensity unit" in response.json()["error"]["message"]


@pytest.mark.parametrize(
    "extra, expected_fields",
    [
        ({"station_or_district": "Gangtok"}, ("station_or_district",)),
        ({"cumulative_rainfall_mm": 100.0}, ("cumulative_rainfall_mm",)),
        ({"station_or_district": "Gangtok", "cumulative_rainfall_mm": 100.0},
         ("station_or_district", "cumulative_rainfall_mm")),
        ({"station_or_district": ""}, ("station_or_district",)),
        ({"cumulative_rainfall_mm": 0.0}, ("cumulative_rainfall_mm",)),
    ],
)
def test_threshold_evaluate_rejects_non_null_unsupported_fields(extra, expected_fields):
    """Never imply ignored location or cumulative rainfall inputs were checked."""
    payload = {
        "equation_id": "monga2026_gangtok_at_site",
        "duration_hours": 48.0,
        "intensity_mm_per_hour": 15.0,
        **extra,
    }
    response = client.post("/api/v1/thresholds/evaluate", json=payload)
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "not supported for threshold evaluation" in message
    assert "location applicability and cumulative rainfall are not checked" in message
    for field in expected_fields:
        assert field in message


def test_threshold_evaluate_omitted_and_null_unsupported_fields_behave_identically():
    """Omitted/null fields remain compatible and never imply they were checked."""
    payload = {
        "equation_id": "monga2026_gangtok_at_site",
        "duration_hours": 48.0,
        "intensity_mm_per_hour": 15.0,
    }
    omitted = client.post("/api/v1/thresholds/evaluate", json=payload)
    nulls = client.post("/api/v1/thresholds/evaluate", json={
        **payload, "station_or_district": None, "cumulative_rainfall_mm": None,
    })
    assert omitted.status_code == 200
    assert nulls.status_code == 200
    assert omitted.json() == nulls.json()


def test_unmapped_research_assessment_exposes_global_reference_without_alert(monkeypatch):
    from app.db.repository import AuditRepository, ResearchAssessmentRepository
    async def fake_record(**kwargs):
        return None
    monkeypatch.setattr(AuditRepository, "record", fake_record)

    def forbidden(*args, **kwargs):
        raise AssertionError("A research screening must not persist assessments or alerts")
    monkeypatch.setattr(AlertRepository, "create", forbidden)
    monkeypatch.setattr(ResearchAssessmentRepository, "create", forbidden)
    payload = {
        "location_name": "Upper Siang research screening",
        "latitude": 28.5,
        "longitude": 95.0,
        "slope_degrees": 34.0,
        "lithology_code": "unspecified",
        "rainfall_duration_hours": 48.0,
        "rainfall_intensity_mm_h": 5.0,
    }
    response = client.post("/api/v1/assessments/research", json=payload)
    assert response.status_code == 409
    detail = response.json()["error"]["message"]
    assert detail["status"] == "NOT_EVALUABLE"
    assert "verified_terrain_slope" in detail["missing_inputs"]
    t = detail["threshold_screening"]
    assert t["equation_id"] == "caine1980_global_fallback"
    assert t["selection_basis"] == "GLOBAL_REFERENCE_FALLBACK"
    assert t["operational_warning_eligible"] is False
    assert "not a locally calibrated" in t["scientific_disclaimer"]


def test_threshold_evaluate_declares_unverified_source_and_location():
    """Valid and out-of-domain screening responses must not imply source or location verification."""
    base = {"equation_id": "harilal2019_gangtok_local", "intensity_mm_per_hour": 2.0}
    valid = client.post("/api/v1/thresholds/evaluate", json={**base, "duration_hours": 48.0})
    assert valid.status_code == 200
    body = valid.json()
    assert body["rainfall_source_verified"] is False
    assert body["geographic_applicability"] == "NOT_CHECKED"
    assert body["operational_warning_eligible"] is False
    assert "not verified" in body["scientific_disclaimer"]

    outside = client.post("/api/v1/thresholds/evaluate", json={**base, "duration_hours": 0.01})
    assert outside.status_code == 200
    body = outside.json()
    assert body["is_valid_duration"] is False
    assert body["rainfall_source_verified"] is False
    assert body["geographic_applicability"] == "NOT_CHECKED"
    assert body["operational_warning_eligible"] is False


@pytest.mark.parametrize("quality, expected_status", [
    ("COMPLETE", "FORECAST_SCREENING_ONLY"),
    ("INCOMPLETE", "FORECAST_DATA_INCOMPLETE"),
])
def test_openmeteo_poll_preserves_forecast_time_and_safety_metadata(monkeypatch, quality, expected_status):
    import asyncio
    from app.services.ingestion.scheduler import ingestion_scheduler

    class FixtureProvider:
        async def fetch_forecast(self, *args, **kwargs):
            return {
                "rain_24h_mm": 24.0 if quality == "COMPLETE" else None,
                "rain_72h_mm": 72.0 if quality == "COMPLETE" else None,
                "forecast_window_start": "2025-06-01T13:00:00+00:00",
                "forecast_window_ends": {"24h": "2025-06-02T13:00:00+00:00"},
                "retrieved_at": "2025-06-01T12:30:00+00:00",
                "forecast_data_quality": quality,
            }

    def forbidden(*args, **kwargs):
        raise AssertionError("Forecast polling must not create alerts")
    monkeypatch.setattr(AlertRepository, "create", forbidden)

    async def exercise():
        return await ingestion_scheduler._scan_single_station(
            ingestion_scheduler.monitoring_stations[0], FixtureProvider(), None, asyncio.Semaphore(1)
        )
    record, alert, error = asyncio.run(exercise())
    assert record["status"] == expected_status
    assert record["forecast_window_start"] == "2025-06-01T13:00:00+00:00"
    assert record["forecast_data_quality"] == quality
    assert record["is_observed_rainfall"] is False
    assert record["operational_warning_eligible"] is False
    assert record["threshold_status"] == "NOT_EVALUATED_FORECAST_NOT_OBSERVED"
    assert record["risk_score"] is None
    assert record["physics_fos"] is None
    assert record["ml_probability"] is None
    assert alert is None
    assert error is None


@pytest.mark.parametrize("terrain_status, integrity, metadata, expected_overall", [
    ("RESEARCH_ONLY", "verified", "verified", "READY"),
    ("NOT_READY", "failed", "failed", "NOT_READY"),
])
def test_readiness_uses_terrain_validation_not_file_presence(monkeypatch, terrain_status, integrity, metadata, expected_overall):
    from app.services.terrain_service import terrain_service
    calls = []
    def validation():
        calls.append(True)
        return {
            "status": terrain_status,
            "data_integrity_status": integrity,
            "metadata_validation_status": metadata,
            "source_provenance_status": "research_archive_unverified_source",
            "operational_eligible": False,
            "reason": "Fixture validation result; not operational approval.",
        }
    monkeypatch.setattr(terrain_service, "get_validation_status", validation)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    result = response.json()
    assert calls == [True]
    terrain = next(component for component in result["components"] if component["name"] == "terrain_service")
    assert terrain["status"] == terrain_status
    assert f"Integrity: {integrity}" in terrain["detail"]
    assert f"metadata: {metadata}" in terrain["detail"]
    assert "research_archive_unverified_source" in terrain["detail"]
    assert "operational eligibility: false" in terrain["detail"]
    assert result["status"] == expected_overall
