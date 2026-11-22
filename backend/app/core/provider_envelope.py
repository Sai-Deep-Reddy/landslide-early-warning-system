"""Normalized provider envelope, per the blueprint's provider adapter contract.

Every adapter returns this shape. Fields the source does not supply stay None;
nothing is filled in. Forecast values must carry valid_from / valid_to and must
never be mixed with observed values.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from .data_quality import DataQualityState, QualityStatus

OBSERVATION_TYPES = {"observed", "historical_gridded", "forecast", "modelled", "event"}


def _utc_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        raise ValueError("Datetimes must be timezone-aware (UTC)")
    return value.astimezone(timezone.utc).isoformat()


@dataclass
class ProviderEnvelope:
    provider_id: str
    source_record_id: str | None
    observation_type: str
    location_id: str | None
    latitude: float | None
    longitude: float | None
    geometry: Any | None
    crs: str | None
    observed_at: datetime | None
    received_at: datetime
    valid_from: datetime | None
    valid_to: datetime | None
    units: str | None
    value: Any | None
    temporal_resolution: str | None
    spatial_resolution: str | None
    quality: QualityStatus
    quality_flags: list[str] = field(default_factory=list)
    licence_access_class: str | None = None
    raw_payload_reference: str | None = None
    adapter_version: str = "0.1.0"

    def __post_init__(self) -> None:
        if self.observation_type not in OBSERVATION_TYPES:
            raise ValueError(f"Unknown observation_type: {self.observation_type}")
        if self.observation_type == "forecast" and (self.valid_from is None or self.valid_to is None):
            raise ValueError("Forecast envelopes require valid_from and valid_to")
        if self.quality.state == DataQualityState.AVAILABLE and self.value is None:
            raise ValueError("AVAILABLE status requires a value; use MISSING instead")
        if self.quality.state != DataQualityState.AVAILABLE and self.value is not None:
            raise ValueError("A non-AVAILABLE status must not carry a value")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must both be set or both be None")

    def to_dict(self) -> dict:
        d = asdict(self)
        for key in ("observed_at", "received_at", "valid_from", "valid_to"):
            d[key] = _utc_iso(getattr(self, key))
        d["quality"] = self.quality.to_dict()
        return d
