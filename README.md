# TerraSentinel — GIS Command Centre & Landslide Early Warning System (LEWS)
### Smart India Hackathon (SIH PS 26001) • Ministry of Development of North Eastern Region (MDoNER)
**Team Endurance (ID: 130283) • Coverage: 8 North Eastern Region (NER) States + Kalimpong / Darjeeling Himalayas**

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20v0.5.0--m5-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Frontend](https://img.shields.io/badge/Frontend-Static%20HTML%2FJS%20PWA%20%2B%20Tailwind%20CDN-38B2AC.svg?logo=tailwindcss&logoColor=white)](https://tailwindcss.com)
[![Leaflet](https://img.shields.io/badge/GIS-Leaflet%201.9.4-199900.svg?logo=leaflet&logoColor=white)](https://leafletjs.com)
[![Database](https://img.shields.io/badge/DB-PostgreSQL%20%2F%20PostGIS%20(asyncpg)-336791.svg?logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Tests](https://img.shields.io/badge/Tests-211%20Passed%20%7C%206%20Skipped-success.svg?logo=pytest&logoColor=white)](https://pytest.org)
[![Governance](https://img.shields.io/badge/Governance-RESEARCH__ONLY-orange.svg)]()

**Live Deployment (Vercel):** [landslide-early-warning-system-sand.vercel.app](https://landslide-early-warning-system-sand.vercel.app)

---

## Executive Summary

**TerraSentinel** is a physics-informed AI Landslide Early Warning System (LEWS) research platform and Multi-Hazard GIS Command Centre built for the North Eastern Region of India under **SIH Problem Statement 26001**.

The platform combines live Open-Meteo ECMWF meteorological telemetry, DEM-derived terrain slope (Copernicus GLO-30 external prerequisite with clean fallback to packaged Sikkim SRTM 30m or Open-Meteo Elevation API), published empirical rainfall thresholds, a TRIGRS/Iverson (2000) transient infiltration physics engine, and a coverage-matched XGBoost research scorer (`v4_coverage_matched`). It operates strictly in **`RESEARCH_ONLY`** mode (`OPERATIONAL_WARNING_ELIGIBLE = False` in `backend/app/config.py`).

---

## Authoritative Data, Physics & Model Provenance

### 1. Digital Elevation Model (DEM) & Terrain Fallback
- **Copernicus GLO-30 (External Prerequisite)**: `copernicus_metadata.json` records **90 tile specifications** (1 arc-second / ~30m, `EPSG:4326`, EGM2008 vertical datum, grid bounds `21°N–29°N`, `88°E–97°E`). Raw `.tif` / `.npz` tiles are **not bundled in git**.
- **Runtime Terrain Fallback**: When raw Copernicus tiles are absent, `/api/v1/terrain` falls back cleanly to the packaged Sikkim SRTM 30m grid (`backend/app/data/dem/terrain_sikkim.npz`, `4141 × 3420`, EGM96, unverified archive provenance) or the **Open-Meteo Elevation API**.
- **IMD 0.25° Daily Gridded Rainfall (External Prerequisite)**: Required only for offline research model retraining; not bundled in git.

### 2. Historical Landslide Catalogs (Exact Repository Counts)
| Artifact | Rows × Cols | Contents & Training Suitability |
| :--- | :--- | :--- |
| `ml_pipeline/gsi_landslide_inventory.parquet` | **30,842 × 54** | Real Geological Survey of India (GSI) landslide inventory. |
| `ml_pipeline/gsi_ner_landslides.csv` | **10,408 × 54** | NER subset of GSI Bhukosh records. Year-only (`3,335`) or unrecorded initiation date code zero (`7,073`) — **spatial-only, unsuitable for event-day ML**. |
| `backend/app/data/landslides/processed/canonical_events.csv` | **11,055** | Deduplicated canonical catalog: `325` rows flagged `training_eligibility=true` (`314` `training_eligible_distinct`, matching `high_confidence_training_events.csv` / `validation_split_manifest.json`, + `11` `training_eligible_probable_duplicate`; live `/api/v1/system/status` reports `high_conf=325`), `294` `spatial_only_uncertainty_exceeds_5km_coolr`, `28` `spatial_only_uncertainty_unknown_coolr`, `10,408` `spatial_only_unverified_time_gsi`. |

Sources in `canonical_events.csv`: `GSI_BHUKOSH_NER_LANDSLIDE_INVENTORY` (`10,408`), `NASA_COOLR_GLC_CATALOG` (`646`), and `FIELD_NEWS_REPORT_MANUAL` (`1`).

### 3. Physics Engine (TRIGRS / Iverson 2000)
Both `backend/app/physics/iverson.py` and `backend/app/services/physics_engine.py` are now aligned on the TRIGRS/Iverson (2000) effective hydraulic diffusivity formulation:
- `D1 = D0 / cos^2(alpha)`, with `D0 = K_sat / C0`
- `t* = 4 * D1 * t / Z^2`
- Response function: `R(t*) = sqrt(t*/pi) * exp(-1/t*) - erfc(1/sqrt(t*))` (zero for `t* <= 1e-12`)
- Infinite-slope Factor of Safety: `FS = tan(phi)/tan(alpha) - [psi * gamma_w * tan(phi)] / [gamma_s * Z * sin(alpha) * cos(alpha)] + c' / [gamma_s * Z * sin(alpha) * cos(alpha)]`

*(An earlier draft of the engine used `4 * D0 * cos^2(alpha)`, which has been corrected and aligned across both modules.)*

### 4. Empirical Rainfall Thresholds Registry (`backend/app/data/rainfall_thresholds/registry.json`, v1.1.0)
All published equations are stored with explicit native units, validity ranges, and `candidate` / `provisional_screening` status (none are approved for automated operational warnings):

- **Monga & Ganguli (2026)** (*J. Hydrol. Eng.* 31(2): 04026003, `doi:10.1061/JHYEFF.HEENG-6745`):
  - NEH Regional: `E = -8.93 + 0.54 * D (24 < D < 1200 h)`
  - Gangtok Station: `E = -15.53 + 0.80125 * D (24 < D < 504 h)`
  - Kalimpong Station: `E = -9.87 + 0.550 * D (24 < D < 264 h)`
- **Dikshit & Satyam (2018)** (*Innov. Infrastruct. Solut.* 3: 71, `doi:10.1007/s41062-018-0132-9`):
  - Kalimpong: `I = 3.52 * D^-0.41 (I in mm/h, D in hours)`
- **Harilal et al. (2019)** (*Landslides* 16: 2395–2408, `doi:10.1007/s10346-019-01244-1`):
  - Sikkim Regional: `I = 43.26 * D^-0.78 (I in mm/day, D in days)`
  - Gangtok Local: `I = 100.0 * D^-0.92 (I in mm/day, D in days)`
- **Koley et al. (2019)** (*J. Geogr. Environ. Earth Sci. Int.* 19(3): 1–11, `doi:10.9734/JGEESI/2019/v19i330086`):
  - North Sikkim Highway Corridor: `I = 4.045 * D^-0.25 (I in mm/h, D in hours)`
- **Caine (1980)** (*Geogr. Ann. A* 62(1/2): 23–27, `doi:10.1080/04353676.1980.11879996`):
  - Global Fallback Screening Baseline: `I = 14.82 * D^-0.39 (I in mm/h, D in hours)`

### 5. Machine Learning Model Metrics (Exact Verified JSON Results)

> **Important Scientific Caveat:** The default scorer (`v4_coverage_matched`, configured in `backend/app/ml/research_scorer.py`) was trained strictly on **NASA GLC + IMD 0.25° daily rainfall (2010–2017) + Copernicus DEM** — **NO soil moisture, NO GSI inventory rows, and NO Open-Meteo forcing**. Probabilities are relative to a 2:1 coverage-matched background sample, **NOT** real-world landslide probabilities. Sample sizes are small (`n=105–114` test rows).

| Model / Artifact | Subset / Split | Test n (pos) | Test ROC-AUC | PR-AUC | Brier | Baseline (`rain_sum_3d`) | 5-Fold Spatial Block CV AUC | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`v4_coverage_matched`** (default scorer) | `core_northeast` (2016–2017) | 105 (30) | **0.7822** | 0.5204 | 0.1681 | 0.7258 | **0.7296** (`n=676`, 118 blocks) | Active research scorer |
| **`v4_coverage_matched`** (default scorer) | `core_plus_supplementary` (2016–2017) | 114 (38) | **0.7881** | 0.6496 | 0.1772 | 0.7524 | **0.7370** (`n=708`, 118 blocks) | Active research scorer |
| `v3_season_matched` | `core_northeast` (2016–2017) | 69 (38) | 0.6749 | 0.6669 | 0.2262 | 0.7419 | 0.7366 (`n=448`, 109 blocks) | Underperformed `rain_sum_3d` |
| `v3_season_matched` | `core_plus_supplementary` (2016–2017) | 73 (41) | 0.6989 | 0.6899 | 0.2192 | 0.7584 | 0.7048 (`n=465`, 109 blocks) | Underperformed `rain_sum_3d` |
| `v2` (superseded) | `core_northeast` (2016–2017) | 81 (38) | 0.8066 | 0.7276 | 0.1816 | 0.8280 | 0.8104 (`n=442`, 119 blocks) | Superseded (inflated by seasonality) |
| `v2` (superseded) | `core_plus_supplementary` (2016–2017) | 84 (41) | 0.8049 | 0.7383 | 0.1810 | 0.8332 | 0.8171 (`n=458`, 119 blocks) | Superseded (inflated by seasonality) |

Sources: `models/research_xgb_v4_coverage_matched/summary_both_runs.json`, `models/research_xgb_v3_season_matched/summary_both_runs.json`, and `models/research_xgb_v2/summary_both_runs.json`.

**Small-Holdout Fusion Evaluation (`backend/app/data/metrics.json`, `status: research_only_not_validated`):**
- Learned L2 logistic meta-learner (`n=77`): ROC-AUC **`0.518`** (95% CI `0.314–0.708`), PR-AUC `0.177`, Precision `13.5%`, Recall `63.6%`, False Alarm Rate `68.2%`, **`measured_lead_time_hours: null`**.
- Note on `artifacts/fusion_table.md`: reports a separate legacy comparison table where L2 logistic stacking achieved ROC-AUC `0.697` (CI `0.539–0.857`), PR-AUC `0.4` (CI `0.226–0.712`), Precision `31.2%`, Recall `45.5%`, Brier `0.196` vs I-D rule `0.72` (CI `0.535–0.882`). Neither evaluation supports operational warning issuance.
- Note on `replay_mangan_2024.json`: contains 73 hourly rows where `risk_score` is a flat clipped **`0.65`** across the entire window. It is an **illustrative clipped window only** — **NOT** an empirically measured warning lead time.

---

## Architecture & Frontend Modules

The production web UI is a **static HTML/JS Progressive Web App (PWA)** served from `public/` using **Tailwind CSS CDN**, **Leaflet 1.9.4**, `manifest.json`, and `sw.js` (no React build step or Vite bundler).

| Page (`public/`) | Role |
| :--- | :--- |
| `index.html` / `overview.html` | Regional KPIs, live Leaflet overview map, health links, and navigation across modules. |
| `live-gis-map.html` | Interactive Leaflet 1.9.4 GIS risk map with monitoring stations and event layers. |
| `environmental-monitoring.html` | Station telemetry views (precipitation, soil moisture, terrain context, threshold checks). |
| `road-infrastructure.html` | Strategic NER highway corridor views and exposure context. |
| `risk-forecast.html` | Forecast screening horizons linked to `/api/v1` and Open-Meteo ECMWF feeds. |
| `alerts-notifications.html` | Alert drafts, CAP preview, and locked-route governance notices. |
| `emergency-prioritisation.html` | Risk-weighted triage matrix for response planning. |
| `field-reports.html` | Field incident reporting interface respecting access-control locks. |
| `satellite-terrain.html`, `research-status.html`, `system-status.html` | Terrain diagnostics, research provenance summary, and API health status. |

**Backend (`FastAPI v0.5.0-m5`, `backend/app/config.py`)**:
- Serverless-friendly **PostgreSQL / PostGIS** persistence via **`asyncpg`** (`DATABASE_URL`, Supabase with Row-Level Security enabled on 8 application tables). When `DATABASE_URL` is unset, the pool disables gracefully instead of crashing.
- Deployed on **Vercel** (`api/index.py`, `vercel.json`) serving both `/api/*` and static `public/`.

---

## Institutional Governance & Access-Control Locks

- **Governance Flag**: `OPERATIONAL_WARNING_ELIGIBLE = False`, `ELIGIBILITY_STATUS = "RESEARCH_ONLY"` in `backend/app/config.py`.
- **Locked Routes** (`backend/app/api/route_policy.py`) — return HTTP **`403`** with `reason_code = "ACCESS_CONTROL_NOT_CONFIGURED"` until authenticated access control is configured:
  - `GET /api/v1/feedback`
  - `GET /api/v1/alerts`, `GET /api/v1/alerts/{alert_id}`, `POST /api/v1/alerts`
  - `POST /api/v1/ingestion/trigger`
  - `GET /api/community-reports`, `POST /api/community-reports`
  - `GET /api/subscribers`, `POST /api/subscribers`, `DELETE /api/subscribers`, `POST /api/subscribers/test-sms`
  - `GET /api/alerts`
- **No Synthetic Fallback**: Missing sensor/DEM values remain explicit `null` or fall back transparently to documented secondary sources (packaged Sikkim SRTM 30m or Open-Meteo Elevation API).

---

## Quick Start & Installation

### Prerequisites
- **Python**: 3.10+
- **PostgreSQL / PostGIS** (optional for local smoke runs; required for full persistence via `DATABASE_URL`)
- **Git**

### Install Dependencies

The repository uses a tiered root requirements layout:

```bash
git clone https://github.com/Sai-Deep-Reddy/landslide-early-warning-system.git
cd landslide-early-warning-system

# 1. Slim serverless runtime dependencies (6 packages: fastapi, pydantic, httpx, requests, numpy, asyncpg)
pip install -r requirements.txt

# 2. Local dev, server & test dependencies (uvicorn, python-dotenv, pytest, pytest-asyncio)
pip install -r requirements-local.txt

# 3. Optional geospatial/research dependencies (xarray, netCDF4, geopandas, shapely, pyproj)
pip install -r requirements-research.txt
```

### Run Locally

```bash
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Or on Windows:
```powershell
.\run_backend.bat
```

FastAPI serves the static PWA (`public/`) directly at:
- **App:** `http://127.0.0.1:8000`
- **OpenAPI / Swagger:** `http://127.0.0.1:8000/docs`

---

## Testing & Verification

```bash
# Collect or run the backend test suite (217 tests collected)
python -m pytest tests --collect-only -q
python -m pytest tests -q
# Last verified: 211 passed, 6 skipped (external raw DEM / generated feature JSON),
# 0 failed, 42 subtests passed (against live Supabase PostGIS: 11,055 landslide rows).

# Syntax-check static PWA JavaScript
node --check public/api.js
node --check public/app.js
```

---

## Repository Structure

```
landslide-early-warning-system/
├── api/                         # Vercel serverless adapter (index.py)
├── artifacts/                   # Research summary tables (e.g., fusion_table.md)
├── backend/
│   └── app/
│       ├── api/                 # Route handlers, route_policy.py (403 locks), v1/endpoints/
│       ├── data/                # Canonical catalog, thresholds registry, metrics.json, Sikkim SRTM NPZ
│       ├── db/                  # PostgreSQL/PostGIS asyncpg pool & repositories
│       ├── ml/                  # research_scorer.py (defaults to v4_coverage_matched)
│       ├── physics/             # iverson.py (D1 = D0 / cos^2(alpha), t* = 4*D1*t/Z^2)
│       ├── services/            # physics_engine.py (aligned with iverson.py) & ingestion/
│       ├── config.py            # Settings, VERSION = "0.5.0-m5", RESEARCH_ONLY lock
│       └── main.py              # FastAPI app, middleware, router wiring
├── ml_pipeline/                 # GSI parquet (30,842×54) & NER CSV (10,408×54)
├── models/                      # research_xgb_v2, v3_season_matched, v4_coverage_matched
├── public/                      # Static HTML/JS PWA (Tailwind CSS CDN + Leaflet 1.9.4)
├── tests/                       # 16 test modules (217 tests collected)
├── copernicus_metadata.json     # Metadata spec for 90 external GLO-30 tiles
├── replay_mangan_2024.json      # Illustrative clipped replay window (flat 0.65; not measured lead time)
├── requirements.txt             # 6 slim serverless deps
├── requirements-local.txt       # Local server & pytest deps
├── requirements-research.txt    # Optional research/geospatial deps
├── build_sih_presentation.py    # SIH 2026 6-slide PPTX generator
└── vercel.json                  # Vercel routing config
```

---

## Team & License

- **Team:** Endurance (Team ID: 130283) — SIH Problem Statement 26001 (MDoNER)
- **Data Providers:** Geological Survey of India (GSI), NASA COOLR / GLC, Copernicus / ESA, IMD, Open-Meteo (ECMWF)
- **License:** MIT License (research and evaluation use only; statutory disaster alerts require authorized disaster authorities).
