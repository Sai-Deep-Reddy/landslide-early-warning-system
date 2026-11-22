"""Base Rainfall Data Provider Interface
Extensible contract for historical observations, numerical weather predictions, and live telemetry feeds.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import datetime


class BaseRainfallProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique identifier of the provider."""
        pass

    @property
    @abstractmethod
    def category(self) -> str:
        """Category: 'HISTORICAL_OBSERVATIONS', 'NUMERICAL_WEATHER_FORECAST', or 'LIVE_TELEMETRY'."""
        pass

    @property
    @abstractmethod
    def spatial_resolution(self) -> str:
        """e.g. '0.25 degree (~25 km)' or 'point_station'."""
        pass

    @abstractmethod
    def is_configured(self) -> bool:
        """Returns True if the provider credentials/local sources are available and ready."""
        pass

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Returns a structured status dict disclosing provenance, freshness, and limitations."""
        pass

    @abstractmethod
    def fetch_observations(
        self,
        latitude: float,
        longitude: float,
        lookback_days: int = 15,
    ) -> Dict[str, Any]:
        """Fetch precipitation observations or forecast time series for coordinates."""
        pass
