"""Forecast-forcing research route (Open-Meteo). RESEARCH SCREENING ONLY. Alerts and CAP stay locked.

ML is NOT run here: the model was trained on IMD daily rainfall, and Open-Meteo model precipitation has
not been validated against IMD. Using it would be an unvalidated distribution shift, so the ML
component is reported as not evaluable. Physics runs only on a complete caller scenario.
"""
from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.ml.research_scorer import LABEL, STUDY_BBOX, terrain_features
from app.physics.assessment import assess
from app.providers import openmeteo as om
from app.api.routes_score import Scenario

ML_REASON = ("ML model was trained on IMD daily rainfall (2010-2017); Open-Meteo model precipitation has not "
             "been validated against IMD, so no ML score is produced on this forcing")


def build_forecast_response(lat: float, lon: float, scenario: Optional[dict] = None,
                            past_days: int = 30, forecast_days: int = 3) -> dict[str, Any]:
    base = {"label": LABEL, "input": {"latitude": lat, "longitude": lon, "past_days": past_days,
                                      "forecast_days": forecast_days, "physics_scenario_supplied": bool(scenario)},
            "ml_screening": {"status": "NOT_EVALUABLE", "reasons": [ML_REASON], "operational_eligible": False},
            "alerts_enabled": False, "cap_enabled": False,
            "fusion": {"status": "not_available", "combined_score": None, "operational_eligible": False,
                       "reason": "ML component not evaluable on forecast forcing"}}

    def physics_blocked(reasons, missing=()):
        return {"status": "not_evaluable", "model_applicability": "inputs_missing", "missing_inputs": list(missing),
                "reasons": list(reasons), "mechanical_exceedance_fraction": None, "operational_eligible": False,
                "research_only": True}

    import math
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lat, lon)) or not (
            STUDY_BBOX[0] <= lat <= STUDY_BBOX[2] and STUDY_BBOX[1] <= lon <= STUDY_BBOX[3]):
        base["forcing"] = {"status": "not_evaluable", "reasons": ["location outside the study region (Northeast India)"]}
        base["physics_assessment"] = physics_blocked(["location outside the study region"], ["location"])
        return base
    try:
        data = om.fetch_hourly(lat, lon, past_days, forecast_days)
    except om.ProviderError as e:
        base["forcing"] = {"status": "not_evaluable", "reasons": [str(e)]}
        base["physics_assessment"] = physics_blocked([f"forecast forcing unavailable: {e}"], ["rainfall_pulses"])
        return base

    prec = data["precipitation_mm"]
    soil = data["soil_moisture_m3_m3"]
    base["forcing"] = {"status": "ok", "provenance": data["provenance"],
                       "rainfall_summary_mm": om.rain_summary(prec, forecast_days),
                       "window_start_utc": data["times"][0], "window_end_utc": data["times"][-1]}
    base["soil_moisture_context"] = {
        "status": "context_only", "units": "m3/m3",
        "latest_values": {k: v[-1] for k, v in soil.items() if v and v[-1] is not None},
        "note": ("modelled volumetric water content, not measured; without soil porosity it cannot be converted to "
                 "degree of saturation, so it is NOT used to set the physics near-saturated flag"),
    }
    tf, reasons = terrain_features(lat, lon)
    slope = tf["slope_deg"] if tf else None
    if reasons:
        base["terrain"] = {"status": "not_evaluable", "reasons": reasons}
    else:
        base["terrain"] = {"status": "ok", "slope_deg": slope, "elevation_m": tf["elevation_m"]}
    pulses, t_eval = om.to_pulses(prec)
    sc = scenario or {}
    phys = assess(slope_deg=slope, params=sc.get("params"), pulses=pulses, eval_time_s=t_eval,
                  water_table_depth_m=sc.get("water_table_depth_m"),
                  initial_state_near_saturated=sc.get("initial_state_near_saturated"),
                  n_samples=int(sc.get("n_samples", 1000)), seed=int(sc.get("seed", 42)),
                  slope_sigma_deg=float(sc.get("slope_sigma_deg", 0.0))).to_dict()
    if reasons:
        phys["reasons"] = list(phys.get("reasons", [])) + reasons
    phys["evaluated_at_end_of_window_utc"] = data["times"][-1]
    phys["forcing_is_model_output"] = True
    base["physics_assessment"] = phys
    return base


class ForecastRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    past_days: int = Field(30, ge=0, le=92)
    forecast_days: int = Field(3, ge=1, le=7)
    scenario: Optional[Scenario] = None


router = APIRouter()


@router.post("/api/v1/research/forecast",
             summary="Research forecast-forcing assessment via Open-Meteo (not an operational warning)")
def research_forecast(req: ForecastRequest) -> Any:
    sc = req.scenario.model_dump() if req.scenario else None
    return build_forecast_response(req.latitude, req.longitude, sc, req.past_days, req.forecast_days)


def make_router() -> APIRouter:
    return router
