"""Data Providers API Endpoint
Exposes status, provenance, and configuration of data sources.
"""

from fastapi import APIRouter
from app.models.schemas import ProvidersStatusResponse, ProviderItem
from app.services.ingestion.scheduler import ingestion_scheduler

router = APIRouter(tags=["Data Providers & Ingestion"])


@router.get("/providers/status", response_model=ProvidersStatusResponse)
async def get_providers_status():
    """Retrieve operational and configuration status of all registered data providers."""
    statuses = ingestion_scheduler.get_all_provider_statuses()
    summary = ingestion_scheduler.scheduler_summary()

    items = []
    for s in statuses:
        items.append(
            ProviderItem(
                provider_name=s.get("provider_name", ""),
                category=s.get("category", ""),
                status=s.get("status", "NOT_CONFIGURED"),
                source_resolution=s.get("source_resolution", ""),
                freshness=s.get("freshness", ""),
                citation_or_doc=s.get("citation_or_doc", ""),
                details=s.get("details", ""),
            )
        )

    return ProvidersStatusResponse(
        providers=items,
        scheduler_status=f"Active providers: {summary.get('active_providers_count')}/{summary.get('total_registered_providers')}. Live monitoring: INACTIVE (Hardware required).",
    )
