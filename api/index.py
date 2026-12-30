"""
Vercel Serverless Function Entrypoint for Landslide Early Warning System (LEWS)
SIH PS 26001
"""
import os
import sys
from urllib.parse import parse_qsl, urlencode

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app  # noqa: E402
from fastapi import Request  # noqa: E402

_DOC_PATHS = {"docs", "openapi.json", "redoc"}


@app.middleware("http")
async def fix_vercel_path(request: Request, call_next):
    """Rewrite Vercel `?path=...` query parameter back into ASGI path & raw_path.

    Only activates when the incoming path targets the serverless entrypoint
    (`/api/index.py` or `/api/index`), preventing caller-supplied `?path=`
    parameters on normal API routes from hijacking routing.
    """
    incoming_path = request.scope.get("path", "")
    if incoming_path in ("/api/index.py", "/api/index"):
        raw_qs = request.scope.get("query_string", b"").decode("latin-1")
        pairs = parse_qsl(raw_qs, keep_blank_values=True)
        subpath = None
        remaining_pairs = []
        for k, v in pairs:
            if k == "path" and subpath is None:
                subpath = v
            else:
                remaining_pairs.append((k, v))

        if subpath is not None and subpath.strip("/") != "":
            clean_subpath = subpath.strip("/")
            if clean_subpath in _DOC_PATHS:
                new_path = f"/{clean_subpath}"
            elif clean_subpath.startswith("api/"):
                new_path = f"/{clean_subpath}"
            else:
                new_path = f"/api/{clean_subpath}"
            request.scope["path"] = new_path
            request.scope["raw_path"] = new_path.encode("latin-1")
            request.scope["query_string"] = urlencode(remaining_pairs).encode("latin-1")
            if hasattr(request, "_url"):
                delattr(request, "_url")
            if hasattr(request, "_query_params"):
                delattr(request, "_query_params")

    return await call_next(request)


@app.get("/api/index")
@app.get("/api/index.py")
def vercel_root():
    return {
        "status": "online",
        "service": "TerraSentinel AI LEWS on Vercel",
        "pilot_region": "Northeast India & Eastern Himalayas",
        "docs_url": "/docs",
        "openapi_url": "/openapi.json",
    }
