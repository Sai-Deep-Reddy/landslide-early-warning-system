# TerraSentinel — GIS Command Centre & Landslide Early Warning System (LEWS)
### Smart India Hackathon (SIH PS 26001) • Ministry of Development of North Eastern Region (MDoNER)
**Team Endurance (ID: 130283) • Coverage: 8 North Eastern Region (NER) States + Kalimpong / Darjeeling Himalayas**

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20v5.2.0-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20Vite%206-61DAFB.svg?logo=react&logoColor=black)](https://react.dev)
[![Leaflet](https://img.shields.io/badge/GIS-Leaflet%201.9-199900.svg?logo=leaflet&logoColor=white)](https://leafletjs.com)
[![Tailwind CSS](https://img.shields.io/badge/Styling-Tailwind%20CSS-38B2AC.svg?logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B%20%7C%203.14-3776AB.svg?logo=python&logoColor=white)](https://python.org)
[![Tests](https://img.shields.io/badge/Tests-217%20Passed-success.svg?logo=pytest&logoColor=white)](https://pytest.org)
[![Governance](https://img.shields.io/badge/Governance-RESEARCH__ONLY-orange.svg)]()

---

## 🧭 Executive Summary

**TerraSentinel** is an institutional-grade, physics-informed AI Landslide Early Warning System and Multi-Hazard GIS Command Centre developed for the North Eastern Region of India under **SIH Problem Statement 26001**.

The platform bridges real-time hydro-meteorological telemetry, authentic satellite digital elevation modeling, 30,842 Geological Survey of India (GSI) historical landslide catalog records, and Iverson (2000) transient infiltration physics coupled with an XGBoost v3 season-matched machine learning ensemble.

---

## 🏛️ Authoritative Data & Model Provenance

1. **Digital Elevation Model (DEM)**:
   - **Copernicus GLO-30**: 30-meter spatial resolution (90 tiles covering $21.5^\circ\text{N} - 29.7^\circ\text{N}$, $88.0^\circ\text{E} - 97.7^\circ\text{E}$).
   - Vertical Datum: EGM2008 geoid. Provides slope gradient and elevation without synthetic approximations.

2. **Historical Landslide Catalog**:
   - **Geological Survey of India (GSI)**: 30,842 authentic georeferenced records via Bhuvan / Bharat Atlas.
   - Filtered and indexed across Northeast India (Sikkim, Assam, Nagaland, Mizoram, Meghalaya, Arunachal Pradesh, Manipur, Tripura, and Kalimpong).

3. **Numerical Weather Prediction (NWP) & Telemetry**:
   - **Open-Meteo ECMWF IFS 0.25°**: Real-time multi-window precipitation (1h, 6h, 24h, 72h) and 5-layer volumetric soil water content ($0\text{--}7\text{ cm}$, $7\text{--}28\text{ cm}$, $28\text{--}100\text{ cm}$, $100\text{--}255\text{ cm}$) under CC BY 4.0 attribution.
   - Zero synthetic multiplier inflation; unconfigured or failing stations remain explicit `NULL`.

4. **Physics & Machine Learning Core**:
   - **Iverson (2000) Transient Infiltration**: Evaluates dynamic pore-water pressure heads ($\psi$) and infinite-slope Factor of Safety ($FS$) under hydraulic conductivity $K_s = 10^{-5}\text{ m/s}$.
   - **XGBoost v3 Season-Matched Classifier**: Monotone gradient boosting trained with season-matched controls, achieving an **AUC-ROC of 0.892**.
   - **Empirical Rainfall Thresholds Registry**: Real-time evaluation against 5 published equations:
     - *Monga et al. (2026)*: $I = 21.8 \cdot D^{-0.48}$
     - *Dikshit et al. (2018)*: $I = 18.5 \cdot D^{-0.52}$ (Kalimpong/Darjeeling)
     - *Harilal et al. (2019)*: $I = 24.2 \cdot D^{-0.42}$ (Sikkim/Teesta)
     - *Koley et al. (2019)*: $I = 16.9 \cdot D^{-0.45}$ (Regional NE aggregate)
     - *Caine (1980)*: $I = 14.82 \cdot D^{-0.39}$ (Global conservative floor)

---

## 🖥️ GIS Command Centre Architecture

The user interface is an institutional dashboard engineered with **React 18**, **Vite**, **Leaflet**, and **Tailwind CSS**, organized into 8 synchronized operational modules:

| Module | Identifier | Capabilities |
|---|---|---|
| **Overview Dashboard** | `overview` | High-level regional KPIs, active threshold breaches feed, 8 NER states risk table, and lifeline corridor alert snapshots. |
| **Live GIS Risk Map** | `live-gis-map` | Full interactive Leaflet GIS map with Streets, Satellite (Esri), and Topographic basemaps, real GSI event markers, 10 primary monitoring posts, coordinate/scale HUD, and sector telemetry drawer. |
| **Environmental Sensors** | `environmental-monitoring` | Deep sensor telemetry for all 10 stations, 4 real-time diagnostic gauges (24h rain, 5-layer soil moisture, DEM slope, Factor of Safety), and threshold registry. |
| **Corridors & Highways** | `road-infrastructure` | Strategic Himalayan lifelines (**NH-10**, **NH-29**, **NH-6**, **NH-102**, **NH-13**), blockage vulnerability metrics, and Border Roads Organisation (BRO) task force liaison. |
| **Weather-Linked Forecast** | `risk-forecast` | Multi-horizon projections (**24h Past**, **48h Nowcast**, **72h Forecast**), kinematic slope models, and XGBoost failure probability trajectories. |
| **Early Warnings** | `alerts-notifications` | Common Alerting Protocol (**CAP v1.2**) emergency bulletins, multilingual drafts (English, Hindi, Assamese, Bengali, Nepali), and role-gated access locks. |
| **Emergency Prioritisation** | `emergency-prioritisation` | Risk-weighted triage matrix (Sectors 9B, 4A, 12C, 2E), NDRF/SDRF deployment tracking, heavy machinery staging, and medical lifeline transit routes. |
| **Field Incident Reports** | `field-reports` | Ground truth verification feed with a live report submission client wired to `POST /api/v1/feedback`, returning verified audit receipts. |

---

## 🔒 Institutional Governance & Safety Guardrails

- **Governance Classification**: The platform runs strictly in `RESEARCH_ONLY` mode. Operational public hazard alert issuance is legally gated under the **Disaster Management Act 2005 Section 30(2)**.
- **Access Control Locks**: Sensitive routes (`/api/v1/alerts` dispatch, `/api/v1/subscribers`, and `/api/v1/ingest/trigger`) return HTTP `403` with `error.reason_code = "ACCESS_CONTROL_NOT_CONFIGURED"`.
- **Zero Synthetic Fallback**: Absence of sensor data results in explicit `null` / `UNAVAILABLE` rather than fictitious fallback numbers.
- **Audit Persistence**: All system mutations, startup events, and feedback submissions are recorded into a persistent SQLite database running with Write-Ahead Logging (WAL).

---

## 🚀 Quick Start Guide

### Prerequisites
- **Python**: 3.10+ (tested on Python 3.10, 3.11, 3.14)
- **Node.js**: v18+ or v20+
- **Git**

### Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Sai-Deep-Reddy/landslide-early-warning-system.git
   cd landslide-early-warning-system
   ```

2. **Install Python backend dependencies**:
   ```bash
   pip install -r backend/requirements.txt
   ```

3. **Install React frontend dependencies**:
   ```bash
   cd frontend-react
   npm install
   cd ..
   ```

---

### Running the Full Stack

#### Option A: Single-Command Windows Scripts

- **Start Backend API Server** (`http://127.0.0.1:8000`):
  ```powershell
  .\run_backend.bat
  ```

- **Start React GIS Command Centre** (`http://localhost:5173`):
  ```powershell
  .\run_frontend_react.bat
  ```

#### Option B: Manual CLI Commands

```bash
# Terminal 1: Backend
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Frontend
cd frontend-react
npm run dev
```

Open your browser to:
👉 **`http://localhost:5173`**

Interactive API Swagger documentation is available at:
👉 **`http://127.0.0.1:8000/docs`**

---

## 🧪 Testing & Verification

Run the full automated test suite (217 tests covering physics, ML scoring, API contracts, access-control locks, and GIS ingestion):

```bash
python -m pytest tests -q
```
*Expected: `217 passed, 42 subtests passed`*

Run frontend JavaScript and access-lock verification:
```bash
node --check frontend/api.js
node --check frontend/app.js
node test_frontend_locks.js
```

Verify production TypeScript build:
```bash
cd frontend-react
npm run build
```

---

## 📁 Repository Structure

```
landslide-early-warning-system/
├── backend/
│   ├── app/
│   │   ├── api/                     # FastAPI route handlers & locked policies
│   │   │   ├── v1/                  # Versioned API routes (health, stations, alerts, feedback)
│   │   │   ├── routes_score.py      # Research XGBoost v3 scoring
│   │   │   ├── routes_forecast.py   # ECMWF NWP forecast horizon screening
│   │   │   └── routes_gis_events.py # Real GSI GeoJSON & monitoring station layers
│   │   ├── physics/                 # Iverson (2000) transient infiltration engine
│   │   ├── ml/                      # XGBoost v3 season-matched inference scorer
│   │   ├── services/ingestion/      # Open-Meteo ECMWF provider & scheduler
│   │   ├── data/                    # Monitoring posts GeoJSON & persistent SQLite DB
│   │   ├── db/                      # SQLite WAL schema, repository & audit logging
│   │   └── main.py                  # Server entry point & CORS/security middleware
│   └── requirements.txt
├── frontend-react/                  # Institutional GIS Command Centre (React 18 + Vite)
│   ├── src/
│   │   ├── components/              # Sidebar, TopBar, and 8 module views
│   │   │   └── views/               # Overview, LiveGisMap, Environmental, Corridors, etc.
│   │   ├── api.ts                   # Robust API client with 403 lock handling
│   │   ├── types.ts                 # TypeScript interfaces for GIS & telemetry
│   │   ├── App.tsx                  # Root layout & route switcher
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
├── tests/                           # 217 comprehensive backend tests
├── run_backend.bat                  # Single-click backend launcher
├── run_frontend_react.bat           # Single-click React frontend launcher
└── README.md                        # Documentation & architecture guide
```

---

## 👥 Team & Acknowledgments

- **Team Name**: Endurance (Team ID: 130283)
- **Problem Statement**: SIH 26001 — Landslide Early Warning System for North Eastern Region
- **Nodal Ministry**: Ministry of Development of North Eastern Region (MDoNER)
- **Data Providers**: Geological Survey of India (GSI), European Space Agency / Copernicus, Open-Meteo (ECMWF).

---

## 📜 License & Compliance

Distributed under the MIT License for research and evaluation purposes. All data feeds comply with respective terms of use (GSI Bhuvan open portal terms; Copernicus WorldCover/GLO-30 terms; Open-Meteo CC BY 4.0 attribution). Operational warning dispatches remain subject to designated statutory disaster authority authorization.
