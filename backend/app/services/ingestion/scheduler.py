"""Ingestion Scheduler & Provider Registry
Manages automated polling architecture, provider status inspections, and ingestion run audits.
Milestone 8 - Live Ingestion Scan and Alert Persistence across Northeast India.
Zero Synthetic Inputs: Missing data remains null; no fabricated rainfall or terrain.
Geographically grounded threshold resolution: returns NO_APPLICABLE_THRESHOLD outside valid corridors.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from app.config import settings
from datetime import datetime, timezone
import httpx

from app.services.ingestion.base_provider import BaseRainfallProvider
from app.services.ingestion.imd_historical import HistoricalIMDProvider
from app.services.ingestion.openmeteo_forecast import OpenMeteoForecastProvider
from app.services.ingestion.live_telemetry import LiveTelemetryProvider
from app.db.repository import IngestionRunRepository, AuditRepository

logger = logging.getLogger("terrasentinel.ingestion")

# Primary monitoring stations across ALL 8 NER states + adjoining Kalimpong corridor
DEFAULT_MONITORING_STATIONS = [
    {
        "station_id": "STN_GANGTOK",
        "name": "Gangtok",
        "state": "Sikkim",
        "district": "East Sikkim",
        "latitude": 27.3389,
        "longitude": 88.6065,
    },
    {
        "station_id": "STN_MANGAN",
        "name": "Mangan",
        "state": "Sikkim",
        "district": "North Sikkim",
        "latitude": 27.5054,
        "longitude": 88.5334,
    },
    {
        "station_id": "STN_KALIMPONG",
        "name": "Kalimpong",
        "state": "West Bengal",
        "district": "Kalimpong",
        "latitude": 27.0667,
        "longitude": 88.4667,
    },
    {
        "station_id": "STN_GUWAHATI",
        "name": "Guwahati",
        "state": "Assam",
        "district": "Kamrup Metropolitan",
        "latitude": 26.1445,
        "longitude": 91.7362,
    },
    {
        "station_id": "STN_AGARTALA",
        "name": "Agartala",
        "state": "Tripura",
        "district": "West Tripura",
        "latitude": 23.8315,
        "longitude": 91.2868,
    },
    {
        "station_id": "STN_KOHIMA",
        "name": "Kohima",
        "state": "Nagaland",
        "district": "Kohima",
        "latitude": 25.6751,
        "longitude": 94.1086,
    },
    {
        "station_id": "STN_AIZAWL",
        "name": "Aizawl",
        "state": "Mizoram",
        "district": "Aizawl",
        "latitude": 23.7271,
        "longitude": 92.7176,
    },
    {
        "station_id": "STN_ITANAGAR",
        "name": "Itanagar",
        "state": "Arunachal Pradesh",
        "district": "Papum Pare",
        "latitude": 27.0844,
        "longitude": 93.6053,
    },
    {
        "station_id": "STN_SHILLONG",
        "name": "Shillong",
        "state": "Meghalaya",
        "district": "East Khasi Hills",
        "latitude": 25.5788,
        "longitude": 91.8933,
    },
    {
        "station_id": "STN_IMPHAL",
        "name": "Imphal",
        "state": "Manipur",
        "district": "Imphal West",
        "latitude": 24.8170,
        "longitude": 93.9368,
    },
]


class IngestionScheduler:
    def __init__(self):
        self.providers: Dict[str, BaseRainfallProvider] = {
            "IMD_HISTORICAL": HistoricalIMDProvider(),
            "OPEN_METEO_FORECAST": OpenMeteoForecastProvider(),
            "LIVE_TELEMETRY": LiveTelemetryProvider(),
        }
        self.is_monitoring_active: bool = False
        self.monitoring_stations = DEFAULT_MONITORING_STATIONS
        self._loop_task: Optional[asyncio.Task] = None

    def get_all_provider_statuses(self) -> List[Dict[str, Any]]:
        statuses = []
        for name, provider in self.providers.items():
            statuses.append(provider.get_status())
        return statuses

    def get_provider(self, name: str) -> Optional[BaseRainfallProvider]:
        return self.providers.get(name)

    async def trigger_historical_sync_audit(self) -> Dict[str, Any]:
        """Record the explicit unavailable state of the historical IMD integration."""
        provider = self.providers["IMD_HISTORICAL"]
        run_record = await IngestionRunRepository.log_run(
            provider_name=provider.provider_name,
            status="UNAVAILABLE",
            records_processed=0,
            source_resolution=provider.spatial_resolution,
            notes=(
                "Historical IMD integration is unavailable until raw-NetCDF extraction "
                "is implemented and verified; the derived training feature table is excluded."
            ),
        )
        return run_record

    async def _scan_single_station(
        self,
        stn: Dict[str, Any],
        open_meteo: OpenMeteoForecastProvider,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Optional[str]]:
        """Processes a single station scan with zero synthetic inputs."""
        lat = stn["latitude"]
        lon = stn["longitude"]
        name = stn["name"]
        state = stn["state"]
        district = stn.get("district", "Regional")

        async with sem:
            # 1. Fetch live forecast series
            try:
                forecast_data = await open_meteo.fetch_forecast(lat, lon, forecast_days=7, client=client)
            except Exception as e:
                logger.warning(f"Forecast fetch failed for {name} ({lat}, {lon}): {e}. Missing data kept null.")
                err_msg = f"{name}: {str(e)}"
                record = {
                    "station_id": stn.get("station_id", f"STN_{name.upper()}"),
                    "name": name,
                    "state": state,
                    "district": district,
                    "latitude": lat,
                    "longitude": lon,
                    "status": "PROVIDER_UNAVAILABLE",
                    "error": f"Forecast provider unavailable: {e}",
                    "rain_24h_mm": None,
                    "rain_72h_mm": None,
                    "slope_deg": None,
                    "elevation_m": None,
                    "risk_score": None,
                    "alert_level": "UNAVAILABLE",
                    "badge_color": "#6b7280",
                    "mode": "SKIPPED_PROVIDER_UNAVAILABLE",
                    "threshold_ratio": None,
                    "threshold_breached": False,
                    "threshold_status": "UNAVAILABLE",
                    "physics_fos": None,
                    "ml_probability": None,
                    "source": "OPEN_METEO_FAILED",
                }
                return record, None, err_msg

        # 2. Extract authentic Copernicus DEM terrain features
        slope_deg = None
        elevation_m = None
        try:
            from app.ml.research_scorer import terrain_features
            tf, _ = terrain_features(lat, lon)
            if tf:
                slope_deg = round(float(tf["slope_deg"]), 1)
                elevation_m = round(float(tf["elevation_m"]), 1)
        except Exception as e:
            logger.debug(f"DEM terrain lookup for {name}: {e}")

        # 3. Resolve and evaluate empirical threshold monitoring equations for research screening
        rain_24h = forecast_data.get("rain_24h_mm")
        rain_72h = forecast_data.get("rain_72h_mm")
        peak_1h = forecast_data.get("peak_hourly_mm")
        soil_0_28cm = forecast_data.get("soil_0_28cm")

        from app.services.threshold_monitor import threshold_monitor
        from app.services.threshold_contracts import intensity_to_mm_per_hour

        thresh_res = threshold_monitor.resolve_threshold_for_location(lat, lon, district)
        threshold_def = thresh_res[0] if isinstance(thresh_res, tuple) else thresh_res

        screening_ratio = None
        screening_breached = False
        screening_status = "BELOW_RESEARCH_THRESHOLD"
        badge_color = "#10b981"
        equation_id = None
        formula_repr = None
        crit_rainfall = None
        thresh_intensity = None

        if threshold_def is not None and rain_24h is not None:
            equation_id = threshold_def.threshold_id
            formula_repr = getattr(threshold_def, "formula_repr", "")
            # Guard against evaluating daily-fitted linear ED thresholds near their
            # negative-intercept boundary (e.g. D=24.1h gives E=4.08mm for NEH regional).
            is_linear_ed = getattr(threshold_def, "equation_type", "") == "ED_LINEAR"
            eval_d = 24.0
            if is_linear_ed and threshold_def.minimum_duration_hours >= 24.0:
                screening_status = "NOT_EVALUABLE_NEAR_DOMAIN_EDGE"
                badge_color = "#64748b"
                caine_crit_i = 14.82 * (24.0 ** (-0.39))
                if (rain_24h / 24.0) >= caine_crit_i:
                    screening_breached = True
                    screening_status = "GLOBAL_SCREENING_EXCEEDANCE"
                    badge_color = "#f59e0b"
            elif threshold_def.is_duration_in_domain(eval_d):
                nat_val, crit_rainfall = threshold_def.evaluate_threshold_value(eval_d)
                thresh_intensity = intensity_to_mm_per_hour(nat_val, threshold_def.native_intensity_unit)
                mean_intensity = rain_24h / 24.0
                screening_ratio = round(rain_24h / crit_rainfall, 3) if crit_rainfall > 0 else 0.0

                if screening_ratio >= 1.0:
                    screening_breached = True
                    screening_status = "RESEARCH_THRESHOLD_BREACHED"
                    badge_color = "#dc2626"
                else:
                    caine_crit_i = 14.82 * (24.0 ** (-0.39))
                    if mean_intensity >= caine_crit_i:
                        screening_breached = True
                        screening_status = "GLOBAL_SCREENING_EXCEEDANCE"
                        badge_color = "#f59e0b"
                    else:
                        screening_breached = False
                        screening_status = "BELOW_RESEARCH_THRESHOLD"
                        badge_color = "#10b981"
        elif rain_24h is not None:
            caine_def = threshold_monitor.get_threshold("caine1980_global_fallback")
            if caine_def:
                equation_id = "caine1980_global_fallback"
                formula_repr = "I = 14.82 * D^-0.39 (mm/h)"
                nat_val, crit_rainfall = caine_def.evaluate_threshold_value(24.0)
                thresh_intensity = nat_val
                mean_intensity = rain_24h / 24.0
                screening_ratio = round(mean_intensity / thresh_intensity, 3) if thresh_intensity > 0 else 0.0
                if screening_ratio >= 1.0:
                    screening_breached = True
                    screening_status = "GLOBAL_SCREENING_EXCEEDANCE"
                    badge_color = "#f59e0b"
                else:
                    screening_breached = False
                    screening_status = "BELOW_RESEARCH_THRESHOLD"
                    badge_color = "#10b981"
        else:
            screening_status = "INSUFFICIENT_DATA"
            badge_color = "#6b7280"

        threshold_screening = {
            "equation_id": equation_id,
            "equation_formula": formula_repr,
            "critical_rainfall_24h_mm": round(crit_rainfall, 2) if crit_rainfall else None,
            "critical_intensity_mm_h": round(thresh_intensity, 3) if thresh_intensity else None,
            "screening_ratio": screening_ratio,
            "screening_breached": screening_breached,
            "screening_status": screening_status,
            "badge_color": badge_color,
            "soil_0_28cm": soil_0_28cm,
            "slope_deg": slope_deg,
            "elevation_m": elevation_m,
            "governance": "RESEARCH_SCREENING_ONLY",
            "operational_warning_eligible": False,
        }

        record = {
            "station_id": stn.get("station_id", f"STN_{name.upper()}"),
            "name": name,
            "state": state,
            "district": district,
            "latitude": lat,
            "longitude": lon,
            "status": ("FORECAST_DATA_INCOMPLETE" if forecast_data.get("forecast_data_quality") == "INCOMPLETE"
                       else "FORECAST_SCREENING_ONLY"),
            "slope_deg": slope_deg,
            "elevation_m": elevation_m,
            "rain_24h_mm": rain_24h,
            "rain_72h_mm": rain_72h,
            "peak_hourly_mm": peak_1h,
            "soil_0_28cm": soil_0_28cm,
            "risk_score": None,
            "alert_level": "UNAVAILABLE",
            "badge_color": badge_color,
            "mode": "FORECAST_ONLY_NOT_THRESHOLD_OR_PHYSICS_EVALUABLE",
            "safety_floor_override": False,
            "threshold_ratio": screening_ratio,
            "threshold_breached": False,
            "threshold_status": "NOT_EVALUATED_FORECAST_NOT_OBSERVED",
            "threshold_screening": threshold_screening,
            "physics_fos": None,
            "ml_probability": None,
            "source": "OPEN_METEO_ECMWF_IFS_025_FORECAST",
            "retrieved_at": forecast_data.get("retrieved_at"),
            "forecast_window_start": forecast_data.get("forecast_window_start"),
            "forecast_window_ends": forecast_data.get("forecast_window_ends"),
            "forecast_data_quality": forecast_data.get("forecast_data_quality"),
            "data_category": "NUMERICAL_WEATHER_FORECAST",
            "is_observed_rainfall": False,
            "operational_warning_eligible": False,
            "missing_requirements": [
                "observed_rainfall_intervals_compatible_with_threshold",
                "forecast_bias_validation",
                "triggered_on_demand_spatial_inputs",
            ],
        }
        return record, None, None

    async def trigger_batch_forecast_scan(
        self, stations: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Runs a live batch numerical weather forecast scan across stations with bounded concurrency."""
        target_stations = stations or self.monitoring_stations
        open_meteo: OpenMeteoForecastProvider = self.providers["OPEN_METEO_FORECAST"]

        station_results = []
        alerts_generated = []
        errors = []

        scan_start = datetime.now(timezone.utc).isoformat()
        sem = asyncio.Semaphore(3)

        async with httpx.AsyncClient(timeout=15.0) as client:
            tasks = [
                self._scan_single_station(stn, open_meteo, client, sem)
                for stn in target_stations
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        for res in results:
            if isinstance(res, Exception):
                errors.append(str(res))
            else:
                rec, alert, err = res
                station_results.append(rec)
                if alert:
                    alerts_generated.append(alert)
                if err:
                    errors.append(err)

        run_record = await IngestionRunRepository.log_run(
            provider_name=open_meteo.provider_name,
            status="SUCCESS" if not errors else ("PARTIAL" if len(station_results) > len(errors) else "FAILED"),
            records_processed=len(station_results),
            source_resolution=open_meteo.spatial_resolution,
            notes=(
                f"Evaluated Open-Meteo forecasts and empirical thresholds across {len(station_results)} locations; "
                f"{len(alerts_generated)} research threshold breach alerts; "
                f"{len(errors)} retrieval errors."
            ),
        )
        await AuditRepository.record(
            action="INGESTION_BATCH_SCAN",
            actor="scheduler",
            detail=(
                f"Run {run_record['run_id']}: {len(station_results)} locations evaluated; "
                f"{len(alerts_generated)} threshold breaches; operational warnings disabled."
            ),
        )

        from app.db.forecast_repository import ForecastSnapshotRepository
        completed_at = datetime.now(timezone.utc).isoformat()
        await ForecastSnapshotRepository.save(run_record["run_id"], completed_at, station_results)
        return {
            "run_id": run_record["run_id"],
            "scan_started_at": scan_start,
            "scan_completed_at": completed_at,
            "status": run_record["status"],
            "stations_scanned": len(station_results),
            "alerts_generated": len(alerts_generated),
            "station_assessments": station_results,
            "errors": errors,
            "governance_notice": (
                "RESEARCH ONLY: Forecast screening is not observed-rainfall threshold "
                "evaluation, a risk assessment, an advisory draft, or a public warning."
            ),
        }

    async def start_monitoring_loop(self, interval_seconds: Optional[int] = None) -> None:
        """Lifecycle-managed forecast polling; not observed-rainfall monitoring."""
        interval_seconds = settings.MONITORING_INTERVAL_SECONDS if interval_seconds is None else interval_seconds
        if not isinstance(interval_seconds, int) or interval_seconds < 60:
            raise ValueError("Polling interval must be an integer of at least 60 seconds")
        self.is_monitoring_active = True
        logger.info(f"Automated ingestion monitoring loop started (interval: {interval_seconds}s).")
        try:
            while True:
                try:
                    logger.info("Executing scheduled batch forecast scan...")
                    await self.trigger_batch_forecast_scan()
                except Exception as e:
                    logger.error(f"Scheduled batch forecast scan error: {e}")
                await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            logger.info("Automated ingestion monitoring loop cancelled.")
        finally:
            self.is_monitoring_active = False

    async def stop_monitoring_loop(self, task: Optional[asyncio.Task] = None) -> None:
        """Gracefully stop background monitoring loop."""
        target = task or self._loop_task
        if target and not target.done():
            target.cancel()
            try:
                await target
            except (asyncio.CancelledError, Exception):
                pass
        self.is_monitoring_active = False

    def scheduler_summary(self) -> Dict[str, Any]:
        return {
            "monitoring_loop_active": self.is_monitoring_active,
            "monitoring_stations_count": len(self.monitoring_stations),
            "automated_polling_interval_seconds": settings.MONITORING_INTERVAL_SECONDS,
            "forecast_polling_enabled": settings.ENABLE_FORECAST_POLLING,
            "observation_monitoring_active": False,
            "live_telemetry_status": "NOT_CONFIGURED",
            "active_providers_count": sum(1 for p in self.providers.values() if p.is_configured()),
            "total_registered_providers": len(self.providers),
            "governance_notice": "Forecast polling is separate from observed-rainfall monitoring. No live observation adapter is configured. Operational warning eligibility is FALSE.",
        }


ingestion_scheduler = IngestionScheduler()
