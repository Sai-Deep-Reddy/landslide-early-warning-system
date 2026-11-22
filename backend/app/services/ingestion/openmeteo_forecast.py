"""Open-Meteo Numerical Weather Prediction Forecast Provider
ECMWF IFS 0.25° forecast data feed with CC BY 4.0 attribution.
Authentic multi-window precipitation and ECMWF soil moisture extraction without synthetic multipliers.
"""

from typing import Dict, Any, Optional
import httpx
import math
from datetime import datetime, timezone
from app.services.ingestion.base_provider import BaseRainfallProvider


class OpenMeteoForecastProvider(BaseRainfallProvider):
    FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
    MODEL = "ecmwf_ifs025"

    @property
    def provider_name(self) -> str:
        return "OPEN_METEO_ECMWF_IFS_025"

    @property
    def category(self) -> str:
        return "NUMERICAL_WEATHER_FORECAST"

    @property
    def spatial_resolution(self) -> str:
        return "0.25 degree (~25 km)"

    def is_configured(self) -> bool:
        return True  # Open API for non-commercial research with attribution

    def get_status(self) -> Dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "category": self.category,
            "status": "AVAILABLE",
            "source_resolution": self.spatial_resolution,
            "freshness": "Configured forecast feed; successful retrieval is checked per poll, not by this status.",
            "citation_or_doc": "European Centre for Medium-Range Weather Forecasts (ECMWF) via Open-Meteo API",
            "documentation_url": "https://open-meteo.com/en/docs/ecmwf-api",
            "details": (
                "Numerical weather prediction model outputs. Forecast intervals are hourly. "
                "Forecast quantities, not observed telemetry. API hourly values may be interpolated from coarser native model steps. "
                "AVAILABLE means configured, not verified live connectivity. License CC BY 4.0; service usage terms apply."
            ),
        }

    async def fetch_forecast(
        self,
        latitude: float,
        longitude: float,
        forecast_days: int = 7,
        client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Fetch real-time numerical forecast series from Open-Meteo with authentic precipitation and soil moisture."""
        if (isinstance(forecast_days, bool) or not isinstance(forecast_days, int)
                or not 1 <= forecast_days <= 7):
            raise ValueError("forecast_days must be an integer from 1 to 7.")
        if (isinstance(latitude, bool) or isinstance(longitude, bool)
                or not math.isfinite(latitude) or not math.isfinite(longitude)
                or not -90 <= latitude <= 90 or not -180 <= longitude <= 180):
            raise ValueError("Forecast coordinates must be finite WGS84 latitude/longitude.")
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": "precipitation,soil_moisture_0_to_7cm,soil_moisture_7_to_28cm",
            # Extra boundary hours accommodate the current partial hour and
            # preceding-hour accumulation timestamps without shortening a window.
            "forecast_hours": forecast_days * 24 + 2,
            "models": self.MODEL,
            "timezone": "GMT",
            "timeformat": "unixtime",
            "precipitation_unit": "mm",
        }
        close_client = False
        if client is None:
            client = httpx.AsyncClient(timeout=15.0)
            close_client = True
        try:
            resp = await client.get(self.FORECAST_URL, params=params)
            resp.raise_for_status()
            data = resp.json()

            return self._normalise_forecast(data, datetime.now(timezone.utc))
        finally:
            if close_client:
                await client.aclose()

    def _normalise_forecast(self, data: Dict[str, Any], reference_time: datetime) -> Dict[str, Any]:
        """Validate API data and total only complete future UTC accumulation hours.

        Precipitation stamped at t covers (t-1h, t]. Windows begin at the
        next whole UTC hour (or this hour at an exact boundary), never midnight
        or a partially elapsed hour. No missing value is replaced with zero.
        """
        if reference_time.tzinfo is None or reference_time.utcoffset() is None:
            raise ValueError("Forecast reference time must be timezone aware.")
        if not isinstance(data, dict) or data.get("error"):
            raise ValueError("Open-Meteo did not return a forecast object.")
        hourly = data.get("hourly")
        units = data.get("hourly_units")
        if not isinstance(hourly, dict) or not isinstance(units, dict):
            raise ValueError("Open-Meteo hourly data or units are missing.")
        if units.get("precipitation") != "mm" or units.get("time") != "unixtime":
            raise ValueError("Open-Meteo must return millimetres and UTC Unix timestamps.")
        times = hourly.get("time")
        rain = hourly.get("precipitation")
        if (not isinstance(times, list) or not times or not isinstance(rain, list)
                or len(times) != len(rain)):
            raise ValueError("Open-Meteo timestamps and precipitation must be nonempty aligned arrays.")

        def number(value, lower, upper=None):
            if value is None:
                return None
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value < lower
                    or (upper is not None and value > upper)):
                raise ValueError("Open-Meteo returned a non-finite, out-of-range or nonnumeric value.")
            return float(value)

        epochs = []
        for value in times:
            timestamp = number(value, 0)
            if timestamp is None or timestamp % 3600 != 0:
                raise ValueError("Open-Meteo timestamps must be whole UTC hours.")
            timestamp = int(timestamp)
            if epochs and timestamp - epochs[-1] != 3600:
                raise ValueError("Open-Meteo timestamps must be unique, increasing and hourly without gaps.")
            epochs.append(timestamp)
        precipitation = [number(value, 0) for value in rain]
        anchor = math.ceil(reference_time.timestamp() / 3600) * 3600
        lookup = dict(zip(epochs, precipitation))

        def iso(epoch):
            return datetime.fromtimestamp(epoch, timezone.utc).isoformat()

        def window(hours):
            values = [lookup.get(anchor + step * 3600) for step in range(1, hours + 1)]
            return round(sum(values), 2) if all(v is not None for v in values) else None

        totals = {f"rain_{label}_mm": window(hours) for label, hours in (
            ("6h", 6), ("24h", 24), ("48h", 48), ("72h", 72), ("7d", 168)
        )}
        peak_values = [lookup.get(anchor + step * 3600) for step in range(1, 25)]
        peak = round(max(peak_values), 2) if all(v is not None for v in peak_values) else None
        soil_layers = []
        for key in ("soil_moisture_0_to_7cm", "soil_moisture_7_to_28cm"):
            values = hourly.get(key)
            if values is None:
                soil_layers.append(None)
                continue
            if (not isinstance(values, list) or len(values) != len(epochs)
                    or units.get(key) not in ("m3/m3", "m³/m³")):
                raise ValueError("Open-Meteo soil moisture arrays or units are invalid.")
            parsed = [number(value, 0, 1) for value in values]
            soil_layers.append(dict(zip(epochs, parsed)).get(anchor))
        soil = (round(0.25 * soil_layers[0] + 0.75 * soil_layers[1], 4)
                if all(value is not None for value in soil_layers) else None)
        return {
            "provider": self.provider_name,
            "model": self.MODEL,
            "latitude": data.get("latitude"),
            "longitude": data.get("longitude"),
            "elevation": data.get("elevation"),
            "generationtime_ms": data.get("generationtime_ms"),
            **totals,
            "peak_hourly_mm": peak,
            "soil_0_28cm": soil,
            "soil_valid_at": iso(anchor) if soil is not None else None,
            "hourly_time_series": [iso(t) for t in epochs],
            "hourly_precipitation": precipitation,
            "retrieved_at": reference_time.astimezone(timezone.utc).isoformat(),
            "forecast_window_start": iso(anchor),
            "forecast_window_ends": {label: iso(anchor + hours * 3600) for label, hours in (
                ("6h", 6), ("24h", 24), ("48h", 48), ("72h", 72), ("7d", 168)
            )},
            "window_policy": "COMPLETE_FUTURE_UTC_HOURS_PRECEDING_HOUR_SUM",
            "data_category": self.category,
            "is_observed_rainfall": False,
            "forecast_data_quality": "COMPLETE" if all(v is not None for v in totals.values()) else "INCOMPLETE",
            "operational_warning_eligible": False,
        }

    def fetch_observations(
        self,
        latitude: float,
        longitude: float,
        lookback_days: int = 15,
    ) -> Dict[str, Any]:
        raise NotImplementedError("Use fetch_forecast() for numerical weather prediction feeds.")
