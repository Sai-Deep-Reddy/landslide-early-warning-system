"""API v1 Router
Aggregates all v1 endpoint routers.
"""

from fastapi import APIRouter
from app.api.v1.endpoints import (
    health,
    regions,
    landslides,
    coverage,
    thresholds,
    alerts,
    feedback,
    assessments,
    providers,
    ingestion,
    models,
    susceptibility_proxy,
)

from app.api.v1.endpoints.workspace import router as workspace_router

api_router = APIRouter()
api_router.include_router(workspace_router)

api_router.include_router(health.router)
api_router.include_router(regions.router)
api_router.include_router(landslides.router)
api_router.include_router(coverage.router)
api_router.include_router(thresholds.router)
api_router.include_router(alerts.router)
api_router.include_router(feedback.router)
api_router.include_router(assessments.router)
api_router.include_router(providers.router)
api_router.include_router(ingestion.router)
api_router.include_router(models.router)
api_router.include_router(susceptibility_proxy.router)
