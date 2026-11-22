"""Research score route. Alerts, subscribers and CAP stay locked (see route_policy)."""
from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.ml.research_scorer import LABEL, score
from app.physics.scenario import fuse, run_physics


def build_response(latitude: float, longitude: float, date: str, scenario: Optional[dict] = None) -> dict:
    ml = score(latitude, longitude, date)
    terrain_slope = (ml.get("features_used") or {}).get("slope_deg")
    # Physics runs only on a complete caller-supplied scenario. No North East soil set is registered.
    phys = run_physics(latitude, longitude, date, terrain_slope, scenario)
    return {
        "label": LABEL,
        "input": {"latitude": latitude, "longitude": longitude, "date": date,
                  "physics_scenario_supplied": bool(scenario)},
        "ml_screening": ml,
        "physics_assessment": phys,
        "fusion": fuse(ml, phys),
        "alerts_enabled": False,
        "cap_enabled": False,
    }


class Scenario(BaseModel):
    params: dict = Field(..., description="parameter spec: each of cohesion_pa, friction_angle_deg, "
                         "soil_unit_weight_n_m3, failure_depth_m, hydraulic_conductivity_m_s, "
                         "soil_water_capacity_per_m with units, provenance_classification, mean, min, max")
    water_table_depth_m: float
    initial_state_near_saturated: bool
    n_samples: int = Field(1000, ge=100, le=20000)
    seed: int = 42
    slope_sigma_deg: float = Field(0.0, ge=0, le=10)


class ScoreRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    scenario: Optional[Scenario] = None


router = APIRouter()


@router.post("/api/v1/research/score", summary="Research screening score (not an operational warning)")
def research_score(req: ScoreRequest) -> Any:
    sc = req.scenario.model_dump() if req.scenario else None
    return build_response(req.latitude, req.longitude, req.date, sc)


def make_router() -> APIRouter:
    return router
