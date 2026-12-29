"""Ingestion Management Endpoints
Milestone 8 - Trigger live numerical forecast scans, list recent ingestion runs and monitoring stations.
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.services.ingestion.scheduler import ingestion_scheduler
from app.db.repository import IngestionRunRepository
from app.api.route_policy import locked_access_exception, locked_route_openapi_extra, locked_route_responses

router = APIRouter(tags=["Data Ingestion & Scheduled Polling"])

class IngestionRunResponse(BaseModel):
    run_id: str
    scan_started_at: str
    scan_completed_at: str
    status: str
    stations_scanned: int
    alerts_generated: int
    station_assessments: List[Dict[str, Any]]
    errors: List[str]
    governance_notice: str


class IngestionHistoryItem(BaseModel):
    run_id: str
    provider_name: str
    status: str
    records_processed: int
    source_resolution: Optional[str] = None
    notes: Optional[str] = None
    executed_at: str


class StationItem(BaseModel):
    station_id: str
    name: str
    state: str
    district: str
    latitude: float
    longitude: float
    default_slope_deg: Optional[float] = None
    elevation_m: Optional[float] = None


@router.post(
    "/ingestion/trigger", response_model=IngestionRunResponse,
    openapi_extra=locked_route_openapi_extra(), responses=locked_route_responses(),
)
async def trigger_forecast_scan():
    """Forecast polling is disabled until authenticated access is implemented."""
    raise locked_access_exception("Forecast-ingestion trigger is disabled until authenticated access is implemented.")


@router.get("/ingestion/runs", response_model=List[IngestionHistoryItem])
async def list_ingestion_runs(limit: int = Query(20, ge=1, le=100)):
    """Retrieve history of ingestion and audit runs recorded in persistent SQLite."""
    runs = await IngestionRunRepository.list_runs(limit=limit)
    return [IngestionHistoryItem(**r) for r in runs]


@router.get("/ingestion/stations", response_model=List[StationItem])
async def list_monitoring_stations():
    """Retrieve the list of primary landslide monitoring stations across Northeast India."""
    return [StationItem(**s) for s in ingestion_scheduler.monitoring_stations]
