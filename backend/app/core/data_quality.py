"""Data-quality states that travel from provider to API to map legend.

Source: TerraSentinel blueprint, 'DATA QUALITY STATES'.
Rules:
- A state is never upgraded silently. Missing or unverified data must say so.
- Anything that is not AVAILABLE must carry a reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DataQualityState(str, Enum):
    AVAILABLE = "AVAILABLE"
    PARTIALLY_AVAILABLE = "PARTIALLY_AVAILABLE"
    STALE = "STALE"
    MISSING = "MISSING"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    ACCESS_DENIED = "ACCESS_DENIED"
    INVALID = "INVALID"
    SOURCE_UNVERIFIED = "SOURCE_UNVERIFIED"


# States that may be shown as usable data. Everything else is shown as a
# limitation, never as a value.
USABLE_STATES = frozenset({DataQualityState.AVAILABLE})


@dataclass(frozen=True)
class QualityStatus:
    state: DataQualityState
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.state not in USABLE_STATES and not self.reason:
            raise ValueError(f"State {self.state.value} requires a reason")

    @property
    def is_usable(self) -> bool:
        return self.state in USABLE_STATES

    def to_dict(self) -> dict:
        return {"state": self.state.value, "reason": self.reason}


def status_for_missing(reason: str) -> QualityStatus:
    return QualityStatus(DataQualityState.MISSING, reason)


def status_for_unverified(reason: str) -> QualityStatus:
    return QualityStatus(DataQualityState.SOURCE_UNVERIFIED, reason)
