"""Susceptibility GIS Map Proxy
Provides WMS tile relay, legend retrieval, WFS feature queries, and metadata for NDEM / NRSC GeoServer layer.
Supports full compatibility with the frontend Leaflet map.
"""

import math
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Optional, AsyncIterator
import httpx
from fastapi import APIRouter, HTTPException, Request, Query
from fastapi.responses import StreamingResponse, JSONResponse
from app.services.ndem_susceptibility_service import NDEM_OWS, ndem_susceptibility_service

router = APIRouter(tags=["Susceptibility GIS Proxy"])

def tile_bbox(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    world = 20037508.342789244
    span = (2 * world) / (2**z)
    min_x = -world + x * span
    max_y = world - y * span
    return min_x, max_y - span, min_x + span, max_y


def tile_geographic_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    n = 2**z
    west = x / n * 360 - 180
    east = (x + 1) / n * 360 - 180
    north = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    south = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    return west, south, east, north


@router.get("/susceptibility/metadata")
async def get_susceptibility_metadata():
    """Discover currently advertised NDEM susceptibility layers, including their extents."""
    return await ndem_susceptibility_service.catalog()


@router.get("/susceptibility/tiles/{z}/{x}/{y}.png")
async def get_susceptibility_tile(z: int, x: int, y: int, layer: str = Query(...)):
    """Proxy visible WMS tile requests to NDEM GeoServer."""
    catalog = await ndem_susceptibility_service.catalog()
    advertised = {item["layer"] for item in catalog.get("layers", [])}
    if catalog.get("status") != "available" or layer not in advertised:
        raise HTTPException(status_code=503, detail="Requested susceptibility layer is not currently available from NDEM discovery.")

    min_x, min_y, max_x, max_y = tile_bbox(z, x, y)
    params = {
        "service": "WMS",
        "version": "1.1.1",
        "request": "GetMap",
        "layers": layer,
        "styles": "",
        "bbox": f"{min_x},{min_y},{max_x},{max_y}",
        "width": "256",
        "height": "256",
        "srs": "EPSG:3857",
        "format": "image/png",
        "transparent": "true",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(NDEM_OWS, params=params)
            if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image/"):
                return StreamingResponse(iter([resp.content]), media_type="image/png")
    except Exception:
        pass
    raise HTTPException(status_code=502, detail="NDEM WMS tile request failed; no substitute tile is generated.")


@router.get("/susceptibility/features")
async def get_susceptibility_features(
    west: float = Query(...),
    south: float = Query(...),
    east: float = Query(...),
    north: float = Query(...),
):
    """Stream only polygons intersecting a caller's requested bbox across advertised layers."""
    result = await ndem_susceptibility_service.stream_bbox((west, south, east, north))
    if result["status"] == "invalid_request":
        raise HTTPException(status_code=400, detail=result["reason"])
    if result["status"] == "source_unavailable":
        raise HTTPException(status_code=503, detail=result)
    return result


@router.get("/susceptibility/legend")
async def get_susceptibility_legend(layer: str = Query(...)):
    """Proxy legend graphic request to NDEM."""
    params = {
        "service": "WMS",
        "version": "1.1.1",
        "request": "GetLegendGraphic",
        "format": "image/png",
        "layer": layer,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(NDEM_OWS, params=params)
            if resp.status_code == 200:
                return StreamingResponse(iter([resp.content]), media_type="image/png")
    except Exception:
        pass
    raise HTTPException(status_code=502, detail="NDEM legend graphic unavailable.")
