"""Fail-closed research assessment on top of the Iverson equations.

- Missing or unverified inputs return status 'not_evaluable' with the missing items listed.
  No default profile, no default water table, no filled values.
- Parameters must carry a provenance class. Synthetic fixtures are refused unless the
  caller sets allow_synthetic=True, and the result is then flagged.
- The output is 'mechanical_exceedance_fraction' (share of sampled parameter sets with FS < 1).
  It is NOT a probability of failure. operational_eligible is always False.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .iverson import factor_of_safety, pressure_head

MIN_PLANAR_SLOPE_DEG = 2.0
VALID_PROVENANCE = {"measured_site_distribution", "published_literature_range",
                    "assumed_sensitivity_distribution", "synthetic_test_fixture",
                    "missing_parameter"}
REQUIRED = {"cohesion_pa": "Pa", "friction_angle_deg": "deg", "soil_unit_weight_n_m3": "N/m^3",
            "failure_depth_m": "m", "hydraulic_conductivity_m_s": "m/s",
            "soil_water_capacity_per_m": "1/m"}


@dataclass
class Assessment:
    status: str
    model_applicability: str
    missing_inputs: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    mechanical_exceedance_fraction: float | None = None
    fs_percentiles: dict[str, float] | None = None
    n_samples: int = 0
    seed: int = 42
    synthetic_inputs: bool = False
    capped_fraction: float | None = None
    operational_eligible: bool = False
    research_only: bool = True

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def _not_evaluable(applic, missing=(), reasons=()):
    return Assessment("not_evaluable", applic, list(missing), list(reasons))


def validate_parameters(spec: dict, allow_synthetic: bool) -> tuple[list[str], list[str], bool]:
    """Returns (missing, reasons, synthetic_flag)."""
    missing, reasons, synthetic = [], [], False
    for name, units in REQUIRED.items():
        p = spec.get(name)
        if p is None:
            missing.append(name)
            continue
        if p.get("units") != units:
            reasons.append(f"{name}: units must be '{units}'")
            continue
        prov = p.get("provenance_classification")
        if prov not in VALID_PROVENANCE:
            reasons.append(f"{name}: unknown or missing provenance")
        elif prov == "missing_parameter":
            missing.append(name)
        elif prov == "synthetic_test_fixture":
            synthetic = True
        if prov == "published_literature_range" and (p.get("sample_count") or 0) > 0:
            reasons.append(f"{name}: literature range must not claim a sample count")
        for key in ("mean", "min", "max"):
            if key not in p:
                reasons.append(f"{name}: missing '{key}'")
        if "min" in p and "max" in p and p["min"] > p["max"]:
            reasons.append(f"{name}: min > max")
    if synthetic and not allow_synthetic:
        reasons.append("synthetic parameters refused (allow_synthetic=False)")
    return missing, reasons, synthetic


def _trunc_normal(rng, mean, std, lo, hi, n):
    """Pure-NumPy truncated normal sampler (avoids scipy dependency).

    Uses batched rejection sampling for standard ranges and exponential-proposal
    Robert (1995) sampling when bounds lie far in a tail.
    """
    if std <= 0 or lo == hi:
        return np.full(n, float(mean))
    a, b = (lo - mean) / std, (hi - mean) / std
    # If bounds overlap the central mass well, vectorized rejection is fast and exact.
    if a < 2.0 and b > -2.0:
        out = np.empty(n, dtype=float)
        filled = 0
        max_batches = 200
        for _ in range(max_batches):
            need = n - filled
            if need <= 0:
                break
            batch = rng.standard_normal(max(need * 4, 256))
            keep = batch[(batch >= a) & (batch <= b)]
            take = min(need, keep.size)
            if take > 0:
                out[filled : filled + take] = keep[:take]
                filled += take
        if filled == n:
            return mean + std * out
    # Tail fallback: Robert (1995) shifted-exponential rejection sampling on standard normal.
    flip = b <= 0
    la, lb = (-b, -a) if flip else (a, b)
    alpha = 0.5 * (la + math.sqrt(la * la + 4.0))
    samples = []
    while len(samples) < n:
        z = la + rng.exponential(1.0 / alpha)
        if z <= lb:
            rho = math.exp(-0.5 * (z - alpha) ** 2)
            if rng.random() <= rho:
                samples.append(-z if flip else z)
    return mean + std * np.asarray(samples, dtype=float)


def sample_parameters(spec: dict, n: int, seed: int) -> dict[str, np.ndarray]:
    """Independent marginals. D0 = K_sat / C0 is derived per draw (hydraulic coupling)."""
    rng = np.random.default_rng(seed)
    out = {}
    for name in ("cohesion_pa", "friction_angle_deg", "soil_unit_weight_n_m3", "failure_depth_m",
                 "soil_water_capacity_per_m"):
        p = spec[name]
        out[name] = _trunc_normal(rng, p["mean"], p.get("std", 0.0), p["min"], p["max"], n)
    k = spec["hydraulic_conductivity_m_s"]
    s_ln = k.get("std_log10", 0.3) * math.log(10.0)
    out["k_sat_m_s"] = np.clip(rng.lognormal(math.log(k["mean"]) - 0.5 * s_ln ** 2, s_ln, n),
                               k["min"], k["max"])
    out["d0_m2_s"] = out["k_sat_m_s"] / out["soil_water_capacity_per_m"]
    return out


def assess(slope_deg, params, pulses, eval_time_s, water_table_depth_m,
           initial_state_near_saturated, n_samples=1000, seed=42,
           slope_sigma_deg=0.0, allow_synthetic=False) -> Assessment:
    missing, reasons = [], []
    if slope_deg is None or (isinstance(slope_deg, float) and math.isnan(slope_deg)):
        missing.append("slope_deg")
    if not pulses:
        missing.append("rainfall_pulses")
    if water_table_depth_m is None:
        missing.append("initial_groundwater_depth")
    if eval_time_s is None:
        missing.append("evaluation_time_s")
    if params is None:
        missing.append("parameter_profile")
    if missing:
        return _not_evaluable("inputs_missing", missing)
    if initial_state_near_saturated is not True:
        return _not_evaluable("initial_state_outside_model_domain", [],
                              ["initial near-saturated state not verified"])
    if slope_deg < MIN_PLANAR_SLOPE_DEG:
        return _not_evaluable("non_applicable_geometry", [],
                              [f"slope < {MIN_PLANAR_SLOPE_DEG} deg: planar sliding does not govern"])
    pm, pr, synthetic = validate_parameters(params, allow_synthetic)
    if pm or pr:
        return _not_evaluable("parameters_invalid_or_missing", pm, pr)
    try:
        s = sample_parameters(params, n_samples, seed)
        rng = np.random.default_rng(seed + 1)
        sl = np.clip(slope_deg + slope_sigma_deg * rng.standard_normal(n_samples), 0.5, 89.0)
        alpha = np.radians(sl)
        ph = pressure_head(alpha, s["failure_depth_m"], s["d0_m2_s"], s["k_sat_m_s"],
                           pulses, eval_time_s, water_table_depth_m)
        psi_used = np.maximum(ph["psi_bounded"], 0.0)  # suction ignored: conservative
        fs = factor_of_safety(alpha, np.radians(s["friction_angle_deg"]), s["cohesion_pa"],
                              s["soil_unit_weight_n_m3"], s["failure_depth_m"], psi_used)
    except ValueError as e:
        return _not_evaluable("input_rejected", [], [str(e)])
    pct = {f"p{q}": float(np.percentile(fs, q)) for q in (5, 25, 50, 75, 95)}
    return Assessment("evaluated", "applicable", [], [], float(np.mean(fs < 1.0)), pct,
                      int(n_samples), seed, synthetic, float(np.mean(ph["psi"] > ph["psi_cap"])))
