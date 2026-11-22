"""Feedback & Citizen Science Observation API Endpoint
Allows field researchers, ground observers, and citizens to submit landslide observations and feedback.
Includes validation guards and in-memory rate limiting.
"""

import time
from collections import defaultdict
from typing import Dict, List
from fastapi import APIRouter, HTTPException, Query, Request, status
from app.models.schemas import FeedbackCreateRequest, FeedbackItem, PaginatedFeedbackResponse
from app.db.repository import FeedbackRepository, AuditRepository
from app.api.route_policy import locked_access_exception, locked_route_openapi_extra, locked_route_responses

router = APIRouter(tags=["Citizen Science & Feedback"])

# Simple in-memory sliding window rate limiter: max 10 submissions per minute per IP
SUBMISSION_HISTORY: Dict[str, List[float]] = defaultdict(list)
MAX_SUBMISSIONS_PER_MINUTE = 10
WINDOW_SECONDS = 60.0


def check_rate_limit(client_ip: str):
    now = time.time()
    history = SUBMISSION_HISTORY[client_ip]
    # Prune timestamps older than window
    SUBMISSION_HISTORY[client_ip] = [t for t in history if now - t < WINDOW_SECONDS]
    if len(SUBMISSION_HISTORY[client_ip]) >= MAX_SUBMISSIONS_PER_MINUTE:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many feedback submissions. Please wait a minute before submitting again.",
        )
    SUBMISSION_HISTORY[client_ip].append(now)


@router.post("/feedback", response_model=FeedbackItem, status_code=status.HTTP_201_CREATED)
async def submit_feedback(req: FeedbackCreateRequest, request: Request):
    """Submit a ground report or feedback. Persists immediately into SQLite database."""
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)

    # Basic content validation guard
    if not req.reporter_name or len(req.reporter_name.strip()) < 2:
        raise HTTPException(status_code=400, detail="Reporter name must have at least 2 characters.")
    if not req.location_name or len(req.location_name.strip()) < 2:
        raise HTTPException(status_code=400, detail="Location name must have at least 2 characters.")

    try:
        report = FeedbackRepository.create(
            reporter_name=req.reporter_name.strip(),
            contact_info=req.contact_info.strip() if req.contact_info else None,
            location_name=req.location_name.strip(),
            latitude=req.latitude,
            longitude=req.longitude,
            observation_type=req.observation_type,
            event_timestamp=req.event_timestamp,
            description=req.description.strip(),
            rainfall_condition=req.rainfall_condition,
            evidence_url=req.evidence_url,
        )
        AuditRepository.record(
            action="SUBMIT_FEEDBACK_REPORT",
            actor=req.reporter_name.strip(),
            detail=f"Report {report['report_id']} at {req.location_name} ({req.latitude}, {req.longitude})",
        )
        return FeedbackItem(**report)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to persist report: {e}")


@router.get(
    "/feedback",
    response_model=PaginatedFeedbackResponse,
    openapi_extra=locked_route_openapi_extra(),
    responses=locked_route_responses(),
)
async def list_feedback(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Report listing is disabled until authenticated access is implemented."""
    raise locked_access_exception("Feedback report listing is disabled until authenticated access is implemented.")
