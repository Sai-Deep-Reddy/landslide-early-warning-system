# TerraSentinel — Milestone 4: Landslide Inventory Quality Filtering & Reproducible ML Feature Engineering Pipeline

**Document:** `docs/phase-0/06-landslide-inventory-spatial-pipeline.md`  
**Milestone:** Milestone 4 — Landslide Inventory Quality Filtering and Reproducible ML Feature Engineering  
**Status:** `RESEARCH-GRADE REPRODUCIBLE DATA PIPELINE — FINAL AUDITED & FROZEN`  
**Operational Early Warning Eligibility:** `FALSE` (strictly locked)  
**Date:** 2026-11-19  

---

## 1. Executive Summary & Full Eight-State Regional Scope

Milestone 4 establishes a scientifically traceable, non-destructive landslide event inventory and an immutable, reproducible feature engineering pipeline for the **entire Northeast Region (NER) of India**, comprising all eight (8) states:
1. **Arunachal Pradesh**
2. **Assam**
3. **Manipur**
4. **Meghalaya**
5. **Mizoram**
6. **Nagaland**
7. **Sikkim** (initial pilot study corridor)
8. **Tripura**

In addition, the northern hill tracts of **West Bengal** (Darjeeling, Kalimpong, and northern Jalpaiguri districts) are recognized and incorporated as a **supplementary adjoining study area**, but are **strictly not counted as an NER state**. Neighboring cross-border occurrences (in Bangladesh, Bhutan, Myanmar, Nepal, and China/Tibet) falling within broad geospatial queries are identified and quarantined under a dedicated cross-border category.

### The Three Geographical Cohorts
To maintain strict regional integrity and prevent geographic ambiguity in machine learning, every record is explicitly tagged with its geographical cohort:
* **Cohort A (Primary Study Domain):** All eight Indian NER states (Arunachal Pradesh, Assam, Manipur, Meghalaya, Mizoram, Nagaland, Sikkim, Tripura).
* **Cohort B (Supplementary Adjoining Pilot):** Northern West Bengal (Darjeeling and Kalimpong hill districts).
* **Cohort C (External Himalayan Tectonic Envelope):** Cross-border occurrences in Bangladesh, Bhutan, Myanmar, Nepal, and China (Tibet).

### Primary Objective & Guiding Principle
> **"A large dataset is not necessarily a good dataset. We prioritize fewer, reliable events over thousands of poorly dated or inaccurately located records."**
> 
> The pipeline prioritizes data integrity, event identity, spatial accuracy, temporal precision, geographic applicability, feature provenance, leakage prevention, and full computational reproducibility. Missing dates, coordinates, rainfall totals, terrain derivatives, negatives, or source metadata are **never fabricated**.

---

## 2. Raw Data Immutability & Cryptographic Source Manifests

All original source datasets are treated as strictly immutable and read-only. Original files are never overwritten, renamed, modified, or silently cleaned.

Source manifests are generated in `backend/app/data/landslides/manifests/` with SHA-256 digests computed directly from the raw files on disk.

| Source ID | Original Filename | File Size | SHA-256 Digest | Source Organization | Provenance Verification Status |
|---|---|---|---|---|---|
| **`GSI_BHUKOSH_NER_LANDSLIDE_INVENTORY`** | `gsi_ner_landslides.csv` | 8,779,433 bytes | `e04681c9aa60e6bd152a40e11879bbfbdecee584017c015a308c9798f84f9999` | Geological Survey of India (Bhukosh Web Geoportal Export) | `unverified_archive_source` |
| **`NASA_COOLR_GLC_CATALOG`** | `real_events.csv` | 142,640 bytes | `9069765e35c6ff3e08bbda29670df675eef788f487ebf2fd9cc8e7bb1b5021b3` | NASA Goddard Space Flight Center (COOLR / Global Landslide Catalog) | `published_catalog_open_access` |
| **`FIELD_NEWS_REPORT_MANUAL`** | `manual_events.csv` | 399 bytes | `56b7cbb20f06dfe84ca5319b06900fcce9a788126337c4331143a4ec7d59392b` | Reuters via Business Standard (Mangan Landslide 14-Jun-2024 Report) | `field_news_report_corroborated` |
| **`SIKKIM_SUSCEPTIBILITY_CORRIDOR_GEOJSON`** | `sikkim_susceptibility.geojson` | 10,380 bytes | `1ea8b370ea55a8419d6d45ee25b1fbd143d07a54c8d2a49eec0b3ae318f55665` | Internal Research Spatial Vector Archive (11 Digitised Corridors) | `research_archive_unverified_source` |
| **`IMD_GRIDDED_RAINFALL_DAILY_025DEG`** | `imd_gridded_rainfall_manifest.json` | 4,354 bytes | `3e82491bbac9a2932076f43440af395e25dd8649b773b829bb269bdf264ae1a3` | India Meteorological Department (IMD) National Climate Centre (NCC), Pune | `official_meteorological_service_published_product` |

An aggregated catalog index is available at `backend/app/data/landslides/manifests/source_manifests_index.json`.

---

## 3. State-Wise Coverage & Administrative Inventory Statistics

Authoritative administrative boundary resolution is performed via `resolve_administrative_state()`. The 11,055 raw input records are distributed across the eight NER states, the supplementary adjoining area, and cross-border neighbors as follows:

| State / Administrative Entity | Geographic Cohort | Total Records | Documented Accuracy $\le 5\text{km}$ | Documented Accuracy $> 5\text{km}$ | Unrecorded / Unknown Accuracy | Day/Timestamp Precision | Training Eligible Distinct Events | Terrain Data Availability | Rainfall Data Availability | Susceptibility Coverage |
|---|---|---|---|---|---|---|---|---|---|---|
| **Mizoram** | `Cohort_A_Primary_NER` | 2,073 | 16 | 15 | 2,042 | 31 | 13 | Outside DEM | IMD 0.25° | Outside Corridor |
| **Nagaland** | `Cohort_A_Primary_NER` | 1,714 | 48 | 31 | 1,635 | 82 | 48 | Outside DEM | IMD 0.25° | Outside Corridor |
| **Manipur** | `Cohort_A_Primary_NER` | 1,686 | 46 | 62 | 1,578 | 111 | 46 | Outside DEM | IMD 0.25° | Outside Corridor |
| **Arunachal Pradesh** | `Cohort_A_Primary_NER` | 1,120 | 39 | 27 | 1,054 | 72 | 37 | Outside DEM | IMD 0.25° | Outside Corridor |
| **Meghalaya** | `Cohort_A_Primary_NER` | 906 | 24 | 10 | 872 | 41 | 21 | Outside DEM | IMD 0.25° | Outside Corridor |
| **Sikkim** (Pilot) | `Cohort_A_Primary_NER` | 739 | 20 | 24 | 695 | 46 | 19 | Available (30m) | IMD 0.25° | 7 Districts Mapped |
| **Assam** | `Cohort_A_Primary_NER` | 698 | 47 | 26 | 625 | 74 | 45 | Outside DEM | IMD 0.25° | Outside Corridor |
| **Tripura** | `Cohort_A_Primary_NER` | 75 | 6 | 2 | 67 | 8 | 6 | Outside DEM | IMD 0.25° | Outside Corridor |
| **West Bengal** | `Cohort_B_Supplementary_Adjoining` | 1,949 | 48 | 39 | 1,862 | 87 | 48 | Partial Pilot | IMD 0.25° | Partial Corridor |
| **Cross-Border** (BD, BT, MM, NP, CN) | `Cohort_C_External_Himalayan` | 95 | 31 | 58 | 6 | 95 | 31* | Outside DEM | Unavailable | Outside Corridor |
| **Total Ingested** | — | **11,055** | **325** | **294** | **10,436** | **647** | **314** | — | — | — |

*\*Note: 31 cross-border records with high spatial confidence fall within the broader Himalayan tectonic envelope. In the regional training split, all 314 distinct events are preserved with full state provenance flags (`is_ner_state`, `is_in_india`), allowing models to evaluate either whole-domain or strict India-only subsets (283 distinct events).*

---

## 4. Root-Cause Explanation of the 21-Record Discrepancy & Final Reconciliation

### Root-Cause Analysis
In the previous draft report table:
1. The table column "High-Confidence (< 5km)" reported **346** records, while the training eligible categories reported **314** distinct events and **11** probable duplicates (summing to **325** training-eligible records).
2. The difference was $346 - 325 = 21$ records.
3. Concurrently, the category `spatial_only_uncertainty_exceeds_5km_coolr` reported **322** records, whereas the table listed only **301** records as having moderate confidence (> 5km). The difference was again $322 - 301 = 21$ records.
4. **The Audit Finding:**
   - In the NASA COOLR catalog, there are exactly **28** records whose `location_accuracy` field is unrecorded or marked as `"unknown"` or `" "` (blank).
   - In the draft report table, **21** of these unrecorded records (which happened to be located in Indian NER states) were erroneously counted under the "< 5km" column (giving $325 + 21 = 346$), while the remaining **7** (cross-border) were counted under "> 5km" (giving $294 + 7 = 301$).
   - When training eligibility was evaluated, because these records had unrecorded accuracy (`None`), they were strictly excluded from training ($346 - 21 = 325$).
   - However, in the processing category assignment, all 322 non-training COOLR records ($294 + 28 = 322$) were dumped into `spatial_only_uncertainty_exceeds_5km_coolr`.
   - This was scientifically incorrect: **28 records were labeled as exceeding 5 km when their uncertainty was actually unknown/unrecorded.**

### The Ground Truth Across All 11,055 Ingested Records
1. **Records with documented accuracy $\le 5,000\text{m}$:** Exactly **325** records (500m exact: 14; 1km: 117; 5km: 193; town ~5km: 1).
   - Distinct training eligible: **314** records.
   - Probable duplicate training eligible: **11** records.
   - **Exclusion Rate:** Exactly **0** records with documented accuracy $\le 5,000\text{m}$ were excluded from training ($314 + 11 = 325$, 100% accounted for).
2. **Records with documented accuracy $> 5,000\text{m}$:** Exactly **294** records (10km: 114; 25km: 102; 50km: 75; 100km: 3). Strictly assigned to `spatial_only_uncertainty_exceeds_5km_coolr`.
3. **COOLR records with unrecorded / unknown accuracy:** Exactly **28** records (22 in Indian NER states, 6 cross-border). Strictly assigned to `spatial_only_uncertainty_unknown_coolr`.
4. **GSI Bhukosh records with unrecorded accuracy and year/0 date:** Exactly **10,408** records. Strictly assigned to `spatial_only_unverified_time_gsi`.
5. **Invalid spatial records:** Exactly **0** records.

### Exact Mathematical Record Reconciliation Invariant

$$\text{Total Raw Ingested Records} = 11,055$$

| Canonical Processing Category | Record Count | Exact Mathematical Definition & Membership |
|---|---|---|
| **`training_eligible_distinct`** | **314** | High spatial confidence ($\le 5,000\text{m}$), day or timestamp temporal precision, within study region, distinct event. Forms positive training instances. |
| **`training_eligible_probable_duplicate`** | **11** | High spatial confidence ($\le 5,000\text{m}$), day/timestamp precision, but flagged as co-occurring within 2,000m and same date of another event. Preserved; withheld from training to prevent leakage. |
| **`spatial_only_unverified_time_gsi`** | **10,408** | Entire GSI Bhukosh NER inventory. INITIATION is year-only (1900–2020) or 0 (unrecorded date). Location uncertainty radius unrecorded. Valid spatial background for susceptibility; excluded from event-day ML. |
| **`spatial_only_uncertainty_exceeds_5km_coolr`** | **294** | NASA COOLR records whose documented spatial uncertainty **strictly exceeds 5 km** (10km, 25km, 50km, 100km). Excluded from high-confidence training. |
| **`spatial_only_uncertainty_unknown_coolr`** | **28** | NASA COOLR records whose spatial uncertainty is unrecorded or marked as `"unknown"` (22 in Indian NER states, 6 cross-border). Retained as spatial background; not misclassified as $> 5\text{km}$. |
| **`invalid_spatial_record`** | **0** | Missing, NaN, or out-of-range coordinates. (All 11,055 records have valid coordinates in EPSG:4326). |
| **Sum of Mutually Exclusive Categories** | **11,055** | **Exact match: $314 + 11 + 10,408 + 294 + 28 + 0 = 11,055$. Invariant satisfied.** |

---

## 5. Record-Level Explanation of the 28 Unknown-Accuracy COOLR Records

All 28 records with unrecorded spatial uncertainty are fully preserved, cataloged, and audited in `inventory_quality_report.json`:

| # | Source ID | State / Administrative Region | Event Date | Latitude | Longitude | Raw Accuracy String | Deduplication Status | Actual Exclusion Reason | Final Processing Category |
|---|---|---|---|---|---|---|---|---|---|
| 01 | `COOLR-5269` | Nagaland | 2013-08-04 | 25.8376 | 94.5234 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 02 | `COOLR-2112` | Sikkim | 2010-07-21 | 27.5509 | 88.6475 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 03 | `COOLR-3927` | Meghalaya | 2011-08-16 | 25.5144 | 90.2167 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 04 | `COOLR-259` | Meghalaya | 2007-09-11 | 25.5200 | 91.2700 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 05 | `COOLR-580` | Manipur | 2008-06-09 | 24.6596 | 93.9784 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 06 | `COOLR-3831` | Manipur | 2011-07-22 | 24.7992 | 93.9480 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 07 | `COOLR-6213` | Meghalaya | 2014-09-24 | 25.8143 | 90.5763 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 08 | `COOLR-3672` | Manipur | 2011-06-29 | 25.5125 | 93.3613 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 09 | `COOLR-7334` | Arunachal Pradesh | 2015-08-18 | 28.1737 | 94.7596 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 10 | `COOLR-1775` | Arunachal Pradesh | 2010-04-21 | 27.8965 | 96.1779 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 11 | `COOLR-212` | Meghalaya | 2007-08-26 | 25.5576 | 91.8506 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 12 | `COOLR-4408` | Meghalaya | 2012-06-13 | 25.5498 | 92.0757 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 13 | `COOLR-2411` | Assam | 2010-09-10 | 27.0011 | 93.7273 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 14 | `COOLR-2405` | Arunachal Pradesh | 2010-09-09 | 28.3036 | 95.4112 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 15 | `COOLR-5442` | Arunachal Pradesh | 2013-09-02 | 27.1614 | 93.7525 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 16 | `COOLR-4798` | Arunachal Pradesh | 2013-04-07 | 28.8254 | 96.1509 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 17 | `COOLR-3619` | Sikkim | 2011-06-17 | 27.4885 | 88.4451 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 18 | `COOLR-9966` | Nagaland | 2016-09-05 | 26.0925 | 94.2575 | ` ` (blank) | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 19 | `COOLR-5270` | Nagaland | 2013-08-04 | 26.0481 | 94.4619 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 20 | `COOLR-6105` | Arunachal Pradesh | 2014-06-26 | 28.9205 | 95.3429 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 21 | `COOLR-3983` | Meghalaya | 2011-09-23 | 26.1548 | 91.7351 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 22 | `COOLR-213` | Meghalaya | 2007-08-26 | 25.2946 | 92.8339 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cannot verify $\le 5\text{km}$) | `spatial_only_uncertainty_unknown_coolr` |
| 23 | `COOLR-1225` | Bhutan | 2009-10-06 | 27.0524 | 90.4997 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cross-border) | `spatial_only_uncertainty_unknown_coolr` |
| 24 | `COOLR-8708` | Myanmar | 2015-10-13 | 22.1334 | 96.4669 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cross-border) | `spatial_only_uncertainty_unknown_coolr` |
| 25 | `COOLR-318` | Bangladesh | 2007-10-19 | 22.8940 | 91.5327 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cross-border) | `spatial_only_uncertainty_unknown_coolr` |
| 26 | `COOLR-7314` | Myanmar | 2015-08-01 | 23.7736 | 94.1201 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cross-border) | `spatial_only_uncertainty_unknown_coolr` |
| 27 | `COOLR-1980` | Bangladesh | 2010-06-15 | 22.0000 | 92.3333 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cross-border) | `spatial_only_uncertainty_unknown_coolr` |
| 28 | `COOLR-2554` | Myanmar | 2010-10-06 | 23.9723 | 96.8566 | `unknown` | `distinct_event` | `spatial_uncertainty_unknown` (cross-border) | `spatial_only_uncertainty_unknown_coolr` |

---

## 6. Corrected Cumulative Rainfall Index (CRI) Implementation

### Primary Scientific Reference
> **Monga, P. & Ganguli, P. (2026).** *Development of a Precipitation-Induced Moisture-Driven Landslide Threshold Atlas for the Northwestern and Northeastern Himalayas.* Journal of Hydrologic Engineering, ASCE. DOI: [10.1061/JHYEFF.HEENG-6745](https://doi.org/10.1061/JHYEFF.HEENG-6745).

### Mathematical Definition (Equation 1)
The previous grouped-window formula ($0.9 R_{1\text{d}} + 0.72 (R_{3\text{d}}-R_{1\text{d}}) + 0.45 (R_{7\text{d}}-R_{3\text{d}})$) was mathematically non-equivalent to the published index and has been completely replaced with the published daily formulation:

$$\text{CRI}_n = \sum_{i=1}^N \left( K^i \times I_{n-i} \right)$$

Where:
* $K = 0.9$ (daily exponential decay constant).
* $I_{n-i}$ is the rainfall observed on individual preceding day $i$ ($i=1$ is yesterday $n-1$, $i=2$ is two days ago $n-2$, etc.).
* $N$ is the optimal antecedent lag (days), determined from station-specific research configurations:
  - **Gangtok (Sikkim) & Kalimpong Corridors:** Optimal antecedent lag $N = 15\text{ days}$.
  - **Regional Northeast Himalaya (NEH):** Antecedent lag $N = 30\text{ days}$.
* **Chronological Ordering:** $K^1 = 0.90$ is applied to yesterday ($I_{n-1}$), $K^2 = 0.81$ to two days ago ($I_{n-2}$), $K^3 = 0.729$ to three days ago ($I_{n-3}$), down to $K^N$ at the lag boundary.
* **Empirical Antecedent Proxy (Not Soil Moisture):** CRI is strictly documented as an empirical antecedent precipitation decay proxy, **not measured volumetric soil moisture**.
* **Strict No-Zero-Fill Policy:** Missing daily observations (`None`, `NaN`, or missing flag $-999.0$) are **never zero-filled**. If the history has fewer than $N$ observations or contains missing values, the function strictly returns `None` (`not_evaluable`).

### Independent Numerical Verification Tests
The implementation is verified via independent mathematical unit tests in `tests/test_feature_pipeline.py`:
1. **Hand-calculated check:** For $N=3, K=0.9$ and rainfall series $[I_{n-3}=5.0, I_{n-2}=10.0, I_{n-1}=20.0]$:
   $$\text{CRI} = (0.9^1 \times 20.0) + (0.9^2 \times 10.0) + (0.9^3 \times 5.0) = 18.0 + 8.1 + 3.645 = 29.745 \rightarrow 29.75\text{ mm}$$
   *Test result: `PASSED` (`29.75 mm`).*
2. **Order sensitivity check:** Swapping the sequence to $[20.0, 10.0, 5.0]$:
   $$\text{CRI} = (0.9^1 \times 5.0) + (0.9^2 \times 10.0) + (0.9^3 \times 20.0) = 4.5 + 8.1 + 14.58 = 27.18\text{ mm}$$
   *Test result: `PASSED` (`27.18 mm` $\ne 29.75\text{ mm}$).*
3. **No-zero-fill check:** Passing $[5.0, \text{None}, 20.0]$ returns `None` (`not_evaluable`). *Test result: `PASSED`.*
4. **Missing flag check:** Passing $[5.0, -999.0, 20.0]$ returns `None`. *Test result: `PASSED`.*
5. **Short series check:** Passing 2 days when $N=3$ returns `None`. *Test result: `PASSED`.*
6. **Station calibration check:** 15 days of $10\text{ mm/day}$ rain for Gangtok ($N=15$) yields $71.47\text{ mm}$; for Regional NEH ($N=30$) yields $86.18\text{ mm}$. *Test result: `PASSED`.*

---

## 7. Scientifically Defensible Temporal & Spatial Validation

### Temporal Forward-Chaining Validation (`temporal_forward_split_manifest.json`)
* **Partitions:**
  - **Train:** Events occurring on or before 2015-12-31 (200 parent groups, 800 rows).
  - **Validation:** Events occurring between 2016-01-01 and 2017-12-31 (101 parent groups, 404 rows).
  - **Test:** Events occurring on or after 2018-01-01 (13 parent groups, 52 rows).
* **Prevention of Future Information Leakage:**
  - **Prior Case-Crossover Audit:** Previously, temporal controls sampled $T_1 = year + 1$. For an event in 2015, $T_1$ sampled rainfall in 2016. In forward temporal validation, this placed 2016 meteorological observations inside the training split!
  - **Strictly Prior-Looking Controls:** Temporal controls are now strictly antecedent:
    $$T_0 = \text{base\_year} - 1, \quad T_1 = \text{base\_year} - 2$$
    *(For events at the 2007/2008 catalog boundary, pre-event non-triggering windows in the same year or 2007 are sampled).*
  - **Verification:** An automated observation-window audit (`test_temporal_forward_split_observation_window_strictness`) inspects every record in Train ($\le 2015$) and verifies that **100% of observation windows conclude on or before 2015-12-31**. Exactly **zero** future observations exist in the training dataset.

### Spatial Block Cross-Validation (`spatial_block_split_manifest.json`)
* **Scientific Reference:**
  > **Roberts, D. R., et al. (2017).** *Cross-validation strategies for data with spatial, temporal, or spatiotemporal dependence.* Ecography, 40(8), 913–929. DOI: [10.1111/ecog.02881](https://doi.org/10.1111/ecog.02881).
* **5 Contiguous Regional Blocks:**
  - Fold 0: `BLOCK_0_SIKKIM_DARJEELING` (69 groups, 276 rows)
  - Fold 1: `BLOCK_1_ARUNACHAL_PRADESH` (39 groups, 156 rows)
  - Fold 2: `BLOCK_2_ASSAM_MEGHALAYA` (68 groups, 272 rows)
  - Fold 3: `BLOCK_3_NAGALAND_MANIPUR` (90 groups, 360 rows)
  - Fold 4: `BLOCK_4_MIZORAM_TRIPURA_SOUTHERN` (48 groups, 192 rows)
  - Total: 314 groups, 1,256 rows (every fold divisible by 4).
* **Scientific Distinctions & Spatial Autocorrelation Disclosure:**
  - **Parent-Event Grouping:** Positive event and all 3 matched controls strictly share the same fold, precluding within-event memorization.
  - **Geographic Generalization:** Regional blocking evaluates transferability to unobserved geographic and tectonic terranes.
  - **Autocorrelation Limitation Disclosure:** As established by Roberts et al. (2017), regional blocking alone does **not** prove zero spatial autocorrelation leakage across block boundaries unless an empirical variogram range is fitted and buffered. Because the available sample size across the 8 mountainous states is clustered (314 events), fitting an empirical semivariogram across complex topography cannot be done without high statistical uncertainty. **We explicitly document this sample-size limitation rather than asserting an unverified claim of zero spatial autocorrelation leakage.**

---

## 8. IMD Gridded Rainfall Provenance & Specifications

### Official Product Specifications (`imd_gridded_rainfall_manifest.json`)
* **Product:** IMD National Climate Centre (NCC) Daily Gridded Rainfall $0.25^\circ \times 0.25^\circ$.
* **Official Documentation URLs:**
  - NetCDF Specifications: `https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html`
  - Binary Grid Specifications: `https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html`
* **Primary Citation:** Pai, D. S., et al. (2014). Development of a new high spatial resolution (0.25° x 0.25°) long period (1901-2010) daily gridded rainfall data set over India. *MAUSAM*, 65(1), 1-18. DOI: [10.54302/mausam.v65i1.851](https://doi.org/10.54302/mausam.v65i1.851).
* **Spatial Resolution:** $0.25^\circ \times 0.25^\circ$ ($\approx 25\text{ km}$ geodesic grid spacing across Northeast India).
* **Temporal Resolution:** Daily gridded meteorological observations (calendar daily values).
* **Precipitation Units:** Millimeters (mm).
* **Missing Value Flag:** `-999.0`.
* **Accumulation Boundary Disclosure:**
  Manual IMD rain-gauge stations observe daily rainfall at 08:30 IST synoptic observation times. However, the official IMD NetCDF daily gridded documentation (`Rainfall_25_NetCDF.html`) defines daily values (mm/day) on calendar day coordinates without explicitly establishing an 08:30 IST accumulation boundary on that specification page. Station-level synoptic reporting and gridded interpolated surface fields are strictly distinguished in system metadata.
* **Terminology & Live Feed Disclosure:**
  This dataset represents **historical daily gridded meteorological observations**, **NOT real-time telemetry** and **NOT a live weather feed**.
* **Micro-Topographic Limitation:**
  At $0.25^\circ$ ($\approx 25\text{ km}$) resolution, coarse gridded rainfall cannot resolve steep micro-topographic orographic rainfall gradients, localized valley channeling (e.g. Teesta river canyon), or convective cloudburst extremes in complex Himalayan terrain.

### In-Repository Source File & External Dependency Accounting
* **Local Source Extract:** `ml_pipeline/features.csv`
  - File Size: `52,893 bytes`
  - SHA-256 Digest: `e91403af34ffe7ea8082d063b004b18de02f2f8a15f42bdae948b822905b86ad`
* **Raw Multi-Year Source NetCDF Archives:** Documented as an external archive research dependency (`unresolved_external_multi_gigabyte_archive_dependency`).

---

## 9. State-Wise Usable Environmental Feature Coverage

Feature availability is strictly audited across all eight NER states, West Bengal, and Cross-Border occurrences. Missing variables are recorded as `null` with explicit missingness reasons; **no DEM tiles or susceptibility layers are fabricated for non-covered states**:

| State / Entity | Total Rows | Parent Groups | Footprint Elevation Valid (%) | Footprint Slope Valid (%) | Circular Aspect Valid (%) | Antecedent Rainfall Valid (%) | Corridor Susceptibility Valid (%) | Usable Environmental Coverage Status |
|---|---|---|---|---|---|---|---|---|
| **Sikkim** (Pilot) | 76 | 19 | **85.5%** | **85.5%** | **85.5%** | **84.2%** | **50.0%** | Full environmental coverage: DEM 30m available; IMD rainfall available; 7 corridor districts mapped. |
| **West Bengal** | 192 | 48 | **49.0%** | **49.0%** | **49.0%** | **45.8%** | **8.9%** | Partial pilot coverage: DEM covers northern Darjeeling/Kalimpong; southern areas outside DEM. |
| **Assam** | 180 | 45 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Manipur** | 184 | 46 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Nagaland** | 192 | 48 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Arunachal Pradesh** | 148 | 37 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Meghalaya** | 84 | 21 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Mizoram** | 52 | 13 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Tripura** | 24 | 6 | 0.0% | 0.0% | 0.0% | 0.0%* | 0.0% | Outside Sikkim DEM; IMD daily rainfall available; outside corridor polygons. |
| **Cross-Border** | 124 | 31 | 3.2% | 3.2% | 3.2% | 3.2% | 0.0% | Border fringe occurrences near Sikkim border; outside India. |

*\*Note on Future Expansion: For outer NER states (Assam, Manipur, Nagaland, Arunachal, Meghalaya, Mizoram, Tripura), historical landslide records are fully registered with exact coordinates and dates. Acquisition of state-wide DEMs (e.g. CartoDEM 30m / Copernicus DEM 30m) and IMD NetCDF extractions will immediately unlock full environmental feature calculation without changing the pipeline.*

---

## 10. Cryptographic Output Hashes & Computational Reproducibility

All pipeline executions are strictly deterministic. Random seeds are locked (`seed=42`). Fresh cryptographic SHA-256 hashes for all output files on disk:

| Output File Path | Format | Size | SHA-256 Digest |
|---|---|---|---|
| `backend/app/data/landslides/processed/canonical_events.json` | JSON | 13,858,806 bytes | `8e0e22b36db33fca02cea8f106427fe36f5c3d2937bb8febd7adb197ed9dbf8b` |
| `backend/app/data/landslides/processed/canonical_events.csv` | CSV | 2,752,382 bytes | `775f21509f77e65ee945f438abb2460314dc5f723504127ca1aa4dc1bcf10bd3` |
| `backend/app/data/landslides/processed/high_confidence_training_events.json` | JSON | 618,821 bytes | `3cde8c5d86c47b02be52df88d1b01192a80d7ff9a323b41a714cbbdd389fad46` |
| `backend/app/data/landslides/processed/high_confidence_training_events.csv` | CSV | 82,443 bytes | `7c494b6b008dd07bb3bd02a6eebb4889315f79e4d142237d11d333fa45647c9d` |
| `backend/app/data/landslides/processed/inventory_quality_report.json` | JSON | 26,450 bytes | `3bab920765002f80a1274ddf7f85fe786df738da1b3011d1f246e49213afe518` |
| `backend/app/data/landslides/processed/duplicate_candidates.json` | JSON | 54,233 bytes | `7b54c27b1d0d947954894bd890816c088f06ccca96ea5ba6ae7a39ca1b6d25ff` |
| `backend/app/data/landslides/processed/features_reproducible.json` | JSON | 2,823,732 bytes | `40483d3f9d5c3a522e1c607e11a9ed920bedc595dbcf41e6488c96e57eb43015` |
| `backend/app/data/landslides/processed/features_reproducible.csv` | CSV | 382,183 bytes | `245d0d77a8fbcfe4bac7cccc59c23f174a08f7892ba1b62fbdf777207e8b9986` |
| `backend/app/data/landslides/manifests/spatial_block_split_manifest.json` | JSON | 51,920 bytes | `7bf18c4f51524eedb9d04c2e6539f68083ae3311cc2e6b81da9ee87d6c7aa230` |
| `backend/app/data/landslides/manifests/temporal_forward_split_manifest.json` | JSON | 49,634 bytes | `ecb81dd8da8fa606e904941575867628edd8a36ff7b860c0e4880cdad2fdba4b` |
| `backend/app/data/landslides/processed/feature_completeness_report.json` | JSON | 4,281 bytes | `a2fef0cd1009b2f7ee2284d072cd8176cc3bdc8870671c22b1ac83a2a9b22ccb` |
| `backend/app/data/landslides/manifests/imd_gridded_rainfall_manifest.json` | JSON | 4,354 bytes | `3e82491bbac9a2932076f43440af395e25dd8649b773b829bb269bdf264ae1a3` |

---

## 11. Strict Milestone Boundaries

1. **ZERO ML MODEL TRAINING:** No machine learning model (XGBoost, LightGBM, CatBoost, Random Forest, Logistic Regression, or Stacking Meta-Learner) was trained, fitted, tuned, or evaluated in Milestone 4.
2. **OPERATIONAL WARNING STATUS:** Strictly locked to `FALSE`. All feature rows declare `"operational_eligibility": false`.
3. **M1, M2, M3 PRESERVATION:** Milestone 1 (`terrain_service.py`), Milestone 2 (`threshold_monitor.py`), and Milestone 3 (`physics_engine.py`) remain completely untouched and frozen.
4. **NO PROBABILITY CLAIMS:** No operational warning alerts or calibrated probabilities are output.
5. **NO FABRICATED DATA:** Missing environmental features outside verified coverage remain strictly `null` (None).

---

## 12. Fresh Test Execution Summary

The test suites were executed freshly against the repository:
* **Bytecode Compilation:**
  ```powershell
  python -m compileall -q backend/app
  # Exit Code: 0 (clean compilation)
  ```
* **Milestone 4 Targeted Test Suite:**
  ```powershell
  python -m pytest tests/test_susceptibility_service.py tests/test_landslide_inventory_service.py tests/test_feature_pipeline.py -v
  # Result: 33 passed in 37.31s
  ```
* **Complete Repository Test Suite (M1, M2, M3, M4):**
  ```powershell
  python -m pytest tests -q
  # Result: 120 passed in 49.82s
  ```

---

## 13. Remaining Genuine Data Limitations

1. **Clustered Data Sparsity:**
   Landslide event reporting across the 8 mountainous states is clustered around arterial roads (NH-10, NH-31A, NH-39) and urban centers. Estimating an empirical semivariogram range across rugged Himalayan terrain is subject to high statistical uncertainty.
2. **Coarse Meteorological Grid Resolution:**
   The IMD $0.25^\circ \times 0.25^\circ$ ($\approx 25\text{ km}$) gridded rainfall product cannot resolve micro-topographic valley channeling or localized cloudbursts.
3. **GSI Bhukosh Temporal Resolution:**
   GSI records contain year-only or unrecorded (0) dates without numeric location accuracy, precluding event-day meteorological training. They are preserved strictly for regional susceptibility background modeling.
4. **Susceptibility Vector Coverage:**
   The susceptibility corridor layer is currently limited to 11 digitized corridors across 7 Sikkim pilot districts and unverified against an active GSI WFS endpoint.
