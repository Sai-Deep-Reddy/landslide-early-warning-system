"""Data Coverage API Endpoint
Exposes verified feature availability by state/region.
STRICT ZERO-FABRICATION POLICY: Missing environmental layers remain explicitly null/unavailable.
"""

from copy import deepcopy

from fastapi import APIRouter
from app.models.schemas import DataCoverageResponse, StateCoverageDetail
from app.services.ndem_susceptibility_service import ndem_susceptibility_service

router = APIRouter(tags=["Data Coverage & Governance"])

COVERAGE_MATRIX = [
    {
        "state_code": "SK",
        "state_name": "Sikkim",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {
            "status": "AVAILABLE",
            "source": "Copernicus GLO-30 / SRTM 30m",
            "resolution_meters": 30.0,
            "file": "terrain_sikkim.npz (29.4 MB)",
            "gradient_method": "Horn (1981) 3x3 convolution with uncertainty propagation",
        },
        "geotechnical_profiles": {
            "status": "RESEARCH_PROFILES_NOT_SITE_EVALUABLE",
            "profiles_count": 4,
            "profiles": ["mangan_colluvium", "chandmari_soil", "chungthang_gneiss", "fresh_bedrock"],
            "provenance": "Research profile archive; no site-specific geometry, groundwater, and initial-state evidence is connected to this request.",
        },
        "rainfall_threshold_calibration": {
            "status": "CALIBRATED_STATION",
            "primary_equation": "MONGA_2026_GANGTOK (24 < D < 504 h)",
            "regional_fallback": "MONGA_2026_NEH_REGIONAL (24 < D < 1200 h)",
            "reference": "Monga & Ganguli (2026), ASCE J. Hydrol. Eng.",
        },
        "susceptibility_layer": {
            "status": "LIVE_DISCOVERY_REQUIRED",
            "source": "NDEM / NRSC WFS (runtime-discovered layers only)",
            "format": "On-demand WFS polygons; no local layer retained",
            "classification": "Susceptibility only; provider attribution and layer schema are checked at runtime before streaming",
        },
        "operational_warning_ready": False,
        "unmet_requirements": [
            "Real-time calibrated pore-water pressure piezometer telemetry",
            "Sub-hourly rain gauge telemetry validation",
            "M6 Operational validation and field false-alarm audit",
        ],
    },
    {
        "state_code": "WB_HILLS",
        "state_name": "Darjeeling & Kalimpong (West Bengal)",
        "cohort": "COHORT_B_ADJOINING",
        "dem_coverage": {
            "status": "UNAVAILABLE_PENDING_SURVEY",
            "source": None,
            "resolution_meters": None,
            "notes": "High-resolution local DEM NPZ tile not yet processed.",
        },
        "geotechnical_profiles": {
            "status": "UNAVAILABLE_PENDING_SURVEY",
            "profiles_count": 0,
            "profiles": [],
            "provenance": None,
        },
        "rainfall_threshold_calibration": {
            "status": "CALIBRATED_STATION",
            "primary_equation": "MONGA_2026_KALIMPONG (24 < D < 264 h)",
            "regional_fallback": "MONGA_2026_NEH_REGIONAL (24 < D < 1200 h)",
            "reference": "Monga & Ganguli (2026), ASCE J. Hydrol. Eng.",
        },
        "susceptibility_layer": {
            "status": "UNAVAILABLE_PENDING_SURVEY",
            "source": None,
            "format": None,
        },
        "operational_warning_ready": False,
        "unmet_requirements": [
            "Local high-resolution DEM extraction",
            "Validated site-specific geotechnical shear strength parameters",
            "District-scale susceptibility layer",
        ],
    },
    {
        "state_code": "AR",
        "state_name": "Arunachal Pradesh",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {
            "status": "UNAVAILABLE_PENDING_SURVEY",
            "source": None,
            "resolution_meters": None,
        },
        "geotechnical_profiles": {
            "status": "UNAVAILABLE_PENDING_SURVEY",
            "profiles_count": 0,
            "profiles": [],
        },
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL (24 < D < 1200 h)",
            "station_calibrated": False,
        },
        "susceptibility_layer": {
            "status": "UNAVAILABLE_PENDING_SURVEY",
            "source": None,
        },
        "operational_warning_ready": False,
        "unmet_requirements": [
            "Statewide 30m DEM tile assembly",
            "In-situ geotechnical laboratory database",
            "Station-specific empirical threshold calibration",
        ],
    },
    {
        "state_code": "AS",
        "state_name": "Assam",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "geotechnical_profiles": {"status": "UNAVAILABLE_PENDING_SURVEY", "profiles_count": 0},
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL",
        },
        "susceptibility_layer": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "operational_warning_ready": False,
        "unmet_requirements": ["Hill district DEM processing", "Geotechnical profiles for Dima Hasao & Karbi Anglong"],
    },
    {
        "state_code": "ML",
        "state_name": "Meghalaya",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "geotechnical_profiles": {"status": "UNAVAILABLE_PENDING_SURVEY", "profiles_count": 0},
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL",
        },
        "susceptibility_layer": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "operational_warning_ready": False,
        "unmet_requirements": ["High-precipitation plateau threshold calibration", "Shillong Plateau geotechnical database"],
    },
    {
        "state_code": "MN",
        "state_name": "Manipur",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "geotechnical_profiles": {"status": "UNAVAILABLE_PENDING_SURVEY", "profiles_count": 0},
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL",
        },
        "susceptibility_layer": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "operational_warning_ready": False,
        "unmet_requirements": ["NH-37 corridor DEM extraction", "Tupul railway corridor geotechnical data"],
    },
    {
        "state_code": "MZ",
        "state_name": "Mizoram",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "geotechnical_profiles": {"status": "UNAVAILABLE_PENDING_SURVEY", "profiles_count": 0},
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL",
        },
        "susceptibility_layer": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "operational_warning_ready": False,
        "unmet_requirements": ["Aizawl city & district DEM processing", "Residual soil geotechnical properties"],
    },
    {
        "state_code": "NL",
        "state_name": "Nagaland",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "geotechnical_profiles": {"status": "UNAVAILABLE_PENDING_SURVEY", "profiles_count": 0},
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL",
        },
        "susceptibility_layer": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "operational_warning_ready": False,
        "unmet_requirements": ["NH-29 Disang shale corridor geotechnical parameters", "Kohima district DEM"],
    },
    {
        "state_code": "TR",
        "state_name": "Tripura",
        "cohort": "COHORT_A_PRIMARY_NER",
        "dem_coverage": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "geotechnical_profiles": {"status": "UNAVAILABLE_PENDING_SURVEY", "profiles_count": 0},
        "rainfall_threshold_calibration": {
            "status": "REGIONAL_ENVELOPE_ONLY",
            "primary_equation": "MONGA_2026_NEH_REGIONAL",
        },
        "susceptibility_layer": {"status": "UNAVAILABLE_PENDING_SURVEY", "source": None},
        "operational_warning_ready": False,
        "unmet_requirements": ["Anticlinal ridge terrain modeling"],
    },
]


@router.get("/data/coverage", response_model=DataCoverageResponse)
async def get_data_coverage():
    """Returns actual feature coverage across all 8 NER states and adjoining hill districts.
    Missing environmental features remain explicitly null or UNAVAILABLE_PENDING_SURVEY.
    """
    states = deepcopy(COVERAGE_MATRIX)
    catalog = await ndem_susceptibility_service.catalog()
    discovered = catalog.get("layers", []) if catalog.get("status") == "available" else []

    def normalized(value: str) -> str:
        return "".join(char for char in value.lower() if char.isalpha())

    for state in states:
        # The provider remains the authority on availability.  This is only a
        # presentation-time name comparison; it never invents a layer name or
        # substitutes a non-susceptibility product.
        display_name = state["state_name"]
        provider_name = (
            display_name.rsplit("(", 1)[-1].rstrip(")")
            if "(" in display_name
            else display_name
        )
        state_key = normalized(provider_name)
        candidates = [
            layer for layer in discovered
            if normalized(layer.get("layer", "").split(":")[-1]).startswith(state_key)
        ]
        if candidates:
            state["susceptibility_layer"] = {
                "status": "LIVE_DISCOVERED_PROVIDER_ADVERTISED",
                "source": catalog.get("service"),
                "layers": [item["layer"] for item in candidates],
                "retrieved_at": catalog.get("retrieved_at"),
                "format": "On-demand bounded WFS polygons; no bulk download",
                "classification": "Static susceptibility conditioning only; not dynamic hazard or risk.",
            }
        elif catalog.get("status") == "available":
            state["susceptibility_layer"] = {
                "status": "NOT_ADVERTISED_IN_CURRENT_LIVE_DISCOVERY",
                "source": catalog.get("service"),
                "retrieved_at": catalog.get("retrieved_at"),
                "format": None,
            }
        else:
            state["susceptibility_layer"] = {
                "status": "LIVE_DISCOVERY_UNAVAILABLE",
                "source": catalog.get("service"),
                "reason": catalog.get("reason"),
                "format": None,
            }

    return DataCoverageResponse(
        summary="Runtime coverage across Northeast India; susceptibility availability comes from live provider discovery.",
        zero_fabrication_policy="Strict zero-fabrication: unavailable live sources and unevaluable site inputs remain explicit states.",
        states=[StateCoverageDetail(**s) for s in states],
    )
