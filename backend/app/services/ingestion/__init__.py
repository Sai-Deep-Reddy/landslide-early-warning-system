"""Data Ingestion Package."""
from app.services.ingestion.base_provider import BaseRainfallProvider
from app.services.ingestion.imd_historical import HistoricalIMDProvider
from app.services.ingestion.openmeteo_forecast import OpenMeteoForecastProvider
from app.services.ingestion.live_telemetry import LiveTelemetryProvider
from app.services.ingestion.scheduler import ingestion_scheduler, IngestionScheduler

__all__ = [
    "BaseRainfallProvider",
    "HistoricalIMDProvider",
    "OpenMeteoForecastProvider",
    "LiveTelemetryProvider",
    "ingestion_scheduler",
    "IngestionScheduler",
]
