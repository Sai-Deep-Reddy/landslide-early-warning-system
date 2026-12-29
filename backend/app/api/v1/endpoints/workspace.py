"""Read-only research workspace. No observed-rainfall feed is implied."""
from datetime import datetime, timezone
from fastapi import APIRouter
from app.db.forecast_repository import ForecastSnapshotRepository
from app.services.ingestion.scheduler import ingestion_scheduler

router = APIRouter(tags=["Research workspace"])

@router.get("/monitoring/status")
async def monitoring_status():
    return {
        "governance": "RESEARCH_ONLY",
        "operational_warning_eligible": False,
        "observation_status": "NOT_CONFIGURED",
        "threshold_breach_status": "NOT_EVALUABLE_NO_OBSERVATION_PROVIDER",
        "threshold_breaches": None,
        "physics_status": "QUARANTINED_PENDING_SITE_INPUTS",
        "ml_status": "QUARANTINED_PENDING_RETRAINING",
        "fusion_status": "QUARANTINED_PENDING_INDEPENDENT_VALIDATION",
        "scheduler": ingestion_scheduler.scheduler_summary(),
        "stations": ingestion_scheduler.monitoring_stations,
        "forecast_snapshots": await ForecastSnapshotRepository.latest(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "notice": "Configured locations are not verified instrumented stations. Forecast snapshots are not observations. No data does not mean low risk.",
    }


@router.get("/monitoring/latest")
async def monitoring_latest():
    """Return latest threshold and environmental evaluations for all monitoring stations."""
    latest = await ForecastSnapshotRepository.latest()
    return {
        "status": "ONLINE",
        "governance": "RESEARCH_ONLY",
        "operational_warning_eligible": False,
        "stations_count": len(latest),
        "evaluations": latest,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/monitoring/breaches")
async def monitoring_breaches():
    """Return only stations currently exceeding an empirical research threshold or Caine baseline."""
    latest = await ForecastSnapshotRepository.latest()
    breaches = [
        item for item in latest
        if (
            (item.get("forecast") or {}).get("threshold_breached") is True
            or ((item.get("forecast") or {}).get("threshold_screening") or {}).get("screening_breached") is True
        )
    ]
    return {
        "status": "ONLINE",
        "governance": "RESEARCH_ONLY",
        "operational_warning_eligible": False,
        "breaches_count": len(breaches),
        "breached_stations": breaches,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/monitoring/areas/{area_id}")
async def monitoring_area(area_id: str):
    """Return latest threshold evaluation for a specific area/station."""
    latest = await ForecastSnapshotRepository.latest()
    target_id = area_id.upper()
    for item in latest:
        stn_id = (item.get("station_id") or "").upper()
        name = ((item.get("forecast") or {}).get("name") or "").upper()
        if target_id in (stn_id, name, f"STN_{name}"):
            return item
    from fastapi import HTTPException
    raise HTTPException(status_code=404, detail=f"Monitoring area or station '{area_id}' not found.")
