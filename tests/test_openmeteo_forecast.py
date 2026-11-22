"""Offline provider-contract regressions. Fixtures are not real weather observations."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.services.ingestion.openmeteo_forecast import OpenMeteoForecastProvider


REFERENCE = datetime(2025, 6, 1, 12, 30, tzinfo=timezone.utc)
ANCHOR = REFERENCE.replace(hour=13, minute=0)


def payload():
    start = REFERENCE.replace(hour=0, minute=0)
    stamps = [int((start + timedelta(hours=i)).timestamp()) for i in range(190)]
    return {
        "latitude": 27.3, "longitude": 88.6,
        "hourly_units": {
            "time": "unixtime", "precipitation": "mm",
            "soil_moisture_0_to_7cm": "m\u00b3/m\u00b3",
            "soil_moisture_7_to_28cm": "m\u00b3/m\u00b3",
        },
        "hourly": {
            "time": stamps,
            "precipitation": [1000.0 if t <= ANCHOR.timestamp() else 1.0 for t in stamps],
            "soil_moisture_0_to_7cm": [0.4] * len(stamps),
            "soil_moisture_7_to_28cm": [0.6] * len(stamps),
        },
    }


class ForecastNormalisationTests(unittest.TestCase):
    def setUp(self):
        self.provider = OpenMeteoForecastProvider()

    def parse(self, data=None, reference=REFERENCE):
        return self.provider._normalise_forecast(payload() if data is None else data, reference)

    def test_midday_window_excludes_midnight_and_partial_hour(self):
        result = self.parse()
        for key, expected in (("6h", 6), ("24h", 24), ("48h", 48), ("72h", 72), ("7d", 168)):
            self.assertEqual(result[f"rain_{key}_mm"], expected)
        self.assertEqual(result["forecast_window_start"], ANCHOR.isoformat())
        self.assertEqual(result["forecast_window_ends"]["24h"], (ANCHOR + timedelta(hours=24)).isoformat())
        self.assertEqual(result["peak_hourly_mm"], 1.0)
        self.assertEqual(result["soil_0_28cm"], 0.55)
        self.assertEqual(result["soil_valid_at"], ANCHOR.isoformat())
        self.assertEqual(result["forecast_data_quality"], "COMPLETE")
        self.assertFalse(result["is_observed_rainfall"])
        self.assertFalse(result["operational_warning_eligible"])

    def test_exact_hour_includes_next_complete_accumulation(self):
        result = self.parse(reference=ANCHOR)
        self.assertEqual(result["forecast_window_start"], ANCHOR.isoformat())
        self.assertEqual(result["rain_6h_mm"], 6.0)

    def test_zero_remains_zero_not_missing(self):
        data = payload()
        data["hourly"]["precipitation"] = [0.0] * 190
        self.assertEqual(self.parse(data)["rain_7d_mm"], 0.0)

    def test_null_rain_does_not_zero_fill(self):
        data = payload()
        data["hourly"]["precipitation"][14] = None
        result = self.parse(data)
        self.assertIsNone(result["rain_6h_mm"])
        self.assertIsNone(result["peak_hourly_mm"])
        self.assertEqual(result["forecast_data_quality"], "INCOMPLETE")

    def test_short_horizon_does_not_shorten_requested_windows(self):
        data = payload()
        for key in data["hourly"]:
            data["hourly"][key] = data["hourly"][key][:40]
        result = self.parse(data)
        self.assertEqual(result["rain_24h_mm"], 24.0)
        self.assertIsNone(result["rain_48h_mm"])
        self.assertIsNone(result["rain_7d_mm"])

    def test_wrong_units_are_rejected(self):
        for key, unit in (("precipitation", "inch"), ("time", "iso8601"), ("soil_moisture_0_to_7cm", "%")):
            with self.subTest(key=key):
                data = payload()
                data["hourly_units"][key] = unit
                with self.assertRaises(ValueError):
                    self.parse(data)

    def test_bad_timestamps_are_rejected(self):
        for mode in ("duplicate", "gap", "reversed", "fractional", "null", "bool"):
            with self.subTest(mode=mode):
                data = payload()
                values = data["hourly"]["time"]
                if mode == "duplicate": values[15] = values[14]
                elif mode == "gap": values[15] += 3600
                elif mode == "reversed": values.reverse()
                elif mode == "fractional": values[15] += 0.5
                elif mode == "null": values[15] = None
                else: values[15] = True
                with self.assertRaises(ValueError): self.parse(data)

    def test_invalid_rain_values_are_rejected(self):
        for value in (float("nan"), float("inf"), -1, True, "1"):
            with self.subTest(value=value):
                data = payload()
                data["hourly"]["precipitation"][14] = value
                with self.assertRaises(ValueError): self.parse(data)

    def test_misaligned_arrays_and_error_payload_are_rejected(self):
        for data in ({"error": True}, {}, [], payload()):
            if isinstance(data, dict) and "hourly" in data:
                data["hourly"]["precipitation"].pop()
            with self.assertRaises(ValueError): self.parse(data)

    def test_optional_soil_is_unavailable_not_fabricated(self):
        data = payload()
        data["hourly"].pop("soil_moisture_0_to_7cm")
        self.assertIsNone(self.parse(data)["soil_0_28cm"])
        data = payload()
        data["hourly"]["soil_moisture_0_to_7cm"][13] = None
        self.assertIsNone(self.parse(data)["soil_0_28cm"])
        data["hourly"]["soil_moisture_7_to_28cm"][13] = 1.1
        with self.assertRaises(ValueError): self.parse(data)

    def test_timezone_aware_reference_required(self):
        with self.assertRaises(ValueError): self.parse(reference=REFERENCE.replace(tzinfo=None))
        offset = REFERENCE.astimezone(timezone(timedelta(hours=5, minutes=30)))
        self.assertEqual(self.parse(reference=offset)["rain_24h_mm"], 24.0)


class ForecastHTTPContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_request_builder_and_parser_with_mock_transport(self):
        calls = []
        def handler(request):
            calls.append(request)
            self.assertEqual(request.url.params["timezone"], "GMT")
            self.assertEqual(request.url.params["timeformat"], "unixtime")
            self.assertEqual(request.url.params["precipitation_unit"], "mm")
            self.assertEqual(request.url.params["forecast_hours"], "170")
            self.assertEqual(request.url.params["models"], "ecmwf_ifs025")
            return httpx.Response(200, json=payload())
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("app.services.ingestion.openmeteo_forecast.datetime", wraps=datetime) as clock:
                clock.now.return_value = REFERENCE
                result = await OpenMeteoForecastProvider().fetch_forecast(27.3389, 88.6065, client=client)
            self.assertFalse(client.is_closed)
            self.assertEqual(result["rain_7d_mm"], 168.0)
        self.assertEqual(len(calls), 1)

    async def test_api_errors_propagate(self):
        def handler(request): return httpx.Response(400, json={"error": True, "reason": "invalid request"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with self.assertRaises(httpx.HTTPStatusError):
                await OpenMeteoForecastProvider().fetch_forecast(27.3, 88.6, client=client)

    async def test_bad_requests_fail_before_network(self):
        provider = OpenMeteoForecastProvider()
        for kwargs in ({"latitude": float("nan"), "longitude": 88.6},
                       {"latitude": 91.0, "longitude": 88.6},
                       {"latitude": 27.3, "longitude": 88.6, "forecast_days": True},
                       {"latitude": 27.3, "longitude": 88.6, "forecast_days": 8}):
            with self.assertRaises(ValueError): await provider.fetch_forecast(**kwargs)


if __name__ == "__main__":
    unittest.main()
