"""Rainfall Thresholds API Endpoint
Provides access to empirical rainfall threshold registry and mathematical evaluation.
"""

from fastapi import APIRouter, HTTPException
from app.models.schemas import (
    ThresholdsStatusResponse,
    ThresholdEquationDetail,
    ThresholdEvaluateRequest,
    ThresholdEvaluateResponse,
)
from app.services.threshold_monitor import threshold_monitor, summarize_threshold_statuses
from app.services.threshold_contracts import (
    AmbiguousThresholdAlias,
    CITATION_VERIFICATION_STATUS,
    UnknownThresholdId,
    intensity_to_mm_per_hour,
    recorded_citation,
    resolve_threshold_id,
)

router = APIRouter(tags=["Rainfall Thresholds"])


@router.get("/thresholds/status", response_model=ThresholdsStatusResponse)
async def get_thresholds_status():
    """Retrieve all registered empirical rainfall threshold equations and operational status."""
    raw_list = threshold_monitor.list_thresholds()
    items = []
    for t in raw_list:
        tid = getattr(t, "threshold_id", getattr(t, "equation_id", ""))
        min_d = getattr(t, "minimum_duration_hours", 24.0)
        max_d = getattr(t, "maximum_duration_hours", 1200.0)
        citation, doi = recorded_citation(t)
        items.append(
            ThresholdEquationDetail(
                equation_id=tid,
                name=getattr(t, "name", tid),
                reference=getattr(t, "data_lineage", getattr(t, "reference", "Published Literature")),
                citation=citation,
                doi=doi,
                citation_verification_status=CITATION_VERIFICATION_STATUS,
                geographic_scope=getattr(t, "geographic_scope", "Himalayan Region"),
                duration_validity=f"{min_d} < D < {max_d} hours",
                valid_range_hours={"min": min_d, "max": max_d},
                equation_formula=getattr(t, "formula_repr", getattr(t, "equation_formula", "")),
                operational_status=getattr(t, "operational_status", "RESEARCH_CANDIDATE"),
            )
        )
    counts = summarize_threshold_statuses(raw_list)
    return ThresholdsStatusResponse(
        registered_thresholds_count=counts["registered"],
        candidate_thresholds_count=counts["candidate"],
        provisional_thresholds_count=counts["provisional"],
        active_thresholds_count=counts["active"],
        other_thresholds_count=counts["other"],
        operational_status="RESEARCH_ONLY",
        registry=items,
    )


@router.get("/thresholds/registry")
async def get_thresholds_registry():
    """Retrieve the complete versioned empirical rainfall threshold registry."""
    import json
    from app.services.threshold_monitor import REGISTRY_PATH
    with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@router.post("/thresholds/evaluate", response_model=ThresholdEvaluateResponse)
async def evaluate_threshold(req: ThresholdEvaluateRequest):
    """Evaluate empirical rainfall threshold for given duration (h) and mean intensity (mm/h).
    Enforces strict duration validity boundaries from published literature.
    """
    unsupported_fields = []
    if req.cumulative_rainfall_mm is not None:
        unsupported_fields.append("cumulative_rainfall_mm")
    if req.station_or_district is not None:
        unsupported_fields.append("station_or_district")
    if unsupported_fields:
        raise HTTPException(
            status_code=422,
            detail=(
                "These fields are not supported for threshold evaluation: "
                + ", ".join(unsupported_fields)
                + ". Omit them or provide null; location applicability and cumulative rainfall are not checked."
            ),
        )
    try:
        target_id = resolve_threshold_id(req.equation_id, threshold_monitor)
    except AmbiguousThresholdAlias as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except UnknownThresholdId as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    threshold_def = threshold_monitor.get_threshold(target_id)
    if threshold_def is None:
        # Fail closed if registry contents change between resolution and lookup.
        raise HTTPException(status_code=404, detail="Resolved threshold equation is no longer registered.")

    is_valid = threshold_def.is_duration_in_domain(req.duration_hours)

    if not is_valid:
        return ThresholdEvaluateResponse(
            equation_id=threshold_def.threshold_id,
            duration_hours=req.duration_hours,
            intensity_mm_per_hour=req.intensity_mm_per_hour,
            is_valid_duration=False,
            threshold_exceeded=None,
            threshold_intensity_mm_h=None,
            critical_rainfall_mm=None,
            message=(
                f"Duration {req.duration_hours}h outside validity domain "
                f"({threshold_def.minimum_duration_hours} < D < {threshold_def.maximum_duration_hours} h)."
            ),
            scientific_disclaimer="Rejected out-of-domain duration per published literature.",
            rainfall_source_verified=False,
            geographic_applicability="NOT_CHECKED",
            operational_warning_eligible=False,
        )

    native_intensity, crit_rainfall = threshold_def.evaluate_threshold_value(req.duration_hours)
    try:
        thresh_intensity = intensity_to_mm_per_hour(native_intensity, threshold_def.native_intensity_unit)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    exceeded = req.intensity_mm_per_hour >= thresh_intensity

    msg = (
        f"Intensity {req.intensity_mm_per_hour:.2f} mm/h EXCEEDS threshold "
        f"({thresh_intensity:.2f} mm/h, {crit_rainfall:.1f} mm cumulative) at D={req.duration_hours}h."
        if exceeded
        else f"Intensity {req.intensity_mm_per_hour:.2f} mm/h is below threshold ({thresh_intensity:.2f} mm/h)."
    )

    return ThresholdEvaluateResponse(
        equation_id=threshold_def.threshold_id,
        duration_hours=req.duration_hours,
        intensity_mm_per_hour=req.intensity_mm_per_hour,
        is_valid_duration=True,
        threshold_exceeded=exceeded,
        threshold_intensity_mm_h=round(thresh_intensity, 3),
        critical_rainfall_mm=round(crit_rainfall, 2),
        message=msg,
        scientific_disclaimer=(
            "Empirical triggering thresholds are statistical approximations for screening. "
            "Evaluations do not constitute an operational public warning or evacuation notice. "
            "The rainfall source and location applicability were not verified by this endpoint."
        ),
        rainfall_source_verified=False,
        geographic_applicability="NOT_CHECKED",
        operational_warning_eligible=False,
    )
