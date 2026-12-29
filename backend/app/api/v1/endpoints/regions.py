"""Regions API Endpoint
Defines geographic coverage across Cohorts A, B, and C pulled from PostGIS.
"""

from fastapi import APIRouter
from app.models.schemas import RegionsResponse, RegionItem
from app.db.repository import RegionsRepository

router = APIRouter(tags=["Regions & Geography"])

@router.get("/regions", response_model=RegionsResponse)
async def list_regions():
    """List all geographic regions across Cohorts A, B, and C from Postgres database."""
    regions_metadata = await RegionsRepository.list_all()
    
    breakdown = {
        "COHORT_A_PRIMARY_NER": sum(1 for r in regions_metadata if r["cohort"] == "COHORT_A_PRIMARY_NER"),
        "COHORT_B_ADJOINING": sum(1 for r in regions_metadata if r["cohort"] == "COHORT_B_ADJOINING"),
        "COHORT_C_EXTERNAL_REFERENCE": sum(
            1 for r in regions_metadata if r["cohort"] == "COHORT_C_EXTERNAL_REFERENCE"
        ),
    }
    
    return RegionsResponse(
        total_regions=len(regions_metadata),
        cohorts_breakdown=breakdown,
        regions=[RegionItem(**r) for r in regions_metadata],
    )
