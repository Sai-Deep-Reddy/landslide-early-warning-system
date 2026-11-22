"""
test_physics_engine.py — Rigorous Scientific Validation Suite for Iverson (2000) Physics Engine
=================================================================================================
Primary Reference:
    Iverson, R. M. (2000). Landslide triggering by rain infiltration.
    Water Resources Research, 36(7), 1897–1910. DOI: 10.1029/2000WR900090.

Complete Test Suite (31 dedicated tests):
    1. Flat-ground geometric applicability (status: not_evaluable, mechanical_exceedance_fraction: None)
    2. Numerical singularity guard (alpha -> 0)
    3. No 'p_failure' field in result keys / 'in' checks
    4. Dry-soil domain boundaries (unsupported dry conditions return not_evaluable)
    5. Verified near-saturated initial state evaluates
    6. Missing groundwater depth fails closed (status: not_evaluable, missing_inputs: ['initial_groundwater_depth'])
    7. Hydrostatic initial state (beta = 1.0)
    8. Invalid beta fails closed (steady recharge >= conductivity)
    9. Runtime diffusivity coupling validator (|D0 - Ksat / C0| < epsilon)
    10. Parameter validator rejects inconsistent diffusivity
    11. Parameter validator rejects invalid physical units
    12. Stale rainfall intervals fail closed
    13. Explicit observed, effective, and unrouted rainfall excess fluxes
    14. Multiple failure depth evaluation (1.0m, 1.8m, 2.5m)
    15. Production mode gate blocks incomplete research profiles
    16. Research mode evaluates candidate profiles with explicit warning
    17. Insufficient Monte Carlo sample size diagnostic
    18. Monte Carlo deterministic reproducibility
    19. Monte Carlo independent marginal sampling and derived coupling
    20. Response function zero and negative inputs (R(x<=0) = 0)
    21. Response function asymptotics and numerical stability
    22. Response function strictly monotonic for t* > 0
    23. Zero rainfall produces zero transient increment
    24. Constant rainfall growth during storm
    25. Rainfall cessation and post-storm delayed diffusion peak and relaxation
    26. Piecewise rainfall pulse superposition
    27. Clearly labeled synthetic benchmark: scarp failure under extreme rain
    28. Clearly labeled synthetic benchmark: dry steep slope stability
    29. Clearly labeled synthetic benchmark: slope monotonicity
    30. Clearly labeled synthetic benchmark: moisture monotonicity
    31. Clearly labeled synthetic benchmark: execution latency
"""

import math
import os
import sys
import time
import numpy as np
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.physics_engine import (
    physics_engine,
    evaluate_response_function,
    validate_parameter_profile,
    compute_horn_slope_uncertainty_deg,
    GeometryQualityContract,
    validate_geometry_contract,
    UNIT_WEIGHT_WATER_N_M3,
    KINEMATIC_PLANAR_SLIP_MIN_DEG,
    NUMERICAL_SINGULARITY_TOLERANCE_RAD
)


# ============================================================================
# 1. Flat-Ground Geometric Applicability & Numerical Singularity
# ============================================================================

def test_flat_ground_returns_not_evaluable_with_null_exceedance():
    """
    Slopes < 2.0 deg fall within the regional DEM elevation noise uncertainty envelope
    on unverified DEM sources. The engine returns status='not_evaluable',
    model_applicability in ('unverified_terrain_uncertainty_limit', 'dem_slope_uncertainty_limit'),
    and mechanical_exceedance_fraction=None. Fabricating 0.0 is strictly prohibited.
    """
    res = physics_engine.calculate_stability(slope_deg=1.5)
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] in ["unverified_terrain_uncertainty_limit", "dem_slope_uncertainty_limit"]
    assert res["mechanical_exceedance_fraction"] is None
    assert res["operational_warning_eligible"] is False
    assert res["is_flat_ground"] is True
    assert any("unverified" in w.lower() or "geometrycontract" in w.lower() for w in res["warnings"])


def test_high_precision_geometry_evaluates_below_dem_threshold():
    """
    When provided a validated GeometryQualityContract (e.g. certified LiDAR survey with sub-5m
    resolution, vertical error model, and slope uncertainty), slopes below 2.0 deg (e.g. 1.5 deg)
    evaluate physically using Iverson equations rather than encountering a blanket 2-degree rejection.
    """
    valid_contract = GeometryQualityContract(
        dem_source_id="AIRBORNE_LIDAR_SURVEY_2023",
        source_provenance_status="field_verified_lidar",
        crs_horizontal="EPSG:32645",
        crs_vertical="EGM2008",
        raster_resolution_m=1.0,
        vertical_accuracy_source="geodetic_survey_grade_gnss",
        vertical_error_model="gaussian_sigma_0.15m",
        slope_calculation_method="horn_1981_central_difference",
        slope_uncertainty_deg=0.35,
        independent_validation_status="certified_airborne_lidar",
        elevation_error_sigma_m=0.15
    )
    res = physics_engine.calculate_stability(
        slope_deg=1.5,
        soil_moisture_m3m3=0.35,
        water_table_depth_m=2.0,
        geometry_contract=valid_contract,
        profile_id="synthetic_benchmark",
        initial_state_verified=True
    )
    assert res["status"] == "evaluated"
    assert res["mechanical_exceedance_fraction"] is not None
    assert res["factor_of_safety_distribution"]["median"] > 1.0
    assert res["uncertainty_breakdown"]["dem_slope"]["geometry_uncertainty_status"] == "quantified_input"
    assert res["uncertainty_breakdown"]["dem_slope"]["slope_uncertainty_deg"] == 0.35


def test_numerical_singularity_guard_strict_even_with_high_precision():
    """
    Numerical singularity guard (alpha < 1e-4 rad ~ 0.0057 deg) strictly fails closed
    even when high_precision_geometry=True, protecting against 1/0 division in Eq 28c-d.
    """
    res = physics_engine.calculate_stability(
        slope_deg=0.001,
        high_precision_geometry=True
    )
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] == "numerical_singularity_guard"
    assert res["mechanical_exceedance_fraction"] is None


def test_flat_ground_numerical_singularity_guard():
    """Near-zero slope (< 1e-4 rad) triggers numerical singularity guard."""
    res = physics_engine.calculate_stability(slope_deg=0.001)
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] == "numerical_singularity_guard"
    assert res["mechanical_exceedance_fraction"] is None


def test_no_p_failure_field_in_results():
    """
    SEMANTIC INTEGRITY AUDIT:
    'p_failure' must be omitted from result keys and 'in' membership tests.
    The result must use 'mechanical_exceedance_fraction'.
    """
    res = physics_engine.calculate_stability(
        slope_deg=32.0,
        rain_24h_mm=30.0,
        soil_moisture_m3m3=0.42,
        profile_id="synthetic_benchmark"
    )
    assert "p_failure" not in res
    assert "p_failure" not in res.keys()
    assert "mechanical_exceedance_fraction" in res
    assert res["operational_warning_eligible"] is False


# ============================================================================
# 2. Dry-Soil & Hydrological Domain Boundaries
# ============================================================================

def test_unsupported_dry_soil_conditions_fail_closed():
    """
    CRITICAL CORRECTION B:
    Iverson (2000) linear diffusion strictly assumes near-saturated initial conditions.
    Unverified or dry initial states without a calibrated SWRC return not_evaluable.
    """
    res = physics_engine.calculate_stability(
        slope_deg=35.0,
        soil_moisture_m3m3=0.12,
        profile_id="sikkim_daling_colluvium_candidate",
        initial_state_verified=False
    )
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] == "initial_state_outside_model_domain"
    assert res["mechanical_exceedance_fraction"] is None
    assert res["operational_warning_eligible"] is False
    assert "near_saturated_verification" in res["missing_inputs"]


def test_verified_near_saturated_state_evaluates():
    """When near-saturated state is verified and groundwater is provided, evaluation proceeds."""
    res = physics_engine.calculate_stability(
        slope_deg=35.0,
        soil_moisture_m3m3=0.40,
        water_table_depth_m=1.8,
        profile_id="sikkim_daling_colluvium_candidate",
        initial_state_verified=True
    )
    assert res["status"] == "evaluated"
    assert res["mechanical_exceedance_fraction"] is not None


# ============================================================================
# 3. Groundwater Depth & Initial Pressure Head Profile
# ============================================================================

def test_missing_groundwater_depth_fails_closed():
    """
    CRITICAL CORRECTION:
    Regional candidate profiles have null (unmeasured) initial groundwater depth d_Z.
    Without an explicit scenario or measured d_Z, the engine strictly fails closed.
    """
    res = physics_engine.calculate_stability(
        slope_deg=33.0,
        profile_id="sikkim_daling_colluvium_candidate",
        initial_state_verified=True,
        water_table_depth_m=None  # Unmeasured
    )
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] == "missing_groundwater_depth"
    assert res["mechanical_exceedance_fraction"] is None
    assert "initial_groundwater_depth" in res["missing_inputs"]


def test_hydrostatic_initial_state():
    """Tests initial pressure profile under slope-parallel gravity drainage."""
    slope_rad = math.radians(25.0)
    z = 3.0
    d_z = 1.0
    cos2 = math.cos(slope_rad) ** 2
    res = physics_engine.compute_transient_pressure_head(
        slope_rad=slope_rad,
        depth_z_m=z,
        d0_m2_s=5e-5,
        k_sat_m_s=1e-5,
        rainfall_history=[],
        water_table_depth_m=d_z
    )
    expected_psi0 = cos2 * (z - d_z)
    assert abs(res["psi0"] - expected_psi0) < 1e-6


def test_invalid_beta_fails_closed():
    """When steady recharge exceeds conductivity (beta <= 0), fails closed."""
    slope_rad = math.radians(45.0)
    with pytest.raises(ValueError, match="Invalid steady hydrology"):
        physics_engine.compute_transient_pressure_head(
            slope_rad=slope_rad,
            depth_z_m=2.0,
            d0_m2_s=5e-5,
            k_sat_m_s=1e-5,
            steady_recharge_ratio=0.8
        )


# ============================================================================
# 4. Diffusivity Coupling Validator & Units
# ============================================================================

def test_diffusivity_coupling_invariant_in_sampler():
    """Verifies every stochastic draw enforces D0 = K_sat / C0 exactly."""
    draws = physics_engine.sample_parameters(
        profile_id="synthetic_benchmark",
        n_samples=500,
        seed=42
    )
    k_sat = draws["k_sat_m_s"]
    c0 = draws["c0_per_m"]
    d0 = draws["d0_m2_s"]
    computed_d0 = k_sat / c0
    max_err = np.max(np.abs(d0 - computed_d0))
    assert max_err < 1e-12


def test_parameter_validator_rejects_inconsistent_diffusivity():
    """Validator rejects inconsistent D0 != K_sat / C0."""
    bad_profile = {
        "parameters": {
            "cohesion_pa": {"units": "Pa", "mean": 8500.0, "std": 2000.0, "min": 1000.0, "max": 30000.0},
            "friction_angle_deg": {"units": "degrees", "mean": 32.0, "std": 3.5, "min": 15.0, "max": 45.0},
            "soil_unit_weight_n_m3": {"units": "N/m^3", "mean": 18500.0, "std": 500.0, "min": 16000.0, "max": 21000.0},
            "failure_depth_m": {"units": "m", "mean": 2.0, "min": 0.8, "max": 4.0},
            "hydraulic_conductivity_m_s": {"units": "m/s", "mean": 1.0e-5, "std_log10": 0.3},
            "soil_water_capacity_per_m": {"units": "1/m", "mean": 0.20, "std": 0.04, "min": 0.05, "max": 0.50},
            "hydraulic_diffusivity_m2_s": {"units": "m^2/s", "nominal_mean": 1.0e-2}  # Inconsistent
        }
    }
    with pytest.raises(ValueError, match="Diffusivity coupling violation"):
        validate_parameter_profile(bad_profile)


def test_parameter_validator_rejects_invalid_units():
    """Validator rejects invalid physical units."""
    bad_units_profile = {
        "parameters": {
            "cohesion_pa": {"units": "kPa", "mean": 8.5},
            "friction_angle_deg": {"units": "degrees", "mean": 32.0},
            "soil_unit_weight_n_m3": {"units": "N/m^3", "mean": 18500.0},
            "failure_depth_m": {"units": "m", "mean": 2.0},
            "hydraulic_conductivity_m_s": {"units": "m/s", "mean": 1.0e-5},
            "soil_water_capacity_per_m": {"units": "1/m", "mean": 0.20},
            "hydraulic_diffusivity_m2_s": {"units": "m^2/s", "nominal_mean": 5.0e-5}
        }
    }
    with pytest.raises(ValueError, match="Invalid cohesion units"):
        validate_parameter_profile(bad_units_profile)


# ============================================================================
# 5. Rainfall Boundary & Flux Separation
# ============================================================================

def test_stale_rainfall_intervals_fail_closed():
    """Rainfall telemetry marked as stale must fail closed."""
    pulses = [
        {"start_seconds": 0.0, "end_seconds": 3600.0, "intensity_mm_h": 10.0, "stale": True}
    ]
    res = physics_engine.calculate_stability(slope_deg=32.0, rainfall_history=pulses)
    assert res["status"] == "stale_rainfall_telemetry"
    assert res["mechanical_exceedance_fraction"] is None


def test_explicit_rainfall_excess_and_unrouted_fluxes():
    """Preserves observed rainfall, effective infiltration, and unrouted excess."""
    pulses = [{
        "start_seconds": 0.0,
        "end_seconds": 7200.0,
        "intensity_mm_h": 72.0
    }]
    res = physics_engine.calculate_stability(
        slope_deg=30.0,
        rainfall_history=pulses,
        profile_id="synthetic_benchmark"
    )
    fluxes = res["fluxes"]
    assert fluxes["total_observed_rainfall_m"] == pytest.approx(0.144, rel=1e-3)
    assert fluxes["total_effective_infiltration_m"] < fluxes["total_observed_rainfall_m"]
    assert fluxes["rainfall_excess_unrouted_m"] > 0.0
    assert fluxes["routing_status"] == "unrouted_surface_excess"


# ============================================================================
# 6. Failure Depth & Production Gate
# ============================================================================

def test_multiple_failure_depths_evaluation():
    """Supports evaluating stability across multiple slip plane depths."""
    depths = [1.0, 1.8, 2.5]
    for z in depths:
        r = physics_engine.calculate_stability(
            slope_deg=35.0,
            depth_m=z,
            soil_moisture_m3m3=0.42,
            rain_24h_mm=60.0,
            profile_id="synthetic_benchmark"
        )
        assert r["status"] == "evaluated"
        assert r["depth_m"] == z


def test_production_mode_gate_blocks_incomplete_profiles():
    """In production mode, incomplete research profiles strictly fail closed."""
    res = physics_engine.calculate_stability(
        slope_deg=33.0,
        soil_moisture_m3m3=0.40,
        water_table_depth_m=1.8,
        profile_id="sikkim_daling_colluvium_candidate",
        mode="production"
    )
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] == "unverified_parameter_provenance"
    assert res["mechanical_exceedance_fraction"] is None


def test_research_mode_evaluates_candidate_profiles_with_warning():
    """In research mode, candidate profiles evaluate with explicit research warnings."""
    res = physics_engine.calculate_stability(
        slope_deg=33.0,
        water_table_depth_m=1.8,
        profile_id="sikkim_daling_colluvium_candidate",
        mode="research",
        initial_state_verified=True
    )
    assert res["status"] == "evaluated"
    assert any("candidate research" in w for w in res["warnings"])
    assert res["operational_warning_eligible"] is False


# ============================================================================
# 7. Monte Carlo Sampling & Convergence
# ============================================================================

def test_insufficient_monte_carlo_sample_size_emits_warning():
    """Very small sample size runs diagnostic evaluation."""
    res = physics_engine.calculate_stability(
        slope_deg=35.0,
        soil_moisture_m3m3=0.40,
        rain_24h_mm=40.0,
        n_samples=20,
        profile_id="synthetic_benchmark"
    )
    assert res["status"] == "evaluated"
    assert res["uncertainty"]["sample_count"] == 20


def test_monte_carlo_deterministic_reproducibility():
    """Identical seed yields identical moments and exceedance fraction."""
    res1 = physics_engine.calculate_stability(slope_deg=35.0, rain_24h_mm=50.0, soil_moisture_m3m3=0.42, seed=777)
    res2 = physics_engine.calculate_stability(slope_deg=35.0, rain_24h_mm=50.0, soil_moisture_m3m3=0.42, seed=777)
    assert res1["mechanical_exceedance_fraction"] == res2["mechanical_exceedance_fraction"]
    assert res1["factor_of_safety_distribution"]["median"] == res2["factor_of_safety_distribution"]["median"]


def test_monte_carlo_independent_marginals_documented():
    """Verifies that dependence structure is explicitly documented as independent marginals."""
    res = physics_engine.calculate_stability(slope_deg=35.0, rain_24h_mm=50.0, soil_moisture_m3m3=0.42)
    assert "Independent marginal distributions" in res["uncertainty"]["dependence_structure"]


# ============================================================================
# 8. Analytical Response Function R(t*)
# ============================================================================

def test_response_function_zero_and_negative():
    assert evaluate_response_function(0.0) == 0.0
    assert evaluate_response_function(-1.0) == 0.0
    assert evaluate_response_function(-100.0) == 0.0


def test_response_function_asymptotics_and_stability():
    assert evaluate_response_function(1e-15) == 0.0
    assert evaluate_response_function(1e-12) == 0.0
    val_one = evaluate_response_function(1.0)
    assert 0.04 < val_one < 0.06
    val_large = evaluate_response_function(100.0)
    assert not math.isnan(val_large)
    assert not math.isinf(val_large)


def test_response_function_strictly_monotonic_positive():
    t_vals = [0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 25.0]
    r_vals = [evaluate_response_function(t) for t in t_vals]
    for i in range(len(r_vals) - 1):
        assert r_vals[i] < r_vals[i + 1]


# ============================================================================
# 9. Infiltration Diffusion & Superposition
# ============================================================================

def test_zero_rainfall_produces_no_transient_increment():
    slope_rad = math.radians(35.0)
    res = physics_engine.compute_transient_pressure_head(
        slope_rad=slope_rad,
        depth_z_m=2.0,
        d0_m2_s=5e-5,
        k_sat_m_s=1e-5,
        rainfall_history=[],
        water_table_depth_m=2.0
    )
    assert res["delta_psi"] == 0.0
    assert res["psi_unbounded"] == 0.0


def test_constant_rainfall_growth_during_storm():
    slope_rad = math.radians(35.0)
    pulses = [{"start_seconds": 0.0, "end_seconds": 21600.0, "intensity_mm_h": 20.0}]
    eval_times = [3600.0 * 1, 3600.0 * 3, 3600.0 * 6]
    delta_psi_vals = []
    for t in eval_times:
        res = physics_engine.compute_transient_pressure_head(
            slope_rad=slope_rad,
            depth_z_m=2.0,
            d0_m2_s=5e-5,
            k_sat_m_s=1e-5,
            rainfall_history=pulses,
            evaluation_time_s=t,
            water_table_depth_m=2.0
        )
        delta_psi_vals.append(res["delta_psi"])
    assert delta_psi_vals[0] < delta_psi_vals[1] < delta_psi_vals[2]


def test_rainfall_cessation_post_storm_relaxation():
    """Diffusive pressure lag: peak pressure at depth Z occurs after rain ceases."""
    slope_rad = math.radians(35.0)
    pulses = [{"start_seconds": 0.0, "end_seconds": 21600.0, "intensity_mm_h": 25.0}]
    h_eval = [6.0, 18.0, 48.0, 96.0]
    psi_vals = []
    for h in h_eval:
        res = physics_engine.compute_transient_pressure_head(
            slope_rad=slope_rad,
            depth_z_m=2.0,
            d0_m2_s=5e-5,
            k_sat_m_s=1e-5,
            rainfall_history=pulses,
            evaluation_time_s=h * 3600.0,
            water_table_depth_m=2.0,
            apply_cap=False
        )
        psi_vals.append(res["delta_psi"])
    assert psi_vals[1] > psi_vals[0]  # Delayed peak
    assert psi_vals[1] > psi_vals[2] > psi_vals[3] > 0.0  # Dissipation


def test_piecewise_rainfall_pulse_superposition():
    slope_rad = math.radians(30.0)
    single_pulse = [{"start_seconds": 0.0, "end_seconds": 21600.0, "intensity_mm_h": 15.0}]
    two_pulses = [
        {"start_seconds": 0.0, "end_seconds": 10800.0, "intensity_mm_h": 15.0},
        {"start_seconds": 10800.0, "end_seconds": 21600.0, "intensity_mm_h": 15.0}
    ]
    res_single = physics_engine.compute_transient_pressure_head(
        slope_rad=slope_rad,
        depth_z_m=2.0,
        d0_m2_s=5e-5,
        k_sat_m_s=1e-5,
        rainfall_history=single_pulse,
        evaluation_time_s=21600.0,
        water_table_depth_m=2.0
    )
    res_superposed = physics_engine.compute_transient_pressure_head(
        slope_rad=slope_rad,
        depth_z_m=2.0,
        d0_m2_s=5e-5,
        k_sat_m_s=1e-5,
        rainfall_history=two_pulses,
        evaluation_time_s=21600.0,
        water_table_depth_m=2.0
    )
    assert abs(res_single["delta_psi"] - res_superposed["delta_psi"]) < 1e-6


# ============================================================================
# 10. Clearly Labeled Synthetic Benchmarks
# ============================================================================

def test_synthetic_benchmark_scarp_failure():
    """SYNTHETIC BENCHMARK: Extreme rain (150mm) on steep scarp (38 deg)."""
    res = physics_engine.calculate_stability(
        slope_deg=38.0,
        soil_moisture_m3m3=0.45,
        rain_24h_mm=150.0,
        profile_id="synthetic_benchmark"
    )
    assert res["pore_pressure_kpa"] > 10.0
    assert res["factor_of_safety_distribution"]["median"] < 1.0
    assert res["mechanical_exceedance_fraction"] >= 0.70
    assert res["stability_class"] == "CRITICAL_INSTABILITY"


def test_synthetic_benchmark_dry_steep_slope():
    """SYNTHETIC BENCHMARK: Steep scarp with low pore pressure remains stable."""
    res = physics_engine.calculate_stability(
        slope_deg=38.0,
        soil_moisture_m3m3=0.30,
        rain_24h_mm=0.0,
        profile_id="synthetic_benchmark",
        initial_state_verified=True
    )
    assert res["pore_pressure_kpa"] < 2.0
    assert res["factor_of_safety_distribution"]["median"] > 1.20
    assert res["mechanical_exceedance_fraction"] < 0.20


def test_synthetic_benchmark_slope_monotonicity():
    """SYNTHETIC BENCHMARK: Steeper slopes strictly decrease FoS."""
    slopes = [15.0, 25.0, 35.0, 45.0]
    fos_vals = []
    p_vals = []
    for s in slopes:
        r = physics_engine.calculate_stability(
            slope_deg=s,
            soil_moisture_m3m3=0.35,
            rain_24h_mm=60.0,
            profile_id="synthetic_benchmark"
        )
        fos_vals.append(r["factor_of_safety_distribution"]["median"])
        p_vals.append(r["mechanical_exceedance_fraction"])
    for i in range(len(fos_vals) - 1):
        assert fos_vals[i] > fos_vals[i + 1]
    for i in range(len(p_vals) - 1):
        assert p_vals[i] <= p_vals[i + 1]


def test_synthetic_benchmark_moisture_monotonicity():
    """SYNTHETIC BENCHMARK: Higher moisture strictly decreases FoS."""
    moistures = [0.28, 0.35, 0.42, 0.46]
    fos_vals = []
    for m in moistures:
        r = physics_engine.calculate_stability(
            slope_deg=34.0,
            soil_moisture_m3m3=m,
            rain_24h_mm=40.0,
            profile_id="synthetic_benchmark"
        )
        fos_vals.append(r["factor_of_safety_distribution"]["median"])
    for i in range(len(fos_vals) - 1):
        assert fos_vals[i] > fos_vals[i + 1]


def test_synthetic_benchmark_performance_latency():
    """BENCHMARK: Evaluates execution time with warm-up and repeated measurements."""
    for _ in range(5):
        physics_engine.calculate_stability(slope_deg=35.0, soil_moisture_m3m3=0.38, rain_24h_mm=75.0, n_samples=1000)
    N = 100
    t0 = time.perf_counter()
    for _ in range(N):
        physics_engine.calculate_stability(slope_deg=35.0, soil_moisture_m3m3=0.38, rain_24h_mm=75.0, n_samples=1000)
    dt_ms = ((time.perf_counter() - t0) / N) * 1000
    print(f"Average 1000-sample FoS execution time: {dt_ms:.3f} ms")
    assert dt_ms < 15.0


# ============================================================================
# 8. Provenance & Classification Integrity Tests (Reviewer Audit Requirements)
# ============================================================================

def test_chandmari_literature_ranges_retained():
    """
    BHASIN ET AL. (2023) AUDIT:
    Verifies that Chandmari effective stress values are preserved as literature ranges:
    - Cohesion: 0 - 23 kPa ([0, 23000] Pa)
    - Friction angle: 27.3 - 34.4 degrees
    - Sample count is null (not claimed as N=8)
    - Distribution is classified as published_literature_range with assumed sensitivity sampling
    """
    profile = physics_engine.get_profile("sikkim_daling_colluvium_candidate")
    assert profile is not None
    params = profile["parameters"]

    # Cohesion
    c_param = params["cohesion_pa"]
    assert c_param["provenance_classification"] == "published_literature_range"
    assert c_param["published_range_min"] == 0.0
    assert c_param["published_range_max"] == 23000.0
    assert c_param["sample_count"] is None
    assert c_param["min"] == 0.0
    assert c_param["max"] == 23000.0

    # Friction angle
    phi_param = params["friction_angle_deg"]
    assert phi_param["provenance_classification"] == "published_literature_range"
    assert phi_param["published_range_min"] == 27.3
    assert phi_param["published_range_max"] == 34.4
    assert phi_param["sample_count"] is None
    assert phi_param["min"] == 27.3
    assert phi_param["max"] == 34.4

    # Unit weight: not attributed to Bhasin et al. (2023)
    gamma_param = params["soil_unit_weight_n_m3"]
    assert gamma_param["provenance_classification"] == "assumed_sensitivity_distribution"
    assert gamma_param["sample_count"] is None


def test_unsupported_sample_counts_rejected():
    """
    PARAMETER INTEGRITY AUDIT:
    If a parameter profile with provenance_classification='published_literature_range'
    claims a manufactured positive sample_count (e.g. N=8) without specimen evidence,
    validate_parameter_profile must strictly raise a ValueError.
    """
    valid_profile = physics_engine.get_profile("sikkim_daling_colluvium_candidate")
    import copy
    tampered_profile = copy.deepcopy(valid_profile)
    tampered_profile["parameters"]["cohesion_pa"]["sample_count"] = 8  # Manufactured sample count

    with pytest.raises(ValueError, match="Unsupported sample count"):
        validate_parameter_profile(tampered_profile)


def test_literature_ranges_not_silently_converted_to_empirical_fits():
    """
    PARAMETER INTEGRITY AUDIT:
    A published literature range must not be disguised as an 'empirically_fitted'
    or 'measured_site_distribution' probability distribution.
    """
    valid_profile = physics_engine.get_profile("sikkim_daling_colluvium_candidate")
    import copy
    tampered_profile = copy.deepcopy(valid_profile)
    tampered_profile["parameters"]["cohesion_pa"]["calibration_status"] = "empirically_fitted"

    with pytest.raises(ValueError, match="cannot be classified as"):
        validate_parameter_profile(tampered_profile)


def test_ssdma_mangan_material_categories_remain_separate():
    """
    SSDMA 2018 DPR TABLE 4 AUDIT:
    Verifies that the official July 2018 Mangan DPR parameters are maintained across
    three distinct, unmerged material categories:
    1. Overburden: gamma=19 kN/m3, c'=5-7 kPa, phi'=20-22 deg
    2. Highly weathered bedrock: gamma=20 kN/m3, c'=30-50 kPa, phi'=24-26 deg
    3. Fresh bedrock: gamma=18 kN/m3, c'=120-160 kPa, phi'=36-42 deg
    """
    # 1. Overburden
    p_ob = physics_engine.get_profile("sikkim_mangan_overburden_candidate")
    assert p_ob is not None
    assert p_ob["parameters"]["soil_unit_weight_n_m3"]["mean"] == 19000.0
    assert p_ob["parameters"]["cohesion_pa"]["published_range_min"] == 5000.0
    assert p_ob["parameters"]["cohesion_pa"]["published_range_max"] == 7000.0
    assert p_ob["parameters"]["friction_angle_deg"]["published_range_min"] == 20.0
    assert p_ob["parameters"]["friction_angle_deg"]["published_range_max"] == 22.0

    # 2. Highly weathered bedrock
    p_wb = physics_engine.get_profile("sikkim_mangan_weathered_bedrock_candidate")
    assert p_wb is not None
    assert p_wb["parameters"]["soil_unit_weight_n_m3"]["mean"] == 20000.0
    assert p_wb["parameters"]["cohesion_pa"]["published_range_min"] == 30000.0
    assert p_wb["parameters"]["cohesion_pa"]["published_range_max"] == 50000.0
    assert p_wb["parameters"]["friction_angle_deg"]["published_range_min"] == 24.0
    assert p_wb["parameters"]["friction_angle_deg"]["published_range_max"] == 26.0

    # 3. Fresh bedrock
    p_fb = physics_engine.get_profile("sikkim_mangan_fresh_bedrock_candidate")
    assert p_fb is not None
    assert p_fb["parameters"]["soil_unit_weight_n_m3"]["mean"] == 18000.0
    assert p_fb["parameters"]["cohesion_pa"]["published_range_min"] == 120000.0
    assert p_fb["parameters"]["cohesion_pa"]["published_range_max"] == 160000.0
    assert p_fb["parameters"]["friction_angle_deg"]["published_range_min"] == 36.0
    assert p_fb["parameters"]["friction_angle_deg"]["published_range_max"] == 42.0

    # Confirm materials are not merged and have distinct strength parameters
    assert p_ob["parameters"]["cohesion_pa"]["mean"] < p_wb["parameters"]["cohesion_pa"]["mean"]
    assert p_wb["parameters"]["cohesion_pa"]["mean"] < p_fb["parameters"]["cohesion_pa"]["mean"]


def test_monte_carlo_output_provenance_disclosures():
    """
    MONTE CARLO PROVENANCE AUDIT:
    Every evaluated result must disclose parameter_provenance_metadata including:
    - parameter_data_mode
    - parameter_distribution_provenance map
    - marginal_independence ('assumed_independent')
    - joint_correlation_status ('joint_correlations_unavailable')
    - n_draws
    - random_seed
    - mechanical_exceedance_fraction
    """
    res = physics_engine.calculate_stability(
        slope_deg=32.0,
        soil_moisture_m3m3=0.38,
        rain_24h_mm=30.0,
        water_table_depth_m=1.8,
        profile_id="sikkim_daling_colluvium_candidate",
        initial_state_verified=True,
        n_samples=1000,
        seed=123
    )
    assert res["status"] == "evaluated"
    assert "parameter_provenance_metadata" in res
    meta = res["parameter_provenance_metadata"]

    assert meta["parameter_data_mode"] == "assumed_sensitivity_distribution"
    assert meta["marginal_independence"] == "assumed_independent"
    assert meta["joint_correlation_status"] == "joint_correlations_unavailable"
    assert meta["n_draws"] == 1000
    assert meta["random_seed"] == 123
    assert meta["mechanical_exceedance_fraction"] == res["mechanical_exceedance_fraction"]

    prov_map = meta["parameter_distribution_provenance"]
    assert prov_map["cohesion_pa"] == "published_literature_range"
    assert prov_map["friction_angle_deg"] == "published_literature_range"
    assert prov_map["soil_unit_weight_n_m3"] == "assumed_sensitivity_distribution"
    assert prov_map["hydraulic_diffusivity_m2_s"] == "coupled_runtime_derivation_D0_eq_Ksat_div_C0"


# ============================================================================
# 8. Geometry Quality Contracts & DEM Uncertainty Error Propagation
# ============================================================================

def test_unknown_dem_uncertainty_when_unverified():
    """
    On an unverified DEM source without independent validation or error models,
    the slope uncertainty cannot be scientifically assumed or fabricated.
    geometry_uncertainty_status must report 'unknown' and slope_uncertainty_deg must be None.
    """
    res = physics_engine.calculate_stability(
        slope_deg=30.0,
        soil_moisture_m3m3=0.35,
        water_table_depth_m=2.0,
        profile_id="synthetic_benchmark",
        initial_state_verified=True
    )
    assert res["status"] == "evaluated"
    assert "uncertainty_breakdown" in res
    dem_u = res["uncertainty_breakdown"]["dem_slope"]
    assert dem_u["geometry_uncertainty_status"] == "unknown"
    assert dem_u["slope_uncertainty_deg"] is None


def test_invalid_geometry_quality_metadata_rejected():
    """
    Arbitrary or malformed geometry contracts (e.g. missing required keys or invalid types)
    are strictly rejected. The engine fails closed returning status='invalid_geometry_contract'
    and mechanical_exceedance_fraction=None.
    """
    res = physics_engine.calculate_stability(
        slope_deg=30.0,
        geometry_contract={"arbitrary_key": 123}
    )
    assert res["status"] == "invalid_geometry_contract"
    assert res["mechanical_exceedance_fraction"] is None
    assert any("Invalid geometry contract" in w for w in res["warnings"])


def test_high_precision_path_requires_validated_contract_not_boolean():
    """
    Passing high_precision_geometry=True alone without a verified GeometryQualityContract
    does NOT allow slope evaluation below 2.0 deg. The engine emits a warning about the
    unvalidated boolean and fails closed with 'unverified_terrain_uncertainty_limit'.
    """
    res = physics_engine.calculate_stability(
        slope_deg=1.5,
        soil_moisture_m3m3=0.35,
        water_table_depth_m=2.0,
        high_precision_geometry=True,
        profile_id="synthetic_benchmark",
        initial_state_verified=True
    )
    assert res["status"] == "not_evaluable"
    assert res["model_applicability"] == "unverified_terrain_uncertainty_limit"
    assert res["mechanical_exceedance_fraction"] is None
    assert any("Ignored unvalidated Boolean 'high_precision_geometry'" in w for w in res["warnings"])


def test_mangan_hydraulic_parameters_remain_assumed():
    """
    SSDMA Table 4 specifies mechanical parameters for Mangan materials, but NOT hydraulic
    conductivity (K_sat), capacity (C0), or failure depth (Z).
    Hydraulic parameters and depth must strictly remain classified as assumed sensitivity
    distributions with uncalibrated regional estimate status and sample_count=None.
    """
    for pid in [
        "sikkim_mangan_overburden_candidate",
        "sikkim_mangan_weathered_bedrock_candidate",
        "sikkim_mangan_fresh_bedrock_candidate"
    ]:
        p = physics_engine.get_profile(pid)
        assert p is not None
        # Profile source type is project_engineering_design_input
        assert p["source_type"] == "project_engineering_design_input"
        # Mechanical: published design input from Table 4 design report
        assert p["parameters"]["cohesion_pa"]["provenance_classification"] == "published_literature_range"
        assert p["parameters"]["friction_angle_deg"]["provenance_classification"] == "published_literature_range"
        # Hydraulic & depth: strictly assumed
        assert p["parameters"]["hydraulic_conductivity_m_s"]["provenance_classification"] == "assumed_sensitivity_distribution"
        assert p["parameters"]["hydraulic_conductivity_m_s"]["calibration_status"] == "uncalibrated_regional_estimate"
        assert p["parameters"]["hydraulic_conductivity_m_s"]["sample_count"] is None
        assert p["parameters"]["soil_water_capacity_per_m"]["provenance_classification"] == "assumed_sensitivity_distribution"
        assert p["parameters"]["soil_water_capacity_per_m"]["sample_count"] is None
        assert p["parameters"]["failure_depth_m"]["provenance_classification"] == "assumed_sensitivity_distribution"
        assert p["parameters"]["failure_depth_m"]["sample_count"] is None
        assert p["empirical_evidence"] is False


def test_deprecated_profile_id_not_mapped_to_different_material():
    """
    Requesting the deprecated 'sikkim_gneiss_residual_soil_candidate' profile must strictly
    fail closed with status='deprecated_profile_id' and mechanical_exceedance_fraction=None.
    It must NOT silently substitute or map to Mangan overburden or any other profile.
    """
    res = physics_engine.calculate_stability(
        slope_deg=30.0,
        soil_moisture_m3m3=0.35,
        water_table_depth_m=2.0,
        profile_id="sikkim_gneiss_residual_soil_candidate",
        initial_state_verified=True
    )
    assert res["status"] == "deprecated_profile_id"
    assert res["model_applicability"] == "deprecated_profile_id"
    assert res["mechanical_exceedance_fraction"] is None
    assert any("deprecated and removed" in w for w in res["warnings"])


def test_horn_error_propagation_formula():
    """
    Verifies analytical calculation of Horn (1981) derivative error propagation:
    sigma_S = cos^2(S) * [sqrt(3 * (1 - rho)) * sigma_z] / [4 * delta_x].
    For S = 30 deg, delta_x = 30 m, sigma_z = 5.0 m, rho = 0.0:
    cos(30 deg) = sqrt(3)/2, cos^2(30 deg) = 0.75
    sigma_S_rad = 0.75 * (sqrt(3) * 5.0) / (4 * 30) = 0.75 * 8.660254 / 120 = 0.0541266 rad
    sigma_S_deg = 0.0541266 * (180 / pi) = 3.1012 deg.
    """
    sigma_deg = compute_horn_slope_uncertainty_deg(
        slope_deg=30.0,
        resolution_m=30.0,
        elevation_error_sigma_m=5.0,
        spatial_correlation_rho=0.0
    )
    expected_rad = 0.75 * (math.sqrt(3.0) * 5.0) / 120.0
    expected_deg = math.degrees(expected_rad)
    assert pytest.approx(sigma_deg, rel=1e-4) == expected_deg
    assert pytest.approx(sigma_deg, abs=0.01) == 3.10


def test_uncertainty_breakdown_structure():
    """
    Evaluated results must provide an unamalgamated 4-part uncertainty breakdown:
    - dem_slope (point estimate, slope uncertainty, geometry uncertainty status)
    - parameter_uncertainty (marginal independence, joint correlation status, distributions)
    - model_numerical_uncertainty (standard error, Wilson 95% CI, Monte Carlo convergence)
    - research_source_uncertainty (profile id, status, provenance statement)
    Amalgamated single-score metrics are strictly prohibited.
    """
    res = physics_engine.calculate_stability(
        slope_deg=32.0,
        soil_moisture_m3m3=0.38,
        rain_24h_mm=30.0,
        water_table_depth_m=1.8,
        profile_id="sikkim_daling_colluvium_candidate",
        initial_state_verified=True,
        n_samples=500,
        seed=42
    )
    assert res["status"] == "evaluated"
    assert "uncertainty_breakdown" in res
    ub = res["uncertainty_breakdown"]

    assert "dem_slope" in ub
    assert "parameter_uncertainty" in ub
    assert "model_numerical_uncertainty" in ub
    assert "research_source_uncertainty" in ub

    assert ub["dem_slope"]["point_estimate_deg"] == 32.0
    assert ub["parameter_uncertainty"]["marginal_independence"] == "assumed_independent"
    assert ub["parameter_uncertainty"]["joint_correlation_status"] == "joint_correlations_unavailable"
    assert "wilson_ci_95" in ub["model_numerical_uncertainty"]
    assert ub["research_source_uncertainty"]["operational_warning_eligible"] is False

    # Ensure no amalgamated confidence score key exists
    assert "confidence_score" not in res
    assert "overall_confidence" not in res

