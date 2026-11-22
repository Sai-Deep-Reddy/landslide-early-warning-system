"""Research alert API routes; access is disabled pending authentication."""

from typing import Optional
from fastapi import APIRouter, Query
from app.models.schemas import PaginatedAlertsResponse, AlertItem, AlertCreateRequest
from app.api.route_policy import locked_access_exception, locked_route_openapi_extra, locked_route_responses

router = APIRouter(tags=["Alerts & Early Warning"])


@router.get(
    "/alerts", response_model=PaginatedAlertsResponse,
    openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses(),
)
async def list_alerts(
    region_id: Optional[str] = Query(None, description="Filter by region"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Alert listing is disabled until authenticated access is implemented."""
    raise locked_access_exception("Alert routes are disabled until authenticated access is implemented.")


@router.get(
    "/alerts/{alert_id}", response_model=AlertItem,
    openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses(),
)
async def get_alert(alert_id: str):
    """Single-alert access is disabled until authenticated access is implemented."""
    raise locked_access_exception("Alert routes are disabled until authenticated access is implemented.")


@router.post(
    "/alerts", response_model=AlertItem,
    openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses(),
)
async def create_alert(alert_in: AlertCreateRequest):
    """Alert creation is disabled until authenticated access is implemented."""
    raise locked_access_exception("Alert routes are disabled until authenticated access is implemented.")
