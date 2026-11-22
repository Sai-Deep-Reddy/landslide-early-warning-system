"""Explicit equation selection and recorded citation handling.

These helpers do not change equations or grant warning eligibility.
"""

from typing import Dict, Mapping, Tuple


# Alias keys are exact strings, not substrings or fuzzy patterns. A generic
# location maps to every intended ID, so ambiguity is explicitly rejected.
THRESHOLD_ALIASES: Dict[str, Tuple[str, ...]] = {
    "gangtok": ("monga2026_gangtok_at_site", "harilal2019_gangtok_local"),
    "kalimpong": ("monga2026_kalimpong_at_site", "dikshit2018_kalimpong"),
    "regional": ("monga2026_neh_regional", "harilal2019_sikkim_regional"),
    "neh": ("monga2026_neh_regional",),
}

CITATION_VERIFICATION_STATUS = "REGISTRY_PROVIDED_NOT_INDEPENDENTLY_VERIFIED"


class UnknownThresholdId(ValueError):
    """The supplied exact ID or alias is not registered."""


class AmbiguousThresholdAlias(ValueError):
    """An alias names more than one candidate and needs an exact ID."""


def resolve_threshold_id(identifier: str, monitor, aliases: Mapping[str, Tuple[str, ...]] = None) -> str:
    """Resolve an exact registered ID first, then an explicitly declared alias."""
    if monitor.get_threshold(identifier) is not None:
        return identifier
    if aliases is None:
        aliases = THRESHOLD_ALIASES
    targets = aliases.get(identifier)
    if not targets:
        raise UnknownThresholdId(f"Unknown threshold equation ID or alias: {identifier!r}.")
    if len(targets) != 1:
        raise AmbiguousThresholdAlias(
            f"Ambiguous threshold alias {identifier!r}; use an exact registered equation ID."
        )
    target = targets[0]
    if monitor.get_threshold(target) is None:
        raise UnknownThresholdId(f"Threshold alias {identifier!r} targets an unregistered equation.")
    return target


def intensity_to_mm_per_hour(value: float, native_unit: str) -> float:
    """Convert a registry equation's native intensity to the API's mm/hour unit."""
    if native_unit == "mm/h":
        return value
    if native_unit == "mm/day":
        return value / 24.0
    raise ValueError(f"Unsupported native threshold intensity unit: {native_unit!r}.")


def recorded_citation(threshold) -> tuple:
    """Return the unmodified registry citation and DOI, or None when absent."""
    provenance = getattr(threshold, "provenance", None) or {}
    return provenance.get("citation"), provenance.get("doi")
