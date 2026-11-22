"""Leakage-safe splits: year-based holdout and spatial-block grouping."""
from __future__ import annotations

import numpy as np


def year_split(years: np.ndarray, train: range, val: list[int], test: list[int]):
    years = np.asarray(years)
    tr = np.isin(years, list(train))
    va = np.isin(years, val)
    te = np.isin(years, test)
    if (tr & va).any() or (tr & te).any() or (va & te).any():
        raise ValueError("year splits overlap")
    return tr, va, te


def block_ids(lat: np.ndarray, lon: np.ndarray, size_deg: float = 0.5) -> np.ndarray:
    la = np.floor(np.asarray(lat, dtype=float) / size_deg).astype(int)
    lo = np.floor(np.asarray(lon, dtype=float) / size_deg).astype(int)
    return np.array([f"{a}_{b}" for a, b in zip(la, lo)])


def group_holdout(groups: np.ndarray, test_fraction: float = 0.2, seed: int = 42):
    """Whole groups go to either side, so no block is shared by train and test."""
    groups = np.asarray(groups)
    uniq = np.array(sorted(set(groups.tolist())))
    rng = np.random.default_rng(seed)
    rng.shuffle(uniq)
    n_test = max(1, int(round(len(uniq) * test_fraction)))
    test_groups = set(uniq[:n_test].tolist())
    te = np.array([g in test_groups for g in groups])
    return ~te, te
