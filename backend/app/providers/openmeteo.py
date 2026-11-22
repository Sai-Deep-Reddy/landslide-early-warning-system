"""Open-Meteo forecast provider (rainfall + modelled soil moisture). RESEARCH SCREENING ONLY.

- Free non-commercial use needs no key. A commercial key, if you have one, is read ONLY from the
  OPEN_METEO_API_KEY environment variable and is never stored, logged or returned.
- Values are numerical-weather-model output (forecast and archived forecast), NOT gauge observations.
- Fail-closed: any missing/null precipitation hour, wrong units or non-contiguous time axis raises
  ProviderError. Nothing is filled or interpolated.
- Soil moisture is volumetric water content (m3/m3) from the weather model. It is context only: without
  soil porosity it cannot be converted into a degree of saturation, so it never sets the physics
  'near saturated' flag.
"""
from __future__ import annotations

import math
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

FREE_URL = "https://api.open-meteo.com/v1/forecast"
COMMERCIAL_URL = "https://customer-api.open-meteo.com/v1/forecast"
SOIL_LAYERS = ("soil_moisture_0_to_1cm", "soil_moisture_1_to_3cm", "soil_moisture_3_to_9cm",
               "soil_moisture_9_to_27cm", "soil_moisture_27_to_81cm")
MAX_PAST_DAYS, MAX_FORECAST_DAYS = 92, 16
HOUR_S = 3600.0


class ProviderError(RuntimeError):
    pass


def _requests_get(url: str, params: dict, timeout: float = 20.0) -> dict:
    import requests
    try:
        r = requests.get(url, params=params, timeout=timeout)
    except Exception as e:  # network down, DNS, timeout
        raise ProviderError(f"Open-Meteo request failed: {type(e).__name__}") from None
    try:
        body = r.json()
    except Exception:
        raise ProviderError(f"Open-Meteo returned non-JSON (HTTP {r.status_code})") from None
    if r.status_code != 200 or (isinstance(body, dict) and body.get("error")):
        reason = body.get("reason") if isinstance(body, dict) else None
        raise ProviderError(f"Open-Meteo error HTTP {r.status_code}: {reason}")
    return body


HTTP_GET: Callable[[str, dict], dict] = _requests_get  # tests replace this; production uses requests


def fetch_hourly(lat: float, lon: float, past_days: int = 30, forecast_days: int = 3) -> dict[str, Any]:
    if not (isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and math.isfinite(lat) and math.isfinite(lon)):
        raise ProviderError("latitude/longitude must be finite numbers")
    if not (0 <= past_days <= MAX_PAST_DAYS and 1 <= forecast_days <= MAX_FORECAST_DAYS):
        raise ProviderError("past_days/forecast_days out of range")
    key = os.environ.get("OPEN_METEO_API_KEY")
    params = {"latitude": lat, "longitude": lon, "timezone": "GMT", "past_days": past_days,
              "forecast_days": forecast_days, "hourly": ",".join(("precipitation",) + SOIL_LAYERS)}
    if key:
        params["apikey"] = key
    url = COMMERCIAL_URL if key else FREE_URL
    body = HTTP_GET(url, params)
    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        hourly, units = body["hourly"], body["hourly_units"]
        times, prec = hourly["time"], hourly["precipitation"]
    except Exception:
        raise ProviderError("Open-Meteo response missing hourly precipitation") from None
    if units.get("precipitation") != "mm":
        raise ProviderError(f"unexpected precipitation unit {units.get('precipitation')!r}")
    n_expected = (past_days + forecast_days) * 24
    if len(times) != n_expected or len(prec) != n_expected:
        raise ProviderError(f"expected {n_expected} hourly values, got {len(times)}/{len(prec)}")
    ts = [datetime.fromisoformat(t) for t in times]
    if any((b - a) != timedelta(hours=1) for a, b in zip(ts, ts[1:])):
        raise ProviderError("time axis is not contiguous hourly")
    bad = [i for i, v in enumerate(prec) if v is None or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0]
    if bad:
        raise ProviderError(f"{len(bad)} missing/invalid precipitation hour(s); series not used, nothing filled")
    soil = {}
    for layer in SOIL_LAYERS:
        vals = hourly.get(layer)
        if vals is not None and units.get(layer) == "m³/m³" and len(vals) == n_expected:
            soil[layer] = vals
    return {
        "times": times, "precipitation_mm": [float(v) for v in prec], "soil_moisture_m3_m3": soil,
        "provenance": {
            "source": "Open-Meteo weather forecast API (https://open-meteo.com)",
            "data_kind": "numerical weather model output (forecast + archived forecast); NOT gauge observations",
            "licence_note": "free for non-commercial use; attribution to Open-Meteo required; commercial use needs a key",
            "used_commercial_key": bool(key), "retrieved_utc": retrieved,
            "grid_cell": {"latitude": body.get("latitude"), "longitude": body.get("longitude"),
                          "elevation_m": body.get("elevation")},
            "requested": {"latitude": lat, "longitude": lon, "past_days": past_days, "forecast_days": forecast_days},
        },
    }


def to_pulses(precipitation_mm: list[float]) -> tuple[list[tuple[float, float, float]], float]:
    """Hourly 'preceding hour sum' (mm) -> [(start_s, end_s, m/s)] with t=0 at the start of the first hour."""
    pulses = [(k * HOUR_S, (k + 1) * HOUR_S, mm / 1000.0 / HOUR_S) for k, mm in enumerate(precipitation_mm)]
    return pulses, len(precipitation_mm) * HOUR_S


def rain_summary(precipitation_mm: list[float], forecast_days: int) -> dict[str, float]:
    tail = precipitation_mm[-forecast_days * 24:]
    return {"window_total_mm": round(sum(precipitation_mm), 2), "window_hours": len(precipitation_mm),
            "last_forecast_days_total_mm": round(sum(tail), 2), "max_hourly_mm": round(max(precipitation_mm), 2)}
