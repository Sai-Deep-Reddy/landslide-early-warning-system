"""Regions API Endpoint
Defines geographic coverage across Cohort A (8 NER states), Cohort B (adjoining WB hill districts), and Cohort C (external reference).
"""

from fastapi import APIRouter
from app.models.schemas import RegionsResponse, RegionItem

router = APIRouter(tags=["Regions & Geography"])

REGIONS_METADATA = [
    # Cohort A: 8 Primary Northeast Indian States
    {
        "id": "NER_SIKKIM",
        "name": "Sikkim",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Sikkim, India",
        "districts_count": 6,
        "capital": "Gangtok",
        "center_latitude": 27.5330,
        "center_longitude": 88.5122,
        "is_operational_target": True,
        "notes": "Primary pilot area. High-resolution 30m DEM and 4 validated lithological profiles active.",
    },
    {
        "id": "NER_ARUNACHAL",
        "name": "Arunachal Pradesh",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Arunachal Pradesh, India",
        "districts_count": 26,
        "capital": "Itanagar",
        "center_latitude": 28.2180,
        "center_longitude": 94.7278,
        "is_operational_target": True,
        "notes": "Eastern Himalayan tectonic belt. Regional NEH threshold envelope applies.",
    },
    {
        "id": "NER_ASSAM",
        "name": "Assam",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Assam, India",
        "districts_count": 35,
        "capital": "Dispur",
        "center_latitude": 26.2006,
        "center_longitude": 92.9376,
        "is_operational_target": True,
        "notes": "Brahmaputra valley and southern hill margins (Dima Hasao, Karbi Anglong).",
    },
    {
        "id": "NER_MEGHALAYA",
        "name": "Meghalaya",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Meghalaya, India",
        "districts_count": 12,
        "capital": "Shillong",
        "center_latitude": 25.4670,
        "center_longitude": 91.3662,
        "is_operational_target": True,
        "notes": "Shillong Plateau; high rainfall intensity corridor (Cherrapunji/Mawsynram).",
    },
    {
        "id": "NER_MANIPUR",
        "name": "Manipur",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Manipur, India",
        "districts_count": 16,
        "capital": "Imphal",
        "center_latitude": 24.6637,
        "center_longitude": 93.9063,
        "is_operational_target": True,
        "notes": "Indo-Burma ranges; NH-37 & Tupul landslide corridor.",
    },
    {
        "id": "NER_MIZORAM",
        "name": "Mizoram",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Mizoram, India",
        "districts_count": 11,
        "capital": "Aizawl",
        "center_latitude": 23.1645,
        "center_longitude": 92.9376,
        "is_operational_target": True,
        "notes": "Fold-and-thrust belt; high residual soil landslide susceptibility.",
    },
    {
        "id": "NER_NAGALAND",
        "name": "Nagaland",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Nagaland, India",
        "districts_count": 16,
        "capital": "Kohima",
        "center_latitude": 26.1584,
        "center_longitude": 94.5624,
        "is_operational_target": True,
        "notes": "Disang shales and active neo-tectonic movements along NH-29.",
    },
    {
        "id": "NER_TRIPURA",
        "name": "Tripura",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Tripura, India",
        "districts_count": 8,
        "capital": "Agartala",
        "center_latitude": 23.9408,
        "center_longitude": 91.9882,
        "is_operational_target": True,
        "notes": "Anticlinal ridges; lower Himalayan slope relief.",
    },
    # Cohort B: Supplementary Adjoining West Bengal Hill Districts
    {
        "id": "ADJOINING_DARJEELING_KALIMPONG",
        "name": "Darjeeling & Kalimpong",
        "cohort": "COHORT_B_ADJOINING",
        "cohort_label": "Cohort B: Adjoining Hill Districts",
        "state_or_country": "West Bengal, India",
        "districts_count": 2,
        "capital": "Darjeeling",
        "center_latitude": 27.0410,
        "center_longitude": 88.2663,
        "is_operational_target": True,
        "notes": "Geologically contiguous with South Sikkim (Teesta River Basin). Station-specific threshold (Kalimpong) active.",
    },
    # Cohort C: External Cross-Border Reference Geography
    {
        "id": "REF_BHUTAN_BORDER",
        "name": "Bhutan Border Region",
        "cohort": "COHORT_C_EXTERNAL_REFERENCE",
        "cohort_label": "Cohort C: External Reference",
        "state_or_country": "Bhutan / Transboundary",
        "districts_count": None,
        "capital": "Thimphu",
        "center_latitude": 27.5142,
        "center_longitude": 90.4336,
        "is_operational_target": False,
        "notes": "Transboundary geological reference only. Excluded from Indian operational alert jurisdiction.",
    },
    {
        "id": "REF_NEPAL_BORDER",
        "name": "Eastern Nepal Border Region",
        "cohort": "COHORT_C_EXTERNAL_REFERENCE",
        "cohort_label": "Cohort C: External Reference",
        "state_or_country": "Nepal / Transboundary",
        "districts_count": None,
        "capital": "Kathmandu",
        "center_latitude": 27.7000,
        "center_longitude": 87.8000,
        "is_operational_target": False,
        "notes": "Kangchenjunga borderlands reference only. Excluded from Indian operational alert jurisdiction.",
    },
    {
        "id": "REF_TIBET_BORDER",
        "name": "Tibet Border / Trans-Himalayan Region",
        "cohort": "COHORT_C_EXTERNAL_REFERENCE",
        "cohort_label": "Cohort C: External Reference",
        "state_or_country": "Tibet Autonomous Region / Transboundary",
        "districts_count": None,
        "capital": "Lhasa",
        "center_latitude": 28.3000,
        "center_longitude": 88.8000,
        "is_operational_target": False,
        "notes": "Trans-Himalayan rain shadow reference only. Excluded from Indian operational alert jurisdiction.",
    },
]


@router.get("/regions", response_model=RegionsResponse)
async def list_regions():
    """List all geographic regions across Cohorts A, B, and C."""
    breakdown = {
        "COHORT_A_PRIMARY_NER": sum(1 for r in REGIONS_METADATA if r["cohort"] == "COHORT_A_PRIMARY_NER"),
        "COHORT_B_ADJOINING": sum(1 for r in REGIONS_METADATA if r["cohort"] == "COHORT_B_ADJOINING"),
        "COHORT_C_EXTERNAL_REFERENCE": sum(
            1 for r in REGIONS_METADATA if r["cohort"] == "COHORT_C_EXTERNAL_REFERENCE"
        ),
    }
    return RegionsResponse(
        total_regions=len(REGIONS_METADATA),
        cohorts_breakdown=breakdown,
        regions=[RegionItem(**r) for r in REGIONS_METADATA],
    )
