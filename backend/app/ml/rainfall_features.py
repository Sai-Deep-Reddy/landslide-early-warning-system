"""Rolling rainfall totals ending on a sample date.

Strict rule: if any day in a window is missing, that window total is NaN.
Nothing is filled or interpolated.
"""
from __future__ import annotations

import numpy as np

DEFAULT_WINDOWS = (1, 2, 3, 7, 14, 30)


def window_total(daily_mm: np.ndarray, end_idx: int, window: int) -> float:
    if window < 1:
        raise ValueError("window must be >= 1")
    start = end_idx - window + 1
    if start < 0 or end_idx >= len(daily_mm):
        return float("nan")
    seg = np.asarray(daily_mm[start:end_idx + 1], dtype=float)
    if np.isnan(seg).any():
        return float("nan")
    return float(seg.sum())


def features_for_sample(daily_mm: np.ndarray, end_idx: int,
                        windows: tuple[int, ...] = DEFAULT_WINDOWS) -> dict[str, float]:
    return {f"rain_{w}d_mm": window_total(daily_mm, end_idx, w) for w in windows}
