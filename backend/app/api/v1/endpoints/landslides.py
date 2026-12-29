"""Landslide Events API Endpoint
Provides query, filtering, and pagination over landslide records from PostGIS database.
"""

from typing import Optional, List
from fastapi import APIRouter, Query
from app.models.schemas import PaginatedLandslidesResponse, LandslideEventItem
from app.db.repository import LandslidesRepository

router = APIRouter(tags=["Landslide Inventory"])

@router.get("/landslides/events", response_model=PaginatedLandslidesResponse)
async def list_landslide_events(
    cohort: Optional[str] = Query(None, description="COHORT_A_PRIMARY_NER, COHORT_B_ADJOINING, COHORT_C_EXTERNAL_REFERENCE"),
    state: Optional[str] = Query(None, description="State filter (e.g. Sikkim, Assam, Arunachal Pradesh)"),
    training_eligible_only: bool = Query(False, description="Filter strictly for training-eligible records (spatial accuracy <= 5km)"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """Retrieve landslide event catalog from Postgres with filtering by cohort, state, and training eligibility."""
    
    total = await LandslidesRepository.count(cohort=cohort, state=state, training_eligible_only=training_eligible_only)
    page_items = await LandslidesRepository.list_all(cohort=cohort, state=state, training_eligible_only=training_eligible_only, limit=limit, offset=offset)

    items = []
    for e in page_items:
        items.append(
            LandslideEventItem(
                event_id=e.get("event_id", ""),
                source_dataset=e.get("source_dataset", ""),
                source_record_id=str(e.get("source_record_id", "")),
                latitude=float(e.get("latitude", 0.0)),
                longitude=float(e.get("longitude", 0.0)),
                event_date=e.get("event_date"),
                date_precision=e.get("date_precision", "unknown"),
                spatial_uncertainty_meters=e.get("spatial_uncertainty_meters"),
                state=e.get("state") or "Unknown",
                district=e.get("district"),
                geographic_cohort=e.get("geographic_cohort", "COHORT_A_PRIMARY_NER"),
                is_training_eligible=bool(e.get("is_training_eligible", False)),
                is_probable_duplicate=bool(e.get("is_probable_duplicate", False)),
                processing_category=e.get("processing_category", "unclassified"),
            )
        )

    return PaginatedLandslidesResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=items,
    )
