"""Sentinel-1 InSAR data ingestion provider stub."""

from typing import Dict, Any
import os
from app.services.ingestion.base_provider import BaseRainfallProvider

class Sentinel1InSARProvider(BaseRainfallProvider):
    @property
    def provider_name(self) -> str:
        return "SENTINEL_1_INSAR"

    @property
    def category(self) -> str:
        return "REMOTE_SENSING"

    @property
    def spatial_resolution(self) -> str:
        return "10m"

    def is_configured(self) -> bool:
        return os.getenv("SENTINEL1_API_KEY") is not None

    def get_status(self) -> Dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "category": self.category,
            "status": "CONFIGURED" if self.is_configured() else "NOT_CONFIGURED",
            "source_resolution": self.spatial_resolution,
            "freshness": "N/A (Stream inactive)",
            "details": "Sentinel-1 InSAR provider. Requires SENTINEL1_API_KEY.",
        }

    def fetch_observations(self, latitude: float, longitude: float, lookback_days: int = 15) -> Dict[str, Any]:
        if not self.is_configured():
            raise RuntimeError("Sentinel-1 InSAR provider is NOT_CONFIGURED. Set SENTINEL1_API_KEY.")
        # Stub implementation
        return {}
