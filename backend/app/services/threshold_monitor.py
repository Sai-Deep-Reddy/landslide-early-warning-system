"""
threshold_monitor.py — Multi-Model Regional Rainfall Threshold Registry & Evaluation Engine
Implements Milestone 2 scientific specifications:
- Data-driven, versioned threshold registry (registry.json) with input temporal/spatial resolution metadata.
- Native unit preservation (mm, mm/h, mm/day, hours, days) with strictly validated conversions.
- Strict duration boundaries: 24 < D < 1200h (NEH), 24 < D < 504h (Gangtok), 24 < D < 264h (Kalimpong).
- Rainfall episode delineation: Monga & Ganguli (2026) inter-event separation (P_daily > 2.5mm, 24h dry spell).
- Decoupled Cumulative Rainfall Index (CRI) with exponential decay (K=0.9) and chronological input convention.
- Removal of automatic Caine fallback: unmapped locations return 'no_local_threshold'.
- Source-specific freshness policies (daily manual gauges vs. hourly AWS telemetry).
- Candidate vs. Active operational gating: candidate breaches never generate operational warnings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
import os
from typing import Any, Dict, Iterable, List, Optional, Tuple

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
REGISTRY_PATH = os.path.join(DATA_DIR, "rainfall_thresholds", "registry.json")
ANTECEDENT_CONFIG_PATH = os.path.join(DATA_DIR, "rainfall_thresholds", "antecedent_indices.json")

def summarize_threshold_statuses(thresholds: Iterable[Any]) -> Dict[str, int]:
    """Count registry classifications without authorizing any operational use.

    An entry is counted as registry-marked active only when it is explicitly
    both validated and active; candidate, provisional and unknown statuses
    must never be treated as operational approval.
    """
    result = {"registered": 0, "candidate": 0, "provisional": 0, "active": 0, "other": 0}
    for threshold in thresholds:
        result["registered"] += 1
        validation = str(getattr(threshold, "validation_status", "")).strip().lower()
        operational = str(getattr(threshold, "operational_status", "")).strip().lower()
        if validation == "validated" and operational == "active":
            result["active"] += 1
        elif validation.startswith("provisional") or operational.startswith("provisional"):
            result["provisional"] += 1
        elif validation.startswith("candidate") or operational.startswith("candidate"):
            result["candidate"] += 1
        else:
            result["other"] += 1
    return result


# Source-specific expected observation frequency and staleness expiry
SOURCE_FRESHNESS_POLICIES = {
    "imd_daily_manual": {"cadence_hours": 24.0, "max_freshness_hours": 36.0},
    "daily": {"cadence_hours": 24.0, "max_freshness_hours": 36.0},
    "aws_hourly_telemetry": {"cadence_hours": 1.0, "max_freshness_hours": 3.0},
    "hourly": {"cadence_hours": 1.0, "max_freshness_hours": 3.0},
    "radar_subhourly": {"cadence_hours": 0.25, "max_freshness_hours": 0.75},
    "nrt_satellite_imerg": {"cadence_hours": 0.5, "max_freshness_hours": 6.0},
}


# ---------------------------------------------------------------------------
# Unit Conversion Utilities
# ---------------------------------------------------------------------------
def duration_to_hours(duration: float, unit: str) -> float:
    """Converts a duration in 'minute', 'hour', or 'day' to hours."""
    u = unit.lower().strip()
    if u in ("h", "hour", "hours"):
        return float(duration)
    if u in ("d", "day", "days"):
        return float(duration) * 24.0
    if u in ("m", "min", "minute", "minutes"):
        return float(duration) / 60.0
    raise ValueError(f"Unsupported duration unit: '{unit}'")


def duration_from_hours(duration_h: float, target_unit: str) -> float:
    """Converts a duration in hours into the target unit ('minute', 'hour', 'day')."""
    u = target_unit.lower().strip()
    if u in ("h", "hour", "hours"):
        return float(duration_h)
    if u in ("d", "day", "days"):
        return float(duration_h) / 24.0
    if u in ("m", "min", "minute", "minutes"):
        return float(duration_h) * 60.0
    raise ValueError(f"Unsupported target duration unit: '{target_unit}'")


def _haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance between two points in km."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def _valid_iso_timestamp(value: Any) -> bool:
    """Validates that value is a timezone-aware ISO timestamp or datetime object."""
    if isinstance(value, datetime):
        return value.tzinfo is not None
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.tzinfo is not None
        except ValueError:
            return False
    return False


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ThresholdDefinition:
    threshold_id: str
    name: str
    equation_type: str  # ID_POWER_LAW, ED_LINEAR, ED_POWER_LAW
    equation_parameters: Dict[str, Any]
    formula_repr: str
    native_duration_unit: str
    native_rainfall_unit: str
    native_intensity_unit: str
    minimum_duration_native: Optional[float]
    maximum_duration_native: Optional[float]
    minimum_duration_hours: Optional[float]
    maximum_duration_hours: Optional[float]
    min_duration_inclusive: bool = True
    max_duration_inclusive: bool = True
    validity_range_status: str = "bounded"
    input_temporal_resolution: str = "daily"
    input_spatial_resolution: str = "station_point"
    event_aggregation_method: str = "daily_accumulation"
    daily_accumulation_boundary: str = "08:30_IST"
    source_timezone: str = "Asia/Kolkata"
    original_research_data_source: str = ""
    geographic_scope: Dict[str, Any] = field(default_factory=dict)
    data_lineage: Dict[str, Any] = field(default_factory=dict)
    methodology: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, Any] = field(default_factory=dict)
    limitations: List[str] = field(default_factory=list)
    validation_status: str = "candidate"
    operational_status: str = "candidate"

    def is_duration_in_domain(self, duration_hours: float) -> bool:
        """
        Validates whether duration_hours is strictly within published validity bounds.
        Respects strict inequality rules (e.g. 24 < D < 1200 h for Monga 2026).
        """
        if self.validity_range_status == "not_explicitly_reported" or self.minimum_duration_hours is None:
            return False

        # Minimum check
        if self.min_duration_inclusive:
            if duration_hours < self.minimum_duration_hours:
                return False
        else:
            if duration_hours <= self.minimum_duration_hours:
                return False

        # Maximum check
        if self.maximum_duration_hours is not None:
            if self.max_duration_inclusive:
                if duration_hours > self.maximum_duration_hours:
                    return False
            else:
                if duration_hours >= self.maximum_duration_hours:
                    return False

        return True

    def evaluate_threshold_value(self, duration_hours: float) -> Tuple[float, float]:
        """
        Calculates threshold intensity (native_intensity_unit) and threshold depth (mm).
        Returns (threshold_intensity_native, threshold_depth_mm).
        """
        dur_native = duration_from_hours(duration_hours, self.native_duration_unit)

        if self.equation_type == "ID_POWER_LAW":
            alpha = float(self.equation_parameters["alpha"])
            beta = float(self.equation_parameters["beta"])
            thr_intensity = alpha * (dur_native ** (-beta))
            if self.native_intensity_unit == "mm/day":
                thr_depth_mm = thr_intensity * dur_native
            else:
                thr_depth_mm = thr_intensity * duration_hours
            return thr_intensity, thr_depth_mm

        elif self.equation_type == "ED_LINEAR":
            a = float(self.equation_parameters["intercept_a"])
            if "slope_b" in self.equation_parameters:
                b = float(self.equation_parameters["slope_b"])
                thr_depth_mm = a + b * duration_hours
            else:
                b_day = float(self.equation_parameters["slope_b_day"])
                thr_depth_mm = a + b_day * (duration_hours / 24.0)

            if self.native_intensity_unit == "mm/h":
                thr_intensity = thr_depth_mm / duration_hours if duration_hours > 0 else 0.0
            else:
                thr_intensity = thr_depth_mm / (duration_hours / 24.0) if duration_hours > 0 else 0.0
            return thr_intensity, thr_depth_mm

        elif self.equation_type == "ED_POWER_LAW":
            alpha = float(self.equation_parameters["alpha"])
            beta = float(self.equation_parameters["beta"])
            thr_depth_mm = alpha * (dur_native ** beta)
            thr_intensity = thr_depth_mm / duration_hours if duration_hours > 0 else 0.0
            return thr_intensity, thr_depth_mm

        raise NotImplementedError(f"Equation type '{self.equation_type}' not supported.")


# ---------------------------------------------------------------------------
# Rainfall Episode Delineation Component
# ---------------------------------------------------------------------------
class RainfallEpisodeSegmenter:
    """
    Implements the Monga & Ganguli (2026) triggering rainfall episode identification:
    - Rainy day criterion: daily precipitation > 2.5 mm.
    - Dry-spell separation: minimum 24-hour separation between distinct rainfall episodes.
    """
    @staticmethod
    def segment_daily_records(
        daily_records: List[Dict[str, Any]],
        rainy_day_threshold_mm: float = 2.5,
        min_dry_spell_days: int = 1
    ) -> List[Dict[str, Any]]:
        """
        Segments a chronologically ascending list of daily records into discrete rainfall episodes.
        Each record must have: 'date' (YYYY-MM-DD), 'precipitation_mm', and optional 'source'.
        """
        if not daily_records:
            return []

        # Sort chronologically by date
        sorted_records = sorted(daily_records, key=lambda x: str(x["date"]))
        episodes = []
        current_episode: Optional[Dict[str, Any]] = None
        consecutive_dry_days = 0

        for rec in sorted_records:
            p = float(rec["precipitation_mm"])
            d_str = str(rec["date"])

            if p > rainy_day_threshold_mm:
                # Rainy day
                if current_episode is None:
                    # Start new episode
                    current_episode = {
                        "episode_id": f"EP_{d_str}_{len(episodes)+1}",
                        "start_date": d_str,
                        "end_date": d_str,
                        "duration_days": 1,
                        "duration_hours": 24.0,
                        "accumulated_rainfall_mm": p,
                        "rainy_days_count": 1,
                        "daily_records": [rec],
                        "completeness_status": "complete"
                    }
                else:
                    # Continue existing episode
                    current_episode["end_date"] = d_str
                    current_episode["duration_days"] += (1 + consecutive_dry_days)
                    current_episode["duration_hours"] = float(current_episode["duration_days"] * 24.0)
                    current_episode["accumulated_rainfall_mm"] += p
                    current_episode["rainy_days_count"] += 1
                    current_episode["daily_records"].append(rec)

                consecutive_dry_days = 0
            else:
                # Dry or sub-threshold day (P <= 2.5 mm)
                if current_episode is not None:
                    consecutive_dry_days += 1
                    if consecutive_dry_days >= min_dry_spell_days:
                        # Close episode
                        current_episode["accumulated_rainfall_mm"] = round(current_episode["accumulated_rainfall_mm"], 2)
                        current_episode["mean_intensity_mm_day"] = round(
                            current_episode["accumulated_rainfall_mm"] / current_episode["duration_days"], 2
                        )
                        episodes.append(current_episode)
                        current_episode = None
                        consecutive_dry_days = 0

        # Close any active episode at the end of the series
        if current_episode is not None:
            current_episode["accumulated_rainfall_mm"] = round(current_episode["accumulated_rainfall_mm"], 2)
            current_episode["mean_intensity_mm_day"] = round(
                current_episode["accumulated_rainfall_mm"] / current_episode["duration_days"], 2
            )
            episodes.append(current_episode)

        return episodes


# ---------------------------------------------------------------------------
# Threshold Registry & Monitor Service
# ---------------------------------------------------------------------------
class ThresholdMonitor:
    def __init__(self, registry_path: str = REGISTRY_PATH, antecedent_path: str = ANTECEDENT_CONFIG_PATH):
        self.registry_path = registry_path
        self.antecedent_path = antecedent_path
        self._registry: Dict[str, ThresholdDefinition] = {}
        self._caine_reference: Optional[ThresholdDefinition] = None
        self._antecedent_config: Dict[str, Any] = {}
        self._loaded: bool = False
        self._load_registry()

    def _load_registry(self) -> None:
        """Loads and validates all entries in the versioned threshold registry."""
        if not os.path.isfile(self.registry_path):
            raise FileNotFoundError(f"Threshold registry not found at: {self.registry_path}")

        with open(self.registry_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self._registry.clear()
        for item in data.get("thresholds", []):
            t_def = ThresholdDefinition(
                threshold_id=item["threshold_id"],
                name=item["name"],
                equation_type=item["equation_type"],
                equation_parameters=item["equation_parameters"],
                formula_repr=item["formula_repr"],
                native_duration_unit=item["native_duration_unit"],
                native_rainfall_unit=item["native_rainfall_unit"],
                native_intensity_unit=item["native_intensity_unit"],
                minimum_duration_native=item.get("minimum_duration_native"),
                maximum_duration_native=item.get("maximum_duration_native"),
                minimum_duration_hours=item.get("minimum_duration_hours"),
                maximum_duration_hours=item.get("maximum_duration_hours"),
                min_duration_inclusive=item.get("min_duration_inclusive", True),
                max_duration_inclusive=item.get("max_duration_inclusive", True),
                validity_range_status=item.get("validity_range_status", "bounded"),
                input_temporal_resolution=item.get("input_temporal_resolution", "daily"),
                input_spatial_resolution=item.get("input_spatial_resolution", "station_point"),
                event_aggregation_method=item.get("event_aggregation_method", "daily_accumulation"),
                daily_accumulation_boundary=item.get("daily_accumulation_boundary", "08:30_IST"),
                source_timezone=item.get("source_timezone", "Asia/Kolkata"),
                original_research_data_source=item.get("original_research_data_source", ""),
                geographic_scope=item.get("geographic_scope", {}),
                data_lineage=item.get("data_lineage", {}),
                methodology=item.get("methodology", {}),
                provenance=item.get("provenance", {}),
                limitations=item.get("limitations", []),
                validation_status=item.get("validation_status", "candidate"),
                operational_status=item.get("operational_status", "candidate"),
            )
            self._registry[t_def.threshold_id] = t_def

            if t_def.threshold_id == "caine1980_global_fallback":
                self._caine_reference = t_def

        # Load decoupled antecedent indices configuration
        if os.path.isfile(self.antecedent_path):
            with open(self.antecedent_path, "r", encoding="utf-8") as f:
                self._antecedent_config = json.load(f)

        self._loaded = True

    def get_threshold(self, threshold_id: str) -> Optional[ThresholdDefinition]:
        return self._registry.get(threshold_id)

    def list_thresholds(self, status: Optional[str] = None) -> List[ThresholdDefinition]:
        if status:
            return [t for t in self._registry.values() if t.operational_status == status or t.validation_status == status]
        return list(self._registry.values())

    # -----------------------------------------------------------------------
    # Geographic Applicability Resolver
    # -----------------------------------------------------------------------
    def check_geographic_applicability(
        self, threshold: ThresholdDefinition, lat: Optional[float], lon: Optional[float]
    ) -> Tuple[bool, str]:
        """
        Determines if a threshold geographically applies to a given (lat, lon) coordinate.
        Returns (is_applicable, reason).
        """
        scope = threshold.geographic_scope
        scope_type = scope.get("scope_type")

        if scope_type == "global_fallback":
            return False, "Global baseline is an opt-in reference candidate; it does not constitute a local threshold."

        if lat is None or lon is None or not (math.isfinite(lat) and math.isfinite(lon)):
            return False, "Missing or non-finite geographic coordinates"

        if scope_type == "point_station":
            coords = scope.get("station_coordinates", {})
            st_lat, st_lon = coords.get("lat"), coords.get("lon")
            buf_km = float(scope.get("station_buffer_km", 30.0))
            if st_lat is None or st_lon is None:
                return False, "Station coordinates missing in registry"
            dist_km = _haversine_distance_km(lat, lon, st_lat, st_lon)
            if dist_km <= buf_km:
                return True, f"Within {buf_km:.0f} km research event-attribution buffer of station {scope.get('station_id')} (distance: {dist_km:.1f} km)"
            return False, f"Outside station event-attribution buffer ({dist_km:.1f} km > {buf_km:.0f} km limit)"

        if scope_type == "regional":
            bbox = scope.get("bounding_box")
            if bbox and len(bbox) == 4:
                min_lon, min_lat, max_lon, max_lat = bbox
                if min_lat <= lat <= max_lat and min_lon <= lon <= max_lon:
                    return True, f"Within published regional domain for {scope.get('region_id')}"
                if lat > max_lat:
                    return False, f"Coordinate latitude ({lat:.2f}N) exceeds published regional domain ({max_lat:.2f}N)"
                return False, f"Coordinate ({lat:.2f}, {lon:.2f}) falls outside published regional domain"
            return True, "Regional scope without strict bbox"

        if scope_type in ("corridor", "study_area"):
            bbox = scope.get("bounding_box")
            if bbox and len(bbox) == 4:
                min_lon, min_lat, max_lon, max_lat = bbox
                if min_lat <= lat <= max_lat and min_lon <= lon <= max_lon:
                    return True, f"Within approximate study corridor envelope: {scope.get('description')}"
                return False, "Outside study corridor envelope"
            return False, "Study area bounds missing"

        return False, f"Unknown scope_type: '{scope_type}'"

    def resolve_threshold_for_location(
        self,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        district: Optional[str] = None,
        prefer_station: bool = True
    ) -> Tuple[Optional[ThresholdDefinition], str]:
        """
        Resolves the most specific applicable local threshold for a location.
        CRITICAL CHANGE: When no validated local threshold applies, returns (None, 'no_local_threshold').
        Never silently falls back to Caine (1980).
        """
        if lat is not None and lon is not None and math.isfinite(lat) and math.isfinite(lon):
            # 1. Station at-site models within research buffer
            if prefer_station:
                for tid in ("monga2026_gangtok_at_site", "monga2026_kalimpong_at_site"):
                    t = self.get_threshold(tid)
                    if t:
                        app, reason = self.check_geographic_applicability(t, lat, lon)
                        if app:
                            return t, reason

            # 2. Highway corridor / study area models
            for tid in ("koley2019_north_sikkim_corridor", "harilal2019_gangtok_local", "dikshit2018_kalimpong"):
                t = self.get_threshold(tid)
                if t:
                    app, reason = self.check_geographic_applicability(t, lat, lon)
                    if app:
                        return t, reason

            # 3. Regional models
            for tid in ("harilal2019_sikkim_regional", "monga2026_neh_regional"):
                t = self.get_threshold(tid)
                if t:
                    app, reason = self.check_geographic_applicability(t, lat, lon)
                    if app:
                        return t, reason

        # District-based resolution as explicit secondary hint
        if district:
            d_lower = district.lower().strip()
            if "gangtok" in d_lower or "east sikkim" in d_lower:
                return self.get_threshold("harilal2019_gangtok_local"), "District mapped to Gangtok local study area"
            if "mangan" in d_lower or "north sikkim" in d_lower:
                return self.get_threshold("koley2019_north_sikkim_corridor"), "District mapped to North Sikkim corridor"
            if "kalimpong" in d_lower:
                return self.get_threshold("dikshit2018_kalimpong"), "District mapped to Kalimpong study area"
            if "sikkim" in d_lower:
                return self.get_threshold("harilal2019_sikkim_regional"), "Mapped to Regional Sikkim model"

        # Explicitly NO local threshold (Caine fallback removed!)
        return None, "No validated local or regional threshold exists for this location."

    # -----------------------------------------------------------------------
    # Cumulative Rainfall Index (CRI) Engine
    # -----------------------------------------------------------------------
    def calculate_cri(
        self,
        daily_rain_series: List[Any],
        k: float = 0.90,
        lag_days: Optional[int] = None,
        station_id: Optional[str] = None,
        chronological_ascending: bool = True
    ) -> Dict[str, Any]:
        """
        Calculates the Cumulative Rainfall Index (CRI):
        CRI_n = sum(K^i * P_{n-i}) for i=1..N

        Chronological input convention:
        - daily_rain_series: [P_{n-N}, ..., P_{n-2}, P_{n-1}] where index -1 (last element)
          is yesterday (day n-1, receiving the highest weight K^1 = 0.90).
        - If input is a list of dicts with 'date' and 'rainfall_mm', it is automatically sorted.
        - Missing values are strictly rejected; zero-filling missing daily rainfall is prohibited.
        """
        if not math.isfinite(k) or not (0.0 < k < 1.0):
            return {
                "status": "invalid_parameters",
                "reason": f"Decay factor K must be between 0 and 1, got {k}",
                "cri_value": None
            }

        # Resolve optimal lag for station if specified
        target_lag = lag_days
        if target_lag is None:
            if station_id and self._antecedent_config:
                opt_lags = self._antecedent_config.get("parameters", {}).get("station_optimal_lags", {})
                target_lag = opt_lags.get(station_id.upper(), 21)
            else:
                target_lag = 21

        if not isinstance(target_lag, int) or target_lag <= 0:
            return {
                "status": "invalid_parameters",
                "reason": f"Lag days must be a positive integer, got {target_lag}",
                "cri_value": None
            }

        if daily_rain_series is None or len(daily_rain_series) < target_lag:
            return {
                "status": "not_evaluable",
                "reason": (
                    f"Incomplete daily rainfall history: provided {len(daily_rain_series) if daily_rain_series else 0} days, "
                    f"requires {target_lag} days. Missing rainfall is never silently zero-filled."
                ),
                "cri_value": None,
                "required_lag_days": target_lag,
                "provided_days": len(daily_rain_series) if daily_rain_series else 0
            }

        # Parse and sort if series contains dictionaries with dates
        if isinstance(daily_rain_series[0], dict):
            sorted_entries = sorted(daily_rain_series, key=lambda x: str(x.get("date", "")))
            extracted_rain = [x.get("rainfall_mm") for x in sorted_entries]
        else:
            extracted_rain = list(daily_rain_series)

        # Truncate to the most recent target_lag days
        if chronological_ascending:
            # Last target_lag elements are the relevant window [P_{n-N}, ..., P_{n-1}]
            recent_window = extracted_rain[-target_lag:]
            # Reverse order so index 0 is yesterday (i=1), index 1 is day n-2 (i=2), etc.
            eval_window = list(reversed(recent_window))
        else:
            # Already ordered newest to oldest
            eval_window = extracted_rain[:target_lag]

        for idx, val in enumerate(eval_window):
            if val is None or not math.isfinite(float(val)) or float(val) < 0.0:
                return {
                    "status": "not_evaluable",
                    "reason": f"Invalid or missing precipitation on day n-{idx+1} ({val}). Zero-filling missing data is prohibited.",
                    "cri_value": None,
                    "invalid_day_index": idx + 1
                }

        # Compute CRI: sum(K^i * P_{n-i})
        cri_val = 0.0
        contributions = []
        for i, depth in enumerate(eval_window, start=1):
            weight = k ** i
            term = weight * float(depth)
            cri_val += term
            contributions.append({
                "day_lag": i,
                "rain_mm": float(depth),
                "weight": round(weight, 5),
                "weighted_contribution_mm": round(term, 4)
            })

        return {
            "status": "evaluated",
            "cri_value": round(cri_val, 3),
            "decay_factor_k": k,
            "lag_days": target_lag,
            "station_id": station_id,
            "contributions": contributions,
            "input_convention": "chronological_ascending (last element is yesterday, i=1)",
            "interpretation": (
                "Cumulative Rainfall Index is an antecedent soil wetness proxy. "
                "It is NOT a standalone landslide probability or public warning trigger."
            )
        }

    # -----------------------------------------------------------------------
    # Comprehensive Evaluation Core
    # -----------------------------------------------------------------------
    def evaluate(
        self,
        region_id: Optional[str] = None,
        rainfall_intervals: Optional[Iterable[Dict[str, Any]]] = None,
        retrieved_at: Optional[str] = None,
        freshness_seconds: Optional[float] = None,
        source_type: Optional[str] = None,
        coordinates: Optional[Tuple[float, float]] = None,
        daily_history: Optional[List[Any]] = None,
        # Legacy keyword parameters for backwards-compatibility
        district: Optional[str] = None,
        rain_24h_mm: Optional[float] = None,
        rain_7d_mm: Optional[float] = None,
        rain_1h_mm: Optional[float] = None,
        duration_hours: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Evaluates dynamic precipitation against a registered threshold model.
        Supports both modern interval-based evaluation and backwards-compatible legacy calls.
        """
        lat, lon = coordinates if coordinates else (None, None)

        # -------------------------------------------------------------------
        # 1. Resolve Target Threshold
        # -------------------------------------------------------------------
        threshold: Optional[ThresholdDefinition] = None
        match_reason: str = ""

        if region_id and region_id in self._registry:
            threshold = self._registry[region_id]
            match_reason = f"Explicitly requested threshold_id: '{region_id}'"
        else:
            eff_district = district or region_id
            threshold, match_reason = self.resolve_threshold_for_location(
                lat=lat, lon=lon, district=eff_district
            )

        # Handle case where NO local threshold applies
        if threshold is None:
            return {
                "threshold_id": None,
                "name": None,
                "status": "no_local_threshold",
                "applicable_thresholds": [],
                "global_reference_candidates": ["caine1980_global_fallback"],
                "operational_warning_eligible": False,
                "trigger_active": False,
                "breach": False,
                "id_ratio": 0.0,
                "id_breached": False,
                "region_selected": district or "Unknown",
                "region_name": district or "Unknown",
                "equation_formula": "None",
                "reason": (
                    "No validated local or regional threshold exists for this location. "
                    "Automatic fallback to Caine (1980) is disabled to prevent uncalibrated early warning alarms."
                )
            }

        fallback = (threshold.threshold_id == "caine1980_global_fallback")

        base_res: Dict[str, Any] = {
            "threshold_id": threshold.threshold_id,
            "name": threshold.name,
            "equation_type": threshold.equation_type,
            "formula_repr": threshold.formula_repr,
            "native_duration_unit": threshold.native_duration_unit,
            "native_rainfall_unit": threshold.native_rainfall_unit,
            "native_intensity_unit": threshold.native_intensity_unit,
            "citation": threshold.provenance.get("citation", ""),
            "doi": threshold.provenance.get("doi", ""),
            "validation_status": threshold.validation_status,
            "operational_status": threshold.operational_status,
            "is_caine_fallback": fallback,
            "match_reason": match_reason,
            "trigger_active": False,
            "operational_warning_eligible": False,
            "breach": False,
            "max_ratio": 0.0,
            "evaluated_intervals": [],
            "status": "unavailable",
            "reason": None,
            # Legacy backwards-compatibility keys
            "id_ratio": 0.0,
            "id_breached": False,
            "region_selected": threshold.geographic_scope.get("description", threshold.name),
            "region_name": threshold.geographic_scope.get("description", threshold.name),
            "equation_formula": threshold.formula_repr,
            "antecedent_saturated": False,
        }

        # Check geographic applicability if coordinates provided
        if lat is not None and lon is not None:
            is_app, app_reason = self.check_geographic_applicability(threshold, lat, lon)
            base_res["geographic_applicability"] = {
                "applicable": is_app,
                "reason": app_reason,
                "coordinates": {"lat": lat, "lon": lon}
            }
            if not is_app and not fallback:
                base_res["reason"] = f"Threshold does not geographically apply: {app_reason}"
                base_res["status"] = "outside_geographic_scope"
                return base_res

        # -------------------------------------------------------------------
        # 2. Evaluate Cumulative Rainfall Index (CRI) if daily history supplied
        # -------------------------------------------------------------------
        if daily_history:
            st_id = threshold.geographic_scope.get("station_id")
            cri_res = self.calculate_cri(daily_history, station_id=st_id)
            base_res["cri_assessment"] = cri_res

        # -------------------------------------------------------------------
        # 3. Handle Modern Interval-based Evaluation
        # -------------------------------------------------------------------
        if rainfall_intervals is not None:
            if retrieved_at is None or not _valid_iso_timestamp(retrieved_at):
                base_res["reason"] = "rainfall retrieval time missing or timezone-naive"
                base_res["status"] = "invalid_timestamp"
                return base_res

            # Source-specific freshness calculation
            retrieval_dt = datetime.fromisoformat(str(retrieved_at).replace("Z", "+00:00"))
            age_seconds = (datetime.now(timezone.utc) - retrieval_dt.astimezone(timezone.utc)).total_seconds()
            if age_seconds < 0:
                base_res["reason"] = "rainfall retrieval time is in the future"
                base_res["status"] = "future_timestamp"
                return base_res

            # Determine freshness limit from source policy or argument
            if freshness_seconds is not None:
                max_age_sec = float(freshness_seconds)
            elif source_type and source_type.lower() in SOURCE_FRESHNESS_POLICIES:
                max_age_sec = SOURCE_FRESHNESS_POLICIES[source_type.lower()]["max_freshness_hours"] * 3600.0
            elif threshold.input_temporal_resolution == "daily":
                max_age_sec = SOURCE_FRESHNESS_POLICIES["daily"]["max_freshness_hours"] * 3600.0
            else:
                max_age_sec = SOURCE_FRESHNESS_POLICIES["hourly"]["max_freshness_hours"] * 3600.0

            if age_seconds > max_age_sec:
                base_res["reason"] = f"Rainfall source response is stale ({age_seconds/3600.0:.1f}h > {max_age_sec/3600.0:.1f}h allowed)"
                base_res["status"] = "stale"
                return base_res

            evaluated = []
            for i, interval in enumerate(rainfall_intervals):
                try:
                    depth = float(interval["depth_mm"])
                    start, end = interval["valid_start"], interval["valid_end"]
                    source = str(interval["source"]).strip()
                    if not source or not _valid_iso_timestamp(start) or not _valid_iso_timestamp(end):
                        continue

                    start_dt = datetime.fromisoformat(str(start).replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(str(end).replace("Z", "+00:00"))
                    dur_h = (end_dt.astimezone(timezone.utc) - start_dt.astimezone(timezone.utc)).total_seconds() / 3600.0

                    if not math.isfinite(depth) or depth < 0.0 or not math.isfinite(dur_h) or dur_h <= 0.0:
                        continue

                    # Strict duration validity bounds checking
                    if not threshold.is_duration_in_domain(dur_h):
                        continue

                    thr_intensity, thr_depth = threshold.evaluate_threshold_value(dur_h)

                    # Compute observed intensity in native units
                    if threshold.native_intensity_unit == "mm/h":
                        obs_intensity = depth / dur_h
                    else:
                        obs_intensity = depth / (dur_h / 24.0)

                    # Calculate ratio R
                    ratio = (depth / thr_depth) if thr_depth > 0 else 0.0
                    is_interval_breached = (depth >= thr_depth)

                    evaluated.append({
                        "valid_start": str(start),
                        "valid_end": str(end),
                        "source": source,
                        "duration_hours": round(dur_h, 2),
                        "duration_native": round(duration_from_hours(dur_h, threshold.native_duration_unit), 3),
                        "observed_depth_mm": round(depth, 2),
                        "threshold_depth_mm": round(thr_depth, 2),
                        "observed_intensity_native": round(obs_intensity, 3),
                        "threshold_intensity_native": round(thr_intensity, 3),
                        "ratio": round(ratio, 3),
                        "breach": is_interval_breached,
                    })
                except (KeyError, TypeError, ValueError):
                    continue

            base_res["evaluated_intervals"] = evaluated

            if not evaluated:
                base_res["status"] = "no_valid_interval_in_domain"
                base_res["reason"] = (
                    f"No rainfall intervals fell within published duration domain "
                    f"({'<' if not threshold.min_duration_inclusive else '<='} {threshold.minimum_duration_hours}h to "
                    f"{'<' if not threshold.max_duration_inclusive else '<='} {threshold.maximum_duration_hours}h)"
                )
                return base_res

            any_breached = any(x["breach"] for x in evaluated)
            max_r = max(x["ratio"] for x in evaluated)
            base_res["breach"] = any_breached
            base_res["max_ratio"] = round(max_r, 3)
            base_res["id_ratio"] = round(max_r, 3)
            base_res["id_breached"] = any_breached

            # Candidate vs Active gating
            if any_breached:
                if threshold.operational_status == "active":
                    base_res["status"] = "research_threshold_breach"
                    base_res["trigger_active"] = False
                    base_res["operational_warning_eligible"] = False
                    base_res["reason"] = "Registry status alone cannot authorise warnings; scientific and governance approval remain unmet."
                elif fallback:
                    base_res["status"] = "provisional_fallback_breach"
                    base_res["trigger_active"] = False
                    base_res["operational_warning_eligible"] = False
                    base_res["reason"] = "Global screening baseline breached; internal screening advisory only (not an operational warning)."
                else:
                    base_res["status"] = "candidate_threshold_breach"
                    base_res["trigger_active"] = False
                    base_res["operational_warning_eligible"] = False
                    base_res["reason"] = "Candidate research threshold breached; not approved for operational alerts."
            else:
                base_res["status"] = "below_threshold"

            return base_res

        # -------------------------------------------------------------------
        # 4. Handle Legacy Parameter-based Evaluation (rain_24h_mm, etc.)
        # -------------------------------------------------------------------
        if rain_24h_mm is not None:
            eff_depth = float(rain_24h_mm)
            dur_h = float(duration_hours) if duration_hours and duration_hours > 0 else 24.0

            if not math.isfinite(eff_depth) or eff_depth < 0.0 or not math.isfinite(dur_h) or dur_h <= 0.0:
                base_res["status"] = "invalid_inputs"
                base_res["reason"] = "rain_24h_mm and duration_hours must be non-negative finite numbers"
                return base_res

            # Strict duration range check
            if not threshold.is_duration_in_domain(dur_h):
                base_res["status"] = "duration_out_of_range"
                base_res["reason"] = (
                    f"Duration {dur_h}h is outside published validity range "
                    f"({'<' if not threshold.min_duration_inclusive else '<='} {threshold.minimum_duration_hours}h to "
                    f"{'<' if not threshold.max_duration_inclusive else '<='} {threshold.maximum_duration_hours}h)"
                )
                return base_res

            thr_intensity, thr_depth = threshold.evaluate_threshold_value(dur_h)
            ratio = (eff_depth / thr_depth) if thr_depth > 0 else 0.0
            is_breach = eff_depth >= thr_depth

            base_res["breach"] = is_breach
            base_res["max_ratio"] = round(ratio, 3)
            base_res["id_ratio"] = round(ratio, 3)
            base_res["id_breached"] = is_breach
            base_res["evaluated_intervals"] = [{
                "duration_hours": dur_h,
                "observed_depth_mm": eff_depth,
                "threshold_depth_mm": round(thr_depth, 2),
                "threshold_intensity_native": round(thr_intensity, 3),
                "ratio": round(ratio, 3),
                "breach": is_breach,
            }]

            if rain_7d_mm is not None and float(rain_7d_mm) >= 150.0:
                base_res["antecedent_saturated"] = True

            if is_breach:
                if threshold.operational_status == "active":
                    base_res["status"] = "research_threshold_breach"
                    base_res["trigger_active"] = False
                    base_res["operational_warning_eligible"] = False
                    base_res["reason"] = "Registry status alone cannot authorise warnings; scientific and governance approval remain unmet."
                elif fallback:
                    base_res["status"] = "provisional_fallback_breach"
                    base_res["trigger_active"] = True
                    base_res["operational_warning_eligible"] = False
                    base_res["reason"] = "Global screening baseline breached; provisional screening only."
                else:
                    base_res["status"] = "candidate_threshold_breach"
                    base_res["trigger_active"] = False
                    base_res["operational_warning_eligible"] = False
                    base_res["reason"] = "Threshold is candidate-only pending geographic/applicability review."
            else:
                base_res["status"] = "NOMINAL"

            return base_res

        base_res["status"] = "unavailable"
        base_res["reason"] = "No rainfall intervals or precipitation values supplied"
        return base_res


threshold_monitor = ThresholdMonitor()
