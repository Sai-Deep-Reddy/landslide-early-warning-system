"""Terrain Lookup & Live Batched Northeast India Weather Endpoints.

GET /api/v1/terrain?lat={lat}&lon={lon}
    Uses local verified Sikkim 30m DEM via terrain_service.lookup_terrain(lat, lon).
    If DEM is absent or coordinate lies outside coverage, gracefully queries
    Open-Meteo Elevation API and returns real elevation with explicit provenance.

GET /api/v1/weather/ne-live
    Fetches live current + 72h hourly rainfall & soil moisture from Open-Meteo
    for all 10 NE India monitoring reference coordinates in a SINGLE batched request.
    Never fabricates values when upstream is unreachable.
"""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx
from fastapi import APIRouter, Query

from app.services.ingestion.scheduler import DEFAULT_MONITORING_STATIONS
from app.services.terrain_service import terrain_service

router = APIRouter(prefix="/api/v1", tags=["Terrain & Live Weather"])

POSTS_PATH = Path(__file__).resolve().parents[1] / "data" / "monitoring_posts.geojson"
OPEN_METEO_ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

_WEATHER_CACHE: Dict[str, Any] = {"fetched_at": 0.0, "payload": None}
_WEATHER_CACHE_TTL_S = 300.0  # 5 minutes


def _load_reference_stations() -> List[Dict[str, Any]]:
    """Load the 10 NE India monitoring reference locations from GeoJSON (or scheduler defaults)."""
    if POSTS_PATH.exists():
        try:
            with POSTS_PATH.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            stations = []
            for f in data.get("features", []):
                props = f.get("properties") or {}
                coords = (f.get("geometry") or {}).get("coordinates") or []
                if len(coords) >= 2:
                    stations.append({
                        "station_id": props.get("station_id"),
                        "name": props.get("name"),
                        "state": props.get("state"),
                        "district": props.get("district"),
                        "latitude": float(coords[1]),
                        "longitude": float(coords[0]),
                        "type": props.get("type", "MONITORING_REFERENCE_LOCATION"),
                        "status": props.get("status", "OPEN_METEO_LINKED"),
                    })
            if stations:
                return stations
        except Exception:
            pass
    return [dict(s, type="MONITORING_REFERENCE_LOCATION", status="OPEN_METEO_LINKED") for s in DEFAULT_MONITORING_STATIONS]


@router.get("/terrain")
async def get_terrain(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitude (WGS84)"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Longitude (WGS84)"),
):
    """Return elevation, slope, and aspect from local DEM, or real elevation via Open-Meteo fallback."""
    dem_result = terrain_service.lookup_terrain(lat, lon)
    if dem_result.get("status") == "available":
        return {
            **dem_result,
            "lat": lat,
            "lon": lon,
            "elevation_source": "LOCAL_SRTM_30M_DEM",
            "fallback_used": False,
        }

    # Graceful fallback to Open-Meteo Elevation API (real Copernicus/SRTM 90m elevation)
    dem_status = dem_result.get("status")
    dem_reason = dem_result.get("reason")
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                OPEN_METEO_ELEVATION_URL,
                params={"latitude": lat, "longitude": lon},
            )
            resp.raise_for_status()
            data = resp.json()
        elev_list = data.get("elevation")
        elev_val = float(elev_list[0]) if isinstance(elev_list, list) and elev_list and elev_list[0] is not None else None
        if elev_val is not None and math.isfinite(elev_val):
            return {
                "status": "available_elevation_only",
                "lat": lat,
                "lon": lon,
                "elevation_m": round(elev_val, 1),
                "slope_deg": None,
                "aspect_deg": None,
                "elevation_source": "OPEN_METEO_ELEVATION_API",
                "source_provenance_status": "open_meteo_copernicus_90m_elevation",
                "fallback_used": True,
                "dem_status": dem_status,
                "dem_fallback_reason": dem_reason,
                "operational_eligible": False,
                "note": "Elevation retrieved live from Open-Meteo Elevation API (90m DEM). Slope/aspect require local high-resolution DEM coverage.",
            }
        raise ValueError("Open-Meteo returned empty elevation array")
    except Exception as exc:
        return {
            "status": "unavailable",
            "lat": lat,
            "lon": lon,
            "elevation_m": None,
            "slope_deg": None,
            "aspect_deg": None,
            "elevation_source": None,
            "fallback_used": True,
            "dem_status": dem_status,
            "dem_fallback_reason": dem_reason,
            "upstream_error": str(exc),
            "operational_eligible": False,
        }


def _safe_sum(values: List[Any]) -> float | None:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return None
    return round(sum(nums), 2)


@router.get("/weather/ne-live")
async def get_ne_live_weather():
    """Fetch live current + 72h hourly rainfall and soil moisture for all 10 NE India reference locations."""
    now = time.time()
    cached = _WEATHER_CACHE.get("payload")
    if cached is not None and (now - _WEATHER_CACHE.get("fetched_at", 0.0)) < _WEATHER_CACHE_TTL_S:
        return {
            **cached,
            "cache_status": "HIT",
            "cache_age_seconds": int(now - _WEATHER_CACHE["fetched_at"]),
        }

    stations = _load_reference_stations()
    lats = ",".join(f"{s['latitude']:.4f}" for s in stations)
    lons = ",".join(f"{s['longitude']:.4f}" for s in stations)

    params = {
        "latitude": lats,
        "longitude": lons,
        "current": "temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m,weather_code",
        "hourly": "precipitation,soil_moisture_0_to_1cm,soil_moisture_1_to_3cm,soil_moisture_3_to_9cm,soil_moisture_9_to_27cm",
        "past_days": 3,
        "forecast_days": 1,
        "timezone": "UTC",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(OPEN_METEO_FORECAST_URL, params=params)
            resp.raise_for_status()
            raw = resp.json()
    except Exception as exc:
        return {
            "status": "UNAVAILABLE",
            "source": "Open-Meteo Forecast API",
            "endpoint": OPEN_METEO_FORECAST_URL,
            "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
            "error": str(exc),
            "station_count": 0,
            "stations": [],
            "operational_warning_eligible": False,
        }

    # Open-Meteo returns a JSON list for multi-coordinate requests, or dict for 1 coordinate
    entries = raw if isinstance(raw, list) else [raw]
    out_stations: List[Dict[str, Any]] = []
    now_iso_hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")

    for stn, entry in zip(stations, entries):
        cur = entry.get("current") or {}
        hourly = entry.get("hourly") or {}
        times = hourly.get("time") or []
        precip = hourly.get("precipitation") or []
        sm_0_1 = hourly.get("soil_moisture_0_to_1cm") or []
        sm_1_3 = hourly.get("soil_moisture_1_to_3cm") or []
        sm_3_9 = hourly.get("soil_moisture_3_to_9cm") or []
        sm_9_27 = hourly.get("soil_moisture_9_to_27cm") or []

        # Locate current UTC hour index in hourly array
        cur_idx = len(times) - 24 if len(times) >= 24 else len(times)
        for idx, t in enumerate(times):
            if t >= now_iso_hour:
                cur_idx = idx
                break

        rain_past_24h = _safe_sum(precip[max(0, cur_idx - 24) : cur_idx])
        rain_past_72h = _safe_sum(precip[max(0, cur_idx - 72) : cur_idx])
        rain_forecast_24h = _safe_sum(precip[cur_idx : cur_idx + 24])

        # Build compact 72h past slice ending at current hour
        start_72 = max(0, cur_idx - 72)
        hourly_72h = [
            {
                "time": times[i],
                "precipitation_mm": precip[i] if i < len(precip) else None,
                "soil_moisture_0_1cm": sm_0_1[i] if i < len(sm_0_1) else None,
                "soil_moisture_3_9cm": sm_3_9[i] if i < len(sm_3_9) else None,
                "soil_moisture_9_27cm": sm_9_27[i] if i < len(sm_9_27) else None,
            }
            for i in range(start_72, min(len(times), cur_idx))
        ]

        latest_sm_idx = max(0, min(cur_idx - 1, len(sm_0_1) - 1)) if sm_0_1 else None

        out_stations.append({
            **stn,
            "elevation_m": entry.get("elevation"),
            "current_time_utc": cur.get("time"),
            "current_temperature_c": cur.get("temperature_2m"),
            "current_humidity_pct": cur.get("relative_humidity_2m"),
            "current_precip_mm": cur.get("precipitation"),
            "current_wind_kmh": cur.get("wind_speed_10m"),
            "weather_code": cur.get("weather_code"),
            "rain_past_24h_mm": rain_past_24h,
            "rain_past_72h_mm": rain_past_72h,
            "rain_forecast_24h_mm": rain_forecast_24h,
            "soil_moisture_0_1cm": sm_0_1[latest_sm_idx] if latest_sm_idx is not None else None,
            "soil_moisture_1_3cm": sm_1_3[latest_sm_idx] if (latest_sm_idx is not None and latest_sm_idx < len(sm_1_3)) else None,
            "soil_moisture_3_9cm": sm_3_9[latest_sm_idx] if (latest_sm_idx is not None and latest_sm_idx < len(sm_3_9)) else None,
            "soil_moisture_9_27cm": sm_9_27[latest_sm_idx] if (latest_sm_idx is not None and latest_sm_idx < len(sm_9_27)) else None,
            "hourly_72h": hourly_72h,
        })

    payload = {
        "status": "LIVE",
        "source": "Open-Meteo Forecast API (batched)",
        "endpoint": OPEN_METEO_FORECAST_URL,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "station_count": len(out_stations),
        "stations": out_stations,
        "cache_status": "MISS",
        "cache_age_seconds": 0,
        "operational_warning_eligible": False,
        "note": "Model-derived numerical weather forecast & soil moisture (not physical rain-gauge observations).",
    }
    _WEATHER_CACHE["fetched_at"] = now
    _WEATHER_CACHE["payload"] = payload
    return payload
