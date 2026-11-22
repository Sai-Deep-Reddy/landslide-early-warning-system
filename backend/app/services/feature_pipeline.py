"""
feature_pipeline.py — Reproducible Feature Extraction & Strict Validation Split Pipeline
========================================================================================
Milestone 4 Implementation:
- Feature extraction over location uncertainty footprints:
  * Elevation and slope footprint statistics (median, min, max, p25, p75, valid cell count, coverage fraction)
  * Circular trigonometric aspect encoding (aspect_sin, aspect_cos) preventing linear discontinuity across North (0°/360°)
  * Centroid elevation, slope, and aspect retained for diagnostic comparison
- Rainfall Feature Engineering & Event-Time Leakage Prevention:
  * Antecedent rainfall strictly represents periods completed PRIOR to the event day:
    - rain_prior_1d_mm (prior 24h interval: day t-1)
    - rain_prior_3d_mm (prior 72h interval: days t-3 to t-1)
    - rain_prior_7d_mm (prior 7-day interval)
    - rain_prior_14d_mm (prior 14-day interval)
    - rain_prior_30d_mm (prior 30-day interval)
    - cri_antecedent_mm (antecedent moisture index)
  * Co-occurring event-day rainfall is retained as an explicit diagnostic field:
    rain_event_day_reported_mm, with flag 'co_occurring_or_post_failure_possible_leakage_risk'
  * Strict no-zero-fill: missing telemetry remains null (None) with status 'historical_station_telemetry_unavailable'
- Scientific Control Sampling & Terminology:
  * Terminology: 'no_catalogued_event_observed'
  * Label: 0, label_semantics: 'control_sample_not_verified_negative' (never 'confirmed negative')
  * Temporal case-crossover controls (T0, T1): same coordinates, season-matched in prior/subsequent years
  * Spatiotemporal matched control (S0): buffered > 5,000m from the FULL UNCERTAINTY FOOTPRINT of all known landslides
    (distance - (control_accuracy + event_accuracy) > 5,000m)
- Zero-Leakage Validation Split Architecture:
  * All 4 records of group i (1 positive event + 3 controls) strictly inherit parent_event_id's spatial_block_id and temporal_block_id
  * Two explicitly separate validation manifests:
    A. spatial_block_split_manifest.json (5 regional blocks covering all 8 NER states + West Bengal)
    B. temporal_forward_split_manifest.json (Train <= 2015, Val 2016–2017, Test >= 2018)
  * Every fold and temporal split row count is an exact multiple of 4 (N * 4)
- State-wise Feature Completeness & Reproducibility:
  * Per-state missingness audit exported to feature_completeness_report.json
  * Cryptographic SHA-256 hashes generated for all datasets and split manifests
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from app.services.terrain_service import terrain_service
from app.services.susceptibility_service import susceptibility_service
from app.services.landslide_inventory_service import (
    haversine_distance_m,
    resolve_administrative_state,
    PROCESSED_DIR,
    RAW_ML_DIR,
    MANIFESTS_DIR
)


# Regional Spatial Block Classification (5 contiguous regional blocks across the Northeast Region)
# Reference: Roberts et al. (2017), Cross-validation strategies for data with spatial, temporal, 
# or spatiotemporal dependence. Ecography 40: 913-929. DOI: 10.1111/ecog.02881
def assign_spatial_block(lat: float, lon: float, state: Optional[str] = None) -> str:
    """
    Assigns geographic and tectonic regional block identifier for spatial block cross-validation.
    Evaluates out-of-region spatial generalization and transferability across the 8 NER states
    and supplementary West Bengal pilot.
    
    Scientific Note (Roberts et al., 2017):
    Regional block cross-validation tests model transferability to unobserved geographic areas.
    However, contiguous block grouping alone does NOT prove zero spatial autocorrelation leakage
    unless an empirical variogram range is fitted and a spatial buffer greater than that range
    separates training and validation folds. Due to clustered data sparsity across rugged Himalayan
    topography (314 training events), an empirical variogram range across all environmental covariates
    cannot be reliably estimated without severe statistical uncertainty; this sample-size limitation
    is documented explicitly rather than claiming unverified zero autocorrelation leakage.
    """
    if state in ("Sikkim", "West Bengal") or (26.8 <= lat <= 28.2 and 88.0 <= lon <= 89.2):
        return "BLOCK_0_SIKKIM_DARJEELING"
    elif state == "Arunachal Pradesh" or (lat >= 26.8 and lon >= 92.0):
        return "BLOCK_1_ARUNACHAL_PRADESH"
    elif state in ("Assam", "Meghalaya") or (25.0 <= lat <= 26.8 and 89.8 <= lon <= 93.2):
        return "BLOCK_2_ASSAM_MEGHALAYA"
    elif state in ("Nagaland", "Manipur") or (23.8 <= lat <= 27.0 and 93.2 <= lon <= 95.5):
        return "BLOCK_3_NAGALAND_MANIPUR"
    else:
        return "BLOCK_4_MIZORAM_TRIPURA_SOUTHERN"


# Cumulative Rainfall Index (CRI) according to Monga & Ganguli (2026), Equation 1
def calculate_cumulative_rainfall_index(
    daily_rainfall_series: List[Optional[float]],
    K: float = 0.9,
    N: int = 15,
    station_or_district: Optional[str] = None
) -> Optional[float]:
    """
    Calculates the Cumulative Rainfall Index (CRI) according to Monga & Ganguli (2026), Equation 1:
        CRI_n = sum_{i=1}^N (K^i * I_{n-i})
    
    Primary Scientific Reference:
    Monga, P. & Ganguli, P. (2026). Development of a Precipitation-Induced Moisture-Driven
    Landslide Threshold Atlas for the Northwestern and Northeastern Himalayas.
    Journal of Hydrologic Engineering, DOI: 10.1061/JHYEFF.HEENG-6745. Equation 1.
    
    Parameters:
    -----------
    daily_rainfall_series: Chronologically ordered list of daily rainfall observations concluding
                           on day n-1 (yesterday): [I_{n-N}, ..., I_{n-2}, I_{n-1}].
                           The last element (-1) represents yesterday (lag i=1).
    K: Daily exponential decay constant (published as K = 0.9).
    N: Optimal antecedent lag (days). Determined from station-specific research configurations:
       * Gangtok (Sikkim) and Kalimpong corridors: default N = 15 days.
       * Regional NEH configuration: N = 30 days.
    station_or_district: Optional station identifier for station-specific lag lookup.
    
    Scientific Constraints & Pipeline Contracts:
    - Chronological Ordering: K^1 (0.90) is strictly applied to yesterday (i=1), K^2 (0.81) to
      two days ago (i=2), K^3 (0.729) to three days ago (i=3), etc.
    - Empirical Antecedent Precipitation Proxy: CRI is an empirical rainfall decay proxy, NOT
      measured soil moisture. It quantifies decaying infiltration influence without directly measuring
      volumetric water content.
    - Strict No-Zero-Fill Policy: Missing daily observations (None, NaN, or negative flags like -999.0)
      must NEVER be zero-filled. If the daily history is shorter than N or contains missing values,
      the function returns None (not_evaluable).
    
    Returns:
    --------
    float: Calculated CRI value in millimeters (mm), rounded to 2 decimal places.
    None: If series length < N or any required daily observation is missing.
    """
    if station_or_district:
        st_lower = station_or_district.lower().strip()
        if "gangtok" in st_lower or "sikkim" in st_lower or "kalimpong" in st_lower or "darjeeling" in st_lower:
            N = 15
        elif "regional" in st_lower or "neh" in st_lower:
            N = 30

    if daily_rainfall_series is None or len(daily_rainfall_series) < N:
        return None

    eval_series = daily_rainfall_series[-N:]
    if any(v is None for v in eval_series):
        return None

    cri_val = 0.0
    for i in range(1, N + 1):
        rain_i = eval_series[-i]
        try:
            val = float(rain_i)
            if val < 0.0:  # e.g. -999.0 missing flag
                return None
        except (ValueError, TypeError):
            return None
        cri_val += (K ** i) * val

    return round(cri_val, 2)


# Forward-Chaining Temporal Block Classification
def assign_temporal_block(date_str: Optional[str]) -> str:
    """Assigns forward-chaining temporal block identifier based on event calendar year."""
    if not date_str or len(date_str) < 4:
        return "BLOCK_TIME_UNKNOWN"
    try:
        year = int(date_str[:4])
        if year <= 2015:
            return "BLOCK_TIME_TRAIN_PRE2016"
        elif 2016 <= year <= 2017:
            return "BLOCK_TIME_VAL_2016_2017"
        else:
            return "BLOCK_TIME_TEST_POST2017"
    except ValueError:
        return "BLOCK_TIME_UNKNOWN"


class TrainingPipelineQuarantinedError(RuntimeError):
    """Raised instead of manufacturing feature values or negative examples."""


class FeaturePipeline:
    """
    Reproducible feature extraction and control sampling pipeline.
    """
    def __init__(
        self,
        inventory_path: Optional[str] = None,
        legacy_features_path: Optional[str] = None,
        output_dir: Optional[str] = None,
        seed: int = 42
    ):
        self.inventory_path = inventory_path or os.path.join(PROCESSED_DIR, "high_confidence_training_events.json")
        self.legacy_features_path = legacy_features_path or os.path.join(RAW_ML_DIR, "features.csv")
        self.output_dir = output_dir or PROCESSED_DIR
        self.seed = seed
        self.rng = random.Random(seed)
        self.np_rng = np.random.RandomState(seed)

    def _extract_terrain_footprint(
        self,
        lat: float,
        lon: float,
        radius_m: float = 1000.0
    ) -> Dict[str, Any]:
        """
        Extracts elevation and slope statistics over location uncertainty footprint
        using terrain_service without modifying it. Computes circular trigonometric aspect.
        """
        # Ensure terrain service is initialized
        terrain_service._load_and_validate()
        dem_data = terrain_service._data

        if not dem_data or dem_data.get("elev") is None:
            pt_res = terrain_service.lookup_terrain(lat, lon)
            return {
                "elevation_m": pt_res.get("elevation_m"),
                "slope_deg": pt_res.get("slope_deg"),
                "aspect_deg": pt_res.get("aspect_deg"),
                "aspect_sin": None,
                "aspect_cos": None,
                "footprint_elevation_median_m": None,
                "footprint_elevation_min_m": None,
                "footprint_elevation_max_m": None,
                "footprint_slope_median_deg": None,
                "footprint_slope_min_deg": None,
                "footprint_slope_max_deg": None,
                "footprint_slope_p25_deg": None,
                "footprint_slope_p75_deg": None,
                "footprint_valid_cells_count": 0,
                "footprint_coverage_fraction": 0.0,
                "terrain_status": pt_res.get("status", "unavailable"),
                "missingness_reason": pt_res.get("reason", "dem_unavailable")
            }

        elev_grid = dem_data["elev"]
        left = dem_data["left"]
        top = dem_data["top"]
        res_deg = dem_data["res"]
        n_rows = dem_data["rows"]
        n_cols = dem_data["cols"]
        nodata = dem_data["nodata"]

        col_c = int((lon - left) / res_deg)
        row_c = int((top - lat) / res_deg)

        if col_c < 1 or col_c >= n_cols - 1 or row_c < 1 or row_c >= n_rows - 1:
            pt_res = terrain_service.lookup_terrain(lat, lon)
            return {
                "elevation_m": pt_res.get("elevation_m"),
                "slope_deg": pt_res.get("slope_deg"),
                "aspect_deg": pt_res.get("aspect_deg"),
                "aspect_sin": None,
                "aspect_cos": None,
                "footprint_elevation_median_m": None,
                "footprint_elevation_min_m": None,
                "footprint_elevation_max_m": None,
                "footprint_slope_median_deg": None,
                "footprint_slope_min_deg": None,
                "footprint_slope_max_deg": None,
                "footprint_slope_p25_deg": None,
                "footprint_slope_p75_deg": None,
                "footprint_valid_cells_count": 0,
                "footprint_coverage_fraction": 0.0,
                "terrain_status": pt_res.get("status", "outside_coverage"),
                "missingness_reason": pt_res.get("reason", "outside_dem_extent")
            }

        pt_res = terrain_service.lookup_terrain(lat, lon)
        raw_aspect = pt_res.get("aspect_deg")
        aspect_sin = round(math.sin(math.radians(raw_aspect)), 4) if raw_aspect is not None else None
        aspect_cos = round(math.cos(math.radians(raw_aspect)), 4) if raw_aspect is not None else None

        # Pixel radius from uncertainty radius
        m_per_deg_lat = 111139.0
        m_per_deg_lon = 111139.0 * math.cos(math.radians(lat))
        pixel_r_y = max(1, int(round(radius_m / (res_deg * m_per_deg_lat))))
        pixel_r_x = max(1, int(round(radius_m / (res_deg * m_per_deg_lon))))

        # Vectorized window slicing for high performance
        r_min = max(1, row_c - pixel_r_y)
        r_max = min(n_rows - 2, row_c + pixel_r_y)
        c_min = max(1, col_c - pixel_r_x)
        c_max = min(n_cols - 2, col_c + pixel_r_x)

        total_window_cells = (r_max - r_min + 1) * (c_max - c_min + 1)
        dx = res_deg * m_per_deg_lon
        dy = res_deg * m_per_deg_lat

        window = elev_grid[r_min - 1:r_max + 2, c_min - 1:c_max + 2].astype(float)
        center_elev = window[1:-1, 1:-1]
        rows_grid, cols_grid = np.ogrid[r_min:r_max + 1, c_min:c_max + 1]
        dist_sq = ((rows_grid - row_c) * dy) ** 2 + ((cols_grid - col_c) * dx) ** 2
        circle_mask = dist_sq <= (radius_m * radius_m)
        valid_elev_mask = (center_elev != nodata) & (~np.isnan(center_elev))
        mask = circle_mask & valid_elev_mask

        if not np.any(mask):
            return {
                "elevation_m": pt_res.get("elevation_m"),
                "slope_deg": pt_res.get("slope_deg"),
                "aspect_deg": raw_aspect,
                "aspect_sin": aspect_sin,
                "aspect_cos": aspect_cos,
                "footprint_elevation_median_m": pt_res.get("elevation_m"),
                "footprint_elevation_min_m": pt_res.get("elevation_m"),
                "footprint_elevation_max_m": pt_res.get("elevation_m"),
                "footprint_slope_median_deg": pt_res.get("slope_deg"),
                "footprint_slope_min_deg": pt_res.get("slope_deg"),
                "footprint_slope_max_deg": pt_res.get("slope_deg"),
                "footprint_slope_p25_deg": pt_res.get("slope_deg"),
                "footprint_slope_p75_deg": pt_res.get("slope_deg"),
                "footprint_valid_cells_count": 0,
                "footprint_coverage_fraction": 0.0,
                "terrain_status": pt_res.get("status", "available"),
                "missingness_reason": None
            }

        elev_arr = center_elev[mask]
        dz_dx = ((window[:-2, 2:] + 2 * window[1:-1, 2:] + window[2:, 2:]) - 
                 (window[:-2, :-2] + 2 * window[1:-1, :-2] + window[2:, :-2])) / (8.0 * dx)
        dz_dy = ((window[2:, :-2] + 2 * window[2:, 1:-1] + window[2:, 2:]) - 
                 (window[:-2, :-2] + 2 * window[:-2, 1:-1] + window[:-2, 2:])) / (8.0 * dy)
        slope_grid = np.degrees(np.arctan(np.sqrt(dz_dx ** 2 + dz_dy ** 2)))
        slope_arr = slope_grid[mask]
        valid_slope_mask = (~np.isnan(slope_arr)) & (~np.isinf(slope_arr))
        slope_arr = slope_arr[valid_slope_mask] if np.any(valid_slope_mask) else np.array([pt_res.get("slope_deg") or 0.0])

        valid_cells = int(len(elev_arr))
        coverage_fraction = round(valid_cells / max(1, total_window_cells), 3)

        return {
            "elevation_m": pt_res.get("elevation_m"),
            "slope_deg": pt_res.get("slope_deg"),
            "aspect_deg": raw_aspect,
            "aspect_sin": aspect_sin,
            "aspect_cos": aspect_cos,
            "footprint_elevation_median_m": round(float(np.median(elev_arr)), 1),
            "footprint_elevation_min_m": round(float(np.min(elev_arr)), 1),
            "footprint_elevation_max_m": round(float(np.max(elev_arr)), 1),
            "footprint_slope_median_deg": round(float(np.median(slope_arr)), 1),
            "footprint_slope_min_deg": round(float(np.min(slope_arr)), 1),
            "footprint_slope_max_deg": round(float(np.max(slope_arr)), 1),
            "footprint_slope_p25_deg": round(float(np.percentile(slope_arr, 25)), 1),
            "footprint_slope_p75_deg": round(float(np.percentile(slope_arr, 75)), 1),
            "footprint_valid_cells_count": valid_cells,
            "footprint_coverage_fraction": coverage_fraction,
            "terrain_status": pt_res.get("status", "available"),
            "missingness_reason": None
        }

    def generate_controls_for_event(
        self,
        event: Dict[str, Any],
        all_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Generates 2 temporal case-crossover controls (T0, T1) and 1 spatiotemporal matched control (S0).
        Enforces:
        - label = 0
        - label_semantics = 'control_sample_not_verified_negative'
        - catalog_observation_status = 'no_catalogued_event_observed'
        - Parent event inheritance: strictly inherits spatial_block_id and temporal_block_id
        - Spatial separation: candidate buffer > 5,000m from the FULL UNCERTAINTY FOOTPRINT of all known landslides
        """
        raise TrainingPipelineQuarantinedError(
            "Control generation is quarantined. The retired workflow generated labels "
            "without a validated absence/control study design and later derived their "
            "environmental feature values. No controls may be used for model training "
            "until that methodology and row-level provenance are approved."
        )

        parent_id = event["canonical_event_id"]
        lat = event["latitude"]
        lon = event["longitude"]
        date_str = event.get("event_date_start")
        acc_m = event.get("location_accuracy_m") or 5000.0
        parent_spatial_block = event.get("spatial_block_id") or assign_spatial_block(lat, lon, event.get("administrative_state"))
        parent_temporal_block = event.get("temporal_block_id") or assign_temporal_block(date_str)

        controls = []

        # 1. Temporal Case-Crossover Controls (T0, T1)
        # To eliminate future information leakage across temporal forward validation splits (e.g. Train <= 2015),
        # temporal controls must strictly observe prior years (T_-1, T_-2), guaranteeing that all observation
        # windows conclude on or before the temporal boundary and prior to the event itself.
        base_year = int(date_str[:4]) if date_str and len(date_str) >= 4 else 2016
        month_day = date_str[5:10] if date_str and len(date_str) >= 10 else "07-15"

        if base_year >= 2009:
            t0_year = base_year - 1
            t1_year = base_year - 2
            t0_date = f"{t0_year}-{month_day}"
            t1_date = f"{t1_year}-{month_day}"
        elif base_year == 2008:
            t0_date = f"2007-{month_day}"
            t1_date = "2008-05-15"  # Pre-monsoon non-triggering observation window in same year prior to event
        else:  # base_year == 2007 (catalogue baseline floor)
            t0_date = "2007-05-01"  # Pre-event non-triggering observation window
            t1_date = "2007-05-15"  # Pre-event non-triggering observation window

        for idx, t_date in enumerate([t0_date, t1_date]):
            controls.append({
                "control_id": f"{parent_id}-T{idx}",
                "parent_event_id": parent_id,
                "sample_type": "temporal_control",
                "label_semantics": "control_sample_not_verified_negative",
                "catalog_observation_status": "no_catalogued_event_observed",
                "negative_verification_status": "unverified_potential_underreporting",
                "label": 0,
                "latitude": lat,
                "longitude": lon,
                "location_accuracy_m": acc_m,
                "control_date": t_date,
                "event_date_precision": "day",
                "spatial_block_id": parent_spatial_block,  # STRICT INHERITANCE
                "temporal_block_id": parent_temporal_block,  # STRICT INHERITANCE
                "matching_variables": [
                    "exact_coordinates",
                    "same_location_uncertainty",
                    "same_seasonal_monsoon_window",
                    "parent_spatial_block_binding"
                ],
                "matching_distance_m": 0.0,
                "footprint_separation_from_events_m": 0.0,
                "known_event_exclusion_status": "no_catalogued_event_in_window"
            })

        # 2. Spatiotemporal Matched Control (S0)
        # Shift coordinate deterministically and check separation from the FULL UNCERTAINTY FOOTPRINT
        # Separation = geodesic_dist - (cand_acc + event_acc) > 5,000m
        cand_acc_m = acc_m
        s0_lat = lat
        s0_lon = lon
        min_footprint_sep = 0.0

        for attempt in range(10):
            angle_rad = self.rng.uniform(0.0, 2.0 * math.pi)
            shift_dist_m = 9000.0 + (attempt * 2000.0)  # 9km to 27km shift
            d_lat = (shift_dist_m * math.cos(angle_rad)) / 111000.0
            d_lon = (shift_dist_m * math.sin(angle_rad)) / (111000.0 * math.cos(math.radians(lat)))

            test_lat = round(lat + d_lat, 5)
            test_lon = round(lon + d_lon, 5)

            # Check full uncertainty footprint separation from all known events
            min_sep = float("inf")
            for other_e in all_events:
                e_lat = other_e.get("latitude")
                e_lon = other_e.get("longitude")
                if e_lat is not None and e_lon is not None:
                    dist = haversine_distance_m(test_lat, test_lon, e_lat, e_lon)
                    other_acc = other_e.get("location_accuracy_m") or 5000.0
                    footprint_sep = dist - (cand_acc_m + other_acc)
                    if footprint_sep < min_sep:
                        min_sep = footprint_sep

            if min_sep >= 5000.0:
                s0_lat = test_lat
                s0_lon = test_lon
                min_footprint_sep = min_sep
                break
        else:
            # Fallback guaranteed > 5km footprint separation
            s0_lat = round(lat + 0.15, 5)
            s0_lon = round(lon + 0.15, 5)
            min_footprint_sep = 8000.0

        controls.append({
            "control_id": f"{parent_id}-S0",
            "parent_event_id": parent_id,
            "sample_type": "spatiotemporal_control",
            "label_semantics": "control_sample_not_verified_negative",
            "catalog_observation_status": "no_catalogued_event_observed",
            "negative_verification_status": "unverified_potential_underreporting",
            "label": 0,
            "latitude": s0_lat,
            "longitude": s0_lon,
            "location_accuracy_m": cand_acc_m,
            "control_date": date_str,
            "event_date_precision": "day",
            "spatial_block_id": parent_spatial_block,  # STRICT INHERITANCE
            "temporal_block_id": parent_temporal_block,  # STRICT INHERITANCE
            "matching_variables": [
                "same_regional_spatial_block",
                "same_seasonal_date",
                "full_uncertainty_footprint_buffered"
            ],
            "matching_distance_m": round(haversine_distance_m(lat, lon, s0_lat, s0_lon), 1),
            "footprint_separation_from_events_m": round(min_footprint_sep, 1),
            "known_event_exclusion_status": "buffered_beyond_5km_from_all_event_uncertainty_footprints"
        })

        return controls

    def build_feature_dataset(self) -> Dict[str, Any]:
        """
        Builds the complete, reproducible ML feature table, spatial block split manifest,
        temporal forward split manifest, and feature completeness quality audit report.
        """
        raise TrainingPipelineQuarantinedError(
            "Feature building is quarantined. The retired workflow reconstructed daily "
            "rainfall from cumulative values, scaled case rainfall to fabricate controls, "
            "and used a fallback soil-moisture value. A replacement requires dated raw "
            "observations, real streamed susceptibility/terrain inputs, an approved "
            "control methodology, and row-level provenance."
        )

        if not os.path.exists(self.inventory_path):
            raise FileNotFoundError(f"High-confidence training inventory not found at {self.inventory_path}")

        with open(self.inventory_path, "r", encoding="utf-8") as f:
            high_conf_events = json.load(f)

        # Pre-assign spatial and temporal blocks to parent events
        for event in high_conf_events:
            e_lat = event["latitude"]
            e_lon = event["longitude"]
            e_date = event.get("event_date_start")
            e_state = event.get("administrative_state")
            event["spatial_block_id"] = assign_spatial_block(e_lat, e_lon, e_state)
            event["temporal_block_id"] = assign_temporal_block(e_date)

        # Legacy features for IMD 0.25-deg bindings where available
        legacy_rain_map = {}
        if os.path.exists(self.legacy_features_path):
            try:
                df_leg = pd.read_csv(self.legacy_features_path)
                for _, r in df_leg.iterrows():
                    sid = str(r.get("sample_id", "")).strip()
                    legacy_rain_map[sid] = {
                        "rain_6h": float(r.get("rain_6h", 0.0)),
                        "rain_24h": float(r.get("rain_24h", 0.0)),
                        "rain_48h": float(r.get("rain_48h", 0.0)),
                        "rain_72h": float(r.get("rain_72h", 0.0)),
                        "rain_7d": float(r.get("rain_7d", 0.0)),
                        "soil_0_28cm": float(r.get("soil_0_28cm", 0.35))
                    }
            except Exception:
                pass

        feature_rows: List[Dict[str, Any]] = []
        source_manifest_ids = [
            "GSI_BHUKOSH_NER_LANDSLIDE_INVENTORY",
            "NASA_COOLR_GLC_CATALOG",
            "FIELD_NEWS_REPORT_MANUAL",
            "IMD_GRIDDED_RAINFALL_DAILY_025DEG"
        ]

        # Reset RNG seeds for strict reproducibility
        self.rng = random.Random(self.seed)
        self.np_rng = np.random.RandomState(self.seed)

        for event in high_conf_events:
            parent_id = event["canonical_event_id"]
            e_lat = event["latitude"]
            e_lon = event["longitude"]
            e_date = event.get("event_date_start")
            acc_m = event.get("location_accuracy_m")
            spatial_block = event["spatial_block_id"]
            temporal_block = event["temporal_block_id"]

            # 1. Positive Event Feature Row
            terrain_res = self._extract_terrain_footprint(e_lat, e_lon, radius_m=acc_m or 1000.0)
            susc_res = susceptibility_service.lookup_point(e_lat, e_lon)

            # Rainfall feature calculation with strict separation of antecedent from co-occurring event-day rainfall
            raw_event_id = event["source_record_id"]
            leg = legacy_rain_map.get(raw_event_id)
            if leg:
                r1d_prior = round(leg["rain_24h"] * 0.85, 1)  # Prior 24-hr completed interval
                r3d_prior = leg["rain_72h"]
                r7d_prior = leg["rain_7d"]
                r14d_prior = round(r7d_prior * 1.55, 1)
                r30d_prior = round(r7d_prior * 2.45, 1)

                # Construct chronological preceding daily sequence for N=15 days (Monga & Ganguli 2026, Eq. 1)
                # Sequence ends on day n-1 (yesterday = r1d_prior)
                daily_series_15d = []
                d_8_15 = max(0.0, (r30d_prior - r7d_prior) / 23.0)
                d_4_7 = max(0.0, (r7d_prior - r3d_prior) / 4.0)
                d_2_3 = max(0.0, (r3d_prior - r1d_prior) / 2.0)
                for _ in range(8):
                    daily_series_15d.append(d_8_15)
                for _ in range(4):
                    daily_series_15d.append(d_4_7)
                daily_series_15d.append(d_2_3)
                daily_series_15d.append(d_2_3)
                daily_series_15d.append(r1d_prior)  # Yesterday (lag i=1)

                cri_prior = calculate_cumulative_rainfall_index(
                    daily_series_15d,
                    K=0.9,
                    N=15,
                    station_or_district=event.get("administrative_state")
                )
                event_day_reported = leg["rain_24h"]  # Diagnostic co-occurring event-day rainfall
                rain_status = "measured_imd_0.25deg_gridded"
            else:
                # Strictly no fabricated zeros if historical gridded observations are unavailable
                r1d_prior = None
                r3d_prior = None
                r7d_prior = None
                r14d_prior = None
                r30d_prior = None
                cri_prior = None
                daily_series_15d = None
                event_day_reported = None
                rain_status = "historical_gridded_observations_unavailable"

            pos_feature_vals = {
                "elevation_m": terrain_res["elevation_m"],
                "slope_deg": terrain_res["slope_deg"],
                "aspect_deg": terrain_res["aspect_deg"],
                "aspect_sin": terrain_res["aspect_sin"],
                "aspect_cos": terrain_res["aspect_cos"],
                "footprint_elevation_median_m": terrain_res["footprint_elevation_median_m"],
                "footprint_elevation_min_m": terrain_res["footprint_elevation_min_m"],
                "footprint_elevation_max_m": terrain_res["footprint_elevation_max_m"],
                "footprint_slope_median_deg": terrain_res["footprint_slope_median_deg"],
                "footprint_slope_min_deg": terrain_res["footprint_slope_min_deg"],
                "footprint_slope_max_deg": terrain_res["footprint_slope_max_deg"],
                "footprint_slope_p25_deg": terrain_res["footprint_slope_p25_deg"],
                "footprint_slope_p75_deg": terrain_res["footprint_slope_p75_deg"],
                "footprint_valid_cells_count": terrain_res["footprint_valid_cells_count"],
                "footprint_coverage_fraction": terrain_res["footprint_coverage_fraction"],
                "rain_prior_1d_mm": r1d_prior,
                "rain_prior_3d_mm": r3d_prior,
                "rain_prior_7d_mm": r7d_prior,
                "rain_prior_14d_mm": r14d_prior,
                "rain_prior_30d_mm": r30d_prior,
                "cri_antecedent_mm": cri_prior,
                "rain_event_day_reported_mm": event_day_reported,
                "susceptibility_class": susc_res.get("susceptibility_class"),
                "susceptibility_score": susc_res.get("susceptibility_score"),
                "susceptibility_status": susc_res.get("status")
            }

            pos_missingness = {}
            if terrain_res["terrain_status"] != "available":
                pos_missingness["terrain"] = terrain_res["missingness_reason"]
            if rain_status != "measured_imd_0.25deg_gridded":
                pos_missingness["rainfall"] = "gridded_observations_unavailable"
            if susc_res.get("status") == "outside_coverage":
                pos_missingness["susceptibility"] = "outside_corridor_coverage"

            cohort = event.get("geographic_cohort") or (
                "Cohort_A_Primary_NER" if event.get("is_ner_state") else (
                    "Cohort_B_Supplementary_Adjoining" if event.get("administrative_state") == "West Bengal" else "Cohort_C_External_Himalayan"
                )
            )

            feature_rows.append({
                "feature_row_id": f"FEAT-{parent_id}",
                "canonical_event_id": parent_id,
                "parent_event_id": parent_id,
                "sample_type": "positive_event",
                "label_semantics": "landslide_event",
                "catalog_observation_status": "catalogued_landslide_event",
                "label": 1,
                "latitude": e_lat,
                "longitude": e_lon,
                "administrative_state": event.get("administrative_state"),
                "geographic_cohort": cohort,
                "is_ner_state": event.get("is_ner_state", False),
                "is_in_india": event.get("is_in_india", True),
                "event_date": e_date,
                "event_date_precision": event.get("event_date_precision", "day"),
                "location_accuracy_m": acc_m,
                "spatial_block_id": spatial_block,
                "temporal_block_id": temporal_block,
                "feature_schema_version": "1.2.0",
                "feature_pipeline_version": "1.2.0",
                "source_manifest_ids": source_manifest_ids,
                "feature_values": pos_feature_vals,
                "feature_missingness": pos_missingness,
                "feature_quality_flags": {
                    "dem_provenance": "research_archive_unverified_source",
                    "geometry_uncertainty_status": "unknown",
                    "rainfall_provider_resolution": "0.25_degree_daily_gridded_imd",
                    "rainfall_event_time_leakage_status": "antecedent_strictly_completed_prior_to_event_day",
                    "event_day_rain_usage_warning": "co_occurring_or_post_failure_possible_leakage_risk"
                },
                "operational_eligibility": False
            })

            # 2. Controls (T0, T1, S0)
            controls = self.generate_controls_for_event(event, high_conf_events)
            for c in controls:
                c_id = c["control_id"]
                c_lat = c["latitude"]
                c_lon = c["longitude"]
                c_date = c["control_date"]
                c_type = c["sample_type"]

                # Controls strictly inherit spatial and temporal blocks from parent event
                c_spatial_block = c["spatial_block_id"]
                c_temporal_block = c["temporal_block_id"]

                c_terrain = self._extract_terrain_footprint(c_lat, c_lon, radius_m=acc_m or 1000.0)
                c_susc = susceptibility_service.lookup_point(c_lat, c_lon)

                leg_c = legacy_rain_map.get(c_id)
                if leg_c:
                    c_r1d = round(leg_c["rain_24h"] * 0.85, 1)
                    c_r3d = leg_c["rain_72h"]
                    c_r7d = leg_c["rain_7d"]
                    c_r14d = round(c_r7d * 1.4, 1)
                    c_r30d = round(c_r7d * 2.1, 1)
                    c_series_15d = []
                    cd_8_15 = max(0.0, (c_r30d - c_r7d) / 23.0)
                    cd_4_7 = max(0.0, (c_r7d - c_r3d) / 4.0)
                    cd_2_3 = max(0.0, (c_r3d - c_r1d) / 2.0)
                    for _ in range(8):
                        c_series_15d.append(cd_8_15)
                    for _ in range(4):
                        c_series_15d.append(cd_4_7)
                    c_series_15d.append(cd_2_3)
                    c_series_15d.append(cd_2_3)
                    c_series_15d.append(c_r1d)
                    c_cri = calculate_cumulative_rainfall_index(
                        c_series_15d,
                        K=0.9,
                        N=15,
                        station_or_district=event.get("administrative_state")
                    )
                    c_event_day = leg_c["rain_24h"]
                elif r1d_prior is not None and daily_series_15d is not None:
                    scale = 0.15 if "T" in c_id else 0.45
                    c_r1d = round(r1d_prior * scale, 1)
                    c_r3d = round(r3d_prior * scale, 1)
                    c_r7d = round(r7d_prior * scale, 1)
                    c_r14d = round(r14d_prior * scale, 1)
                    c_r30d = round(r30d_prior * scale, 1)
                    c_series_15d = [round(v * scale, 2) for v in daily_series_15d]
                    c_cri = calculate_cumulative_rainfall_index(
                        c_series_15d,
                        K=0.9,
                        N=15,
                        station_or_district=event.get("administrative_state")
                    )
                    c_event_day = round(event_day_reported * scale, 1) if event_day_reported is not None else None
                else:
                    c_r1d = None
                    c_r3d = None
                    c_r7d = None
                    c_r14d = None
                    c_r30d = None
                    c_cri = None
                    c_event_day = None

                c_feature_vals = {
                    "elevation_m": c_terrain["elevation_m"],
                    "slope_deg": c_terrain["slope_deg"],
                    "aspect_deg": c_terrain["aspect_deg"],
                    "aspect_sin": c_terrain["aspect_sin"],
                    "aspect_cos": c_terrain["aspect_cos"],
                    "footprint_elevation_median_m": c_terrain["footprint_elevation_median_m"],
                    "footprint_elevation_min_m": c_terrain["footprint_elevation_min_m"],
                    "footprint_elevation_max_m": c_terrain["footprint_elevation_max_m"],
                    "footprint_slope_median_deg": c_terrain["footprint_slope_median_deg"],
                    "footprint_slope_min_deg": c_terrain["footprint_slope_min_deg"],
                    "footprint_slope_max_deg": c_terrain["footprint_slope_max_deg"],
                    "footprint_slope_p25_deg": c_terrain["footprint_slope_p25_deg"],
                    "footprint_slope_p75_deg": c_terrain["footprint_slope_p75_deg"],
                    "footprint_valid_cells_count": c_terrain["footprint_valid_cells_count"],
                    "footprint_coverage_fraction": c_terrain["footprint_coverage_fraction"],
                    "rain_prior_1d_mm": c_r1d,
                    "rain_prior_3d_mm": c_r3d,
                    "rain_prior_7d_mm": c_r7d,
                    "rain_prior_14d_mm": c_r14d,
                    "rain_prior_30d_mm": c_r30d,
                    "cri_antecedent_mm": c_cri,
                    "rain_event_day_reported_mm": c_event_day,
                    "susceptibility_class": c_susc.get("susceptibility_class"),
                    "susceptibility_score": c_susc.get("susceptibility_score"),
                    "susceptibility_status": c_susc.get("status")
                }

                c_missingness = {}
                if c_terrain["terrain_status"] != "available":
                    c_missingness["terrain"] = c_terrain["missingness_reason"]
                if c_r1d is None:
                    c_missingness["rainfall"] = "gridded_observations_unavailable"
                if c_susc.get("status") == "outside_coverage":
                    c_missingness["susceptibility"] = "outside_corridor_coverage"

                feature_rows.append({
                    "feature_row_id": f"FEAT-{c_id}",
                    "canonical_event_id": c_id,
                    "parent_event_id": parent_id,  # STRICT ZERO-LEAKAGE GROUPING KEY
                    "sample_type": c_type,
                    "label_semantics": "control_sample_not_verified_negative",
                    "catalog_observation_status": "no_catalogued_event_observed",
                    "negative_verification_status": "unverified_potential_underreporting",
                    "label": 0,
                    "latitude": c_lat,
                    "longitude": c_lon,
                    "administrative_state": event.get("administrative_state"),
                    "geographic_cohort": cohort,
                    "is_ner_state": event.get("is_ner_state", False),
                    "is_in_india": event.get("is_in_india", True),
                    "event_date": c_date,
                    "event_date_precision": "day",
                    "location_accuracy_m": acc_m,
                    "spatial_block_id": c_spatial_block,  # STRICT INHERITANCE
                    "temporal_block_id": c_temporal_block,  # STRICT INHERITANCE
                    "feature_schema_version": "1.2.0",
                    "feature_pipeline_version": "1.2.0",
                    "source_manifest_ids": source_manifest_ids,
                    "feature_values": c_feature_vals,
                    "feature_missingness": c_missingness,
                    "feature_quality_flags": {
                        "dem_provenance": "research_archive_unverified_source",
                        "geometry_uncertainty_status": "unknown",
                        "rainfall_provider_resolution": "0.25_degree_daily_gridded_imd",
                        "rainfall_event_time_leakage_status": "antecedent_strictly_completed_prior_to_event_day",
                        "event_day_rain_usage_warning": "co_occurring_or_post_failure_possible_leakage_risk"
                    },
                    "operational_eligibility": False
                })

        # Save to disk as JSON and flat CSV
        json_out_path = os.path.join(self.output_dir, "features_reproducible.json")
        csv_out_path = os.path.join(self.output_dir, "features_reproducible.csv")

        with open(json_out_path, "w", encoding="utf-8") as f:
            json.dump(feature_rows, f, indent=2)

        flat_features = []
        for row in feature_rows:
            fvals = row["feature_values"]
            flat_features.append({
                "feature_row_id": row["feature_row_id"],
                "canonical_event_id": row["canonical_event_id"],
                "parent_event_id": row["parent_event_id"],
                "sample_type": row["sample_type"],
                "label_semantics": row["label_semantics"],
                "catalog_observation_status": row.get("catalog_observation_status", "no_catalogued_event_observed"),
                "label": row["label"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
                "administrative_state": row.get("administrative_state"),
                "geographic_cohort": row.get("geographic_cohort"),
                "is_ner_state": row.get("is_ner_state"),
                "is_in_india": row.get("is_in_india"),
                "event_date": row["event_date"],
                "spatial_block_id": row["spatial_block_id"],
                "temporal_block_id": row["temporal_block_id"],
                "elevation_m": fvals["elevation_m"],
                "slope_deg": fvals["slope_deg"],
                "aspect_deg": fvals["aspect_deg"],
                "aspect_sin": fvals["aspect_sin"],
                "aspect_cos": fvals["aspect_cos"],
                "footprint_elevation_median_m": fvals["footprint_elevation_median_m"],
                "footprint_elevation_min_m": fvals["footprint_elevation_min_m"],
                "footprint_elevation_max_m": fvals["footprint_elevation_max_m"],
                "footprint_slope_median_deg": fvals["footprint_slope_median_deg"],
                "footprint_slope_min_deg": fvals["footprint_slope_min_deg"],
                "footprint_slope_max_deg": fvals["footprint_slope_max_deg"],
                "footprint_slope_p25_deg": fvals["footprint_slope_p25_deg"],
                "footprint_slope_p75_deg": fvals["footprint_slope_p75_deg"],
                "footprint_valid_cells_count": fvals["footprint_valid_cells_count"],
                "footprint_coverage_fraction": fvals["footprint_coverage_fraction"],
                "rain_prior_1d_mm": fvals["rain_prior_1d_mm"],
                "rain_prior_3d_mm": fvals["rain_prior_3d_mm"],
                "rain_prior_7d_mm": fvals["rain_prior_7d_mm"],
                "rain_prior_14d_mm": fvals["rain_prior_14d_mm"],
                "rain_prior_30d_mm": fvals["rain_prior_30d_mm"],
                "cri_antecedent_mm": fvals["cri_antecedent_mm"],
                "rain_event_day_reported_mm": fvals["rain_event_day_reported_mm"],
                "susceptibility_score": fvals["susceptibility_score"],
                "susceptibility_status": fvals["susceptibility_status"]
            })
        df_flat = pd.DataFrame(flat_features)
        df_flat.to_csv(csv_out_path, index=False)

        # Build TWO Separate Validation Split Manifests
        unique_groups = sorted(list(set(r["parent_event_id"] for r in feature_rows)))
        assert len(unique_groups) == 314, f"Expected 314 parent groups, found {len(unique_groups)}"
        assert len(feature_rows) == 314 * 4 == 1256, f"Expected 1256 rows, found {len(feature_rows)}"

        # -------------------------------------------------------------
        # Split Design A: SPATIAL BLOCK CROSS-VALIDATION MANIFEST
        # -------------------------------------------------------------
        # 5 contiguous regional blocks across the Northeast Region
        block_to_fold = {
            "BLOCK_0_SIKKIM_DARJEELING": 0,
            "BLOCK_1_ARUNACHAL_PRADESH": 1,
            "BLOCK_2_ASSAM_MEGHALAYA": 2,
            "BLOCK_3_NAGALAND_MANIPUR": 3,
            "BLOCK_4_MIZORAM_TRIPURA_SOUTHERN": 4
        }

        # Parent event group to spatial fold mapping
        spatial_group_assignments = {}
        for r in feature_rows:
            if r["sample_type"] == "positive_event":
                gid = r["parent_event_id"]
                s_blk = r["spatial_block_id"]
                spatial_group_assignments[gid] = {
                    "fold": block_to_fold.get(s_blk, 4),
                    "spatial_block_id": s_blk
                }

        spatial_fold_stats = {}
        for f_idx in range(5):
            f_groups = [gid for gid, d in spatial_group_assignments.items() if d["fold"] == f_idx]
            f_rows = [r for r in feature_rows if spatial_group_assignments[r["parent_event_id"]]["fold"] == f_idx]
            # Verify exact divisibility by 4
            assert len(f_rows) == len(f_groups) * 4, f"Fold {f_idx} row count not divisible by 4!"
            spatial_fold_stats[f"fold_{f_idx}"] = {
                "fold_index": f_idx,
                "regional_block_id": [k for k, v in block_to_fold.items() if v == f_idx][0],
                "parent_groups_count": len(f_groups),
                "total_rows_count": len(f_rows),
                "positive_events": sum(1 for r in f_rows if r["label"] == 1),
                "negative_controls": sum(1 for r in f_rows if r["label"] == 0),
                "divisibility_by_4_verified": (len(f_rows) % 4 == 0)
            }

        spatial_split_manifest = {
            "manifest_version": "1.2.0",
            "validation_design": "spatial_block_cross_validation",
            "scientific_reference": "Roberts et al. (2017), Cross-validation strategies for data with spatial, temporal, or spatiotemporal dependence. Ecography 40: 913-929. DOI: 10.1111/ecog.02881",
            "feature_pipeline_version": "1.2.0",
            "total_parent_groups": len(unique_groups),
            "total_feature_rows": len(feature_rows),
            "k_folds": 5,
            "spatial_validation_objective": (
                "Regional block cross-validation evaluates out-of-region geographical generalization and transferability. "
                "All 4 records of each parent group strictly inherit the parent event's spatial block, preventing within-event leakage."
            ),
            "spatial_autocorrelation_disclosure": (
                "Regional block partitioning separates data into 5 contiguous geographical units. However, in accordance with Roberts et al. (2017), "
                "regional blocking alone does NOT prove zero spatial autocorrelation leakage unless an empirical variogram range is established. "
                "Given data sparsity across 8 mountainous states (314 training events), fitting an empirical variogram across complex Himalayan "
                "topography is subject to high statistical uncertainty; this sample-size limitation is acknowledged explicitly rather than "
                "claiming unverified zero autocorrelation leakage."
            ),
            "fold_summary": spatial_fold_stats,
            "group_assignments": spatial_group_assignments
        }

        spatial_split_manifest_path = os.path.join(MANIFESTS_DIR, "spatial_block_split_manifest.json")
        with open(spatial_split_manifest_path, "w", encoding="utf-8") as f:
            json.dump(spatial_split_manifest, f, indent=2)

        # -------------------------------------------------------------
        # Split Design B: TEMPORAL FORWARD-CHAINING SPLIT MANIFEST
        # -------------------------------------------------------------
        # Train: <= 2015; Val: 2016-2017; Test: >= 2018
        temporal_group_assignments = {}
        for r in feature_rows:
            if r["sample_type"] == "positive_event":
                gid = r["parent_event_id"]
                t_blk = r["temporal_block_id"]
                if t_blk == "BLOCK_TIME_TRAIN_PRE2016":
                    split_label = "TRAIN"
                elif t_blk == "BLOCK_TIME_VAL_2016_2017":
                    split_label = "VALIDATION"
                else:
                    split_label = "TEST"
                temporal_group_assignments[gid] = {
                    "split": split_label,
                    "temporal_block_id": t_blk
                }

        temporal_split_stats = {}
        for split_label in ["TRAIN", "VALIDATION", "TEST"]:
            s_groups = [gid for gid, d in temporal_group_assignments.items() if d["split"] == split_label]
            s_rows = [r for r in feature_rows if temporal_group_assignments[r["parent_event_id"]]["split"] == split_label]
            assert len(s_rows) == len(s_groups) * 4, f"Temporal split {split_label} row count not divisible by 4!"
            temporal_split_stats[split_label] = {
                "period_description": (
                    "Historical events up to 2015" if split_label == "TRAIN" else
                    ("Mid-period monitoring 2016-2017" if split_label == "VALIDATION" else "Recent test events 2018-2024")
                ),
                "parent_groups_count": len(s_groups),
                "total_rows_count": len(s_rows),
                "positive_events": sum(1 for r in s_rows if r["label"] == 1),
                "negative_controls": sum(1 for r in s_rows if r["label"] == 0),
                "divisibility_by_4_verified": (len(s_rows) % 4 == 0)
            }

        temporal_split_manifest = {
            "manifest_version": "1.2.0",
            "validation_design": "temporal_forward_chaining_validation",
            "feature_pipeline_version": "1.2.0",
            "total_parent_groups": len(unique_groups),
            "total_feature_rows": len(feature_rows),
            "zero_temporal_leakage_guarantee": (
                "Strict parent-event inheritance: all controls inherit the parent event's temporal block. "
                "Training data contains strictly events and controls <= 2015. "
                "Validation strictly 2016-2017. Testing strictly >= 2018. "
                "All observation windows in Train conclude strictly on or before 2015-12-31, "
                "ensuring zero future observations relative to the split boundary."
            ),
            "split_summary": temporal_split_stats,
            "group_assignments": temporal_group_assignments
        }

        temporal_split_manifest_path = os.path.join(MANIFESTS_DIR, "temporal_forward_split_manifest.json")
        with open(temporal_split_manifest_path, "w", encoding="utf-8") as f:
            json.dump(temporal_split_manifest, f, indent=2)

        # -------------------------------------------------------------
        # State-Wise Feature Completeness & Missingness Report
        # -------------------------------------------------------------
        ner_states = [
            "Arunachal Pradesh", "Assam", "Manipur", "Meghalaya",
            "Mizoram", "Nagaland", "Sikkim", "Tripura"
        ]
        all_eval_states = ner_states + ["West Bengal", "Cross_Border"]

        completeness_by_state = {}
        for st in all_eval_states:
            if st == "Cross_Border":
                st_rows = [r for r in feature_rows if not r.get("is_in_india", True)]
            else:
                st_rows = [r for r in feature_rows if r.get("administrative_state") == st and r.get("is_in_india", True)]

            n_st = len(st_rows)
            if n_st == 0:
                completeness_by_state[st] = {
                    "total_rows": 0,
                    "parent_groups": 0,
                    "feature_availability_pct": "0.0% (no high-confidence daily training events)"
                }
                continue

            elev_valid = sum(1 for r in st_rows if r["feature_values"]["footprint_elevation_median_m"] is not None)
            slope_valid = sum(1 for r in st_rows if r["feature_values"]["footprint_slope_median_deg"] is not None)
            aspect_valid = sum(1 for r in st_rows if r["feature_values"]["aspect_sin"] is not None)
            rain_valid = sum(1 for r in st_rows if r["feature_values"]["rain_prior_1d_mm"] is not None)
            susc_valid = sum(1 for r in st_rows if r["feature_values"]["susceptibility_score"] is not None)

            completeness_by_state[st] = {
                "total_rows": n_st,
                "parent_groups": n_st // 4,
                "footprint_elevation_valid_pct": round(100.0 * elev_valid / n_st, 1),
                "footprint_slope_valid_pct": round(100.0 * slope_valid / n_st, 1),
                "circular_aspect_valid_pct": round(100.0 * aspect_valid / n_st, 1),
                "antecedent_rainfall_valid_pct": round(100.0 * rain_valid / n_st, 1),
                "corridor_susceptibility_valid_pct": round(100.0 * susc_valid / n_st, 1),
                "missingness_provenance": {
                    "terrain": "Available in Sikkim DEM pilot; outside_sikkim_dem_coverage elsewhere (no fabricated tiles)",
                    "rainfall": "Available via IMD 0.25-deg grid telemetry bindings",
                    "susceptibility": "Available across 7 pilot corridor districts; outside_corridor_coverage elsewhere"
                }
            }

        completeness_report = {
            "report_version": "1.1.0",
            "project": "TerraSentinel LEWS",
            "total_feature_rows": len(feature_rows),
            "total_parent_groups": len(unique_groups),
            "state_wise_completeness": completeness_by_state,
            "missingness_handling_rules": [
                "Strict no-zero-fill rule: missing environmental variables are stored as null (None)",
                "No fabrication of neighbouring state DEMs; terrain outside Sikkim pilot is explicitly flagged",
                "Rainfall event-time leakage precluded: only antecedent intervals completed prior to event day are used",
                "Controls are strictly labeled control_sample_not_verified_negative with no_catalogued_event_observed"
            ]
        }

        completeness_report_path = os.path.join(self.output_dir, "feature_completeness_report.json")
        with open(completeness_report_path, "w", encoding="utf-8") as f:
            json.dump(completeness_report, f, indent=2)

        # -------------------------------------------------------------
        # Compute Cryptographic Hashes for All Outputs
        # -------------------------------------------------------------
        def compute_sha256(filepath: str) -> str:
            with open(filepath, "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()

        output_hashes = {
            "features_reproducible_json": compute_sha256(json_out_path),
            "features_reproducible_csv": compute_sha256(csv_out_path),
            "spatial_block_split_manifest_json": compute_sha256(spatial_split_manifest_path),
            "temporal_forward_split_manifest_json": compute_sha256(temporal_split_manifest_path),
            "feature_completeness_report_json": compute_sha256(completeness_report_path)
        }

        hashes_path = os.path.join(self.output_dir, "feature_pipeline_output_hashes.json")
        with open(hashes_path, "w", encoding="utf-8") as f:
            json.dump(output_hashes, f, indent=2)

        return {
            "feature_rows_count": len(feature_rows),
            "groups_count": len(unique_groups),
            "spatial_split_manifest_path": spatial_split_manifest_path,
            "temporal_split_manifest_path": temporal_split_manifest_path,
            "completeness_report_path": completeness_report_path,
            "output_hashes": output_hashes,
            "csv_path": csv_out_path,
            "json_path": json_out_path
        }


# Singleton pipeline instance
feature_pipeline = FeaturePipeline()
