"""Real-data map endpoints for the frontend.

GET /api/v1/landslides/gsi-geojson   -> GeoJSON FeatureCollection served from:
                                        1) GSI Bhuvan/Bharat Atlas GeoJSON if present on disk
                                        2) Real canonical_events.csv (GSI Bhukosh NER + NASA COOLR records)
                                        3) Fallback backend/app/data/gsi_landslides.json (converted & explicitly flagged)
GET /api/v1/monitoring/stations      -> 10 NE India monitoring reference locations from
                                        backend/app/data/monitoring_posts.geojson (Open-Meteo linked)
"""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/v1", tags=["map-layers"])

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
GSI_GEOJSON_PATH = REPO_ROOT / "terrasentinel-rebuild" / "data" / "raw" / "gsi_inventory" / "gsi_landslides.geojson"
CANONICAL_CSV_PATH = DATA_DIR / "landslides" / "processed" / "canonical_events.csv"
GSI_JSON_FALLBACK_PATH = DATA_DIR / "gsi_landslides.json"
POSTS_PATH = DATA_DIR / "monitoring_posts.geojson"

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


def _in_ne_bbox(lat: float, lon: float) -> bool:
    min_lat, min_lon, max_lat, max_lon = NE_BBOX
    return min_lat <= lat <= max_lat and min_lon <= lon <= max_lon


@lru_cache(maxsize=1)
def _load_gsi_ne() -> tuple[list[dict], int, dict, str]:
    """Load Northeast India landslide inventory features once and cache in memory."""
    # 1. Preferred: external full GSI GeoJSON if deployed alongside repo
    if GSI_GEOJSON_PATH.exists():
        with GSI_GEOJSON_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        feats = data.get("features", []) if isinstance(data, dict) else []
        kept, bad = [], 0
        for f in feats:
            geom = (f or {}).get("geometry") or {}
            pair = _first_pair(geom.get("coordinates"))
            if not pair:
                bad += 1
                continue
            lon, lat = pair
            if not _in_ne_bbox(lat, lon):
                continue
            kept.append({"type": "Feature", "geometry": geom, "properties": _clean_props(f.get("properties"))})
        meta = {
            "source_file": GSI_GEOJSON_PATH.name,
            "total_features_in_file": len(feats),
            "features_without_valid_geometry": bad,
            "bbox_filter": list(NE_BBOX),
            "citation": "Geological Survey of India landslide inventory via Bhuvan / Bharat Atlas",
            "note": "Historic records as published. Positional accuracy varies.",
        }
        return kept, len(feats), meta, "GSI-BHARAT-ATLAS-REAL"

    # 2. Real canonical inventory CSV (GSI Bhukosh NER + NASA COOLR GLC)
    if CANONICAL_CSV_PATH.exists():
        kept, total, bad = [], 0, 0
        with CANONICAL_CSV_PATH.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                total += 1
                try:
                    lat = float(row.get("latitude") or "")
                    lon = float(row.get("longitude") or "")
                except ValueError:
                    bad += 1
                    continue
                if not _in_ne_bbox(lat, lon):
                    continue
                props = _clean_props({
                    "event_id": row.get("canonical_event_id"),
                    "source_id": row.get("source_id"),
                    "state": row.get("administrative_state"),
                    "cohort": row.get("geographic_cohort"),
                    "event_date": row.get("event_date_start") or None,
                    "date_precision": row.get("event_date_precision"),
                    "accuracy_m": float(row["location_accuracy_m"]) if row.get("location_accuracy_m") else None,
                    "processing_category": row.get("processing_category"),
                    "training_eligible": str(row.get("training_eligibility", "")).strip().lower() == "true",
                })
                kept.append({
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                    "properties": props,
                })
        meta = {
            "source_file": CANONICAL_CSV_PATH.name,
            "total_features_in_file": total,
            "features_without_valid_geometry": bad,
            "bbox_filter": list(NE_BBOX),
            "citation": "GSI Bhukosh NER Landslide Inventory & NASA COOLR GLC (canonical_events.csv)",
            "note": "Real historic catalog records; spatial/temporal precision varies per record.",
        }
        return kept, total, meta, "GSI-BHUKOSH-CANONICAL-CSV"

    # 3. Last-resort fallback: convert backend/app/data/gsi_landslides.json to FeatureCollection
    if GSI_JSON_FALLBACK_PATH.exists():
        with GSI_JSON_FALLBACK_PATH.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if isinstance(raw, dict) and raw.get("type") == "FeatureCollection":
            records = raw.get("features", [])
        elif isinstance(raw, dict):
            records = raw.get("records", raw.get("features", []))
        elif isinstance(raw, list):
            records = raw
        else:
            records = []
        kept, bad = [], 0
        for rec in records:
            if not isinstance(rec, dict):
                bad += 1
                continue
            if rec.get("type") == "Feature" and rec.get("geometry"):
                pair = _first_pair(rec["geometry"].get("coordinates"))
                if not pair:
                    bad += 1
                    continue
                lon, lat = pair
                if not _in_ne_bbox(lat, lon):
                    continue
                kept.append({"type": "Feature", "geometry": rec["geometry"], "properties": _clean_props(rec.get("properties"))})
            else:
                try:
                    lat = float(rec.get("lat", rec.get("latitude")))
                    lon = float(rec.get("lon", rec.get("longitude")))
                except (TypeError, ValueError):
                    bad += 1
                    continue
                if not _in_ne_bbox(lat, lon):
                    continue
                kept.append({
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                    "properties": _clean_props(rec),
                })
        meta = {
            "source_file": GSI_JSON_FALLBACK_PATH.name,
            "total_features_in_file": len(records),
            "features_without_valid_geometry": bad,
            "bbox_filter": list(NE_BBOX),
            "citation": (raw.get("metadata", {}).get("source") if isinstance(raw, dict) else "fallback"),
            "note": "Fallback JSON dataset converted to GeoJSON FeatureCollection (may include placeholder records).",
        }
        return kept, len(records), meta, "GSI-JSON-FALLBACK"

    raise FileNotFoundError("No GSI landslide inventory dataset found on disk")


@router.get("/landslides/gsi-geojson")
def gsi_geojson(limit: int = Query(6000, ge=1, le=20000), offset: int = Query(0, ge=0)):
    try:
        feats, _, meta, prov_header = _load_gsi_ne()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    page = feats[offset : offset + limit]
    body = {
        "type": "FeatureCollection",
        "features": page,
        "matched": len(feats),
        "returned": len(page),
        "truncated": offset + limit < len(feats),
        "provenance": meta,
    }
    return JSONResponse(body, headers={"X-Data-Provenance": prov_header})


@router.get("/monitoring/stations")
def monitoring_stations():
    if not POSTS_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="No monitoring reference file found (backend/app/data/monitoring_posts.geojson)",
        )
    with POSTS_PATH.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    feats = data.get("features", []) if isinstance(data, dict) else []
    out = [
        {"type": "Feature", "geometry": f.get("geometry"), "properties": _clean_props(f.get("properties"))}
        for f in feats
        if _first_pair((f.get("geometry") or {}).get("coordinates"))
    ]
    if not out:
        raise HTTPException(status_code=404, detail="Monitoring reference file has no valid point features")
    return JSONResponse(
        {
            "type": "FeatureCollection",
            "features": out,
            "returned": len(out),
            "note": "Configured NE India monitoring reference locations linked to Open-Meteo model forecasts (not physical AWS instruments).",
        },
        headers={"X-Data-Provenance": "MONITORING-REFERENCE-LOCATIONS"},
    )
