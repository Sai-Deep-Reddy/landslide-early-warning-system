"""Live Telemetry Rainfall Provider Interface
Status: NOT_CONFIGURED
Discloses requirement for actual MoES/IMD AWS telemetry feeds or in-situ tipping-bucket rain gauges.
"""

from typing import Dict, Any
from app.config import settings
from app.services.ingestion.base_provider import BaseRainfallProvider


class LiveTelemetryProvider(BaseRainfallProvider):
    @property
    def provider_name(self) -> str:
        return "IMD_AWS_LIVE_TELEMETRY"

    @property
    def category(self) -> str:
        return "LIVE_TELEMETRY"

    @property
    def spatial_resolution(self) -> str:
        return "Point station gauge"

    def is_configured(self) -> bool:
        # An environment flag is not an implemented, authenticated observation adapter.
        # Remain unavailable until source contracts and calibration evidence exist.
        return False

    def get_status(self) -> Dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "category": self.category,
            "status": "NOT_CONFIGURED",
            "is_live_telemetry_active": False,
            "source_resolution": self.spatial_resolution,
            "freshness": "N/A (Stream inactive)",
            "citation_or_doc": "India Meteorological Department (IMD) / State Disaster Management Authority (SDMA) AWS Network",
            "details": (
                "Hardware telemetry and automatic weather station (AWS) live feeds are NOT configured. "
                "Operational connection requires bilateral MoES/IMD API access agreements, secure credentials, "
                "and verified sensor uptime. Fake live readings are strictly prohibited."
            ),
            "unmet_dependencies": [
                "IMD / MoES Live AWS Stream API Credentials",
                "Authenticated WebSocket / MQTT telemetry bridge",
                "Station hardware health monitoring and calibration log",
            ],
        }

    def fetch_observations(
        self,
        latitude: float,
        longitude: float,
        lookback_days: int = 15,
    ) -> Dict[str, Any]:
        raise RuntimeError(
            "Live telemetry provider is NOT_CONFIGURED. Hardware stream credentials are required."
        )
