"""Machine-learning model governance endpoint.

Saved artifacts are not exposed as validated model evidence until their source
data, labels, physics inputs, and constrained stacking procedure are approved.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["Machine Learning & Fusion Diagnostics"])

@router.get("/models/metrics")
async def get_model_metrics():
    """Refuse to present quarantined artifact metrics as model validation."""
    raise HTTPException(
        status_code=503,
        detail={
            "status": "QUARANTINED_PENDING_RETRAINING",
            "reason": (
                "The saved artifacts were trained from a feature table whose raw rainfall "
                "lineage, geotechnical inputs, control-label validity, and non-negative "
                "meta-learner constraint are not yet verified."
            ),
            "requirements": [
                "provenance-complete event and feature records",
                "validated outcome/control-label methodology",
                "independent physics inputs with documented units and coverage",
                "out-of-fold base predictions and non-negative constrained stacking",
                "independent temporal and spatial validation plus probability calibration",
            ],
        },
    )
