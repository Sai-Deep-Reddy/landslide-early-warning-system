"""TerraSentinel Application Server Entry Point
Milestone 5 - FastAPI Server with Persistent SQLite, Structured Logging, CORS, and Lifespan Management.
"""

import logging
import sys
import time
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError

from app.config import settings
from app.db.database import db_manager
from app.db.repository import AuditRepository
from app.api.v1.router import api_router
from app.api.v1.endpoints.susceptibility_proxy import router as direct_susceptibility_router
from app.api.legacy_compat import legacy_router
from app.api.route_policy import LOCKED_API_ROUTES
from app.services.ingestion.scheduler import ingestion_scheduler

# Configure Structured Logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("terrasentinel.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown lifecycle manager."""
    logger.info("Initializing TerraSentinel Backend Server (Milestone 5)...")
    logger.info(f"Environment: {settings.ENVIRONMENT} | Debug: {settings.DEBUG}")

    # 1. Initialize PostgreSQL / PostGIS connection check (never crash cold start if unreachable)
    try:
        await db_manager.initialize_schema()
        await AuditRepository.record(
            action="SERVER_STARTUP",
            actor="system",
            detail=f"Version {settings.VERSION} launched on {settings.HOST}:{settings.PORT}",
        )
        logger.info("Database schema initialized and verified.")
    except Exception as e:
        logger.warning(
            f"Database unavailable during startup (continuing in degraded mode): {e}"
        )

    logger.info("TerraSentinel Backend Server successfully initialized and ready.")
    
    # 2. Launch Background Automated Ingestion & Monitoring Worker
    monitor_task = None
    if settings.ENABLE_FORECAST_POLLING:
        logger.info("Starting opt-in forecast polling; observed rainfall monitoring remains unavailable.")
        monitor_task = asyncio.create_task(ingestion_scheduler.start_monitoring_loop(
            interval_seconds=settings.MONITORING_INTERVAL_SECONDS))
    else:
        logger.info("Forecast polling disabled by configuration; no live observation adapter configured.")

    yield

    # Shutdown
    logger.info("Shutting down TerraSentinel Backend Server...")
    await ingestion_scheduler.stop_monitoring_loop(monitor_task)
    try:
        await AuditRepository.record(action="SERVER_SHUTDOWN", actor="system", detail="Clean shutdown.")
    except Exception:
        pass
    logger.info("Shutdown complete.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=settings.DESCRIPTION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS (credentials disabled with wildcard Vercel preview regex for safety)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# Request timing & audit middleware
@app.middleware("http")
async def add_process_time_and_audit(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    response.headers["X-TerraSentinel-Version"] = settings.VERSION
    response.headers["X-Operational-Eligibility"] = "FALSE"
    return response


# Consistent API Error Response Handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    error_payload = {
        "code": f"HTTP_{exc.status_code}",
        "message": exc.detail,
        "path": str(request.url.path),
    }
    if isinstance(exc.detail, dict) and isinstance(exc.detail.get("reason_code"), str):
        error_payload["reason_code"] = exc.detail["reason_code"]
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": error_payload},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in err.get("loc", [])),
            "message": err.get("msg", ""),
            "type": err.get("type", ""),
        })
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request parameters or payload.",
                "details": errors,
                "path": str(request.url.path),
            },
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled server error on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal server error occurred.",
                "path": str(request.url.path),
            },
        },
    )


# Mount Versioned API Router
app.include_router(api_router, prefix=settings.API_V1_STR)

# Direct compatibility proxy for GIS endpoints (e.g. /api/susceptibility/...)
app.include_router(direct_susceptibility_router, prefix="/api")

# Research Score & Forecast Routers (Open-Meteo & XGBoost v3)
from app.api.routes_score import router as research_score_router
from app.api.routes_forecast import router as research_forecast_router
app.include_router(research_score_router)
app.include_router(research_forecast_router)

# Real-data map layers: GSI / Bharat Atlas historic events + monitoring reference locations
from app.api.routes_gis_events import router as gis_events_router
app.include_router(gis_events_router)

# Live terrain lookup (DEM + Open-Meteo elevation fallback) & batched NE India Open-Meteo weather
from app.api.routes_terrain_weather import router as terrain_weather_router
app.include_router(terrain_weather_router)

# Legacy Compatibility & Audit Remediation Router (e.g. /api/ner-zones, /api/predict, /api/evacuation-route)
app.include_router(legacy_router)


def _registered_api_endpoints() -> list[dict]:
    """List API operations from the OpenAPI schema.

    The schema includes routes from nested routers, which FastAPI does not
    always expose as flat entries in app.routes.
    """
    entries = []
    for path, operations in app.openapi().get("paths", {}).items():
        if not path.startswith("/api/"):
            continue
        for method_key, operation in operations.items():
            if method_key.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            method = method_key.upper()
            entry = {"path": path, "methods": [method]}
            reason_code = operation.get("x-terrasentinel-reason-code") or LOCKED_API_ROUTES.get((path, method))
            if reason_code:
                entry.update({"access": "LOCKED", "http_status": 403, "reason_code": reason_code})
            entries.append(entry)
    return sorted(entries, key=lambda item: (item["path"], item["methods"]))


# Root and Frontend Static Files Serving
frontend_dir = settings.STATIC_DIR
if frontend_dir.exists():
    @app.get("/")
    async def serve_index(request: Request):
        accept_header = request.headers.get("accept", "")
        # If client explicitly requests application/json, return JSON status per acceptance tests
        if "application/json" in accept_header and "text/html" not in accept_header:
            return JSONResponse(
                content={
                    "status": "ONLINE",
                    "service": settings.PROJECT_NAME,
                    "version": settings.VERSION,
                    "governance": "RESEARCH_ONLY",
                    "operational_warning_eligible": False,
                    "endpoints": _registered_api_endpoints(),
                }
            )
        index_file = frontend_dir / "index.html"
        if not index_file.exists():
            index_file = frontend_dir / "research-status.html"
        if index_file.exists():
            return FileResponse(index_file)
        return {"status": "ONLINE", "service": settings.PROJECT_NAME}

    @app.get("/styles.css")
    async def serve_styles():
        return FileResponse(frontend_dir / "styles.css", media_type="text/css")

    @app.get("/api.js")
    async def serve_api_js():
        return FileResponse(frontend_dir / "api.js", media_type="application/javascript")

    @app.get("/app.js")
    async def serve_app_js():
        return FileResponse(frontend_dir / "app.js", media_type="application/javascript")

    @app.get("/manifest.json")
    async def serve_manifest():
        target = frontend_dir / "manifest.json"
        if target.exists():
            return FileResponse(target, media_type="application/manifest+json")
        raise HTTPException(status_code=404, detail="manifest.json not found")

    @app.get("/sw.js")
    async def serve_sw():
        target = frontend_dir / "sw.js"
        if target.exists():
            return FileResponse(target, media_type="application/javascript")
        raise HTTPException(status_code=404, detail="sw.js not found")

    @app.get("/{page_name}.html")
    async def serve_html_page(page_name: str):
        candidate = (frontend_dir / f"{page_name}.html").resolve()
        if candidate.parent == frontend_dir.resolve() and candidate.is_file():
            return FileResponse(candidate, media_type="text/html")
        raise HTTPException(status_code=404, detail=f"Page '{page_name}.html' not found")

    @app.get("/screens/{img_name}")
    async def serve_screen_img(img_name: str):
        target = frontend_dir / "screens" / img_name
        if target.exists():
            return FileResponse(target)
        raise HTTPException(status_code=404, detail="Image not found")

    # Retired dashboards are not exposed through a directory mount.
else:
    @app.get("/")
    async def serve_root():
        return {
            "service": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "status": "online",
            "api_documentation": "/docs",
            "governance": "RESEARCH_ONLY (Operational warnings disabled)",
        }
