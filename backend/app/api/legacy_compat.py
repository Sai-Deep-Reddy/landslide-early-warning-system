"""Retained compatibility endpoints and genuine community-report persistence.

The former zone, prediction, and evacuation endpoints are explicitly retired:
they used generated environmental inputs or invented route data.
"""

import re
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query, HTTPException, status
from pydantic import BaseModel, Field
from app.api.route_policy import locked_access_exception, locked_route_openapi_extra, locked_route_responses

logger = logging.getLogger("terrasentinel.compat")

legacy_router = APIRouter(prefix="/api", tags=["Legacy Compatibility & Audit Remediation"])

class PredictRequest(BaseModel):
    """Deprecated request shape retained solely for an explicit 410 response."""
    rainfall_1d: Optional[float] = None


class CommunityReportPayload(BaseModel):
    reporter_name: str = Field(..., min_length=2, max_length=100)
    location_name: str = Field(..., min_length=2, max_length=150)
    latitude: float = Field(..., ge=20.0, le=32.0)
    longitude: float = Field(..., ge=85.0, le=98.0)
    observation_type: str = Field("slope_crack")
    rainfall_condition: Optional[str] = Field("moderate_rain")
    description: Optional[str] = Field(None, max_length=1000)
    contact_info: Optional[str] = Field(None, max_length=100)


class SubscriberPayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    phone_number: str = Field(..., min_length=7, max_length=20)
    channel: str = Field("SMS", pattern="^(SMS|WHATSAPP)$")


class TestSmsPayload(BaseModel):
    phone_number: str
    message: Optional[str] = "TerraSentinel Research Alert Test"


# ================= 1. /api/ner-zones (Audit Finding [F1]) =================
@legacy_router.get("/ner-zones")
async def get_ner_zones():
    """Retrieve NER monitoring zones (ner-01 to ner-08).
    Dynamically evaluated with 30m SRTM DEM slopes, real forecast feeds, and Monotonic ML scores.
    """
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Disabled: this legacy endpoint generated rainfall, terrain, and risk values without source-backed inputs. Use provider-status and coverage endpoints until the trigger-first pipeline is implemented.",
    )

# ================= 2. /api/predict (Audit Finding [F4]) =================
@legacy_router.post("/predict")
async def legacy_predict(req: PredictRequest):
    """Predict landslide risk score using Monotonic XGBoost & Stacking Meta-Learner
    instead of the arbitrary 40/30/20/10 heuristic formula.
    """
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Disabled: this legacy endpoint inferred missing rainfall windows, terrain, and soil moisture. It cannot produce a real risk score.",
    )

# ================= 3. /api/evacuation-route (Audit Finding [F3]) =================
@legacy_router.get("/evacuation-route")
async def get_evacuation_route(zone_id: str = Query("ner-03")):
    """Compute real graph-based evacuation path using NetworkX Dijkstra shortest path
    instead of static hardcoded route arrays.
    """
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Disabled: the legacy evacuation graph uses invented roads, shelters, distances, and hazard states. A route can be enabled only from an authoritative road and shelter dataset.",
    )

# ================= 4. /api/community-reports (restricted) =================
@legacy_router.get("/community-reports", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def list_community_reports():
    """Legacy report listing is disabled pending authenticated access."""
    raise locked_access_exception("Community-report routes are disabled until authenticated access is implemented.")


@legacy_router.post("/community-reports", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def create_community_report():
    """Legacy report submission is disabled; use the canonical public feedback route."""
    raise locked_access_exception("Use the canonical feedback submission route; legacy community-report routes are disabled.")


# ================= 5. /api/subscribers (restricted) =================
@legacy_router.get("/subscribers", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def get_subscribers():
    """Subscriber listing is disabled pending authenticated access."""
    raise locked_access_exception("Subscriber routes are disabled until authenticated access is implemented.")


@legacy_router.post("/subscribers", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def add_subscriber():
    """Subscriber creation is disabled pending authenticated access."""
    raise locked_access_exception("Subscriber routes are disabled until authenticated access is implemented.")


@legacy_router.delete("/subscribers", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def delete_subscriber():
    """Subscriber deletion is disabled pending authenticated access."""
    raise locked_access_exception("Subscriber routes are disabled until authenticated access is implemented.")


@legacy_router.post("/subscribers/test-sms", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def test_sms():
    """Simulated notification action is disabled pending authenticated access."""
    raise locked_access_exception("Subscriber routes are disabled until authenticated access is implemented.")


# ================= 6. /api/alerts (restricted) =================
@legacy_router.get("/alerts", openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses())
async def get_active_alerts():
    """Legacy alert listing is disabled pending authenticated access."""
    raise locked_access_exception("Alert routes are disabled until authenticated access is implemented.")
