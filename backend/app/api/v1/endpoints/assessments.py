"""Research Assessment API Endpoint
Executes Iverson 2000 geotechnical physics simulation.
STRICT GOVERNANCE: Results are exclusively for research sensitivity assessment.
"""

from fastapi import APIRouter, HTTPException
from app.models.schemas import (
    ResearchAssessmentRequest,
    ResearchAssessmentResponse,
    FusionAssessmentRequest,
    FusionAssessmentResponse,
)
from app.services.orchestration_service import workflow_orchestrator
from app.services.fusion_model import fusion_model

router = APIRouter(tags=["Research Assessment & Physics Engine"])


@router.post("/assessments/research", response_model=ResearchAssessmentResponse)
async def run_research_assessment(req: ResearchAssessmentRequest):
    """Run an on-demand transient infiltration & factor of safety calculation.
    Uses Iverson (2000) Richards equation 1D diffusion with site lithology.
    """
    try:
        res = await workflow_orchestrator.execute_rainfall_event_pipeline(
            latitude=req.latitude,
            longitude=req.longitude,
            duration_hours=req.rainfall_duration_hours,
            intensity_mm_h=req.rainfall_intensity_mm_h,
            location_name=req.location_name,
            lithology_code=req.lithology_code,
            source_provider="ON_DEMAND_RESEARCH_API",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Assessment error: {e}")

    phys = res.get("physics_evaluation", {})
    if phys.get("status") == "NOT_EVALUABLE":
        raise HTTPException(
            status_code=409,
            detail={
                "status": "NOT_EVALUABLE",
                "reason": phys.get("reason"),
                "missing_inputs": phys.get("missing_inputs", []),
                "threshold_screening": res.get("threshold_evaluation"),
            },
        )

    fos = phys.get("factor_of_safety")
    p_fail = phys.get("failure_probability")
    if fos is None or p_fail is None:
        raise HTTPException(status_code=409, detail="Physics result is incomplete; no assessment was persisted.")

    return ResearchAssessmentResponse(
        assessment_id=res["execution_id"],
        location_name=req.location_name,
        latitude=req.latitude,
        longitude=req.longitude,
        slope_degrees=req.slope_degrees,
        lithology_code=req.lithology_code,
        rainfall_duration_hours=req.rainfall_duration_hours,
        rainfall_intensity_mm_h=req.rainfall_intensity_mm_h,
        factor_of_safety=round(fos, 3),
        failure_probability=round(p_fail, 4),
        research_only_flag=True,
        governance_notice=(
            "RESEARCH ONLY: Calculated using Iverson (2000) 1D diffusion model. "
            "Operational warning eligibility is FALSE. Not calibrated for civil evacuation."
        ),
        calculation_details=res,
        created_at=res.get("completed_at", ""),
    )


@router.post("/assessments/fusion", response_model=FusionAssessmentResponse)
async def run_decision_fusion(req: FusionAssessmentRequest):
    """Executes multi-tier stacking meta-learner fusion:
    Tier 1: District Empirical I-D Threshold Breach Ratio
    Tier 2: Infinite-Slope Geotechnical Physics Failure Probability
    Tier 3: Monotonic XGBoost Machine Learning Probability
    Includes flat terrain physics routing, safety floor override, and explainability trace.
    """
    raise HTTPException(
        status_code=409,
        detail={
            "status": "NOT_EVALUABLE",
            "reason": "This endpoint used to derive multi-window rainfall, soil moisture, and physics inputs from incomplete request values. It is disabled until a provenance-backed fusion contract is implemented.",
            "missing_inputs": [
                "source_backed_rainfall_windows",
                "soil_moisture_observation",
                "validated_physics_assessment",
                "validated_nonnegative_meta_learner",
            ],
        },
    )
