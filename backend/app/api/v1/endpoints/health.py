"""Health & System Status Endpoints
Live, Ready, and Full System Operational Status checks.
"""

from datetime import datetime, timezone
import json
from fastapi import APIRouter
from app.config import settings
from app.db.database import db_manager
from app.models.schemas import (
    LivenessResponse,
    ReadinessResponse,
    ReadinessComponent,
    SystemStatusResponse,
)
from app.services.threshold_monitor import threshold_monitor, summarize_threshold_statuses
from app.services.terrain_service import terrain_service
from app.services.physics_engine import physics_engine
from app.services.ingestion.scheduler import ingestion_scheduler
from app.services.fusion_model import fusion_model
from app.db.repository import FeedbackRepository, AlertRepository, ResearchAssessmentRepository

router = APIRouter(tags=["Health & System Status"])


async def _inventory_counts() -> dict:
    """Read derived inventory counts without pretending a damaged file is empty."""
    canonical_path = settings.APP_DIR / "data" / "landslides" / "processed" / "canonical_events.json"
    try:
        with open(canonical_path, "r", encoding="utf-8") as handle:
            events = json.load(handle)
        if not isinstance(events, list):
            raise ValueError("canonical inventory top level is not a list")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        return {
            "landslide_inventory_status": "UNAVAILABLE_INTEGRITY_ERROR",
            "landslide_inventory_reason": str(error),
            "landslide_events_canonical": None,
            "landslide_events_high_confidence": None,
        }
    return {
        "landslide_inventory_status": "AVAILABLE_DERIVED_FROM_MANIFEST_VERIFIED_SOURCES",
        "landslide_events_canonical": len(events),
        "landslide_events_high_confidence": sum(
            event.get("training_eligibility") is True for event in events
        ),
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
    """Readiness probe: verifies database, terrain NPZ, threshold registry, and physics engine."""
    components = []

    # 1. Database
    db_health = await db_manager.health_check()
    db_ok = db_health.get("connected", False)
    components.append(
        ReadinessComponent(
            name="database_sqlite",
            status="READY" if db_ok else "NOT_READY",
            detail=f"Path: {db_health.get('db_path')}",
        )
    )

    # 2. Terrain: verify artifacts, not just file presence. A validated research
    # archive is still not an operationally approved terrain source.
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

    # 4. Physics engine: profile-file presence is not a site-specific,
    # provenance-complete evaluation capability. Manual API requests are
    # deliberately screened only, and the physics path remains quarantined.
    physics_ok = False
    components.append(
        ReadinessComponent(
            name="physics_engine",
            status="QUARANTINED_PENDING_SITE_INPUTS",
            detail=(
                f"Loaded profiles: {len(physics_engine.profiles)}; no source-backed "
                "site geometry, groundwater, material, and initial-state inputs are "
                "available for an operational physics evaluation."
            ),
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
    """Detailed system status including scientific governance, providers, and records."""
    providers_summary = {}
    for p in ingestion_scheduler.get_all_provider_statuses():
        providers_summary[p["provider_name"]] = p["status"]

    records_loaded = {
        "feedback_reports": await FeedbackRepository.count(),
        "alerts_recorded": await AlertRepository.count(),
        "research_assessments": len(await ResearchAssessmentRepository.list_all(limit=1000)),
        "geotechnical_profiles": len(physics_engine.profiles),
    }
    records_loaded.update(await _inventory_counts())

    # Artifact presence is not evidence of a deployable scientific model.  The
    # current artifacts are quarantined pending a provenance-complete training
    # corpus and a validated non-negative meta-learner.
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
