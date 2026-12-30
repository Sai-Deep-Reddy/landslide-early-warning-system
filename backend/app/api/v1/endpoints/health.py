"""Health & System Status Endpoints
Live, Ready, and Full System Operational Status checks.
"""

import csv
import math
from datetime import datetime, timezone

from fastapi import APIRouter

from app.config import settings
from app.db.database import db_manager
from app.db.repository import FeedbackRepository, AlertRepository, ResearchAssessmentRepository
from app.models.schemas import (
    LivenessResponse,
    ReadinessResponse,
    ReadinessComponent,
    SystemStatusResponse,
)
from app.services.fusion_model import fusion_model
from app.services.ingestion.scheduler import ingestion_scheduler
from app.services.physics_engine import physics_engine
from app.services.terrain_service import terrain_service
from app.services.threshold_monitor import threshold_monitor, summarize_threshold_statuses

router = APIRouter(tags=["Health & System Status"])


def _check_physics_engine() -> tuple[bool, str]:
    """Verify the pure-NumPy/stdlib Iverson (2000) engine is importable and runnable."""
    try:
        from app.physics.iverson import response_function

        r_val = float(response_function(1.0))
        if not math.isfinite(r_val) or r_val <= 0.0:
            return False, f"Iverson response function returned unexpected value: {r_val}"
        return True, (
            f"Iverson (2000) analytical engine runnable (pure stdlib/NumPy, no scipy); "
            f"loaded profiles: {len(physics_engine.profiles)}; "
            f"R(1.0)={r_val:.4f}. Research-only (site inputs required per slope)."
        )
    except Exception as exc:
        return False, f"Iverson physics engine check failed: {exc}"


async def _inventory_counts() -> dict:
    """Read derived inventory counts from canonical_events.csv without pretending a damaged file is empty."""
    canonical_path = settings.APP_DIR / "data" / "landslides" / "processed" / "canonical_events.csv"
    try:
        total = 0
        high_conf = 0
        with open(canonical_path, "r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ValueError("canonical_events.csv has no header row")
            for row in reader:
                total += 1
                if str(row.get("training_eligibility", "")).strip().lower() == "true":
                    high_conf += 1
    except (OSError, ValueError, csv.Error) as error:
        return {
            "landslide_inventory_status": "UNAVAILABLE_INTEGRITY_ERROR",
            "landslide_inventory_reason": str(error),
            "landslide_events_canonical": None,
            "landslide_events_high_confidence": None,
        }
    return {
        "landslide_inventory_status": "AVAILABLE_DERIVED_FROM_MANIFEST_VERIFIED_SOURCES",
        "landslide_inventory_source": canonical_path.name,
        "landslide_events_canonical": total,
        "landslide_events_high_confidence": high_conf,
    }


@router.get("/health/live", response_model=LivenessResponse)
async def get_liveness():
    """Liveness probe: returns 200 if the process is running."""
    return LivenessResponse(
        status="alive",
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/health/ready", response_model=ReadinessResponse)
async def get_readiness():
    """Readiness probe: verifies Postgres DB, terrain DEM, threshold registry, and Iverson physics engine."""
    components = []

    # 1. Database (PostgreSQL / PostGIS)
    db_health = await db_manager.health_check()
    db_ok = bool(db_health.get("connected", False))
    db_detail = db_health.get("db_url") or "PostgreSQL"
    if not db_ok and db_health.get("error"):
        db_detail = f"{db_detail} — {db_health['error']}"
    components.append(
        ReadinessComponent(
            name="database_postgres",
            status="READY" if db_ok else "NOT_READY",
            detail=db_detail,
        )
    )

    # 2. Terrain: verify artifacts, not just file presence.
    terrain_validation = terrain_service.get_validation_status()
    terrain_ok = terrain_validation["status"] == "RESEARCH_ONLY"
    components.append(
        ReadinessComponent(
            name="terrain_service",
            status=terrain_validation["status"],
            detail=(
                f"Integrity: {terrain_validation['data_integrity_status']}; "
                f"metadata: {terrain_validation['metadata_validation_status']}; "
                f"source provenance: {terrain_validation['source_provenance_status']}; "
                "operational eligibility: false. "
                + terrain_validation["reason"]
            ),
        )
    )

    # 3. Threshold Registry
    thresh_list = threshold_monitor.list_thresholds()
    counts = summarize_threshold_statuses(thresh_list)
    thresh_ok = counts["registered"] > 0
    components.append(
        ReadinessComponent(
            name="threshold_registry",
            status="RESEARCH_ONLY" if thresh_ok else "NOT_READY",
            detail=(
                f"Registered: {counts['registered']}; candidates: {counts['candidate']}; "
                f"provisional: {counts['provisional']}; registry-marked active and validated: {counts['active']}. "
                "Registry presence is not operational approval."
            ),
        )
    )

    # 4. Physics engine (Iverson 2000 analytical engine runnable without scipy)
    physics_ok, physics_detail = _check_physics_engine()
    components.append(
        ReadinessComponent(
            name="physics_engine",
            status="RESEARCH_ONLY" if physics_ok else "NOT_READY",
            detail=physics_detail,
        )
    )

    # 5. External weather provider (Open-Meteo live forecast & elevation)
    components.append(
        ReadinessComponent(
            name="open_meteo_api",
            status="CONFIGURED",
            detail="Live forecast, soil moisture, and elevation endpoints available via /api/v1/weather/ne-live and /api/v1/terrain.",
        )
    )

    overall_status = "READY" if (db_ok and terrain_ok and thresh_ok and physics_ok) else "NOT_READY"

    return ReadinessResponse(
        status=overall_status,
        database=db_health,
        components=components,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/system/status", response_model=SystemStatusResponse)
async def get_system_status():
    """Detailed system status including scientific governance, providers, engine health, and records.

    Degrades gracefully (HTTP 200 with null counts and error metadata) if PostgreSQL is unreachable.
    """
    providers_summary = {}
    for p in ingestion_scheduler.get_all_provider_statuses():
        providers_summary[p["provider_name"]] = p["status"]
    providers_summary["OPEN_METEO_LIVE_API"] = "AVAILABLE_LIVE_QUERY"

    physics_ok, physics_detail = _check_physics_engine()

    db_status = "CONNECTED"
    db_error = None
    feedback_count = None
    alerts_count = None
    assessments_count = None
    try:
        feedback_count = await FeedbackRepository.count()
        alerts_count = await AlertRepository.count()
        assessments_count = len(await ResearchAssessmentRepository.list_all(limit=1000))
    except Exception as exc:
        db_status = "DEGRADED_UNAVAILABLE"
        db_error = str(exc)

    records_loaded = {
        "database_status": db_status,
        "database_error": db_error,
        "feedback_reports": feedback_count,
        "alerts_recorded": alerts_count,
        "research_assessments": assessments_count,
        "geotechnical_profiles": len(physics_engine.profiles),
        "active_physics_engine": {
            "name": "Iverson (2000) Infinite-Slope Transient Infiltration",
            "runtime": "pure_numpy_stdlib_no_scipy",
            "runnable": physics_ok,
            "detail": physics_detail,
        },
        "open_meteo_status": "CONFIGURED_LIVE_ENDPOINT",
        "live_weather_endpoint": "/api/v1/weather/ne-live",
        "terrain_endpoint": "/api/v1/terrain",
    }
    records_loaded.update(await _inventory_counts())

    ml_model_status = "QUARANTINED_PENDING_RETRAINING"
    fusion_status = (
        "QUARANTINED_PENDING_RETRAINING"
        if not fusion_model.is_model_available()
        else "AVAILABLE"
    )

    return SystemStatusResponse(
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        operational_warning_eligible=settings.OPERATIONAL_WARNING_ELIGIBLE,
        eligibility_status=settings.ELIGIBILITY_STATUS,
        ml_model_status=ml_model_status,
        fusion_status=fusion_status,
        data_providers=providers_summary,
        records_loaded=records_loaded,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
