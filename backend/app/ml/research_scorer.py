"""Research-only ML scorer for one location and date.

RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING.

Fail-closed: if any required feature cannot be observed from the registered datasets
(IMD daily rainfall files, Copernicus GLO-30 DEM tiles) the result is NOT_EVALUABLE with the
reasons listed. Nothing is filled, defaulted or interpolated.
The score is relative to the training background sample; it is NOT a real-world probability.
"""
from __future__ import annotations

import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[3]  # terrasentinel-rebuild/
LABEL = "RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING"
WINDOWS = (1, 2, 3, 7, 14, 30)
RAIN_FEATURES = [f"rain_{k}_{w}d" for w in WINDOWS for k in ("sum", "max")]
FEATURES = RAIN_FEATURES + ["elevation_m", "slope_deg", "aspect_sin", "aspect_cos"]
STUDY_BBOX = (22.0, 87.9, 29.5, 97.5)  # min_lat, min_lon, max_lat, max_lon (training sample extent, padded)
DEFAULT_MODEL_DIR = os.environ.get("TERRASENTINEL_MODEL_DIR",
                                   "models/research_xgb_v4_coverage_matched/core_northeast")


def _result(status: str, reasons: list[str] | None = None, **kw: Any) -> dict[str, Any]:
    return {"status": status, "label": LABEL, "reasons": reasons or [], "operational_eligible": False,
            "research_only": True, **kw}


@lru_cache(maxsize=1)
def _load_rain(imd_dir: str):
    import pandas as pd
    import xarray as xr
    files = sorted(Path(imd_dir).glob("ind*_rfp25.nc"))
    if not files:
        return None
    chunks, dates_all, lat0, lon0 = [], [], None, None
    for f in files:
        year = int(re.search(r"ind(\d{4})", f.name).group(1))
        ds = xr.open_dataset(f)
        var = [v for v in ds.data_vars if v.upper() == "RAINFALL"] or list(ds.data_vars)
        da = ds[var[0]]
        td = next(d for d in da.dims if "time" in d.lower())
        yd = next(d for d in da.dims if "lat" in d.lower())
        xd = next(d for d in da.dims if "lon" in d.lower())
        da = da.transpose(td, yd, xd)
        lats, lons = np.asarray(ds[yd].values, float), np.asarray(ds[xd].values, float)
        if lat0 is None:
            lat0, lon0 = lats, lons
        elif not (np.allclose(lat0, lats) and np.allclose(lon0, lons)):
            raise RuntimeError(f"IMD grid mismatch in {f.name}")
        tv = ds[td].values
        idx = pd.DatetimeIndex(tv).normalize() if np.issubdtype(tv.dtype, np.datetime64) \
            else pd.date_range(f"{year}-01-01", periods=len(tv))
        if idx.year.nunique() != 1 or idx[0].year != year:
            raise RuntimeError(f"{f.name}: dates do not match filename year")
        a = np.asarray(da.values, dtype="float32")
        a[(a < 0) | (a > 900)] = np.nan  # IMD missing value (-999) and unphysical values -> NaN
        chunks.append(a)
        dates_all.append(idx)
        ds.close()
    return (np.concatenate(chunks, 0), pd.DatetimeIndex(np.concatenate([d.values for d in dates_all])), lat0, lon0)


def _find_imd_dir(imd_dir: Path | None = None) -> Path:
    if imd_dir and Path(imd_dir).exists():
        return Path(imd_dir)
    for p in (ROOT / "data/raw/imd", ROOT / "data/raw/imd_rebuild", ROOT / "terrasentinel-rebuild/data/raw/imd"):
        if p.exists() and list(p.glob("ind*_rfp25.nc")):
            return p
    return ROOT / "data/raw/imd"


def _find_dem_dir(dem_dir: Path | None = None) -> Path:
    if dem_dir and Path(dem_dir).exists():
        return Path(dem_dir)
    for p in (ROOT / "terrasentinel-rebuild/data/raw/dem", ROOT / "data/raw/dem_rebuild", ROOT / "data/raw/dem"):
        if p.exists() and len(list(p.glob("Copernicus_DSM_COG_10_*_DEM.tif"))) >= 10:
            return p
    return ROOT / "data/raw/dem"


def rain_features(lat: float, lon: float, date_str: str, imd_dir: Path | None = None):
    import pandas as pd
    resolved_imd = _find_imd_dir(imd_dir)
    cache = _load_rain(str(resolved_imd))
    if cache is None:
        return None, ["no IMD rainfall files registered"]
    data, dates, lat0, lon0 = cache
    i, j = int(np.argmin(np.abs(lat0 - lat))), int(np.argmin(np.abs(lon0 - lon)))
    if abs(lat0[i] - lat) > 0.25 or abs(lon0[j] - lon) > 0.25:
        return None, ["location outside the IMD grid"]
    d = pd.Timestamp(date_str).normalize()
    days = pd.date_range(d - pd.Timedelta(days=29), d)
    pos = dates.get_indexer(days)
    if (pos < 0).any():
        return None, [f"IMD rainfall not available for all 30 days ending {d.date()} "
                      f"(coverage {dates.min().date()} to {dates.max().date()})"]
    series = data[pos, i, j].astype("float64")
    if np.isnan(series).any():
        return None, [f"IMD rainfall has {int(np.isnan(series).sum())} missing day(s) in the 30-day window"]
    out = {}
    for w in WINDOWS:
        seg = series[-w:]
        out[f"rain_sum_{w}d"], out[f"rain_max_{w}d"] = float(seg.sum()), float(seg.max())
    return out, []


def terrain_features(lat: float, lon: float, dem_dir: Path | None = None):
    import rasterio
    from rasterio.merge import merge
    dem_dir = _find_dem_dir(dem_dir)
    tiles = {}
    for f in dem_dir.glob("Copernicus_DSM_COG_10_*_DEM.tif"):
        m = re.search(r"_N(\d+)_00_E(\d+)_00_", f.name)
        if m:
            tiles[(int(m.group(1)), int(m.group(2)))] = f
    home = (int(math.floor(lat)), int(math.floor(lon)))
    if home not in tiles:
        return None, [f"DEM tile N{home[0]} E{home[1]} not available"]
    pad = 0.0012
    keys = {(int(math.floor(y)), int(math.floor(x))) for y in (lat - pad, lat + pad) for x in (lon - pad, lon + pad)}
    dsets = [rasterio.open(tiles[k]) for k in keys if k in tiles]
    try:
        mos, t = merge(dsets, bounds=(lon - pad, lat - pad, lon + pad, lat + pad), nodata=-9999.0, dtype="float32")
    finally:
        for d in dsets:
            d.close()
    z = mos[0].astype("float64")
    z[z == -9999.0] = np.nan
    col, row = ~t * (lon, lat)
    r, c = int(math.floor(row)), int(math.floor(col))
    if r < 1 or c < 1 or r + 1 >= z.shape[0] or c + 1 >= z.shape[1]:
        return None, ["DEM window out of bounds"]
    w3 = z[r - 1:r + 2, c - 1:c + 2]
    if np.isnan(w3).any():
        return None, ["DEM neighbourhood has missing cells (edge of available tiles)"]
    dx = abs(t.a) * 111320.0 * math.cos(math.radians(lat))
    dy = abs(t.e) * 110574.0
    dzdx = ((w3[0, 2] + 2 * w3[1, 2] + w3[2, 2]) - (w3[0, 0] + 2 * w3[1, 0] + w3[2, 0])) / (8 * dx)
    dzdn = -((w3[2, 0] + 2 * w3[2, 1] + w3[2, 2]) - (w3[0, 0] + 2 * w3[0, 1] + w3[0, 2])) / (8 * dy)
    g = math.hypot(dzdx, dzdn)
    asp = math.degrees(math.atan2(-dzdx, -dzdn)) % 360.0 if g > 0 else float("nan")  # flat: undefined, left null
    return {"elevation_m": float(w3[1, 1]), "slope_deg": math.degrees(math.atan(g)),
            "aspect_sin": math.sin(math.radians(asp)) if g > 0 else float("nan"),
            "aspect_cos": math.cos(math.radians(asp)) if g > 0 else float("nan")}, []


def score(lat: float, lon: float, date_str: str, model_dir: str | None = None) -> dict[str, Any]:
    """Return a research screening score or NOT_EVALUABLE. Never fabricates a value."""
    import pandas as pd
    reasons: list[str] = []
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lat, lon)):
        return _result("NOT_EVALUABLE", ["latitude/longitude must be finite numbers"])
    if not (STUDY_BBOX[0] <= lat <= STUDY_BBOX[2] and STUDY_BBOX[1] <= lon <= STUDY_BBOX[3]):
        return _result("NOT_EVALUABLE", ["location outside the training region (Northeast India)"])
    try:
        pd.Timestamp(date_str)
    except Exception:
        return _result("NOT_EVALUABLE", ["date must be YYYY-MM-DD"])
    rel_m = model_dir or DEFAULT_MODEL_DIR
    mdir = ROOT / rel_m
    if not ((mdir / "model.json").exists() and (mdir / "platt_calibrator.json").exists()):
        alt_mdir = ROOT / "terrasentinel-rebuild" / rel_m
        if (alt_mdir / "model.json").exists() and (alt_mdir / "platt_calibrator.json").exists():
            mdir = alt_mdir
        else:
            return _result("NOT_EVALUABLE", [f"trained model not found at {rel_m}"])
    rf, r1 = rain_features(lat, lon, date_str)
    tf, r2 = terrain_features(lat, lon)
    reasons += r1 + r2
    if reasons:
        return _result("NOT_EVALUABLE", reasons, missing_inputs=sorted(
            (["rainfall"] if r1 else []) + (["terrain"] if r2 else [])))
    if tf["slope_deg"] is None or tf["elevation_m"] is None:
        return _result("NOT_EVALUABLE", ["terrain features unavailable"])
    try:
        import xgboost as xgb
    except Exception:
        return _result("NOT_EVALUABLE", ["model runtime (xgboost) unavailable"])
    feats = {**rf, **tf}
    X = np.array([[feats[k] for k in FEATURES]], dtype="float64")  # NaN aspect (flat) handled natively by XGBoost, not filled
    m = xgb.XGBClassifier()
    m.load_model(str(mdir / "model.json"))
    raw = float(m.predict_proba(X)[0, 1])
    cal = json.loads((mdir / "platt_calibrator.json").read_text(encoding="utf-8"))
    p = min(max(raw, 1e-6), 1 - 1e-6)
    z = float(cal["coef"][0][0]) * math.log(p / (1 - p)) + float(cal["intercept"][0])
    s = 1.0 / (1.0 + math.exp(-z))
    return _result("SCORED", [], relative_screening_score=round(s, 4), raw_model_output=round(raw, 4),
                   score_meaning="relative to the training background sample; NOT a real-world landslide probability",
                   model_dir=str(mdir.relative_to(ROOT)),
                   features_used={k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in feats.items()},
                   data_sources=["IMD 0.25deg daily rainfall (Pai et al. 2014)", "Copernicus GLO-30 DEM"],
                   caveats=["25 km daily rainfall; no sub-daily information",
                            "no soil, geology, land-cover or lithology inputs",
                            "background samples are not confirmed absences",
                            "rainfall data only cover 2010-2017"])
