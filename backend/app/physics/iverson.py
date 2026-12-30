"""Iverson (2000) transient infiltration and infinite-slope stability equations.

Reference: Iverson, R. M. (2000). Landslide triggering by rain infiltration.
Water Resources Research 36(7), 1897-1910. doi:10.1029/2000WR900090

Research use only. Nothing here is an operational warning.

Conventions
-----------
alpha : slope angle (rad).  Z : vertical depth to the slip surface (m).
D1 = D0 / cos^2(alpha), with D0 = K_sat / C0 (as in the TRIGRS description of Iverson 2000).
t* = 4 * D1 * t / Z^2 and R(t*) = sqrt(t*/pi) exp(-1/t*) - erfc(1/sqrt(t*)).
Pressure head: psi = beta (Z - d) + sum_n (I_n/K_sat) Z [R(t*_onset) - R(t*_cessation)]
with beta = cos^2(alpha) - I_ZLT/K_sat.
Factor of safety (Eq. 28): FS = tan(phi)/tan(alpha)
                              + (c - psi gamma_w tan(phi)) / (gamma_s Z sin(alpha) cos(alpha)).

Note: the earlier project engine used 4 * D0 * cos^2(alpha) for the effective diffusivity.
That differs from D1 = D0 / cos^2(alpha) and is not carried over.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np


def _erfc(x):
    """Pure-stdlib/NumPy complementary error function (avoids scipy dependency)."""
    arr = np.asarray(x, dtype=float)
    vec = np.vectorize(math.erfc, otypes=[float])
    out = vec(arr)
    return float(out.item()) if arr.ndim == 0 else out

GAMMA_W_N_M3 = 9806.65


def response_function(t_star):
    """R(t*). Zero for t* <= 1e-12 (the t* -> 0+ limit)."""
    t = np.asarray(t_star, dtype=float)
    out = np.zeros_like(t)
    m = t > 1e-12
    if np.any(m):
        tv = t[m]
        out[m] = np.sqrt(tv / math.pi) * np.exp(-1.0 / tv) - _erfc(1.0 / np.sqrt(tv))
    return float(out) if out.ndim == 0 else out


def diffusivity_d1(d0_m2_s, slope_rad):
    c2 = np.cos(slope_rad) ** 2
    return np.asarray(d0_m2_s, dtype=float) / c2


def _check_pulses(pulses: Sequence[tuple[float, float, float]]):
    clean = []
    for p in pulses:
        if len(p) != 3:
            raise ValueError("pulse must be (start_s, end_s, intensity_m_s)")
        s, e, i = (float(x) for x in p)
        if any(math.isnan(x) for x in (s, e, i)):
            raise ValueError("pulse contains NaN")
        if i < 0:
            raise ValueError("negative rainfall intensity")
        if e < s:
            raise ValueError("pulse ends before it starts")
        clean.append((s, e, i))
    return clean


def pressure_head(slope_rad, depth_z_m, d0_m2_s, k_sat_m_s, pulses, eval_time_s,
                  water_table_depth_m, steady_recharge_ratio=0.0, apply_cap=True):
    """Pressure head at depth Z and time eval_time_s. Arrays broadcast together."""
    if water_table_depth_m is None:
        raise ValueError("water_table_depth_m is required; it is never substituted")
    alpha = np.asarray(slope_rad, dtype=float)
    z = np.asarray(depth_z_m, dtype=float)
    k = np.asarray(k_sat_m_s, dtype=float)
    if np.any(z <= 0) or np.any(k <= 0):
        raise ValueError("depth and conductivity must be positive")
    beta = np.cos(alpha) ** 2 - float(steady_recharge_ratio)
    if np.any(beta <= 0):
        raise ValueError("beta <= 0: steady recharge exceeds conductivity")
    d1 = diffusivity_d1(d0_m2_s, alpha)
    psi0 = beta * (z - float(water_table_depth_m))
    delta = np.zeros(np.broadcast(psi0, z, k, d1).shape)
    infiltrated = 0.0
    excess = 0.0
    for s, e, i in _check_pulses(pulses):
        if eval_time_s <= s or e == s:
            continue
        i_eff = np.minimum(i, k)
        excess = excess + np.maximum(0.0, i - k) * (min(e, eval_time_s) - s)
        infiltrated = infiltrated + i_eff * (min(e, eval_time_s) - s)
        ratio = i_eff / k
        r_on = response_function(4.0 * d1 * (eval_time_s - s) / z ** 2)
        if eval_time_s <= e:
            delta = delta + z * ratio * r_on
        else:
            r_off = response_function(4.0 * d1 * (eval_time_s - e) / z ** 2)
            delta = delta + z * ratio * (r_on - r_off)
    psi = psi0 + delta
    cap = beta * z
    psi_b = np.minimum(psi, cap) if apply_cap else psi
    return {"psi0": psi0, "delta_psi": delta, "psi": psi, "psi_bounded": psi_b,
            "psi_cap": cap, "capped": bool(np.any(psi > cap)) if apply_cap else False,
            "infiltrated_m": infiltrated, "unrouted_excess_m": excess, "beta": beta}


def factor_of_safety(slope_rad, friction_rad, cohesion_pa, gamma_s_n_m3, depth_z_m, psi_m):
    a = np.asarray(slope_rad, dtype=float)
    if np.any(a <= 0):
        raise ValueError("slope must be > 0 for FS")
    tphi = np.tan(friction_rad)
    denom = np.asarray(gamma_s_n_m3) * np.asarray(depth_z_m) * np.sin(a) * np.cos(a)
    return tphi / np.tan(a) + (cohesion_pa - np.asarray(psi_m) * GAMMA_W_N_M3 * tphi) / denom


def horn_slope_sigma_deg(slope_deg, resolution_m, elevation_sigma_m, rho=0.0):
    """Slope uncertainty from elevation error through the Horn (1981) kernel."""
    if resolution_m <= 0 or elevation_sigma_m <= 0:
        return 0.0
    s = math.radians(max(0.0, min(89.9, float(slope_deg))))
    f = max(0.0, 1.0 - float(rho))
    return math.degrees(math.cos(s) ** 2 * math.sqrt(3.0 * f) * elevation_sigma_m / (4.0 * resolution_m))
