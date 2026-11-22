"""Real-data map endpoints for the frontend.

GET /api/v1/landslides/gsi-geojson   -> GeoJSON FeatureCollection from the GSI / Bharat Atlas inventory
                                        (terrasentinel-rebuild/data/raw/gsi_inventory/gsi_landslides.geojson)
GET /api/v1/monitoring/stations      -> real monitoring posts from backend/app/data/monitoring_posts.geojson
                                        (404 if that file has not been provided; nothing is invented)

Research only. No values are generated, imputed or simulated here.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/v1", tags=["map-layers"])

REPO_ROOT = Path(__file__).resolve().parents[3]
GSI_PATH = REPO_ROOT / "terrasentinel-rebuild" / "data" / "raw" / "gsi_inventory" / "gsi_landslides.geojson"
POSTS_PATH = REPO_ROOT / "backend" / "app" / "data" / "monitoring_posts.geojson"
# Northeast India + Darjeeling/Kalimpong (min_lat, min_lon, max_lat, max_lon)
NE_BBOX = (21.5, 88.0, 29.7, 97.7)
MAX_PROP_LEN = 400


def _first_pair(coords: Any):
    if isinstance(coords, (list, tuple)):
        if len(coords) >= 2 and all(isinstance(c, (int, float)) for c in coords[:2]):
            return float(coords[0]), float(coords[1])  # lon, lat
        for item in coords:
            found = _first_pair(item)
            if found:
                return found
    return None


def _clean_props(props: dict | None) -> dict:
    out = {}
    for k, v in (props or {}).items():
        if v is None or isinstance(v, (dict, list)):
            continue
        out[str(k)] = v[:MAX_PROP_LEN] if isinstance(v, str) else v
    return out


@lru_cache(maxsize=1)
def _load_gsi_ne() -> tuple[list[dict], int, dict]:
    """Read the GeoJSON once and keep only Northeast-bbox features with valid coordinates."""
    if not GSI_PATH.exists():
        raise FileNotFoundError(str(GSI_PATH))
    with GSI_PATH.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    feats = data.get("features", []) if isinstance(data, dict) else []
    kept, bad = [], 0
    min_lat, min_lon, max_lat, max_lon = NE_BBOX
    for f in feats:
        geom = (f or {}).get("geometry") or {}
        pair = _first_pair(geom.get("coordinates"))
        if not pair:
            bad += 1
            continue
        lon, lat = pair
        if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
            continue
        kept.append({"type": "Feature", "geometry": geom, "properties": _clean_props(f.get("properties"))})
    meta = {"source_file": GSI_PATH.name, "total_features_in_file": len(feats),
            "features_without_valid_geometry": bad, "bbox_filter": list(NE_BBOX)}
    return kept, len(feats), meta


@router.get("/landslides/gsi-geojson")
def gsi_geojson(limit: int = Query(6000, ge=1, le=20000), offset: int = Query(0, ge=0)):
    try:
        feats, _, meta = _load_gsi_ne()
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="GSI inventory GeoJSON not found on this machine")
    page = feats[offset: offset + limit]
    body = {"type": "FeatureCollection", "features": page,
            "matched": len(feats), "returned": len(page), "truncated": offset + limit < len(feats),
            "provenance": {**meta, "citation": "Geological Survey of India landslide inventory via Bhuvan / Bharat Atlas",
                           "note": "Historic records as published. Positional accuracy varies."}}
    return JSONResponse(body, headers={"X-Data-Provenance": "GSI-BHARAT-ATLAS-REAL"})


@router.get("/monitoring/stations")
def monitoring_stations():
    if not POSTS_PATH.exists():
        raise HTTPException(status_code=404, detail="No monitoring-post file provided (backend/app/data/monitoring_posts.geojson)")
    with POSTS_PATH.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    feats = data.get("features", []) if isinstance(data, dict) else []
    out = [{"type": "Feature", "geometry": f.get("geometry"), "properties": _clean_props(f.get("properties"))}
           for f in feats if _first_pair((f.get("geometry") or {}).get("coordinates"))]
    if not out:
        raise HTTPException(status_code=404, detail="Monitoring-post file has no valid point features")
    return JSONResponse({"type": "FeatureCollection", "features": out, "returned": len(out)},
                        headers={"X-Data-Provenance": "USER-SUPPLIED-REAL"})
