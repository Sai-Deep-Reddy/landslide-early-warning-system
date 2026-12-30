# TerraSentinel (LEWS): Project Chronicle & Honest Technical Dossier
### Smart India Hackathon (SIH 2026) | Problem Statement ID: SIH_26001
**Team Name:** Endurance (Team ID: 130283)  
**Theme:** Disaster Management / Climate Resilience  
**Category:** Software / Geo-AI Decision Support  
**Version:** `v0.5.0-m5` (`OPERATIONAL_WARNING_ELIGIBLE = False`, `RESEARCH_ONLY`)  
**Public Code Repository:** [github.com/Sai-Deep-Reddy/landslide-early-warning-system](https://github.com/Sai-Deep-Reddy/landslide-early-warning-system)  
**Live Production Dashboard:** [landslide-early-warning-system-sand.vercel.app](https://landslide-early-warning-system-sand.vercel.app)  

---

## 1. The Official Problem Statement (SIH_26001)

> *"The North Eastern Region (NER) frequently faces landslides, flash floods, road blockages, and slope failures due to heavy rainfall, fragile terrain, and unplanned hill cutting. These incidents often disrupt connectivity, damage infrastructure, delay emergency response, and isolate remote villages for days. Currently, monitoring of vulnerable zones is mostly reactive and dependent on manual reporting. There is limited use of real-time predictive systems for identifying high-risk zones and issuing early warnings to authorities and local communities. With increasing climate vulnerability in the region, there is an urgent need for an AI-enabled real-time monitoring and predictive system that can evaluate risk factors, forecast potential failures, and dispatch actionable alerts."*

Key regional realities: fragile Himalayan geology, intense monsoonal precipitation, lifeline highway closures (e.g., NH-10), sparse physical geotechnical sensor networks, and the need for slope- and corridor-scale decision support rather than coarse district weather bulletins.

---

## 2. The Engineering & Scientific Journey

### Chapter 1: The Initial Prototype & Quarantined `1.00` Leaked Baseline
Early in the hackathon, the team paired historical landslide records with terrain and weather features and trained initial Random Forest / XGBoost models. That first pipeline reported **100% Precision, 100% Recall, and `1.00` ROC-AUC**.

### Chapter 2: Forensic Audit — Catching and Quarantining Data Leakage
Instead of shipping an unrealistic `1.00` score, the team audited the training matrix and uncovered **three compounding sources of leakage**:
1. **Soil Moisture Saturation Leakage**: Positive events in that early prototype had been assigned a constant saturated soil value (`soil_0_10cm = 0.540`), while synthetic negatives capped out lower (`max = 0.440`). The model simply learned a threshold shortcut on soil moisture rather than slope kinematics.
2. **Biased Negative Control Distribution**: Synthetic non-landslide samples did not match seasonal or spatial coverage of real failure records.
3. **Unvalidated Hard Slope Cutoff**: An early rule claiming slopes below 22° cannot fail was rejected because debris flows, toe undercutting, and weathered planar slides can initiate at lower angles.

**Outcome:** The leaked baseline and synthetic event generators were **quarantined** and excluded from training (see `docs/phase-0/09-training-corpus-quarantine.md`).

### Chapter 3: Clean Canonical Data Audit
The repository now separates real inventories from event-day training-eligible records:
- **`ml_pipeline/gsi_landslide_inventory.parquet`**: **`30,842 × 54`** real GSI inventory rows.
- **`ml_pipeline/gsi_ner_landslides.csv`**: **`10,408 × 54`** NER records — **`7,073`** have unrecorded initiation date code zero and **`3,335`** have year-only precision, making them **spatial-only and unsuitable for event-day ML**.
- **`backend/app/data/landslides/processed/canonical_events.csv`**: **`11,055`** rows broken down as:
  - `314` `training_eligible_distinct` (matching `high_confidence_training_events.csv` and `validation_split_manifest.json`)
  - `11` `training_eligible_probable_duplicate` (`325` total flagged `training_eligibility=true` in `canonical_events.csv` / live `/api/v1/system/status` `high_conf=325`)
  - `294` `spatial_only_uncertainty_exceeds_5km_coolr`
  - `28` `spatial_only_uncertainty_unknown_coolr`
  - `10,408` `spatial_only_unverified_time_gsi`

### Chapter 4: Iterative ML Modeling (Replacing Leaked & Inflated Runs)
Rather than relying on unverified headlines, every iteration was logged as JSON with temporal splits (`2010–2014` train, `2015` val, `2016–2017` test) and 5-fold spatial block CV:
- **`v2` (superseded — inflated by seasonality)**: Test ROC-AUC **`0.8066`** (`core_northeast`, `n=81`, `38` pos; vs `rain_sum_30d` `0.8354`) and **`0.8049`** (`core_plus_supplementary`, `n=84`, `41` pos; vs `rain_sum_30d` `0.8434`).
- **`v3_season_matched`**: Test ROC-AUC **`0.6749`** (`core_northeast`, `n=69`, `38` pos; vs `rain_sum_3d` `0.7419`; spatial block CV `0.7366`) and **`0.6989`** (`core_plus_supplementary`, `n=73`, `41` pos; vs `rain_sum_3d` `0.7584`; spatial block CV `0.7048`) — **worse than simple 3-day cumulative rainfall**.
- **`v4_coverage_matched` (current default scorer in `backend/app/ml/research_scorer.py`)**:
  - `core_northeast`: Test ROC-AUC **`0.7822`** (`n=105`, `30` pos, PR-AUC `0.5204`, vs `rain_sum_3d` `0.7258`; 5-fold spatial block CV **`0.7296`**, `n=676`, `118` blocks).
  - `core_plus_supplementary`: Test ROC-AUC **`0.7881`** (`n=114`, `38` pos, PR-AUC `0.6496`, vs `rain_sum_3d` `0.7524`; 5-fold spatial block CV **`0.7370`**, `n=708`, `118` blocks).
  - **Training inputs:** **NASA GLC + IMD 0.25° daily rainfall (2010–2017) + Copernicus DEM** — **NO soil moisture, NO GSI records, NO Open-Meteo forcing**.
  - **Important caveat:** Small test sample (`n=105–114`). Probabilities are relative to a 2:1 coverage-matched background sample, **not** real-world failure probabilities.

### Chapter 5: Small-Holdout Fusion & Replay Honesty
- **`backend/app/data/metrics.json`** (`status: research_only_not_validated`, `n=77`): L2 logistic stacking meta-learner scored ROC-AUC **`0.518`** (95% CI `0.314–0.708`), PR-AUC `0.177`, Precision `13.5%`, Recall `63.6%`, FAR `68.2%`, with **`measured_lead_time_hours: null`**.
- **`artifacts/fusion_table.md`** (separate legacy table): L2 logistic stacking ROC-AUC `0.697` (CI `0.539–0.857`), PR-AUC `0.4` (CI `0.226–0.712`), Precision `31.2%`, Recall `45.5%`, Brier `0.196` vs I-D rule `0.72` (CI `0.535–0.882`).
- **`replay_mangan_2024.json`**: Contains 73 hourly records where `risk_score` is a **flat clipped `0.65`** across the entire window. It is an **illustrative clipped replay window**, **NOT** an empirically measured warning lead time.

### Chapter 6: Physics Alignment, Architecture Hardening & Vercel Productionization
- **Physics Diffusivity Fix**: Corrected TRIGRS/Iverson (2000) effective hydraulic diffusivity to **`D1 = D0 / cos^2(alpha)`**, **`t* = 4 * D1 * t / Z^2`** across both `backend/app/physics/iverson.py` and `backend/app/services/physics_engine.py`.
- **Static PWA Frontend (`public/`)**: Replaced heavy frontend assumptions with a lean static HTML/JS PWA using **Tailwind CSS CDN**, **Leaflet 1.9.4**, `manifest.json`, and `sw.js`, served directly from Vercel Edge CDN.
- **Database Migration**: Persistence migrated to **PostgreSQL / PostGIS via `asyncpg`** (`DATABASE_URL`, Supabase with RLS enabled on 8 application tables). When `DATABASE_URL` is absent, the connection pool degrades gracefully.
- **Access-Control Locks (`backend/app/api/route_policy.py`)**: Unauthenticated mutation/sensitive routes (`/api/v1/feedback` GET, `/api/v1/alerts`, `/api/v1/ingestion/trigger`, `/api/community-reports`, `/api/subscribers`, `/api/alerts`) return HTTP `403` with `reason_code: "ACCESS_CONTROL_NOT_CONFIGURED"`.
- **Slim Serverless Packaging**: Split dependencies into root `requirements.txt` (6 slim runtime packages), `requirements-local.txt` (`uvicorn`, `python-dotenv`, `pytest`, `pytest-asyncio`), and `requirements-research.txt` (`xarray`, `netCDF4`, `geopandas`, `shapely`, `pyproj`).
- **Live Deployment**: FastAPI **`v0.5.0-m5`** deployed via `api/index.py` and `vercel.json` at [landslide-early-warning-system-sand.vercel.app](https://landslide-early-warning-system-sand.vercel.app).

---

## 3. Current Technical Inventory

| Subsystem | Status | Verified Details |
| :--- | :--- | :--- |
| **Backend API** | Live (`v0.5.0-m5`) | FastAPI deployed on Vercel (`api/index.py`); `OPERATIONAL_WARNING_ELIGIBLE = False` (`RESEARCH_ONLY`). |
| **Frontend UI** | Live (Static PWA) | Static HTML/JS in `public/` with Tailwind CSS CDN + Leaflet 1.9.4 + `manifest.json` + `sw.js`. |
| **Database** | Configured | PostgreSQL / PostGIS via `asyncpg` (`DATABASE_URL`, Supabase with RLS on 8 app tables). |
| **Terrain / DEM** | Fallback-ready | Raw Copernicus GLO-30 tiles (90 specs in `copernicus_metadata.json`) & IMD 0.25° grids are external prerequisites; `/api/v1/terrain` falls back cleanly to packaged `terrain_sikkim.npz` (SRTM 30m) or Open-Meteo Elevation API. |
| **Landslide Catalog** | Audited | `canonical_events.csv` (`11,055` rows; `314` distinct + `11` probable duplicate training-eligible; `10,408` spatial-only GSI). |
| **Physics Engine** | Aligned | Both `backend/app/physics/iverson.py` and `backend/app/services/physics_engine.py` use `D1 = D0 / cos^2(alpha)` and `t* = 4 * D1 * t / Z^2`. |
| **Rainfall Thresholds** | Registry v1.1.0 | 5 published sources (8 equations) in `backend/app/data/rainfall_thresholds/registry.json` (`candidate` / `provisional_screening` only): Monga & Ganguli (2026), Dikshit & Satyam (2018), Harilal et al. (2019), Koley et al. (2019), Caine (1980). |
| **ML Research Scorer** | Default `v4` | `v4_coverage_matched`: `0.7822` core / `0.7881` core+supp (spatial block CV `0.7296` / `0.7370`). Small sample; NASA GLC + IMD + Copernicus DEM only. |
| **Access Locks** | Enforced | `backend/app/api/route_policy.py` locks sensitive routes with HTTP `403` (`ACCESS_CONTROL_NOT_CONFIGURED`). |
| **Automated Tests** | 217 collected | `python -m pytest tests --collect-only -q` collects 217 tests across 16 test files. |

---

## 4. Published Threshold Equations (`registry.json` v1.1.0)

- **Monga & Ganguli (2026)**:
  - NEH: `E = -8.93 + 0.54 * D (24 < D < 1200 h)`
  - Gangtok: `E = -15.53 + 0.80125 * D (24 < D < 504 h)`
  - Kalimpong: `E = -9.87 + 0.550 * D (24 < D < 264 h)`
- **Dikshit & Satyam (2018)**: `I = 3.52 * D^-0.41 (I in mm/h, D in hours)`
- **Harilal et al. (2019)**:
  - Sikkim: `I = 43.26 * D^-0.78 (I in mm/day, D in days)`
  - Gangtok: `I = 100.0 * D^-0.92 (I in mm/day, D in days)`
- **Koley et al. (2019)**: `I = 4.045 * D^-0.25 (I in mm/h, D in hours)`
- **Caine (1980)**: `I = 14.82 * D^-0.39 (I in mm/h, D in hours)`

---

## 5. Roadmap (What Remains Before Operational Eligibility)

1. **Authenticated RBAC & Audit**: Implement statutory role-based authentication so locked routes in `route_policy.py` can be safely enabled for authorized district/SDMA officers.
2. **Larger Event-Day Inventory**: Expand high-confidence, day-precise landslide catalogs (e.g., digitized/verified GSI records with exact initiation dates and <5 km spatial accuracy) to move beyond small `n=105–114` test sets.
3. **Sub-Daily Forcing & Soil Moisture Calibration**: Integrate validated station gauges / radar / reanalyses consistently at both train and inference time without distribution shift.
4. **Empirical Lead-Time Validation**: Measure true out-of-sample warning lead times, precision, recall, and false-alarm rates against held-out events with unclipped dynamic scores before enabling `OPERATIONAL_WARNING_ELIGIBLE`.
5. **Official GSI NLSM 1:50k Integration & Runout Modeling**: Replace proxy susceptibility boundaries with licensed GSI Bhukosh shapefiles and add catchment-scale runout screening.
6. **Hardware & Field Dispatch**: Future LoRaWAN slope sensors (soil moisture/tilt), authorized CAP v1.2 SMS/push dispatch, and offline IndexedDB field-report sync.

---

## 6. Architecture Overview

```
      [ DATA SOURCES & EXTERNAL PREREQUISITES ]
  Copernicus GLO-30 (90 specs; fallback: Sikkim SRTM 30m / Open-Meteo)
  Open-Meteo ECMWF Live Telemetry  |  IMD 0.25° Daily (offline training)
  NASA GLC + GSI Catalogs (canonical_events.csv: 11,055 rows)
                             │
                             ▼
            [ FASTAPI v0.5.0-m5 (Vercel) ]
  ┌──────────────────────────┼──────────────────────────┐
  ▼                          ▼                          ▼
[ ML SCORER (v4) ]   [ PHYSICS ENGINE ]     [ THRESHOLD REGISTRY ]
NASA GLC + IMD +     TRIGRS/Iverson (2000)  5 sources / 8 equations
Copernicus DEM       D1 = D0 / cos^2(alpha) Monga, Dikshit, Harilal,
AUC 0.7822 / 0.7881  t* = 4 * D1 * t / Z^2  Koley, Caine
  └──────────────────────────┼──────────────────────────┘
                             ▼
      [ PostgreSQL / PostGIS (asyncpg, Supabase RLS) ]
      [ route_policy.py HTTP 403 Locks | RESEARCH_ONLY ]
                             │
                             ▼
      [ STATIC HTML/JS PWA (public/, Vercel Edge) ]
      Tailwind CSS CDN  |  Leaflet 1.9.4  |  manifest.json + sw.js
```
