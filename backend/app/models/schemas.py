"""TerraSentinel API Schemas
Pydantic models for request validation, structured responses, and serialization.
"""

from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, ConfigDict


class StandardErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Any] = None


class StandardResponse(BaseModel):
    success: bool = True
    data: Optional[Any] = None
    meta: Optional[Dict[str, Any]] = None
    error: Optional[StandardErrorDetail] = None


# Health & System Status
class LivenessResponse(BaseModel):
    status: str = "alive"
    service: str = "TerraSentinel AI LEWS"
    version: str
    timestamp: str


class ReadinessComponent(BaseModel):
    name: str
    status: str  # 'READY', 'DEGRADED', 'NOT_READY'
    detail: Optional[str] = None


class ReadinessResponse(BaseModel):
    status: str  # 'READY', 'NOT_READY'
    database: Dict[str, Any]
    components: List[ReadinessComponent]
    timestamp: str


class SystemStatusResponse(BaseModel):
    service: str
    version: str
    environment: str
    operational_warning_eligible: bool = False
    eligibility_status: str = "RESEARCH_ONLY"
    ml_model_status: str = "NO_TRAINED_MODEL_YET"
    fusion_status: str = "UNAVAILABLE_PENDING_TRAINED_MODEL"
    data_providers: Dict[str, str]
    records_loaded: Dict[str, Any]
    timestamp: str


# Regions
class RegionItem(BaseModel):
    id: str
    name: str
    cohort: str  # 'COHORT_A_PRIMARY_NER', 'COHORT_B_ADJOINING', 'COHORT_C_EXTERNAL_REFERENCE'
    cohort_label: str
    state_or_country: str
    districts_count: Optional[int] = None
    capital: Optional[str] = None
    center_latitude: float
    center_longitude: float
    is_operational_target: bool
    notes: str


class RegionsResponse(BaseModel):
    total_regions: int
    cohorts_breakdown: Dict[str, int]
    regions: List[RegionItem]


# Landslide Events
class LandslideEventItem(BaseModel):
    event_id: str
    source_dataset: str
    source_record_id: str
    latitude: float
    longitude: float
    event_date: Optional[str] = None
    date_precision: str
    spatial_uncertainty_meters: Optional[float] = None
    state: str
    district: Optional[str] = None
    geographic_cohort: str
    is_training_eligible: bool
    is_probable_duplicate: bool
    processing_category: str


class PaginatedLandslidesResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[LandslideEventItem]


# Data Coverage
class StateCoverageDetail(BaseModel):
    state_code: str
    state_name: str
    cohort: str
    dem_coverage: Dict[str, Any]
    geotechnical_profiles: Dict[str, Any]
    rainfall_threshold_calibration: Dict[str, Any]
    susceptibility_layer: Dict[str, Any]
    operational_warning_ready: bool = False
    unmet_requirements: List[str]


class DataCoverageResponse(BaseModel):
    summary: str
    zero_fabrication_policy: str
    states: List[StateCoverageDetail]


# Rainfall Thresholds
class ThresholdEquationDetail(BaseModel):
    equation_id: str
    name: str
    reference: Union[str, Dict[str, Any]]
    citation: Optional[str] = Field(default=None, description="Citation exactly as recorded in the registry")
    doi: Optional[str] = Field(default=None, description="DOI exactly as recorded in the registry")
    citation_verification_status: str = Field(description="Registry-provided; not necessarily independently verified")
    geographic_scope: Union[str, Dict[str, Any]]
    duration_validity: str
    valid_range_hours: Dict[str, Optional[float]]
    equation_formula: str
    operational_status: str


class ThresholdsStatusResponse(BaseModel):
    registered_thresholds_count: int
    candidate_thresholds_count: int
    provisional_thresholds_count: int
    active_thresholds_count: int = Field(description="Registry-marked active and validated; not an authorization to issue warnings")
    other_thresholds_count: int
    operational_status: str
    registry: List[ThresholdEquationDetail]


class ThresholdEvaluateRequest(BaseModel):
    equation_id: str
    duration_hours: float = Field(gt=0, description="Duration in hours")
    intensity_mm_per_hour: float = Field(gt=0, description="Mean intensity in mm/h")
    cumulative_rainfall_mm: Optional[float] = Field(
        default=None, description="Unsupported for threshold evaluation; omit or pass null."
    )
    station_or_district: Optional[str] = Field(
        default=None, description="Unsupported for threshold evaluation; omit or pass null."
    )


class ThresholdEvaluateResponse(BaseModel):
    equation_id: str
    duration_hours: float
    intensity_mm_per_hour: float
    is_valid_duration: bool
    threshold_exceeded: Optional[bool]
    threshold_intensity_mm_h: Optional[float]
    critical_rainfall_mm: Optional[float]
    message: str
    scientific_disclaimer: str
    # Explicit screening limits: this endpoint never verifies the rainfall source
    # or the location, and never permits warnings.
    rainfall_source_verified: bool = False
    geographic_applicability: str = "NOT_CHECKED"
    operational_warning_eligible: bool = False


# Alerts
class AlertCreateRequest(BaseModel):
    region_id: str = Field(..., description="Target region or corridor, e.g. 'East Sikkim' or 'Mangan'")
    severity: str = Field(default="ADVISORY", description="'CRITICAL', 'HIGH', 'ADVISORY'")
    trigger_source: str = Field(default="MANUAL_OPERATOR", description="Source of trigger")
    summary: str = Field(..., min_length=3, max_length=1000, description="Alert description or advisory text")
    payload: Optional[Dict[str, Any]] = None


class AlertItem(BaseModel):
    alert_id: str
    region_id: str
    severity: str
    trigger_source: str
    status: str
    operational_warning_eligible: bool = False
    classification: str = "RESEARCH_ONLY"
    summary: str
    payload: Dict[str, Any]
    created_at: str


class PaginatedAlertsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[AlertItem]


# Feedback
class FeedbackCreateRequest(BaseModel):
    reporter_name: str = Field(min_length=2, max_length=100)
    contact_info: Optional[str] = Field(default=None, max_length=100)
    location_name: str = Field(min_length=2, max_length=150)
    latitude: float = Field(ge=20.0, le=32.0, description="Valid Himalayan NER latitude")
    longitude: float = Field(ge=85.0, le=98.0, description="Valid Himalayan NER longitude")
    observation_type: str = Field(
        description="e.g. 'landslide_occurrence', 'slope_crack', 'rockfall', 'culvert_blockage', 'dry_slope'"
    )
    event_timestamp: str = Field(description="ISO timestamp of observation")
    description: Optional[str] = Field(default=None, max_length=1000)
    rainfall_condition: Optional[str] = Field(
        default=None, description="e.g. 'heavy_downpour', 'moderate_rain', 'light_drizzle', 'clear'"
    )
    evidence_url: Optional[str] = None


class FeedbackItem(BaseModel):
    report_id: str
    reporter_name: str
    contact_info: Optional[str]
    location_name: str
    latitude: float
    longitude: float
    observation_type: str
    event_timestamp: str
    description: Optional[str]
    rainfall_condition: Optional[str]
    evidence_url: Optional[str]
    status: str
    created_at: str


class PaginatedFeedbackResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[FeedbackItem]


# Research Infiltration & FoS Calculation Request
class ResearchAssessmentRequest(BaseModel):
    location_name: str
    latitude: float = Field(ge=20.0, le=32.0)
    longitude: float = Field(ge=85.0, le=98.0)
    slope_degrees: float = Field(gt=0.0, lt=90.0)
    lithology_code: str = Field(description="e.g. 'mangan_colluvium', 'chandmari_soil', 'chungthang_gneiss'")
    rainfall_duration_hours: float = Field(gt=0.0)
    rainfall_intensity_mm_h: float = Field(ge=0.0)
    depth_m: Optional[float] = Field(default=None, gt=0.1)


class ResearchAssessmentResponse(BaseModel):
    assessment_id: str
    location_name: str
    latitude: float
    longitude: float
    slope_degrees: float
    lithology_code: str
    rainfall_duration_hours: float
    rainfall_intensity_mm_h: float
    factor_of_safety: float
    failure_probability: float
    research_only_flag: bool = True
    governance_notice: str
    calculation_details: Dict[str, Any]
    created_at: str


# Fusion Multi-Tier Assessment Schemas
class FusionAssessmentRequest(BaseModel):
    slope_degrees: float = Field(ge=0.0, le=90.0, description="Slope angle in degrees")
    elevation_m: float = Field(ge=0.0, le=8000.0, description="Elevation in meters")
    rainfall_24h_mm: float = Field(ge=0.0, description="24-hour rainfall accumulation in mm")
    rainfall_7d_mm: float = Field(ge=0.0, description="7-day antecedent rainfall accumulation in mm")
    soil_moisture_m3m3: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    district: Optional[str] = Field(default=None)


class FusionAssessmentResponse(BaseModel):
    risk_score: float
    alert_level: str  # 'LOW', 'MODERATE', 'HIGH', 'CRITICAL'
    badge_color: str
    fusion_mode: str
    safety_floor_override: bool
    ml_probability: Optional[float]
    physics: Dict[str, Any]
    threshold: Dict[str, Any]
    explanation: Dict[str, Any]
    governance_notice: str


# Provider Status
class ProviderItem(BaseModel):
    provider_name: str
    category: str  # 'HISTORICAL_OBSERVATIONS', 'NUMERICAL_WEATHER_FORECAST', 'LIVE_TELEMETRY'
    status: str  # 'AVAILABLE', 'CONFIGURED', 'NOT_CONFIGURED', 'DEPRECATED'
    source_resolution: str
    freshness: str
    citation_or_doc: str
    details: str


class ProvidersStatusResponse(BaseModel):
    providers: List[ProviderItem]
    scheduler_status: str
