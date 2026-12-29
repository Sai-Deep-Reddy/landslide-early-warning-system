"""TerraSentinel Service Orchestrator
Coordinates the workflow between rainfall monitoring, empirical thresholds, terrain, geotechnical physics, and alerts.
Workflow Steps A through H executed with strict research-only governance.
"""

import logging
import json
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from app.services.threshold_monitor import threshold_monitor
from app.services.threshold_contracts import intensity_to_mm_per_hour
from app.services.terrain_service import terrain_service
from app.services.physics_engine import physics_engine
from app.services.susceptibility_service import susceptibility_service
from app.services.fusion_model import fusion_model
from app.services.ingestion.scheduler import ingestion_scheduler
from app.db.repository import AlertRepository, ResearchAssessmentRepository, AuditRepository

logger = logging.getLogger("terrasentinel.orchestration")


class WorkflowOrchestrator:
    def __init__(self):
        self.operational_warning_eligible = False
        self.eligibility_status = "RESEARCH_ONLY"

    async def execute_rainfall_event_pipeline(
        self,
        latitude: float,
        longitude: float,
        duration_hours: float,
        intensity_mm_h: float,
        location_name: Optional[str] = None,
        lithology_code: Optional[str] = None,
        source_provider: str = "MANUAL_OR_EXTERNAL",
    ) -> Dict[str, Any]:
        """Screen a manual rainfall summary for research; do not generate alerts.

        Local/regional matches take precedence over a Caine global reference.
        Missing sourced inputs keep physics and fusion unavailable. An audit entry
        is recorded, but no assessment or alert is persisted.
        """
        exec_start = datetime.now(timezone.utc).isoformat()
        loc_str = location_name or f"Point ({latitude:.4f}, {longitude:.4f})"

        # Step A & B: Validation
        if not (20.0 <= latitude <= 32.0 and 85.0 <= longitude <= 98.0):
            raise ValueError(f"Coordinates ({latitude}, {longitude}) outside Northeast Region domain.")
        if duration_hours <= 0:
            raise ValueError(f"Duration {duration_hours}h must be strictly positive.")
        if intensity_mm_h < 0:
            raise ValueError(f"Intensity {intensity_mm_h} mm/h cannot be negative.")

        validation_result = {
            "status": "VALID",
            "source_provider": source_provider,
            "latitude": latitude,
            "longitude": longitude,
            "duration_hours": duration_hours,
            "intensity_mm_h": intensity_mm_h,
            "timestamp": exec_start,
        }

        # Select a local/regional match, or the clearly labelled global reference.
        threshold_info = threshold_monitor.resolve_threshold_for_location(latitude, longitude)
        threshold_def = threshold_info[0] if isinstance(threshold_info, tuple) else threshold_info
        local_match = threshold_def is not None
        fallback_used = False
        if not local_match:
            threshold_def = threshold_monitor.get_threshold("caine1980_global_fallback")
            fallback_used = threshold_def is not None

        eq_id = threshold_def.threshold_id if threshold_def else None
        is_valid_d = threshold_def.is_duration_in_domain(duration_hours) if threshold_def else None
        threshold_breached = None
        thresh_intensity = None
        crit_rainfall = None
        status = "NOT_EVALUABLE"
        disclaimer = (
            "Caine (1980) is a global historical reference, not a locally calibrated "
            "threshold or an operational warning; rainfall below the curve is not proof of safety."
            if fallback_used else
            "Research screening only; not an operational warning or proof of safety."
        )

        if threshold_def is None:
            msg = "No applicable local threshold was resolved and the Caine global reference is unavailable."
        elif not is_valid_d:
            msg = f"Duration {duration_hours}h is outside the selected equation's registered validity domain."
        else:
            try:
                # Verify the unit before computing or publishing any numerical result.
                intensity_to_mm_per_hour(0.0, threshold_def.native_intensity_unit)
            except ValueError:
                msg = "Threshold evaluation unavailable: unsupported native intensity unit."
            else:
                native_intensity, crit_rainfall = threshold_def.evaluate_threshold_value(duration_hours)
                thresh_intensity = intensity_to_mm_per_hour(native_intensity, threshold_def.native_intensity_unit)
                threshold_breached = intensity_mm_h >= thresh_intensity
                status = "EVALUATED"
                comparison = "exceeds" if threshold_breached else "below"
                label = "Caine global research reference" if fallback_used else "selected research threshold"
                msg = f"Intensity {intensity_mm_h:.2f} mm/h is {comparison} the {label} ({thresh_intensity:.2f} mm/h)."

        threshold_eval = {
            "equation_id": eq_id,
            "selection_basis": "GLOBAL_REFERENCE_FALLBACK" if fallback_used else (
                "LOCAL_OR_REGIONAL_MATCH" if local_match else "NO_THRESHOLD"
            ),
            "local_or_regional_match": local_match,
            "status": status,
            "duration_hours": duration_hours,
            "intensity_mm_per_hour": intensity_mm_h,
            "is_valid_duration": is_valid_d,
            "threshold_exceeded": threshold_breached,
            "threshold_intensity_mm_h": thresh_intensity,
            "critical_rainfall_mm": crit_rainfall,
            "message": msg,
            "scientific_disclaimer": disclaimer,
            "operational_warning_eligible": False,
        }

        # This endpoint accepts only a manually supplied rainfall summary.  It has no
        # provenance-backed slope, elevation, lithology, groundwater, failure-plane,
        # soil-moisture, or rainfall-interval inputs.  Do not manufacture them.  A
        # threshold comparison is a research screening result, never permission to
        # run physics/ML or create an alert.
        missing_inputs = [
            "provenance_backed_rainfall_intervals",
            "verified_terrain_slope",
            "verified_terrain_elevation",
            "mapped_lithology_and_geotechnical_profile",
            "failure_plane_depth",
            "initial_groundwater_depth",
            "near_saturated_initial_state_verification",
            "soil_moisture_observation",
        ]
        physics_result = {
            "status": "NOT_EVALUABLE",
            "factor_of_safety": None,
            "failure_probability": None,
            "missing_inputs": missing_inputs,
            "reason": "The manual screening request does not contain the sourced inputs required by the physics engine.",
            "research_only": True,
        }
        fusion_evaluation = {
            "status": "NOT_EVALUABLE",
            "fusion_output_probability": None,
            "missing_inputs": missing_inputs,
            "reason": "Fusion is disabled until independently valid physics and ML inputs are available.",
            "operational_warning_eligible": False,
        }

        await AuditRepository.record(
            action="SCREENING_ONLY_INCOMPLETE_INPUTS",
            actor="orchestrator",
            detail=f"Location: {loc_str}; no assessment persisted or alert drafted because required inputs are unavailable.",
        )

        # Never persist a fake FoS/failure probability and never draft an alert from
        # a manual, provenance-incomplete screening request.
        return {
            "execution_id": None,
            "validation": validation_result,
            "threshold_evaluation": threshold_eval,
            "terrain_context": None,
            "physics_evaluation": physics_result,
            "fusion_evaluation": fusion_evaluation,
            "alert": None,
            "operational_warning_eligible": False,
            "eligibility_status": "RESEARCH_ONLY",
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }


workflow_orchestrator = WorkflowOrchestrator()
