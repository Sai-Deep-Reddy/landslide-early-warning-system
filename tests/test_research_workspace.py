"""Research contract integration tests replacing retired operational assumptions."""
import asyncio
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app
from app.config import settings
from app.services.cap_alert import build_alert, approve, OperationalWarningDisabled
from app.services.alert_service import alert_service
from app.services.ingestion.live_telemetry import LiveTelemetryProvider
from app.services.ml_engine import MLEngine
from app.services.ingestion.scheduler import IngestionScheduler
from app.db.forecast_repository import ForecastSnapshotRepository
from app.db.repository import FeedbackRepository

client = TestClient(app)

@pytest.mark.parametrize("status", ["Actual", "Draft", "Exercise", "Test"])
def test_cap_export_cannot_bypass_research_lock(status):
    with pytest.raises(OperationalWarningDisabled):
        build_alert("HIGH", 27.5, 88.5, "Test fixture", 0.9, status=status)


def test_officer_string_cannot_authorise_warning():
    with pytest.raises(OperationalWarningDisabled):
        approve("<alert/>", "officer")

@pytest.mark.parametrize("method", ["get_active_alerts", "get_field_reports", "add_field_report"])
def test_legacy_alert_services_fail_closed(method):
    with pytest.raises(OperationalWarningDisabled):
        getattr(alert_service, method)()


def test_live_flag_does_not_invent_provider(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_LIVE_TELEMETRY", True)
    assert LiveTelemetryProvider().is_configured() is False


def test_direct_ml_loader_cannot_deserialize(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Quarantined model must never be deserialized")
    monkeypatch.setattr("app.services.ml_engine.joblib.load", forbidden)
    engine = MLEngine()
    engine._ensure_loaded()
    assert engine._model is None
    assert engine.predict_probability({}, 35, 1000) is None


def test_monitoring_contract_does_not_claim_all_clear():
    response = client.get("/api/v1/monitoring/status")
    assert response.status_code == 200
    data = response.json()
    assert data["threshold_breaches"] is None
    assert data["observation_status"] == "NOT_CONFIGURED"
    assert data["operational_warning_eligible"] is False
    assert len({s["state"] for s in data["stations"] if s["state"] != "West Bengal"}) == 8
    assert data["scheduler"]["automated_polling_interval_seconds"] == settings.MONITORING_INTERVAL_SECONDS


def test_forecast_storage_is_separate_and_idempotent():
    from app.db.database import db_manager

    fixture = {"station_id": "TEST_FIXTURE", "rain_24h_mm": 12.0}

    async def exercise():
        try:
            await ForecastSnapshotRepository.save("TEST_RUN", "2020-01-01T00:00:00+00:00", [fixture])
            await ForecastSnapshotRepository.save("TEST_RUN", "2020-01-01T00:00:00+00:00", [fixture])
            rows = await ForecastSnapshotRepository.latest()
            return [r for r in rows if r["station_id"] == "TEST_FIXTURE"]
        finally:
            async with db_manager.session() as conn:
                await conn.execute(
                    "DELETE FROM forecast_snapshots WHERE run_id = $1 AND station_id = $2",
                    "TEST_RUN", "TEST_FIXTURE",
                )

    result = asyncio.run(exercise())
    assert len(result) == 1
    assert result[0]["forecast"]["is_observed_rainfall"] is False
    assert result[0]["forecast"]["operational_warning_eligible"] is False


def test_feedback_without_description_is_persisted_unverified():
    from app.db.database import db_manager

    response = client.post("/api/v1/feedback", json={
        "reporter_name": "Test fixture", "location_name": "Test fixture location",
        "latitude": 27.3, "longitude": 88.6, "observation_type": "slope_crack",
        "event_timestamp": "2020-01-01T00:00:00Z"
    })
    assert response.status_code == 201
    item = response.json()
    assert item["status"] == "RECEIVED"
    assert item["evidence_url"] is None

    async def fetch_and_cleanup():
        try:
            return await FeedbackRepository.get_by_id(item["report_id"])
        finally:
            async with db_manager.session() as conn:
                await conn.execute("DELETE FROM feedback_reports WHERE report_id = $1", item["report_id"])

    stored = asyncio.run(fetch_and_cleanup())
    assert stored["description"] is None
    assert stored["status"] != "VERIFIED"

@pytest.mark.parametrize("path", ["/api/v1/feedback", "/api/v1/alerts"])
def test_sensitive_listing_remains_locked(path):
    assert client.get(path).status_code == 403


def test_root_keeps_research_governance():
    response = client.get("/", headers={"Accept": "application/json"})
    assert response.status_code == 200
    assert response.json()["operational_warning_eligible"] is False
