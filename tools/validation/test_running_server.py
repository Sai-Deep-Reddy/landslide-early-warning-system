"""Read-only HTTP checks for the running local research server.

Run explicitly: python -m pytest tools/validation/test_running_server.py -q
Does not submit reports, invoke forecasts, or alter scientific inputs.
"""
import httpx
import pytest
BASE = "http://127.0.0.1:8000"

@pytest.mark.parametrize("path", ["/", "/docs", "/openapi.json", "/api/v1/health/live", "/api/v1/health/ready", "/api/v1/system/status", "/api/v1/monitoring/status", "/api/v1/thresholds/status", "/api/v1/landslides/events?limit=2", "/api/v1/data/coverage"])
def test_registered_read_endpoint(path):
    with httpx.Client(timeout=60) as client:
        response = client.get(BASE + path)
    assert response.status_code == 200, (path, response.text[:500])
    if path == "/":
        assert "Historical inventory" in response.text
        assert "Submit a field report" in response.text
    if path == "/api/v1/monitoring/status":
        assert response.json()["threshold_breaches"] is None
        assert response.json()["operational_warning_eligible"] is False

@pytest.mark.parametrize("path", ["/api/v1/feedback", "/api/v1/alerts"])
def test_restricted_records_are_not_public(path):
    with httpx.Client(timeout=20) as client:
        assert client.get(BASE + path).status_code == 403
