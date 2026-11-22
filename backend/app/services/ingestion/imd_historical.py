"""Historical IMD 0.25° Gridded Rainfall Data Provider
Provenance: Pai et al. (2014), Mausam, DOI: 10.54302/mausam.v65i1.851.
"""

from pathlib import Path
from typing import Dict, Any, Optional
import os
from app.config import settings
from app.services.ingestion.base_provider import BaseRainfallProvider


class HistoricalIMDProvider(BaseRainfallProvider):
    def __init__(self, features_csv_path: Optional[Path] = None):
        self.csv_path = features_csv_path or settings.IMD_GRIDDED_SOURCE_PATH
        # Check for optional authentic raw NetCDF archive
        raw_nc_env = os.getenv("IMD_NETCDF_PATH")
        self.netcdf_path = Path(raw_nc_env) if raw_nc_env else (settings.BASE_DIR / "backend" / "app" / "data" / "imd" / "rainfall_025.nc")

    @property
    def provider_name(self) -> str:
        return "IMD_GRIDDED_RAINFALL_DAILY_025DEG"

    @property
    def category(self) -> str:
        return "HISTORICAL_OBSERVATIONS"

    @property
    def spatial_resolution(self) -> str:
        return "0.25 degree (~25 km)"

    def is_configured(self) -> bool:
        """No historical source is ready until raw-NetCDF extraction is verified."""
        return False

    def get_status(self) -> Dict[str, Any]:
        has_netcdf = self.netcdf_path.exists()
        if has_netcdf:
            status = "RAW_ARCHIVE_PRESENT_EXTRACTION_UNIMPLEMENTED"
            file_size = self.netcdf_path.stat().st_size
            data_source = str(self.netcdf_path)
            note = (
                "Raw IMD archive is present, but its spatial/temporal extraction has not "
                "been implemented and verified. It is not available to the application."
            )
        else:
            status = "NOT_CONFIGURED"
            file_size = 0
            data_source = "None"
            note = (
                "Authentic IMD 0.25° NetCDF archive is not installed. The local "
                "feature table is an unvalidated derived training artifact and is not "
                "exposed as an IMD observation source."
            )

        return {
            "provider_name": self.provider_name,
            "category": self.category,
            "status": status,
            "source_resolution": self.spatial_resolution,
            "freshness": "Historical archive (1901-2022); not live telemetry",
            "citation_or_doc": "Pai et al. (2014), Mausam, 65(1):1-18. DOI: 10.54302/mausam.v65i1.851",
            "documentation_url": "https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html",
            "details": (
                "Historical daily gridded meteorological observations. "
                "Represents calendar daily aggregates (not 08:30 IST synoptic telemetry). "
                "Micro-topographical smoothing across steep Himalayan terrain is acknowledged."
            ),
            "file_size_bytes": file_size,
            "data_source": data_source,
            "configuration_note": note,
        }

    def fetch_observations(
        self,
        latitude: float,
        longitude: float,
        lookback_days: int = 15,
    ) -> Dict[str, Any]:
        """Query a configured raw IMD archive (not a derived feature table)."""
        if not self.is_configured():
            raise RuntimeError(
                "IMD historical observations are unavailable: configure IMD_NETCDF_PATH "
                "to an authenticated, documented raw archive."
            )

        raise RuntimeError(
            "Raw IMD NetCDF point extraction has not been implemented or verified; "
            "the service will not substitute the derived feature table."
        )
