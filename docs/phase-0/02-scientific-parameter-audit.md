# TerraSentinel — Scientific Parameter Audit and Technical Specification

**Document:** `docs/phase-0/02-scientific-parameter-audit.md`  
**Project:** SIH PS26001 — GIS/AI landslide early-warning decision-support system  
**Audit basis:** `PS26001 (2).zip` supplied on 19 November 2026  
**Status:** `PHASE-0 REFINEMENT — SAFE SERVICE CONTRACTS IMPLEMENTED; NOT APPROVED FOR OPERATIONAL WARNINGS`  
**Implementation status:** The named service and training-pipeline files in this refinement package implement the fail-closed contracts described here. They do not establish live ingestion, verified susceptibility coverage, a calibrated model, or operational alerts. Existing serialized model artifacts are retained only as an experimental snapshot and are not loaded by the refined services.

> This document distinguishes (a) what is present in the supplied repository, (b) what is supported by published sources, and (c) what remains an engineering assumption or an unresolved data dependency. No missing scientific input may be replaced with a guessed value, fabricated data file, or silent default.

> **Refinement note, 19 November 2026.** The original ZIP's 50 shared source/data/artifact files were byte-for-byte unchanged by the prior review; its only added project file was this audit. The original test suite was reproduced as 28 passing tests, but those tests asserted prototype defaults and did not validate the science or automatic workflow. This package replaces those assertions with tests of explicit provenance, input-completeness and no-data behavior. A read-only check of the configured Bhuvan WFS returned `Service WFS is disabled`; no live susceptibility source is claimed.

---

## 1. Executive decision

The repository contains working prototype components for rainfall thresholds, DEM lookup, an infinite-slope calculation, susceptibility lookup, XGBoost inference and logistic-score fusion. It does **not** yet implement the automatic end-to-end application described in the project brief. In particular, the supplied ZIP has no functioning live-data ingestion service, scheduler/worker, event queue, persistent event/alert database, verified upstream susceptibility-data adapter, end-to-end orchestration, alert-delivery integration, authority workflow, or complaint/report API.

The original supplied code is a research prototype, not an operational early-warning system. Its original `pytest -q` result of **28 passed** was reproduced, but it validates the present implementation against its own test assumptions; it does not validate the physical model, rainfall thresholds, data lineage, forecast skill, or public-warning safety. The warning set varies with the installed scientific Python stack, so it must not be treated as an artifact-compatibility certificate.

### Approval gates

| Gate | Decision | Reason |
|---|---|---|
| Rainfall threshold equations | **REVISE** | Multiple unit, attribution, spatial-scope and duration errors; a fixed 150 mm antecedent trigger is unsupported. |
| Terrain derivatives | **REVISE / METADATA BLOCKED** | The current NPZ lacks CRS, affine/pixel-centre semantics, NoData metadata and provenance; current derivatives use an incorrect fixed 30 m spacing. |
| Physics engine | **REPLACE HYDROLOGY INPUT MODEL** | Moisture-to-pore-pressure conversion and rainfall boosts are arbitrary; no transient infiltration solver is implemented. |
| Susceptibility layer | **BLOCKED** | Local GeoJSON provenance is unverified; the tested WFS endpoint did not expose validated landslide-layer metadata. |
| ML training | **DO NOT RETRAIN YET** | Event labels, feature provenance, negatives, spatial precision, holdout splitting and current model performance are insufficient. |
| Meta-learner | **REPLACE WITH NON-NEGATIVE OOF STACKING** | Existing fitted meta-model assigns a negative weight to physics and performs worse than the comparators in its report. |
| Automatic operations / alerts | **NOT IMPLEMENTED** | Requires ingestion, orchestration, persistence, event lifecycle and governance. |

**Refinement decision:** This package implements safe corrections to the threshold, terrain, physics, susceptibility, ML inference, fusion, and training-entry contracts. Rebuild the historical data-generation pipeline before training or replacing any model artifact. Do not issue public or authority alerts from the current scores.

---

## 2. Intended application behaviour — authoritative target workflow

The system must be event-driven and automatic. The dashboard is for observation, investigation and control; it must not be the mechanism that starts risk calculations.

### 2.1 Operational flow

1. **Continuous ingestion.** Scheduled connectors obtain precipitation observations/estimates and forecasts, soil-moisture products, and available local sensor telemetry. Every value is stored with source, location, timestamp, accumulation interval, units, spatial resolution, latency, quality flag, licence/terms, and version. Observed rainfall and forecast rainfall remain separate data streams.
2. **Regional rainfall screening.** A threshold service evaluates each configured catchment/grid/monitoring region using its explicitly assigned and scientifically scoped I–D or E–D curve. All curves retain their native time and intensity units. It must not infer a district curve using substring matching.
3. **Automatic trigger event.** When an evaluated duration crosses its assigned trigger line, the backend creates a deduplicated trigger event with the region geometry, event time, threshold ID, data lineage and trigger evidence. A threshold exceedance is a screening signal, not by itself a calibrated landslide probability.
4. **On-demand regional context.** Only after a region is triggered does the backend request/cache the spatial inputs for that region and an appropriate buffer: verified susceptibility, DEM-derived terrain, geology/soil, land cover, drainage/road cuts where available, and the latest soil/hydrologic state. Each missing or stale layer is represented as `NO_DATA` or `STALE`; it is not filled with a safe-looking number. Susceptibility may prioritise computation, field verification and display, but must not be a hard exclusion mask: a landslide can occur outside a mapped high-susceptibility polygon, including where the layer is incomplete or stale. The system must retain coverage/status for the whole triggered assessment region and make missing susceptibility explicit.
5. **Physics engine.** A rainfall-infiltration model estimates time-varying pressure head at candidate slip depths. A suitable first model is a Richards-equation/validated reduced-diffusion infiltration formulation coupled to an infinite-slope limit-equilibrium calculation for shallow translational failures. Material parameters must come from field measurements, mapped soil/lithology data with traceable pedotransfer estimates, or explicitly declared uncertainty distributions.
6. **ML model.** A separately trained model uses historical event/control samples with traceable event-time, location uncertainty, rainfall, terrain, soil and inventory provenance. It returns a probability only for a stated event definition, region and prediction horizon where it has been validated.
7. **Meta-learner.** Physics and ML outputs are fused using non-negative constrained stacking trained on out-of-fold (OOF) base-model predictions. The rainfall trigger may be included as another monotone feature only after its dependence on rainfall features is tested. The fused output is calibrated on independent, region/time-blocked data.
8. **Tile/risk output.** The backend generates compact high-risk raster/vector products for the triggered area, with uncertainty, no-data mask, timestamp, model version, threshold ID and source lineage. The client receives only relevant high-priority tiles and associated explanations.
9. **Alert lifecycle.** The system records every trigger, risk evaluation, alert and status transition. In-app alerts are automatic. SMS/email/WhatsApp/authority notifications require an approved contact registry, delivery policy, audit log and explicit institutional authorisation.
10. **Human feedback and governance.** Local residents and authorised staff can submit geotagged reports/complaints with timestamp, location uncertainty, optional photo and consent. These reports enter a verification workflow; they do not become ML labels automatically.
11. **Historical monitoring.** Backtesting, event replay, calibration, missed-event analysis, false alarms per area/time, lead-time and model/data health are continuously available to reviewers and administrators.

### 2.2 Separate the four concepts

- **Susceptibility:** long-term spatial predisposition (where failures are more likely over time).
- **Trigger / hazard:** time-varying forcing such as rainfall/infiltration and the probability of failure over a defined horizon.
- **Exposure and vulnerability:** people, buildings, roads and assets that may be affected.
- **Risk:** a decision quantity that combines hazard with exposure/consequence. Do not label a susceptibility score or `P(FoS < 1)` as “risk probability” without a defined and calibrated outcome.

### 2.3 Core service boundaries

Recommended logical services (these may initially be modules in one backend deployment):

- `ingestion_connectors` — IMD, IMERG, soil products, local sensor endpoints.
- `normalization_and_quality` — units, timestamps, station/grid metadata, quality and staleness.
- `time_series_store` — immutable raw and normalized observations.
- `threshold_scheduler` — scheduled scans of current rainfall windows.
- `trigger_event_service` — event IDs, deduplication, state and dispatch.
- `regional_context_builder` — lazy retrieval/cache of verified spatial layers.
- `terrain_service` / `susceptibility_service` / `soil_parameter_service`.
- `infiltration_solver` + `slope_stability_engine`.
- `ml_inference_service` + `model_registry`.
- `fusion_and_calibration_service`.
- `risk_tile_builder` — COG/GeoTIFF for raster risk and MVT/PMTiles or GeoJSON for vector overlays.
- `alert_service` — in-app and authorised external delivery.
- `report_intake_service` — public/authority observations and adjudication.
- `backtesting_service` — replay and evaluation on historical events.

A queue/worker or equivalent durable event mechanism is needed between threshold scanning, enrichment, model inference and output generation. The pipeline must be idempotent: retrying an event must not create duplicate alerts or different results for the same versioned inputs.

---

## 3. Rainfall threshold equations and native units

### 3.1 Definitions and correct dimensional handling

For a rainfall accumulation `E(D,t)` (mm) over a duration `D`:

\[
I_{obs}(D,t)=\frac{E(D,t)}{D}
\]

The duration denominator must use the curve's native unit. For an I–D power law:

\[
I_{thr}(D)=\alpha D^{-\beta},\qquad
R_{ID}(D,t)=\frac{I_{obs}(D,t)}{I_{thr}(D)}
\]

`R_ID >= 1` means the selected empirical threshold has been crossed. It is **not** equivalent to `P(landslide) >= 1` and should not itself be described as a calibrated probability.

For a daily curve, use `I` in **mm/day** and `D` in **days**. Example: for a single 24-hour total `P24`, set `D=1 day` and `I_obs=P24/1 day` in mm/day. Do not divide `P24` by 24 and then pass `D=24` to a daily equation.

For an hourly curve, use `I` in **mm/hour** and `D` in **hours**. Example: for a 24-hour total `P24`, set `D=24 h` and `I_obs=P24/24 h` in mm/hour.

The threshold-equivalent event rainfall is:

\[
E_{thr}(D)=I_{thr}(D)D=\alpha D^{1-\beta}
\]

The implementation must evaluate rainfall windows at the same time scale and temporal resolution used to derive the selected curve. It must not create an hourly trigger by interpolating a daily-only curve or derive an event duration from only one fixed 24-hour field.

### 3.2 Published curves found for the target geography

The table below is the set of relevant published relationships located in this audit. “Operational scope” is deliberately narrower than the administrative district wherever the paper studied a town, road corridor or individual slide.

| Study / scope | Published relationship | Native units | Reported duration validity | Audit decision |
|---|---|---|---|---|
| **Caine (1980), global lower envelope for shallow landslides/debris flows** | `I = 14.82 D^-0.39` | `I`: mm h⁻¹; `D`: hours | 10 minutes to 10 days (`D = 1/6` to `240 h`) | Use only as a provisional global fallback when no valid local/regional relation applies. It is not a universal safety floor and does not imply no landslide below the line. DOI: [10.1080/04353676.1980.11879996](https://doi.org/10.1080/04353676.1980.11879996). |
| **Harilal et al. (2019), Sikkim regional** | `I = 43.26 D^-0.78` | `I`: mm day⁻¹; `D`: days | 1–30 days (daily rainfall data) | Regional Sikkim relationship; not a Mangan-specific or district-specific curve. DOI: [10.1007/s10346-019-01244-1](https://doi.org/10.1007/s10346-019-01244-1). |
| **Harilal et al. (2019), Gangtok local** | `I = 100 D^-0.92` | `I`: mm day⁻¹; `D`: days | 1–30 days in the study framework | Scope is Gangtok study area; do not map it to all East Sikkim. DOI: [10.1007/s10346-019-01244-1](https://doi.org/10.1007/s10346-019-01244-1). |
| **Koley et al. (2019), North Sikkim road corridor** | `I = 4.045 D^-0.25` | `I`: mm h⁻¹; `D`: hours | Exact fitted bounds are not clearly stated in the accessible abstract; do not extrapolate until the full paper/data are checked. | This is a corridor-specific equation, not a blanket North Sikkim district curve. 210 landslides were examined; 155 were paired with rainfall. The paper reports 24 h threshold intensity about 1.82 mm h⁻¹. DOI: [10.9734/jgeesi/2019/v19i330086](https://doi.org/10.9734/jgeesi/2019/v19i330086). |
| **Dikshit & Satyam (2018), Kalimpong area** | `I = 3.52 D^-0.41` | `I`: mm h⁻¹; `D`: hours | Original paper's exact permitted bounds must be confirmed from full text before production use; published event plots are concentrated over multi-hour to multi-day durations. | Correct curve for the Kalimpong study, not the existing `17.5 D^-0.52`. Do not assign it to all Darjeeling or the full Teesta corridor without spatial validation. DOI: [10.1007/s41062-018-0132-9](https://doi.org/10.1007/s41062-018-0132-9). |
| **Mandal & Sarkar (2021), NH-10 Darjeeling corridor** | `I = (20.10 ± 1.84) D^(-(0.45 ± 0.05))` | `I`: mm day⁻¹; `D`: days | The accessible abstract does not specify a formal fit interval; the study is based on 2011–2018 observations. | Corridor-specific alternative to the older Kalimpong curve where the exact NH-10 study footprint and lithostratigraphic unit mapping match. 288 rainfall events and 681 landslides were reported. DOI: [10.1007/s11069-020-04407-9](https://doi.org/10.1007/s11069-020-04407-9). |
| **Bhusan et al. (2014), Guwahati city** | `I = 5.9 D^-0.479` | The paper uses hourly TRMM 3B41RT data and an I–D plot; the abstract/visible equation does not explicitly print the axes' units. `mm h⁻¹` and hours are plausible from the hourly data, but must be confirmed from the figure/source data before registering as native units. | Formal bounds not stated in the abstract; 19 shallow-slide events in Guwahati (2000–2012). | Research candidate only. Study rainfall grid was 0.25°; authors report systematic underestimation at high rainfall and recommend additional local gauges. Do not silently assume exact unit metadata. DOI: [10.5194/isprsarchives-XL-8-15-2014](https://doi.org/10.5194/isprsarchives-XL-8-15-2014). |
| **Monga & Ganguli (2026), Northeastern Himalaya PML regional ED threshold** | `E = -8.93 + 0.54 D` | `E`: mm; `D`: hours | `24 < D < 1200 h`; 20th-percentile noncrossing quantile-regression fit. | Strong current regional candidate: 1,109 precipitation-induced moisture-driven landslides (2007–2018), 12 NEH rainfall stations, including Gangtok, Kalimpong, Darjeeling, Imphal, Kohima, Shillong, Guwahati, Itanagar and Aizawl. It uses daily IMD station data and 0.25° gridded rainfall reconstruction, and the paper evaluates event-duration thresholds at a subweekly (3-day) resolution. It is not an hourly-observation or 30 m-scale calibrated threshold. DOI: [10.1061/JHYEFF.HEENG-6745](https://doi.org/10.1061/JHYEFF.HEENG-6745). |
| **Roul et al. (2025), broad Northeastern Himalaya regional analysis** | `I = 5.8294 D^-0.4141`; reported E–D companion: `E = 1.3728 D^1.1083` | The accessible abstract does not explicitly state native units or the study's precise polygon/duration bounds. | Not stated in accessible abstract. | Important recent research candidate, but do not activate until the full paper's units, study boundary, event definition, time resolution and applicability are verified. DOI: [10.1007/s12040-025-02551-z](https://doi.org/10.1007/s12040-025-02551-z). |

**Important distinction:** the broad northeastern-Himalaya equation from Roul et al. (2025) may prove useful as a regional comparator, but the abstract alone is not enough to use it as a production “district equation.” Administrative `district` and geomorphic/rainfall `study area` are not interchangeable.

### 3.3 2026 Northeastern-Himalaya PML threshold atlas — important new candidate

Monga & Ganguli (2026), *Development of a Precipitation-Induced Moisture-Driven Landslide Threshold Atlas for the Northwestern and Northeastern Himalayas*, is directly relevant to this application and should be assessed before selecting a fallback for NEH regions. The study compiles 1,109 precipitation-induced moisture-driven landslide (PML) records from 2007–2018 and analyses 12 NEH stations. The NEH domain is described as 23.7–27.4° N; the station set includes Aizawl, Lengpui, Imphal, Kohima, Shillong, Barapani, Guwahati, Itanagar, Gangtok, Kalimpong, Darjeeling and Tadong. The authors extracted events within a 30 km radius of each monitoring station. This is a substantially more geographically relevant candidate than using Caine everywhere, but it does not prove that every district or every slope unit has the same threshold. The station rainfall record is not uniformly complete: the supplementary material reports substantial missingness during the 2007–2019 event period at several NEH stations (notably Aizawl, Kohima and Tadong), with lower reconstruction skill also noted at Aizawl, Kohima and Lengpui. These station-specific data-quality differences must travel with the threshold metadata and be considered in any operational confidence level.

The regional 20th-percentile noncrossing-quantile ED relationship is:

\[
\boxed{E_{20}(D)=-8.93+0.54D,\qquad 24<D<1200\;\mathrm{h}}
\]

where `E` is event rainfall accumulation in mm and `D` is event duration in hours. The slope coefficient is therefore in mm/hour. This is a linear **E–D** model; do not confuse it with an I–D power law or evaluate it using a rain-intensity value. The study also publishes station-specific intercept/slope parameters (Supplementary Table S6). The table below expresses those parameters with `D_day` in days and `b_day` in mm/day. Equivalent hourly slope is `b_hour = b_day/24`; the event accumulation remains mm.

| NEH station area | `a` (mm) | `b_day` (mm/day) | optimal antecedent lag (days) |
|---|---:|---:|---:|
| Aizawl | -2.00 | 9.70 | 15 |
| Lengpui | -16.33 | 19.63 | 7 |
| Imphal | -11.56 | 14.33 | 30 |
| Kohima | -7.23 | 11.23 | 25 |
| Shillong | -12.67 | 16.67 | 11 |
| Barapani | -10.58 | 15.86 | 11 |
| Guwahati | -4.80 | 9.80 | 15 |
| Itanagar | -15.36 | 22.76 | 25 |
| Gangtok | -15.53 | 19.23 | 21 |
| Kalimpong | -9.87 | 13.20 | 11 |
| Darjeeling | -8.60 | 13.30 | 30 |
| Tadong | -16.13 | 15.13 | 30 |

Station-specific ED equation: `E = a + b_day * D_day`. The paper's comparison table gives explicit updated duration ranges for Gangtok (24–504 h) and Kalimpong (24–264 h); do not assume every station has the same valid duration interval unless it is confirmed in the article/supplement. For example, the station values convert to approximately `E = -15.53 + 0.801 D_hour` for Gangtok and `E = -9.87 + 0.550 D_hour` for Kalimpong, consistent with the paper's comparison table. The other station-specific equations remain candidates pending confirmation of their individual fit ranges and local replay.

The same paper replaces a fixed antecedent-rain total with a decay-weighted cumulative rainfall index. It defines rainy days as daily rainfall above 2.5 mm, separates triggering rainfall episodes by at least 24 hours from a preceding rainy event, and derives CRI from daily rainfall. The paper uses a 30 km radius around monitoring stations to collect COOLR events; this event/station support is another reason not to interpret the threshold as a precise 30 m cell trigger:

\[
\boxed{CRI_n=\sum_{i=1}^{N}K^i P_{n-i}},\qquad K=0.9
\]

where `P_{n-i}` is the daily rainfall on the preceding day `i` days before day `n`, `N` is selected for the site, and the authors examine lags from 3 to 60 days. Their NEH site optimal lags are listed in the table above (7–30 days). This is an antecedent wetness **index**, not a universal rainfall threshold in mm; use the published/validated site-specific decision method if recreating the paper's probability-based trigger. Do not replace the current arbitrary 150 mm / 7-day threshold with a new arbitrary cut-off on CRI.

The paper defines a rainy day as daily precipitation greater than 2.5 mm and defines a triggering rainfall episode after a minimum 24-hour separation from a preceding rainy event. This is a study-specific daily event delineation; it is not automatically the right segmentation rule for a 30-minute feed. The paper uses daily IMD station observations and 0.25° gridded rainfall to reconstruct gaps. It therefore supports daily-window/ED candidate screening and antecedent moisture conditioning, but cannot simply be reinterpreted as a 30-minute, 10 km, or 30 m calibrated threshold. The study reports an improved AUC for its updated threshold versus published curves at Gangtok (0.86 vs 0.77) and Kalimpong (0.76 vs 0.66), but these are study-specific evaluations and do not guarantee skill in other districts or in a future live deployment.

**Recommended action:** create a dedicated `ED_LINEAR` threshold type and a separate `CRI_ANTECEDENT_INDEX` implementation. Map station locations and the paper's local spatial support before using an at-site coefficient. Compare the new NEH regional ED threshold, station-level ED thresholds, Harilal's Sikkim I–D curves and Caine on a common, time-ordered local historical replay. Keep the rainfall source/cadence consistent with each curve. This paper should be considered before a Caine fallback for covered NEH station areas, but should not be blindly assigned to unrepresented districts.

### 3.4 E–D and special antecedent-rainfall studies (not interchangeable with I–D)


1. **Kalimpong E–D curve (Teja, Dikshit & Satyam, 2019):**

   \[
   E=(4.2\pm1.3)D^{(0.56\pm0.05)}
   \]

   `E` is accumulated event rainfall in mm and `D` is event duration in hours. The reported 5% exceedance line is calibrated using 28 maximum-probability rainfall conditions from the 2010–2016 period; stated applicability is `24 <= D <= 288 h` and `10 <= E <= 226 mm`. The study reports validation against July 2017–August 2020 observations in a later assessment. DOI: [10.3390/geosciences9070302](https://doi.org/10.3390/geosciences9070302). This is an **E–D** threshold; it cannot be fed into an I–D engine without converting and preserving the exact event definition.

2. **Lanta Khola, North Sikkim (Sengupta, Gupta & Anbarasu, 2010):** the study reports a special criterion involving normalized cumulative rainfall over periods longer than 15 days exceeding 250 mm for the studied 15 km slide-prone road stretch. The abstract does not provide enough of the normalization definition to implement this safely. It is not a generic North Sikkim or 7-day rule. DOI: [10.1007/s11069-009-9352-9](https://doi.org/10.1007/s11069-009-9352-9).

3. **Harilal et al. antecedent-rainfall analysis:** the study examined daily, 3-day, 5-day, 7-day and 20-day accumulated rainfall associations. It did not establish a universal fixed 150 mm / 7-day saturation trigger. The current `150 mm` constant must be removed unless a later local study or local validation justifies it.

4. **North Sikkim road-corridor antecedent values:** Koley et al. report 58 mm over 10 days and 139 mm over 20 days in their study area. Treat these as study-specific findings, not statewide hard limits or an interchangeable second trigger without a defined event methodology.

### 3.5 What curves should the application select?

Use a registry with explicit records, not fuzzy string matching. A curve record must contain at least:

```text
threshold_id
curve_family                 # ID_POWER_LAW, ED_POWER_LAW, ED_LINEAR or CRI_ANTECEDENT_INDEX
alpha, beta                  # or ED parameters and uncertainties
intensity_unit, duration_unit, accumulation_unit
min_duration, max_duration
study_geometry_id            # authoritative polygon/corridor/town footprint
trigger_mechanism            # e.g. shallow soil/debris slide
study_period, event_count, rainfall_source
citation_doi, source_version
validation_status            # candidate / locally validated / operationally approved
uncertainty_parameters
```

Selection order:

1. A locally validated curve whose **study geometry** contains the tile and whose failure mechanism matches the model.
2. A regional curve whose published study polygon and rainfall regime are appropriate.
3. Caine (1980) as a provisional fallback only when no suitable regional/local curve is available.
4. If no curve's domain can be established, return `NO_VALID_THRESHOLD` rather than silently selecting a neighboring district's curve.

Explicit candidates for this repo are: Monga & Ganguli (2026) NEH regional and station-specific ED/CRI candidates (after station-support and duration-range mapping); Gangtok and Sikkim I–D curves; the Koley North Sikkim road-corridor footprint (once digitised); Kalimpong; NH-10 (once its study footprint/lithology boundaries are mapped); and Guwahati. The eight-state Northeast Region does not currently have a verified set of local curves for every district. Do not invent missing ones.

### 3.6 Dynamic evaluation requirements

- Ingest observations as time-stamped increments or explicitly labelled accumulations. Store `start_time`, `end_time`, `interval_seconds`, `rain_mm`, `source`, `quality`, and spatial support.
- Maintain rolling accumulations at durations supported by each curve. For hourly curves, calculate only durations resolvable by the rainfall input cadence; for daily studies, use daily windows.
- Prefer event reconstruction with a source-paper or locally validated inter-event dry-gap rule. Until that rule is established, compute declared rolling windows and do not call a rolling 24-hour total a reconstructed storm event.
- Use all relevant durations within the documented fit range, at a grid matching the rainfall product; retain the duration giving the maximum valid threshold ratio and its evidence.
- Do not mix observed rainfall with forecast rainfall in the same value. A forecast threshold exceedance should be separately labelled `FORECAST_TRIGGER` and carry forecast horizon/model metadata.
- Missing rainfall is `NO_DATA`, not zero. Partial-day or stale readings are not complete windows.
- Apply local validation to estimate missed-event and false-alarm rates before turning the threshold state into an alert policy.

---

## 4. Rainfall data sources and freshness contract

### 4.1 Candidate source roles

| Source | Useful role | Important limitations / contract |
|---|---|---|
| **IMD API Management Platform** | First-choice official India observations, AWS/ARG data, station/current observations, district rainfall and warnings where authorised endpoints provide the required data. | Public portal is a gateway with registration/login. Inspect API schema, access approval, terms, timestamp, accumulation period and actual station coverage before claiming continuous hourly rainfall. The documented Current Weather API includes “last 24 hrs rainfall”; this is not by itself a complete 1-hour hyetograph. [API portal](https://api.imd.gov.in/public/) · [API reference](https://api.imd.gov.in/public/api_reference.html). |
| **NASA GPM IMERG Early Run V07B** | Near-real-time satellite rainfall estimate; useful as a gridded spatial observation/backup and regional scan input. | 30-minute products, approximately 0.1° / 10 km, minimum latency about 4 hours. It is not instantaneous and cannot resolve 30 m orographic rain variation. Keep the exact product run and accumulation type. [NASA IMERG](https://gpm.nasa.gov/data/imerg) · [NASA directory](https://gpm.nasa.gov/data/directory). |
| **ERA5-Land** | Historical hourly rainfall/soil-water covariates and delayed model-state context for training/reanalysis. | Hourly, 0.1° (~9 km native), updated daily. Soil layers are 0–7, 7–28, 28–100 and 100–289 cm. It is reanalysis/land-model output, not a live field sensor. Do not rename a single native layer to `soil_0_28cm`; combine layer data explicitly if justified. [Copernicus dataset](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land). |
| **SMAP soil moisture** | Regional soil wetness background / temporal anomaly. | Coarse spatial scale and product-dependent latency; not slip-plane pore pressure and not a 2 m soil measurement. Use only with exact product, time and uncertainty metadata. [NASA SMAP](https://smap.jpl.nasa.gov/). |
| **Local rain gauges, AWS and profile sensors** | Needed for fast local rainfall and depth-specific moisture/pore-pressure validation at priority slopes. | Requires field installation, telemetry, maintenance, calibration and station metadata. A rain gauge network is particularly important in steep orographic terrain. |

### 4.2 Data contract

Each measurement must carry:

```json
{
  "variable": "precipitation",
  "value": 12.4,
  "unit": "mm",
  "interval_start_utc": "...",
  "interval_end_utc": "...",
  "observed_at_utc": "...",
  "source_id": "...",
  "product_or_station_id": "...",
  "spatial_support": "point|grid_cell|district_aggregate",
  "spatial_resolution_m": 10000,
  "latency_seconds": 14400,
  "quality_flag": "VALID|SUSPECT|MISSING|STALE",
  "version": "..."
}
```

The numerical values above are illustrative schema examples only; no data stream is configured in the supplied repository. The backend must track observed-time freshness and ingestion-time freshness separately, detect gaps, preserve raw inputs and never silently forward-fill or substitute zero for missing rainfall.

---

## 5. SRTM terrain: geodesic horizontal spacing and Horn derivatives

### 5.1 Current DEM audit

The supplied `backend/app/data/dem/terrain_sikkim.npz` contains only:

- `elev`: `(4141, 3420)`, `int16`, values 182–8376 m.
- `slope`: same shape, `uint8`, values 0–87 degrees.
- `left = 88.0`, `top = 28.150236045542904`, `res = 0.00027770063871146905` degrees.

It does **not** contain CRS/WKT, affine transform, whether `left/top` denote the upper-left pixel corner or centre, pixel-is-area/point semantics, row-direction metadata, vertical datum, NoData value, source URL/download manifest, void-fill process or the algorithm used to generate the stored slope band. The code's label “USGS/NASA SRTM 1 Arc-Second Global” is therefore not proven by this NPZ alone. USGS SRTM 1 arc-second global product is geographic WGS84, nominally 1 arc-second (~30 m), vertical datum EGM96, but its product identity must be established from an original tile/manifest. DOI: [10.5066/F7PR7TFT](https://doi.org/10.5066/F7PR7TFT).

The current service uses fixed 30 m for both east-west and north-south derivatives, computes only aspect with this kernel, uses a potentially ambiguous rounded row/column mapping, and fabricates `aspect=180°` at edges/flat windows.

### 5.2 WGS84 geodesic pixel spacing

For latitude `φ` in radians, WGS84 semi-major axis `a = 6378137 m`, flattening `f = 1/298.257223563`, and eccentricity squared `e² = f(2-f)`:

\[
N(\phi)=\frac{a}{\sqrt{1-e^2\sin^2\phi}}
\]

\[
M(\phi)=\frac{a(1-e^2)}{(1-e^2\sin^2\phi)^{3/2}}
\]

For geographic grid increments `Δλ` and `Δφ` in **degrees**:

\[
\boxed{\Delta x(\phi)=N(\phi)\cos\phi\;\left|\Delta\lambda\right|\frac{\pi}{180}}
\]

\[
\boxed{\Delta y(\phi)=M(\phi)\;\left|\Delta\phi\right|\frac{\pi}{180}}
\]

Use the actual raster resolution in degrees, not a rounded nominal 1 arc-second. With the NPZ's `res=0.00027770063871146905°` at latitude 27° these evaluate to approximately:

- `Δx = 27.56 m` east-west;
- `Δy = 30.77 m` north-south.

The east-west spacing changes with latitude. Do not replace the formulas with a fixed 30 m scalar. At each row, evaluate `Δx` and `Δy` at the row's representative latitude, or reproject the DEM to an appropriate local metric CRS and use its affine pixel size.

### 5.3 Horn 3×3 derivative kernel

For a north-up 3×3 elevation neighbourhood:

```text
NW  N  NE
 W  C   E
SW  S  SE
```

with east-positive `x` and north-positive `y`, the Horn derivatives are:

\[
\frac{\partial z}{\partial x}=
\frac{(NE+2E+SE)-(NW+2W+SW)}{8\Delta x}
\]

\[
\frac{\partial z}{\partial y}=
\frac{(NW+2N+NE)-(SW+2S+SE)}{8\Delta y}
\]

\[
\theta=\tan^{-1}\left(\sqrt{(\partial z/\partial x)^2+(\partial z/\partial y)^2}\right)
\]

\[
\text{slope}_{deg}=\theta\frac{180}{\pi}
\]

Downslope aspect, clockwise from geographic north, can be computed as:

\[
\text{aspect}_{deg}=\operatorname{mod}\left(\operatorname{atan2}\left(-\frac{\partial z}{\partial x},-\frac{\partial z}{\partial y}\right)\frac{180}{\pi},360\right)
\]

For a truly flat cell or an invalid/NoData neighbourhood, aspect is undefined and must be `null`, not an invented compass direction. Use a consistent aspect convention in storage, tests, APIs and UI.

### 5.4 Required georeferencing and validation before code correction

1. Recover the original source GeoTIFF/DTED header or download manifest and confirm CRS, transform, `left/top` semantics, row orientation, NoData, vertical datum and source version.
2. If the only copy remains the NPZ, do not assume the first array element is a pixel centre. Mark the grid georeferencing as `UNVERIFIED`; block point queries that require precise cell assignment until this is resolved.
3. Prefer GDAL/Rasterio to read the source transform and NoData, then reproject to a metric CRS or calculate row-specific geodesic cell sizes.
4. Recompute both slope and aspect from the same elevation source and derivative kernel; verify against the stored slope band only after its origin/method is discovered.
5. Add tests using synthetic planes with analytically known slope/aspect, nodata edges, constant elevation, north/south/east/west gradients, raster bounds and pixel-centre/corner cases. Add comparison against an independently generated reference DEM/slope raster.
6. Preserve a `terrain_quality` flag and source citation in returned values. Static DEM is not a live dynamic feed.

---

## 6. Infiltration, soil moisture and slip-surface pore pressure

### 6.1 What is wrong with the current conversion

The current `physics_engine.py` converts a nominal `soil_moisture_m3m3` value into a linear saturation ratio using hardcoded `θr=0.08` and `θs=0.48`, then adds hand-set rain boosts when 24-hour or 7-day rain crosses fixed values. It then treats that ratio as a water-table fraction in `u = γw m z cos²(α)`. This does not solve infiltration or establish pore pressure at the slip surface.

A surface/root-zone moisture observation is not interchangeable with pressure head at a failure plane two metres deep. The current code also invents a universal 2 m regolith depth and generic Himalayan strength distributions without local geotechnical calibration. `P(FoS<1)` from those assumptions is not an observed landslide probability.

### 6.2 Preferred continuum model: Richards equation

Use a one-dimensional vertical infiltration model initially, with optional hillslope-parallel flow or 2D/3D extension only when the data and complexity justify it. Let vertical coordinate `z` be positive upward, pressure head `h(z,t)` be in metres of water, volumetric water content be `θ`, and hydraulic conductivity be `K(h)` in m/s. The vertical Richards equation is:

\[
\boxed{\frac{\partial\theta(h)}{\partial t}=
\frac{\partial}{\partial z}\left[K(h)\left(\frac{\partial h}{\partial z}+1\right)\right]}
\]

State the sign convention explicitly in the solver. In code, one may use a positive-downward depth coordinate instead, but then the Darcy-flux sign and boundary conditions must be changed consistently and verified with a known infiltration test.

### 6.3 van Genuchten water-retention curve and Mualem conductivity

For unsaturated pressure head `h < 0`, effective saturation is:

\[
S_e=\frac{\theta-\theta_r}{\theta_s-\theta_r}
=\left[1+(\alpha_{VG}|h|)^n\right]^{-m},\qquad m=1-\frac{1}{n}
\]

The inverse retention relationship used to infer pressure head from **co-located, depth-specific** water content is:

\[
h=-\frac{1}{\alpha_{VG}}\left(S_e^{-1/m}-1\right)^{1/n}
\]

Mualem–van Genuchten unsaturated conductivity is commonly expressed as:

\[
K(S_e)=K_s S_e^{\ell}\left[1-\left(1-S_e^{1/m}\right)^m\right]^2
\]

where `θr`, `θs`, `αVG`, `n`, `m`, `Ks` and pore-connectivity parameter `ℓ` must be identified from measured local soil samples or an explicitly named/calibrated pedotransfer source, with uncertainty ranges. Do not insert generic constants and label them local Himalayan parameters.

Foundational references:

- van Genuchten, M.Th. (1980), *A closed-form equation for predicting the hydraulic conductivity of unsaturated soils*, Soil Science Society of America Journal 44, 892–898. DOI: [10.2136/sssaj1980.03615995004400050002x](https://doi.org/10.2136/sssaj1980.03615995004400050002x).
- Mualem, Y. (1976), *A new model for predicting the hydraulic conductivity of unsaturated porous media*, Water Resources Research 12, 513–522. DOI: [10.1029/WR012i003p00513](https://doi.org/10.1029/WR012i003p00513).

### 6.4 Boundary, initial and lower-boundary conditions

The infiltration solver needs all of the following, not only a rain total and one soil-moisture number:

- A time series of rainfall flux at the surface, converted to m/s with exact observation intervals.
- A surface flux boundary that limits infiltration to infiltration capacity and routes excess rainfall to runoff/surface storage; the numerical implementation must be mass-conservative.
- An initial vertical moisture/pressure profile `θ(z,0)` or `h(z,0)` for the soil column. A single satellite surface layer is insufficient to initialize a multi-metre column uniquely.
- Soil hydraulic parameters (`θr`, `θs`, `αVG`, `n`, `Ks`, `ℓ`) and soil thickness/horizon/stratigraphy.
- A lower boundary: measured groundwater level, seepage/drainage condition, or a declared no-flow boundary supported by the local setting. A perched water table or low-permeability layer must be modelled if supported by geology.
- A defined candidate slip depth `H` (or a depth grid/distribution) and its uncertainty.
- A method for converting unsaturated suction to effective stress, rather than truncating all negative pressure heads to zero.

At the slip plane, if the pressure head is positive (saturated positive pressure), pore pressure is:

\[
u_w(H,t)=\gamma_w\,\max(h(H,t),0)
\]

where `γw ≈ 9.81 kN m⁻³` and `h` is in metres. Unsaturated soil with negative pressure head has matric suction; an unsaturated effective-stress formulation such as Bishop's form is needed:

\[
\sigma'=(\sigma-u_a)+\chi(S_e)(u_a-u_w)
\]

where `χ` must be selected/calibrated for the chosen soil model. Do not interpret negative `h` as positive pore pressure and do not silently discard suction.

### 6.5 Reduced transient-diffusion alternative

For a first computational prototype, Iverson (2000) gives a reduced transient pore-pressure diffusion approximation derived from a linearised Richards-equation treatment near saturation, with approximately constant hydraulic diffusivity and conductivity. A governing diffusion form is:

\[
\boxed{\frac{\partial\psi}{\partial t}=D_0\cos^2\alpha\;\frac{\partial^2\psi}{\partial Z^2}}
\]

where `ψ` is pore-water pressure, `Z` is vertical depth, `D0` is a characteristic hydraulic diffusivity (m²/s), and `α` is slope angle. The characteristic transient response time at depth `H` scales as:

\[
t_c\sim\frac{H^2}{D_0}
\]

For a single constant-intensity rainfall pulse, the short-term pressure-head response at a candidate slip depth `Z` can be written in the reduced model as:

\[
\psi(Z,t)=\psi_0(Z)+Z\frac{I_z}{K_z}R(t^*),\quad 0\leq t^*\leq T^*
\]

\[
\psi(Z,t)=\psi_0(Z)+Z\frac{I_z}{K_z}\left[R(t^*)-R(t^*-T^*)\right],\quad t^*>T^*
\]

with:

\[
t^*=\frac{4D_0\cos^2\alpha}{Z^2}t,\qquad
T^*=\frac{4D_0\cos^2\alpha}{Z^2}T
\]

and response function:

\[
R(t^*)=\sqrt{\frac{t^*}{\pi}}\exp\left(-\frac{1}{t^*}\right)
-\operatorname{erfc}\left(\frac{1}{\sqrt{t^*}}\right).
\]

Here `I_z` is the effective infiltrating rainfall flux normal to the slope (m/s), `K_z` is the corresponding saturated/near-saturated hydraulic conductivity (m/s), `D_0` is characteristic hydraulic diffusivity (m²/s), `Z` is the slip depth coordinate (m), `T` is pulse duration, and `ψ_0(Z)` is initial pressure head. For multiple rainfall pulses, apply the appropriate superposition of pulse responses; convert rain supply to infiltration flux using a surface boundary/runoff model rather than assuming all rain infiltrates. This approximation assumes near-saturated initial conditions and simplified soil hydraulic behaviour; do not apply it uncritically to dry, layered or strongly nonlinear unsaturated profiles. The solver must document the exact adopted derivation, boundary response and parameter calibration.

Reference: Iverson, R.M. (2000), *Landslide triggering by rain infiltration*, Water Resources Research 36(7), 1897–1910. DOI: [10.1029/2000WR900090](https://doi.org/10.1029/2000WR900090).

### 6.6 TRIGRS is a model, not a label

USGS TRIGRS solves transient rainfall infiltration using analytical solutions to one-dimensional vertical-flow PDEs for saturated/unsaturated conditions and computes infinite-slope factor of safety cell-by-cell. It includes material-property heterogeneity, variable rainfall step series and runoff routing options. The current repository does **not** implement TRIGRS. To call this module “TRIGRS”, the implementation must meet the published model's governing equations/input conventions and validation. Consider integrating the official model or implementing a clearly named, independently tested reduced solver first.

Reference: Baum, R.L., Savage, W.Z. & Godt, J.W. (2008), USGS Open-File Report 2008–1159, DOI: [10.3133/ofr20081159](https://doi.org/10.3133/ofr20081159). Also see the [USGS TRIGRS model description](https://data.usgs.gov/modelcatalog/model/dc8785f6-588d-4e97-ac8d-7ee9753c860b).

### 6.7 Infinite-slope factor of safety

For a shallow translational slide on an idealized planar slope, using vertical depth `z` and slope angle `α`:

\[
\boxed{FoS=\frac{c'+\left(\gamma z\cos^2\alpha-u\right)\tan\phi'}
{\gamma z\sin\alpha\cos\alpha}}
\]

where:

- `c'`: effective cohesion (kPa),
- `φ'`: effective friction angle (degrees),
- `γ`: soil bulk unit weight (kN/m³),
- `z`: vertical soil depth to the assumed failure plane (m),
- `u`: pore-water pressure on the plane (kPa),
- `α`: slope angle (degrees).

The exact depth convention must match the adopted formula and code. The model is appropriate only for the assumed shallow translational mechanism; it does not represent every rockfall, wedge failure, rotational slide, deep-seated movement, debris flow or structure-controlled failure.

For each pixel/soil unit, parameters must come from site/soil/lithology data. Use Monte Carlo or Bayesian propagation of measured parameter uncertainty. The reported fraction of draws with `FoS < 1` is:

\[
P(FoS<1\mid\text{assumed/measured parameter distributions})
\]

It is a **mechanical exceedance fraction under the parameter distributions**, not automatically the calibrated probability of a landslide event in the next hour/day. Rename the current `p_failure` field unless and until an event-based calibration establishes that probability interpretation.

For a near-flat or invalid cell, return `NOT_APPLICABLE` / `NO_DATA` as appropriate. Do not fabricate `FoS=10` and `P=0`. Do not impose a blanket 15° lower ML cut-off: the current feature table contains 17/80 positive samples below 15°.

### 6.8 Physics module output contract

At minimum:

```text
status: READY | NO_DATA | STALE_INPUT | OUT_OF_DOMAIN | NOT_APPLICABLE
mechanism_scope: shallow_translational | ...
slip_depth_m + uncertainty
soil_parameter_source + uncertainty
initial_state_source + timestamp
rainfall_series_source + freshness
pressure_head_at_slip_plane_m
pore_pressure_kpa
unit_weight_kn_m3
cohesion_kpa, friction_angle_deg
fos_median, fos_interval
mechanical_exceedance_fraction
solver_name + version + configuration hash
```

If required input is missing, the calculation must not silently fall back to the current constants. The backend should report “physics assessment unavailable” and retain the separate threshold-screening status.

---

## 7. Non-negative constrained meta-learner

### 7.1 Model form

Only fuse base-model outputs that have the same prediction target and forecast horizon and are calibrated using independent data. Do not pass the raw mechanical exceedance fraction into a probability logit unless it has first been calibrated to the same event target. After calibration, clip probabilities to `[ε, 1−ε]` (for example, a documented numerical ε) before applying `logit`, so exact zero/one predictions cannot produce infinities. A suitable monotonic logistic stack is:

\[
\boxed{p_{fuse}=\sigma\left(\beta_0+
\beta_{ML}\operatorname{logit}(p_{ML})+
\beta_{phys}\operatorname{logit}(p_{phys})+
\beta_{ID}\log(1+R_{ID})\right)}
\]

with:

\[
\beta_{ML}\ge0,\qquad\beta_{phys}\ge0,\qquad\beta_{ID}\ge0
\]

and unconstrained intercept `β0`. `σ(x)=1/(1+e^-x)`. A non-negative coefficient prevents the stack from learning that a higher input risk score should reduce fused odds, but it does not guarantee calibration, predictive skill, or causal validity.

If the physics input is only `P(FoS<1 | parameter draws)`, retain that name and do not call it an event probability. First establish an event-calibration layer or use a physically meaningful, monotone stability feature (for example a validated transformed FoS distribution). The same requirement applies to the ML output.

### 7.2 Fitting objective

Given OOF feature rows `x_i`, labels `y_i`, and logistic prediction `p_i=σ(β0+x_i^Tβ)`, fit:

\[
\mathcal{L}(\beta_0,\beta)=
-\sum_i w_i\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right]
+\frac{\lambda}{2}\|\beta\|_2^2
\]

subject to `β_j >= 0`. The intercept is not penalized. Use a bounded optimizer (e.g. `scipy.optimize.minimize` with L-BFGS-B bounds, or an equivalent constrained solver). Weights `w_i` must account for case-control sampling and any spatial/event grouping design; the current 1:3 sampled class ratio must not be mistaken for real event prevalence.

### 7.3 Correct stacking protocol

1. Freeze the outer held-out test groups/time period before training.
2. Generate base-model predictions out-of-fold for every training row using **spatial/event groups**, with all rows tied to one landslide incident or local cluster held in the same fold.
3. Calibrate base predictions using only training-fold/OOF data, never the outer test.
4. Train the constrained meta-learner on those OOF base predictions.
5. Refit base models on the full training partition; score the untouched outer test.
6. Apply the frozen base calibrators and stack to the outer test exactly once.
7. Repeat outer evaluation over independent time blocks and spatial blocks where sample volume permits. Bootstrap uncertainty by event/site/group, not independent rows.
8. Report PR-AUC, ROC-AUC, Brier score, reliability/calibration curves, precision, recall, false alarms per area/time, lead time and uncertainty intervals. Report performance separately by region and mechanism.

### 7.4 Do not double-count rainfall

`R_ID` is a function of rainfall and is likely correlated with the ML rainfall inputs. Test model ablations: ML only, physics only, threshold only, ML+physics, ML+threshold, physics+threshold, full stack. Retain `β_ID` only if OOF and independent holdout evidence demonstrates incremental value. Constrained stacking cannot repair duplicated features, label bias, weak base models or leakage.

### 7.5 Current artifact finding

`artifacts/fusion_report.json` reports the fitted coefficients:

- ML logit weight `+0.237`;
- physics logit weight `−0.088`;
- ID weight `+0.625`;
- intercept `−1.001`.

That is not a non-negative stack. On the report's 77-row test set (11 positives), the learned meta-model has ROC-AUC 0.517, PR-AUC 0.177, recall 0.636 and Brier 0.264; the fixed blend has ROC-AUC 0.686 and PR-AUC 0.272, although the fixed blend is also an unvalidated heuristic and should not be deployed. The meta-learner is therefore not approved for production.

---

## 8. Quality filtering and provenance for the 10,408 GSI-labelled records

### 8.1 What is actually in the supplied file

`ml_pipeline/gsi_ner_landslides.csv` has 10,408 rows and 54 columns. Its state counts are:

| State field in CSV | Rows |
|---|---:|
| Mizoram | 2,042 |
| West Bengal | 1,862 |
| Nagaland | 1,632 |
| Manipur | 1,575 |
| Arunachal Pradesh | 1,048 |
| Meghalaya | 865 |
| Sikkim | 693 |
| Assam | 624 |
| Tripura | 67 |
| **Total** | **10,408** |

The standard eight-state Northeast India set is Arunachal Pradesh, Assam, Manipur, Meghalaya, Mizoram, Nagaland, Sikkim and Tripura. West Bengal is not one of the eight states; its 1,862 records must be maintained as a separate adjacent Darjeeling/Kalimpong/NH-10 research region, not counted as NER. Under that definition, the supplied file has **8,546 rows in the eight-state subset** and 1,862 West Bengal rows. `process_gsi_ner.py` currently includes West Bengal in `ner_states`, which must be corrected.

The file's `INITIATION` field has 3,335 non-zero year values and 7,073 zero/unknown values. A year alone is not a date/time precise enough to align an event to hourly/daily rainfall windows. Unknown/zero is not a negative event.

### 8.2 Data quality findings and risks

- **Geometry and coordinate precision:** 9,790 unique coordinate pairs occur in 10,408 rows. There are 389 repeated-coordinate groups covering 1,007 records. These may represent duplicates, multiple events at a known site, or generalized centroid locations. Resolve them using source identifiers, event dates, geometry overlap and report provenance; never drop them solely because coordinates match.
- **Location accuracy:** many records have kilometre-scale accuracy. In the NASA-derived event inventory, the location accuracy distribution includes 193 records at 5 km, 117 at 1 km, 114 at 10 km, 102 at 25 km, 75 at 50 km, 27 unknown and only 14 labelled exact. This is not adequate to sample a single 30 m terrain pixel as if it were the landslide scarp location.
- **Event time:** `INITIATION` is often a year only. This cannot align a point to hourly or daily rainfall windows. A year-only event may support long-term susceptibility/inventory mapping, but not a precise rainfall-trigger label.
- **Administrative fields:** trim whitespace, normalize case, use an authoritative state/district code registry and keep the original field. Never silently merge ambiguous place names.
- **Trigger and movement taxonomy:** normalize source-specific vocabularies while preserving raw values. Rainfall-triggered shallow translational slides are not interchangeable with rockfalls, rockslides, debris flows, deep-seated failures or unknown mechanisms.
- **Provenance:** the supplied CSV and Parquet-related scripts do not, by themselves, establish an authoritative GSI source, reuse licence, complete data dictionary, CRS, download checksum or transformation history. A third-party object-store URL and a TLS-verification bypass are not proof of official provenance. Verify directly with the data owner before publishing or training on the data.
- **Missingness:** zero/blank/unknown must be represented as unknown, not a valid year, valid trigger, or negative label.

### 8.3 Required ingestion and quality filter

Keep an immutable raw copy and create a versioned normalized table. Each row should include at least `source_dataset`, `source_record_id`, `source_url_or_document`, `source_license`, `retrieved_at`, `raw_row_hash`, `original_geometry`, `normalized_geometry`, `crs`, `location_accuracy_m`, `event_start`, `event_end`, `time_precision`, `mechanism_raw`, `mechanism_normalized`, `trigger_raw`, `trigger_normalized`, `adjudication_state`, and `quality_tier`.

Apply the following checks in order:

1. **Authority and rights:** record the data owner, authoritative download location, reuse terms, version/date and checksum. Quarantine material whose lineage or permission cannot be established.
2. **Geographic validity:** parse geometry; verify source CRS; transform to EPSG:4326 for interchange; validate finite longitude/latitude and expected state bounds. Flag points outside the stated state/region rather than silently clipping them.
3. **Administrative normalization:** reconcile spelling, whitespace and boundary changes with authoritative codes; preserve raw values and boundary vintage.
4. **Geometry precision:** attach the stated horizontal uncertainty. Do not treat a town centroid or 5–50 km geocoded point as an exact event point. Buffer sampling or probabilistic location sampling is allowed only when uncertainty is explicitly propagated.
5. **Temporal validity:** parse dates and precision. Preserve year-only values as year-only. Require event-time precision compatible with the rainfall product and prediction horizon for rainfall-trigger training.
6. **Mechanism and trigger:** retain only mechanism/trigger categories relevant to the target model. Keep unknown and mixed cases for inventory/susceptibility analyses where appropriate, but do not silently assign rainfall trigger.
7. **Duplicate adjudication:** use event IDs, reports, geometry, time windows and source provenance. Store duplicate/related-event links and adjudication decisions; do not blindly drop repeated coordinates.
8. **Completeness and label semantics:** distinguish `confirmed_event`, `probable_event`, `unverified_report`, `no_report`, and `verified_non_event`. The absence of a catalog record is not a negative event.
9. **Spatial and temporal leakage:** group all records from one incident, source report, slope unit or correlated event cluster in the same fold. Keep held-out years and geographies isolated from preprocessing and model selection.
10. **Auditability:** produce row counts at every filter, reasons for removal/quarantine, geographic coverage maps and a machine-readable quality report.

### 8.4 Recommended data tiers

| Tier | Minimum evidence | Permitted use |
|---|---|---|
| **A — event-calibration eligible** | Verified lineage/rights; valid event geometry with uncertainty compatible with model grid; timestamp/precision compatible with rainfall cadence; relevant mechanism and trigger evidence. | Rainfall-trigger ML, event calibration, carefully designed backtesting. |
| **B — coarse/weak event evidence** | Credible event record but coarse location/time or incomplete trigger/mechanism. | Inventory and coarse regional susceptibility; sensitivity analysis. Not a point-level hourly rainfall label. |
| **C — spatial inventory only** | Plausible location/polygon but no useful event time or trigger evidence. | Static susceptibility/inventory mapping with uncertainty. Not dynamic trigger training. |
| **Quarantine** | Invalid geometry, conflicting record, unverified lineage/rights, impossible attributes or unresolved duplication. | No model input until adjudicated. |

These are project quality tiers, not an official GSI classification. The row count 10,408 is not the number of usable training labels. The target must be assessed after provenance and quality adjudication. Public GSI material describes a national landslide inventory; a separate 2025 government summary gives different NER totals and should not be used to validate this supplied file without matching definitions and source versions.

---

## 9. NASA event inventory and current feature-table audit

### 9.1 What is in the supplied files

- `ml_pipeline/real_events.csv`: 647 records, 646 labelled NASA COOLR/GLC and one manually verified record; dates range from 11 April 2007 to 13 June 2024. Coordinates are not all precise; most are multi-kilometre geolocations.
- `ml_pipeline/features.csv`: 320 rows, comprising 80 positive samples and 240 negative/control samples (160 temporal and 80 spatial). There are 80 unique positive event IDs. This is only a subset of the event inventory, not a complete feature table for all 647 events.
- Positive feature years cover 2007–2018 and 2024, with no 2019–2023 records in this table. The absence is a coverage gap, not evidence that no events occurred.
- A large share of the positive locations are too coarse for extracting a specific 30 m terrain pixel. Only two of the 80 positive feature records are labelled exact in the current accuracy field.
- The archive does not contain a complete, auditable feature-builder pipeline that deterministically regenerates every feature row from immutable raw rainfall/soil/terrain sources and records the exact source timestamp, pixel/cell and extraction uncertainty.

### 9.2 Current model input hazards

`ml_engine.py` uses rainfall windows, maximum hourly rainfall, a soil-moisture feature, slope and elevation. Missing values are silently filled using constants (including rainfall zero and a nominal moisture value); the maximum-hourly-rain fallback is derived from a 24-hour total. Such substitutions create plausible-looking but unobserved values. Missingness must remain explicit, and inference should return `INSUFFICIENT_INPUT` or use an independently validated missing-data model.

The current code applies a hard 15° slope condition. The feature table has 17 of 80 positive rows below this cutoff. A physical mechanism may be slope-dependent, but an unreferenced threshold that filters real positive records is not justified. It must be removed or supported by an independently validated target/mechanism definition. Do not assume one slope cutoff fits all landslide types.

The feature set is case-control sampled at 1:3 positive:negative. Its apparent class prevalence is designed, not the natural event prevalence. Unweighted model probabilities trained on this sample cannot be interpreted as operational probabilities without prevalence correction and calibration on representative deployment data. Temporal and spatial controls require evidence that the sampled control location/time was genuinely observed and not merely absent from the inventory.

### 9.3 Current evaluation is not sufficient

The current time-based test contains 77 rows and only 11 positives. There are 50 spatial groups appearing on both sides of the train/test split, so the split does not fully isolate geography. Row-level bootstrap confidence intervals would overstate independent information. One reported model threshold is zero and predicts all examples positive, yielding full recall but a 100% false-positive rate. This is not useful warning skill.

`artifacts/fusion_report.json` reports the following current test results (77 rows / 11 positives):

| Model | ROC-AUC | PR-AUC | Precision | Recall | False-positive rate | Brier |
|---|---:|---:|---:|---:|---:|---:|
| Threshold/ID feature | 0.643 | 0.218 | 0.175 | 0.909 | 0.712 | 0.706 |
| Physics | 0.671 | 0.349 | 0.143 | 1.000 | 1.000 | 0.186 |
| XGBoost | 0.579 | 0.206 | 0.164 | 0.909 | 0.773 | 0.275 |
| Fixed blend | 0.686 | 0.272 | 0.167 | 0.909 | 0.758 | 0.192 |
| Learned meta-model | 0.517 | 0.177 | 0.146 | 0.636 | 0.621 | 0.264 |

These values are small-sample prototype diagnostics, not reliable operational estimates. The physics and threshold precision/recall values depend on the report's chosen operating threshold; the physics threshold predicts all test examples positive. Recompute all metrics with an untouched spatial/event/time-blocked holdout and a declared operating policy. Do not promote the current XGBoost or fusion artifacts.

### 9.4 Rebuild the ML data pipeline before training

Create a deterministic, versioned pipeline with these stages:

1. Import and version raw event records; resolve provenance, location uncertainty and event-time precision.
2. Harmonize event geometries and create incident/event groups; preserve related-event relationships.
3. Choose a declared prediction target, e.g. `rainfall-triggered shallow translational slide within region R and horizon H`. Do not mix all landslide mechanisms by default.
4. Extract rainfall at the event time and spatial support that matches its accuracy. Record rainfall source/product, cell/station, native cadence, accumulation windows and missingness. Reanalysis can support historical context but must not be described as real-time observation.
5. Extract terrain and geology at a scale compatible with event-location uncertainty. For coarse locations, use distributional summaries over the uncertainty region rather than one pixel.
6. Construct controls using a documented positive-unlabelled/case-control design. Exclude known events and their temporal/spatial neighbourhoods; distinguish `verified_non_event` from `no_inventory_record`.
7. Split by site/landslide incident and time before any feature selection, imputation, scaling, calibration or tuning.
8. Fit base models and calibration within folds; generate OOF predictions for stacking.
9. Evaluate outer held-out regions/time blocks and report prevalence-aware calibration, PR-AUC, false alarms per area/week or catchment-season, missed events, lead-time and confidence intervals.
10. Store data, code, model, calibration and feature-schema versions with every model artifact.

A baseline can begin with a transparent regularized logistic model and a simple physical/threshold comparator. Complexity must be earned by independent test improvement, not by adding a model because it is available.

---
## 10. Susceptibility layer and terrain-context retrieval

### 10.1 Current implementation findings

`backend/app/services/susceptibility_service.py` points at a Bhuvan WFS URL and an assumed layer name, but the supplied probe output does not establish that the service currently publishes the required landslide-susceptibility layer. The upstream request is disabled by default. The local `sikkim_susceptibility.geojson` contains 11 polygons but has no verifiable source, licence, map scale, vintage, CRS declaration or transformation history in the archive. The service labels the local layer as an official GSI/NLSM source without supporting provenance. That attribution must be removed until proven.

The HTTP client disables TLS certificate/hostname verification. This must be restored. A failed or empty upstream query must not silently be represented as a valid official product. Outside the local polygon coverage, the service currently returns a generic `Moderate / 0.50` value; this fabricates certainty where there is no mapped value. Return `UNKNOWN_OUTSIDE_COVERAGE` instead.

The current point-in-polygon implementation must be checked for CRS compatibility and interior rings/holes. A WFS BBOX query is not a vector-tile implementation. Do not report streaming or live susceptibility when a static local GeoJSON is actually being returned.

### 10.2 Data-source verification contract

Before an upstream layer is used, record and test:

- provider/owner and direct source URL;
- WFS/OGC service version, `GetCapabilities` response and exact `typeName`/layer identifier;
- layer title, abstract, CRS, geometry type, attribute schema and coverage extent;
- publication date, update frequency, scale/resolution and known accuracy;
- access policy, API key/authentication and licence/reuse terms;
- pagination, spatial filter, timeout, rate limits and server status;
- a sample query against independently known locations and a saved response checksum.

A 200 HTTP status does not mean the requested layer exists or that its data are suitable. Cache verified immutable source versions with retrieval timestamps. Treat a susceptibility map as a static or slowly updated prior, not a live measurement. Retrieve it on demand for the triggered region and cache by layer version and region geometry.

### 10.3 Context hierarchy and missing values

For each triggered tile, request only available and appropriate layers: validated susceptibility class/score; DEM, slope and aspect; geology/lithology; soil texture and hydraulic parameters; land cover/vegetation; drainage and road-cut context where available; rainfall fields; and soil moisture observations/reanalysis. Track each layer's `AVAILABLE`, `STALE`, `NO_COVERAGE`, `ACCESS_DENIED`, `SOURCE_ERROR` or `NOT_APPLICABLE` status. A missing layer cannot silently become a numeric default or be converted into lower risk.

---

## 11. Automatic orchestration, tiles, alerts and local reports

### 11.1 Automatic trigger and job lifecycle

Use a durable job/event state machine. Suggested trigger states:

`OBSERVED → SCREENED → TRIGGERED → ENRICHING → MODELLED → PUBLISHED → CLOSED`

Failure states should be explicit (`INSUFFICIENT_DATA`, `SOURCE_UNAVAILABLE`, `MODEL_FAILED`, `REVIEW_REQUIRED`, `CANCELLED`) and retryable where safe. Every job must preserve input timestamps, source versions, threshold/model versions, configuration hash, processing timestamps and failure reason.

Idempotency key suggestion: `region_id + threshold_id + accumulation_window_end + source_snapshot_version`. Alert deduplication must additionally consider an active alert episode and its cooldown/clearance policy. A threshold crossing should create a candidate event; it should not automatically message the public until the region-specific validation and operating procedure are approved.

### 11.2 Dynamic versus static data

Do not repeatedly download static susceptibility and DEM data with every rainfall update. Ingest/cache validated static layers once, indexed by region and version. Fetch or refresh them on demand when a triggered region is not cached or when the provider has published a newer version. Live rainfall and soil observations are time series and require continuous freshness monitoring. Forecasts, satellite estimates, reanalysis and field observations must keep separate source/type labels.

Candidate infrastructure in the first deployment can be a modular backend with a scheduler, durable queue/worker, Postgres/PostGIS, object storage for raster/tile products and a model registry. The exact technologies should be selected against expected event rate, institution deployment constraints and operational support; do not add distributed infrastructure before needed.

### 11.3 Risk tiles and compact delivery

For raster output, prefer Cloud Optimized GeoTIFF (COG) or an equivalent tiled raster with overview levels and compression. For vector hazard zones or alert footprints, use vector tiles (MVT/PMTiles) or compressed GeoJSON for small regions. Return a manifest with:

```json
{
  "region_id": "...",
  "event_id": "...",
  "valid_time": "...",
  "prediction_horizon": "...",
  "risk_layer_uri": "...",
  "encoding": "COG|MVT|PMTiles|GeoJSON.gz",
  "crs": "...",
  "resolution_m": 0,
  "model_version": "...",
  "threshold_id": "...",
  "uncertainty_layer_uri": "...",
  "data_freshness": {},
  "provenance": []
}
```

The `0` is a schema placeholder, not a real resolution. Every tile needs a no-data mask and explicit `UNKNOWN` state. Use risk quantiles/uncertainty so low-confidence areas are not rendered as confidently safe.

### 11.4 Alert registry and future authority integration

Persist alerts as records with alert ID, originating trigger, footprint, severity, confidence/uncertainty, observed/forecast evidence, valid-from/until, created/updated times, status, recipients, delivery attempts, acknowledgements and audit history. Suggested lifecycle: `DRAFT → ACTIVE → UPDATED → CLEARED/EXPIRED`, with `WITHDRAWN` for corrections. Every change is append-only audit history.

In-app notification can be an initial channel. SMS/email/WhatsApp and authority dispatch require recipient consent/authorisation, approved severity/action matrix, message templates, escalation and fallback procedures, delivery receipts, duplicate suppression and human governance. The prototype must not claim official warning capability or send authority alerts without institutional agreement and a validated standard operating procedure.

### 11.5 Local complaints and field reports

A report intake should accept an approximate location/geometry, location accuracy, observation timestamp, submission timestamp, reporter category (public/official, with privacy controls), optional image, description, consent and contact preference. Validate uploads, protect personal information, restrict access, retain provenance and record moderation/adjudication status (`RECEIVED`, `NEEDS_REVIEW`, `VERIFIED`, `REJECTED`, `DUPLICATE`). A complaint/report is a situational observation, not automatically a confirmed landslide label or a training example. Provide an acknowledgement/reference ID and escalation workflow for urgent reports.

### 11.6 Explainability

The explanation shown to a user should be generated from saved evidence, not a free-form guess. Include: which rainfall window crossed which named threshold; input rainfall values and timestamps; freshness and spatial resolution; susceptibility class/source; slope/soil/geology context; estimated pore pressure and FoS interval; ML contribution summary; fused score/calibration and known limitations. SHAP may be used for model attribution only after correct fold/model setup; it is not causal explanation. A language model may translate structured evidence into plain language, but must not add facts not present in the evidence payload.

### 11.7 Historical replay and operations dashboard

Historical backtesting must replay information **as it would have been available at the time**, including product latency and missing data. It should measure hit/miss rate, false alerts per catchment-week/area, warning lead time, alert duration, precision/recall, calibration, spatial overlap and performance by region/mechanism/season. Avoid evaluating only on event dates with perfect hindsight. The dashboard should expose ingestion freshness, source health, job backlog, failures, model versions, coverage, drift, alert lifecycle, complaints, and backtest reports. It is an observability and review surface; the scheduler/worker performs automatic monitoring independently.

---

## 12. File-by-file correction register

| File / area | Finding | Required action | Priority |
|---|---|---|---|
| `backend/app/services/threshold_monitor.py` | Curves are assigned by fuzzy district substring; daily Sikkim equations are treated as hourly; wrong Kalimpong equation; Koley's North Sikkim corridor curve missing; `rain_1h_mm` unused; only 24h rainfall is divided by arbitrary duration; fixed 150 mm/7d trigger unsupported. | Replace with a threshold registry and dimension-safe evaluator. Use exact region geometry IDs and explicit curve duration units/ranges. Add appropriate local/regional candidates only after study-scope mapping. Return `NO_VALID_THRESHOLD` for unsupported regions. Keep observed and forecast triggers distinct. | P0 |
| `backend/app/services/terrain_service.py` | DEM georeferencing/provenance is incomplete; 30 m fixed x/y spacing; slope/aspect source consistency unclear; default south aspect at boundaries/flats; pixel mapping and NoData unclear. | Recover original DEM metadata/source tiles; validate transform/CRS/vertical datum/NoData; compute derivatives in projected metric CRS or use WGS84 geodesic spacing; null invalid aspect; validate against a known GIS reference. | P0 |
| `backend/app/services/physics_engine.py` | Hardcoded depth/soil parameters; root-zone moisture used as slip-plane saturation; arbitrary rainfall boosts; no transient infiltration PDE; slope<2° hardcoded FoS=10. | Separate infiltration solver from limit-equilibrium solver. Implement Richards or independently validated reduced-diffusion model only when required hydraulic inputs exist. Remove fake defaults and return `INSUFFICIENT_INPUT`. Keep Monte Carlo as parameter uncertainty, not claimed event probability. | P0 |
| `backend/app/services/susceptibility_service.py` | Upstream WFS layer not verified; local 11-polygon layer falsely attributed; TLS verification disabled; default Moderate 0.50 outside coverage. | Verify provider/layer/CRS/licence; restore TLS verification; add explicit coverage status and unknown response; handle holes/CRS; version static cache. | P0 |
| `backend/app/services/ml_engine.py` | Missing values silently imputed to plausible constants; arbitrary slope cutoff; model target/probability semantics unclear. | Define target/horizon and feature contract; fail closed on missing critical input; remove unjustified cutoff; keep missingness indicators only if training supports them. | P0 |
| `backend/app/services/fusion_model.py` | Negative physics coefficient; uncalibrated heuristic fallback and risk override; likely rainfall double-counting; current artifact weak. | Implement non-negative OOF stack, compare ablations, calibrate independently; no heuristic fallback. Return `UNAVAILABLE` if approved model bundle is absent/incompatible. | P0 |
| `ml_pipeline/train_ml.py` | Training data and features not reproducibly rebuilt from documented sources; small holdout and possible spatial leakage. | Rebuild auditable event/feature/control pipeline with uncertainty, grouping, nested validation, OOF stack and prevalence-aware calibration. | P0 |
| `process_gsi_ner.py`, `download_gsi_parquet.py` | West Bengal treated as standard eight-state NER; source/rights not authenticated; TLS bypass. | Correct state grouping; authenticate source and licence; remove TLS bypass; validate schema/CRS; publish quality-tier report and checksums. | P0 |
| `ml_pipeline/features.csv` and artifacts | Current features not sufficiently traceable; old artifacts not version compatible or trustworthy. | Preserve as experimental historical snapshot; do not overwrite silently. Recreate from pipeline and version all artifacts/dependencies. | P0 |
| API/application layer | No demonstrated live API, scheduler, queue, durable state, tile publishing, alerts, complaint intake or authority adapter in supplied archive. | Design and implement after data/physics contracts are approved. Add integration tests for full automatic trigger-to-tile lifecycle. | P1 |

### 12.1 API/data contracts to introduce

Every service should exchange typed, versioned objects. At minimum, define `Observation`, `ThresholdDefinition`, `ThresholdEvaluation`, `TriggerEvent`, `RegionalContext`, `PhysicsAssessment`, `MLAssessment`, `FusionAssessment`, `RiskTileManifest`, `Alert`, and `FieldReport`. Every model output should include status, score or interval, target/horizon, timestamp, source/model/config version and reason codes. Avoid positional dictionaries with silent defaults.

---

## 13. Blockers that need external evidence or a project decision

| Blocker | Why it blocks implementation | Required evidence / decision |
|---|---|---|
| Live rainfall credentials and coverage | Public documentation does not prove station-level hourly coverage for every target district or production API access. | Obtain IMD API registration/permissions; test exact endpoints, sampling frequency, spatial coverage and terms. Evaluate IMERG fallback with measured local bias. |
| Regional threshold study polygons | Papers describe sites/corridors/study areas, not always current district boundaries. | Digitise verified study extents and map them against operational regions; approve which tiles each curve is allowed to cover. |
| Local curve coverage | Not every target district has a verified equation. | Use a documented regional curve only when its spatial/mechanism scope is defensible; otherwise provisional Caine or `NO_VALID_THRESHOLD` as policy permits. |
| Soil hydraulic properties and failure depth | DEM and surface/root-zone satellite moisture do not identify slip depth or hydraulic parameters. | Obtain soil/lithology maps, field sampling/in-situ moisture or piezometer data, depth estimates and parameter uncertainty; define pedotransfer-model policy where measurement is absent. |
| Susceptibility layer | Local polygons and WFS endpoint are not authenticated. | Obtain official layer/service metadata, licence, CRS, scale, version and sample response from NRSC/GSI/other owner. |
| GSI inventory source/rights | Supplied file provenance and licence are unresolved. | Get official source URL, data dictionary, record IDs, date precision, geometry accuracy and reuse permission. |
| Training labels and verified negatives | Missing catalogue entries are not confirmed non-events; event timestamps/locations can be too imprecise. | Design adjudication/control sampling; collect local incident reports and known observation coverage. |
| Ground-truth instrumentation | Physics model needs pore pressure/moisture/depth validation. | Identify pilot slopes, sensors, maintenance plan and responsible institution. |
| Alerting authority and SOP | Public warning is a safety-critical institutional action. | Secure authority partnership, approved recipient registry, escalation thresholds, message approval and liability/governance. |
| Prediction target | “Risk” conflates susceptibility, failure probability and impact. | Define target mechanism, spatial unit, horizon, intended action and acceptable false-alarm/missed-event tradeoff. |

### 13.1 Known data-source limitations

- IMERG Early Run is a near-real-time satellite estimate with latency and kilometre-scale cells; it is a useful regional data source, not a substitute for slope-level rain gauges.
- ERA5-Land is a reanalysis/land-model product; it is useful for historical features and slow context, not live point soil moisture.
- SMAP soil moisture is coarse and is not pore pressure at a slip surface.
- A susceptibility layer and DEM are static/slow-changing context. Their availability does not mean the full hazard pipeline is live.

---

## 14. Implementation sequence after review approval

Do not start with XGBoost or dashboard polish. The safe implementation order is:

1. **Data contracts and provenance:** registry schemas, source manifests, region IDs/geometries, unit types, freshness/NoData semantics and immutable raw data store.
2. **Threshold engine correction:** implement curve registry, native-unit conversions, exact geometry applicability, duration evaluation, tests for unit errors and no-valid-threshold state.
3. **Terrain data verification:** recover DEM origin/metadata, georeference and NoData; derive slope/aspect consistently; benchmark with GIS reference.
4. **Hydrology/physics design:** decide Richards versus validated reduced model; identify parameters and boundary conditions; make a small reproducible benchmark before integration.
5. **Susceptibility provider adapter:** verify an official source or clearly label the local research layer as unverified and prevent operational use.
6. **Event data curation:** quality-tier GSI and NASA records; resolve rights, event types, dates/locations and control strategy.
7. **Reproducible ML pipeline:** feature extraction, grouped validation, calibration, base-model comparisons, OOF predictions and non-negative fusion. Only then train an updated model.
8. **Orchestration and output:** automatic scheduler/queue, trigger event state, lazy context retrieval, risk tile generation, persistence and in-app alert registry.
9. **Backtesting and explanation:** event replay with data latency, per-region performance, false-alarm policy, evidence-backed explanation and monitoring.
10. **Pilot/authority readiness:** field validation, shadow mode, human review and institutional approval before public/authority warning delivery.

### 14.1 Acceptance criteria before enabling automatic alerting

- Each threshold has exact units, validity range, source, study geometry and approved status.
- Every required observation has traceable provenance, quality and freshness; no missing value is converted to zero or fabricated default.
- Terrain derivatives are reproducible from source DEM and independently benchmarked.
- Physics solver passes published benchmark and pilot-data checks; parameter uncertainty is reported separately from event probability.
- ML and fusion are evaluated on untouched spatial and temporal groups with event-level confidence intervals and calibration.
- A non-negative meta-learner has no negative risk weights; OOF and test isolation are demonstrated; ablations show incremental value.
- No-data, stale-source, timeout, partial-window and model-failure scenarios fail explicitly and safely.
- Trigger-to-alert is automatic, idempotent, auditable and load-tested; deduplication/clearance rules are documented.
- Historical replay demonstrates the chosen operational trade-off and reports false alarms per area/time.
- Authority notification is disabled until formally authorised and tested under an approved SOP.

---

## 15. Review checklist and approval record

Peer reviewer should explicitly approve or request changes for:

- [ ] Regional threshold equations, native units, duration bounds and study footprints.
- [ ] Use of Caine only as a provisional fallback where no relevant local/regional curve exists.
- [ ] WGS84 terrain spacing equations and DEM metadata recovery plan.
- [ ] Richards/reduced-diffusion infiltration model and required hydraulic inputs.
- [ ] Infinite-slope applicability and parameter calibration strategy.
- [ ] GSI/NASA provenance, licence, quality tiers, uncertainty and negative-control design.
- [ ] Non-negative OOF meta-learner and validation protocol.
- [ ] Automatic orchestration, alert governance, local-report verification and authority integration boundaries.

**Approval state:** Pending. No scientific parameter or model correction is considered approved for operational deployment until reviewed. The next engineering change set should implement the accepted decisions with tests and a before/after report; it should not quietly broaden scope or fill unresolved values with constants.

---

## 16. References

1. Harilal, G. T., Madhu, D., Ramesh, M. V. & Pullarkatt, D. (2019). *Towards establishing rainfall thresholds for a real-time landslide early warning system in Sikkim, India*. DOI: [10.1007/s10346-019-01244-1](https://doi.org/10.1007/s10346-019-01244-1).
2. Koley, B. et al. (2019). *Assessment of rainfall thresholds for rain-induced landslide activity in North Sikkim road corridor in Sikkim Himalaya, India*. DOI: [10.9734/jgeesi/2019/v19i330086](https://doi.org/10.9734/jgeesi/2019/v19i330086).
3. Dikshit, A. & Satyam, D. N. (2018). *Estimation of rainfall thresholds for landslide occurrences in Kalimpong, India*. DOI: [10.1007/s41062-018-0132-9](https://doi.org/10.1007/s41062-018-0132-9).
4. Caine, N. (1980). *The rainfall intensity-duration control of shallow landslides and debris flows*. DOI: [10.1080/04353676.1980.11879996](https://doi.org/10.1080/04353676.1980.11879996).
5. Mandal, S. & Sarkar, S. (2021). *Estimation of rainfall threshold for the early warning of shallow landslides along National Highway-10 in Darjeeling Himalayas*. DOI: [10.1007/s11069-020-04407-9](https://doi.org/10.1007/s11069-020-04407-9).
6. Bhusan, K., Kundu, S. S., Goswami, K. & Sudhakar, S. (2014). *Susceptibility mapping and estimation of rainfall threshold using space based input for assessment of landslide hazard in Guwahati city in North East India*. DOI: [10.5194/isprsarchives-XL-8-15-2014](https://doi.org/10.5194/isprsarchives-XL-8-15-2014).
7. Teja, T. S., Dikshit, A. & Satyam, N. (2019). *Determination of rainfall thresholds for landslide prediction using an algorithm-based approach: Case study in the Darjeeling Himalayas, India*. DOI: [10.3390/geosciences9070302](https://doi.org/10.3390/geosciences9070302).
8. Sengupta, A., Gupta, S. & Anbarasu, K. (2010). *Rainfall thresholds for the initiation of landslide at Lanta Khola in North Sikkim, India*. DOI: [10.1007/s11069-009-9352-9](https://doi.org/10.1007/s11069-009-9352-9).
9. Monga, D. & Ganguli, P. (2026). *Development of a precipitation-induced moisture-driven landslide threshold atlas for the northwestern and northeastern Himalayas*. Journal of Hydrologic Engineering 31(2), 04026003. DOI: [10.1061/JHYEFF.HEENG-6745](https://doi.org/10.1061/JHYEFF.HEENG-6745).
10. Roul, A., Pradhan, S. P. & Panda, S. D. (2025). *The relation between rainfall and landslides in India: An empirical approach for prediction of landslide*. DOI: [10.1007/s12040-025-02551-z](https://doi.org/10.1007/s12040-025-02551-z).
11. van Genuchten, M. Th. (1980). *A closed-form equation for predicting the hydraulic conductivity of unsaturated soils*. DOI: [10.2136/sssaj1980.03615995004400050002x](https://doi.org/10.2136/sssaj1980.03615995004400050002x).
12. Mualem, Y. (1976). *A new model for predicting the hydraulic conductivity of unsaturated porous media*. DOI: [10.1029/WR012i003p00513](https://doi.org/10.1029/WR012i003p00513).
13. Iverson, R. M. (2000). *Landslide triggering by rain infiltration*. DOI: [10.1029/2000WR900090](https://doi.org/10.1029/2000WR900090).
14. Baum, R. L., Savage, W. Z. & Godt, J. W. (2008). *TRIGRS—A Fortran program for transient rainfall infiltration and grid-based regional slope-stability analysis, version 2.0*. USGS Open-File Report 2008–1159. DOI: [10.3133/ofr20081159](https://doi.org/10.3133/ofr20081159).
15. USGS. *Shuttle Radar Topography Mission (SRTM) 1 Arc-Second Global*. DOI: [10.5066/F7PR7TFT](https://doi.org/10.5066/F7PR7TFT).
16. NASA/JAXA. *Global Precipitation Measurement — IMERG product documentation*. [NASA IMERG](https://gpm.nasa.gov/data/imerg).
17. ECMWF/Copernicus. *ERA5-Land hourly data from 1950 to present*. DOI: [10.24381/cds.e2161bac](https://doi.org/10.24381/cds.e2161bac).
18. India Meteorological Department. *API Management Platform and API Reference*. [API portal](https://api.imd.gov.in/public/) · [API reference](https://api.imd.gov.in/public/api_reference.html).
19. Geological Survey of India. *Landslide hazard and National Landslide Susceptibility Mapping information*. [GSI landslide hazard portal](https://gsi.gov.in/landslide-hazard/).
20. EPSG Geodetic Parameter Dataset / Guidance Note 7-2. *Coordinate conversions and ellipsoidal parameters*. See the WGS 84 ellipsoid parameters and prime-vertical/meridian radii of curvature in the guidance note; an accessible transcription is maintained by GDAL: [EPSG Guidance Note 7](https://gdal.org/en/stable/proj_list/guid7.html).

---

**End of draft.** The document is a technical audit and proposed specification, not a declaration that unavailable data sources, instruments, credentials, external services or operational permissions have been obtained.
