"""Landslide Events API Endpoint
Provides query, filtering, and pagination over the 11,055 canonical landslide records and 325 high-confidence events.
"""

import json
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, Query, HTTPException
from app.config import APP_DIR
from app.models.schemas import PaginatedLandslidesResponse, LandslideEventItem

router = APIRouter(tags=["Landslide Inventory"])

CANONICAL_PATH = APP_DIR / "data" / "landslides" / "processed" / "canonical_events.json"
TRAINING_PATH = APP_DIR / "data" / "landslides" / "processed" / "high_confidence_training_events.json"

# In-memory cache for fast filtering and pagination
_cached_events: Optional[List[dict]] = None


def _load_events() -> List[dict]:
    global _cached_events
    if _cached_events is not None:
        return _cached_events
    if not CANONICAL_PATH.exists():
        return []
    try:
        with open(CANONICAL_PATH, "r", encoding="utf-8") as f:
            loaded = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "INVENTORY_UNAVAILABLE_INTEGRITY_ERROR",
                "reason": "The derived canonical inventory cannot be parsed.",
                "source_path": str(CANONICAL_PATH),
                "repair": "Rebuild derived inventory outputs from manifest-verified raw sources.",
            },
        ) from exc
    if not isinstance(loaded, list):
        raise HTTPException(
            status_code=503,
            detail={
                "status": "INVENTORY_UNAVAILABLE_INTEGRITY_ERROR",
                "reason": "The derived canonical inventory has an invalid top-level schema.",
                "source_path": str(CANONICAL_PATH),
            },
        )
    _cached_events = loaded
    return _cached_events


@router.get("/landslides/events", response_model=PaginatedLandslidesResponse)
async def list_landslide_events(
    cohort: Optional[str] = Query(None, description="COHORT_A_PRIMARY_NER, COHORT_B_ADJOINING, COHORT_C_EXTERNAL_REFERENCE"),
    state: Optional[str] = Query(None, description="State filter (e.g. Sikkim, Assam, Arunachal Pradesh)"),
    training_eligible_only: bool = Query(False, description="Filter strictly for training-eligible records (spatial accuracy <= 5km)"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """Retrieve landslide event catalog with filtering by cohort, state, and training eligibility."""
    all_events = _load_events()

    filtered = all_events
    if training_eligible_only:
        filtered = [e for e in filtered if e.get("training_eligibility") is True]
    if cohort:
        cohort_upper = cohort.upper()
        filtered = [e for e in filtered if e.get("geographic_cohort", "").upper() == cohort_upper]
    if state:
        state_lower = state.lower()
        filtered = [e for e in filtered if state_lower in (e.get("administrative_state") or "").lower()]

    total = len(filtered)
    page_items = filtered[offset : offset + limit]

    items = []
    for e in page_items:
        items.append(
            LandslideEventItem(
                event_id=e.get("canonical_event_id", ""),
                source_dataset=e.get("source_id", ""),
                source_record_id=str(e.get("source_record_id", "")),
                latitude=float(e.get("latitude", 0.0)),
                longitude=float(e.get("longitude", 0.0)),
                event_date=e.get("event_date_start"),
                date_precision=e.get("event_date_precision", "unknown"),
                spatial_uncertainty_meters=e.get("location_accuracy_m"),
                state=e.get("administrative_state") or "Unknown",
                district=e.get("district"),
                geographic_cohort=e.get("geographic_cohort", "COHORT_A_PRIMARY_NER"),
                is_training_eligible=bool(e.get("training_eligibility", False)),
                is_probable_duplicate=(e.get("deduplication_status") == "probable_duplicate"),
                processing_category=e.get("processing_category", "unclassified"),
            )
        )

    return PaginatedLandslidesResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=items,
    )
