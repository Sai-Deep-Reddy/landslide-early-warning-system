"""Scenario physics + transparent fusion. RESEARCH SCREENING ONLY.

The physics side runs ONLY when the caller supplies a complete scenario: a soil parameter
spec (units + provenance class per parameter), a groundwater depth and a verified
near-saturated initial state. Nothing is defaulted. No North East India parameter set is
registered, so without a caller scenario the physics result is not_evaluable.

Fusion is a descriptive agreement category, not a weighted score. The two cut-offs below are
descriptive only and are NOT validated against outcomes.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from .assessment import assess

DAY_S = 86400.0
ML_HIGH_CUTOFF = 0.5          # descriptive only, unvalidated; ML score is relative, not a probability
PHYS_HIGH_CUTOFF = 0.5        # descriptive only, unvalidated; exceedance fraction is not a probability
FUSION_NOTE = ("descriptive agreement category only; cut-offs are unvalidated, no weights are used, "
               "result is not a probability and not an operational warning")


def rain_pulses(lat: float, lon: float, date_str: str, imd_dir: Path | None = None):
    """30 daily IMD totals ending on date_str -> [(start_s, end_s, intensity_m_s)], eval_time_s.
    Returns (None, None, reasons) when any day is missing. Nothing is filled."""
    import pandas as pd
    from app.ml.research_scorer import ROOT, _load_rain, _find_imd_dir
    imd_dir = _find_imd_dir(imd_dir)
    cache = _load_rain(str(imd_dir))
    if cache is None:
        return None, None, ["no IMD rainfall files registered"]
    data, dates, lat0, lon0 = cache
    i, j = int(np.argmin(np.abs(lat0 - lat))), int(np.argmin(np.abs(lon0 - lon)))
    if abs(lat0[i] - lat) > 0.25 or abs(lon0[j] - lon) > 0.25:
        return None, None, ["location outside the IMD grid"]
    d = pd.Timestamp(date_str).normalize()
    pos = dates.get_indexer(pd.date_range(d - pd.Timedelta(days=29), d))
    if (pos < 0).any():
        return None, None, ["IMD rainfall not available for all 30 days"]
    series = data[pos, i, j].astype("float64")
    if np.isnan(series).any():
        return None, None, ["IMD rainfall has missing days in the 30-day window"]
    pulses = [(k * DAY_S, (k + 1) * DAY_S, float(mm) / 1000.0 / DAY_S) for k, mm in enumerate(series)]
    return pulses, 30 * DAY_S, []


def run_physics(lat, lon, date_str, slope_deg, scenario: dict | None, imd_dir: Path | None = None) -> dict[str, Any]:
    if not scenario:
        return assess(slope_deg=slope_deg, params=None, pulses=None, eval_time_s=None,
                      water_table_depth_m=None, initial_state_near_saturated=None).to_dict()
    pulses, t_eval, reasons = rain_pulses(lat, lon, date_str, imd_dir)
    if reasons:
        out = assess(slope_deg=slope_deg, params=scenario.get("params"), pulses=None, eval_time_s=None,
                     water_table_depth_m=scenario.get("water_table_depth_m"),
                     initial_state_near_saturated=scenario.get("initial_state_near_saturated")).to_dict()
        out["reasons"] = list(out["reasons"]) + reasons
        return out
    out = assess(slope_deg=slope_deg, params=scenario.get("params"), pulses=pulses, eval_time_s=t_eval,
                 water_table_depth_m=scenario.get("water_table_depth_m"),
                 initial_state_near_saturated=scenario.get("initial_state_near_saturated"),
                 n_samples=int(scenario.get("n_samples", 1000)), seed=int(scenario.get("seed", 42)),
                 slope_sigma_deg=float(scenario.get("slope_sigma_deg", 0.0))).to_dict()
    out["scenario_supplied_by_caller"] = True
    return out


def fuse(ml: dict, phys: dict) -> dict[str, Any]:
    ml_ok = ml.get("status") == "SCORED" and ml.get("relative_screening_score") is not None
    ph_ok = phys.get("status") == "evaluated" and phys.get("mechanical_exceedance_fraction") is not None
    if not ml_ok or not ph_ok:
        why = []
        if not ml_ok:
            why.append("ML component not scored")
        if not ph_ok:
            why.append("physics component not evaluated (needs a complete caller scenario)")
        return {"status": "not_available", "reason": "; ".join(why),
                "combined_score": None, "operational_eligible": False}
    ml_hi = float(ml["relative_screening_score"]) >= ML_HIGH_CUTOFF
    ph_hi = float(phys["mechanical_exceedance_fraction"]) >= PHYS_HIGH_CUTOFF
    cat = ("both_elevated" if ml_hi and ph_hi else "both_low" if not ml_hi and not ph_hi
           else "ml_elevated_physics_low" if ml_hi else "physics_elevated_ml_low")
    return {"status": "evaluated", "agreement": cat, "components_agree": ml_hi == ph_hi,
            "combined_score": None, "note": FUSION_NOTE,
            "physics_scenario_only": True, "operational_eligible": False}
