# TerraSentinel — Milestone 2: Multi-Model Regional Rainfall Threshold Registry

**Document:** `docs/phase-0/04-rainfall-threshold-registry.md`  
**Milestone:** Milestone 2 — Scientifically Traceable Rainfall Threshold Registry and Engine  
**Status:** `RESEARCH & REGISTRY SPECIFICATION — ALL THRESHOLDS CANDIDATE STATUS ONLY`  
**Date:** 2026-11-19 (Revised)

---

## 1. Executive Summary

Milestone 2 establishes a scientifically grounded, dimensionally verified, and geographically bounded rainfall threshold registry for the TerraSentinel landslide early-warning decision-support system. It directly addresses the critical scientific and engineering requirements identified during peer review:

1. **Strict Duration Boundaries**: Duration validity domains are enforced as strict inequalities ($24 < D < 1200\text{ h}$ for NEH Regional; $24 < D < 504\text{ h}$ for Gangtok; $24 < D < 264\text{ h}$ for Kalimpong). Exactly 24 hours and upper boundaries are strictly rejected.
2. **Rainfall Episode Delineation**: Incorporates the Monga & Ganguli (2026) triggering rainfall episode segmentation methodology ($P_{\text{daily}} > 2.5\text{ mm}$ rainy day definition, separated by $\ge 24\text{ hours}$ dry spells). Rolling windows are prohibited from masquerading as discrete storm episodes.
3. **Data Resolution & Source Cadence**: Distinguishes daily research calibrations from live telemetry feeds. Implements source-specific freshness rules based on observation frequency and latency, replacing arbitrary 300-second timeouts.
4. **Decoupled Antecedent Wetness ($CRI$)**: Moves the Cumulative Rainfall Index into a dedicated `antecedent_indices` configuration. $CRI$ is an antecedent soil wetness proxy with no independent breach threshold. Input ordering is explicitly defined chronologically ascending.
5. **Geographic Applicability**: Eliminates simplistic latitude-only checks and blanket district bounding boxes. Documents that the 30 km station radius is a research event-attribution buffer, and marks highway corridors as approximate pending verified centerline vectors.
6. **Removal of Automatic Caine Fallback**: Unknown or unmapped locations return `status: "no_local_threshold"`. Caine (1980) is maintained solely as an opt-in global reference screening candidate, never silently substituting for absent local science.
7. **Candidate Status Invariant**: Every empirical research equation is classified as `candidate` status. No candidate threshold can generate operational warnings.

---

## 2. Research Analysis of Original Literature

### 2.1 Monga & Ganguli (2026) — Northeastern Himalaya Threshold Atlas

* **Full Citation**: Monga, D., & Ganguli, P. (2026). *Development of a Precipitation-Induced Moisture-Driven Landslide Threshold Atlas for the Northwestern and Northeastern Himalayas*. Journal of Hydrologic Engineering (ASCE), 31(2), 04026003. DOI: [10.1061/JHYEFF.HEENG-6745](https://doi.org/10.1061/JHYEFF.HEENG-6745).
* **Inventory & Data Foundation**:
  - 1,109 precipitation-induced, moisture-driven landslide (PML) records across the Northeastern Himalayas between 2007 and 2018.
  - Landslides collected within a $30\text{ km}$ radius buffer around 12 key monitoring stations to account for geotagging uncertainty in the NASA COOLR catalogue.
  - Precipitation data: India Meteorological Department (IMD) daily station records merged with $0.25^\circ$ gridded reanalysis to reconstruct observation gaps. Subweekly (3-day) analytical resolution.
* **Noncrossing Quantile Regression Meaning**:
  - The 20th-percentile noncrossing quantile regression line ($E_{20}$) represents the lower envelope below which only 20% of historical triggering rainfall events occurred.
  - **CRITICAL STATISTICAL DISTINCTION**: $E_{20}$ is a conditional rainfall distribution quantile; it is **NOT a 20% probability of landslide occurrence**.

#### Strict Duration Validity Boundaries
The published paper explicitly defines strict inequalities for event duration $D$:
$$\boxed{24 < D < 1200\text{ hours} \quad (\text{Regional NEH})}$$
$$\boxed{24 < D < 504\text{ hours} \quad (\text{Gangtok at-site})}$$
$$\boxed{24 < D < 264\text{ hours} \quad (\text{Kalimpong at-site})}$$
*Evaluating any of these equations at exactly $D = 24.0\text{ hours}$ or at/above the upper bound is mathematically outside the published domain and must be rejected.*

#### Triggering Rainfall Episode Delineation
Monga & Ganguli do not evaluate arbitrary rolling time windows. They segment precipitation series into discrete triggering rainfall episodes:
1. **Rainy Day Criterion**: A calendar day is classified as a rainy day if:
   $$P_{\text{daily}} > 2.5\text{ mm}$$
2. **Inter-Event Dry Spell Separation**: Consecutive rainy periods separated by $\ge 24\text{ hours}$ of precipitation $\le 2.5\text{ mm/day}$ constitute independent rainfall episodes.
3. **Episode Parameters**: Each delineated episode carries an `episode_id`, `start_time`, `end_time`, `duration_hours`, `accumulated_rainfall_mm`, and `completeness_status`.

#### Regional NEH Equation
$$\boxed{E_{20}(D) = -8.93 + 0.54 D \quad (24 < D < 1200\text{ h})}$$
* Native units: $E$ in $\text{mm}$, $D$ in $\text{hours}$.
* Geographic Domain: Strictly within the Northeastern Himalayan domain defined by states in the $23.7^\circ\text{N} \le \text{Latitude} \le 27.4^\circ\text{N}$ and $88.0^\circ\text{E} \le \text{Longitude} \le 97.5^\circ\text{E}$ envelope. **Must not** be extrapolated north of $27.4^\circ\text{N}$ (e.g. Mangan, Chungthang, Lachen, Lachung).

#### Station-Specific At-Site Equations & Unit Conversions
Published in Supplementary Table S6 with daily duration $D_{\text{day}}$ in **days** and slope $b_{\text{day}}$ in **$\text{mm/day}$**. Converted hourly slope is $b_{\text{hour}} = b_{\text{day}} / 24$:

$$\boxed{E(D) = a + b_{\text{day}} \cdot D_{\text{day}} = a + \left(\frac{b_{\text{day}}}{24}\right) D_{\text{hour}}}$$

| Station Area | Station Lat / Lon | Intercept $a$ (mm) | Slope $b_{\text{day}}$ (mm/day) | Converted $b_{\text{hour}}$ (mm/h) | Strict Duration Bounds | Optimal Antecedent Lag $N$ (days) |
|---|---|---|---|---|---|---|
| **Gangtok** | $27.33^\circ\text{N}, 88.62^\circ\text{E}$ | $-15.53$ | $19.23$ | $0.80125$ | $24 < D < 504\text{ h}$ | 21 days |
| **Kalimpong** | $27.06^\circ\text{N}, 88.47^\circ\text{E}$ | $-9.87$ | $13.20$ | $0.550$ | $24 < D < 264\text{ h}$ | 11 days |
| **Darjeeling** | $27.04^\circ\text{N}, 88.26^\circ\text{E}$ | $-8.60$ | $13.30$ | $0.554$ | Not explicitly bounded | 30 days |
| **Tadong** | $27.31^\circ\text{N}, 88.60^\circ\text{E}$ | $-16.13$ | $15.13$ | $0.630$ | Not explicitly bounded | 30 days |
| **Shillong** | $25.57^\circ\text{N}, 91.88^\circ\text{E}$ | $-12.67$ | $16.67$ | $0.695$ | Not explicitly bounded | 11 days |
| **Guwahati** | $26.18^\circ\text{N}, 91.75^\circ\text{E}$ | $-4.80$ | $9.80$ | $0.408$ | Not explicitly bounded | 15 days |
| **Aizawl** | $23.73^\circ\text{N}, 92.72^\circ\text{E}$ | $-2.00$ | $9.70$ | $0.404$ | Not explicitly bounded | 15 days |
| **Kohima** | $25.67^\circ\text{N}, 94.10^\circ\text{E}$ | $-7.23$ | $11.23$ | $0.468$ | Not explicitly bounded | 25 days |
| **Imphal** | $24.82^\circ\text{N}, 93.95^\circ\text{E}$ | $-11.56$ | $14.33$ | $0.597$ | Not explicitly bounded | 30 days |
| **Itanagar** | $27.10^\circ\text{N}, 93.62^\circ\text{E}$ | $-15.36$ | $22.76$ | $0.948$ | Not explicitly bounded | 25 days |

---

### 2.2 Harilal et al. (2019) — Sikkim Regional & Gangtok Local Thresholds

* **Full Citation**: Harilal, G. T., Madhu, D., Ramesh, M. V., & Pullarkatt, D. (2019). *Towards establishing rainfall thresholds for a real-time landslide early warning system in Sikkim, India*. Landslides, 16(12), 2395–2408. DOI: [10.1007/s10346-019-01244-1](https://doi.org/10.1007/s10346-019-01244-1).
* **Native Units**: Intensity $I$ in **$\text{mm/day}$**, Duration $D$ in **$\text{days}$**.
* **Regional Sikkim**: $I = 43.26 \cdot D^{-0.78}$ ($1 \le D \le 30\text{ days}$).
* **Gangtok Local**: $I = 100.0 \cdot D^{-0.92}$ ($1 \le D \le 30\text{ days}$).
* Must be evaluated using daily accumulations. Hourly conversions must divide daily intensity consistently ($I_{\text{h}} = I_{\text{day}} / 24$).

---

### 2.3 Koley et al. (2019) — North Sikkim Road Corridor Threshold

* **Full Citation**: Koley, B., et al. (2019). *Assessment of Rainfall Threshold for Rain-Induced Landslide Activity in North Sikkim Road Corridor in Sikkim Himalaya, India*. Journal of Geography, Environment and Earth Science International, 19(3), 1–11. DOI: [10.9734/JGEESI/2019/v19i330086](https://doi.org/10.9734/JGEESI/2019/v19i330086).
* **Equation**: $I = 4.045 \cdot D^{-0.25}$ ($I$ in $\text{mm/h}$, $D$ in $\text{hours}$, $24 \le D \le 720\text{ h}$).
* **Spatial Footprint**: $137\text{ km}$ road corridor along North Sikkim Highway (Mangan-Chungthang-Lachen/Lachung).
* **Geographic Limitation**: The bounding box in the registry is an approximate study envelope. It is NOT an exact surveyed centerline vector and must not be treated as a blanket threshold for the entire Mangan district ($4,226\text{ km}^2$).

---

### 2.4 Caine (1980) — Global Reference Screening Baseline

* **Full Citation**: Caine, N. (1980). *The Rainfall Intensity - Duration Control of Shallow Landslides and Debris Flows*. Geografiska Annaler: Series A, Physical Geography, 62(1/2), 23–27. DOI: [10.1080/04353676.1980.11879996](https://doi.org/10.1080/04353676.1980.11879996).
* **Equation**: $I = 14.82 \cdot D^{-0.39}$ ($I$ in $\text{mm/h}$, $D$ in $\text{hours}$, $0.167 \le D \le 240\text{ h}$).
* **Operational Role**: Global reference screening baseline. Automatic fallback to Caine for unmapped regions is strictly disabled. Unmapped coordinates return `no_local_threshold`. Caine is exposed only when explicitly queried for global comparative screening.

---

### 2.5 Kalimpong Area Studies: Dikshit & Satyam (2018)

* **Citation**: Dikshit, A., & Satyam, D. N. (2018). *Estimation of rainfall thresholds for landslide occurrences in Kalimpong, India*. Innovative Infrastructure Solutions, 3(1), 71. DOI: [10.1007/s41062-018-0132-9](https://doi.org/10.1007/s41062-018-0132-9).
* **Equation**: $I = 3.52 \cdot D^{-0.41}$ ($I$ in $\text{mm/h}$, $D$ in $\text{hours}$).
* **Duration Domain**: The original text does NOT report a formal maximum duration. Therefore, `maximum_duration = null` and `validity_range_status = "not_explicitly_reported"`. It remains candidate-research-only and is ineligible for operational warning use.

---

## 3. Antecedent Wetness Index ($CRI$) Formulation

The Cumulative Rainfall Index ($CRI$) is decoupled from the threshold registry into an independent configuration:
$$\boxed{CRI_n = \sum_{i=1}^{N} K^i \cdot P_{n-i}}$$
* $K = 0.90$ (daily memory decay coefficient).
* $N$ is the optimal antecedent lag (Gangtok: 21 days; Kalimpong: 11 days; Darjeeling: 30 days).
* **Chronological Ascending Ordering**: Input array $[P_{n-N}, \dots, P_{n-2}, P_{n-1}]$ is ordered from oldest to newest, such that the final element $P_{n-1}$ is yesterday ($i=1$, receiving weight $K^1 = 0.90$).
  - For chronological input $[10, 20, 30]$ (where $30\text{ mm}$ was yesterday):
    $$CRI = 0.90^1(30) + 0.90^2(20) + 0.90^3(10) = 27.0 + 16.2 + 7.29 = \mathbf{50.49\text{ mm}}$$
* Missing observations are strictly rejected; zero-filling missing daily rainfall is prohibited.

---

## 4. Source-Specific Freshness Policy

| Provider / Feed Type | Observation Cadence | Expected Latency | Freshness Expiry Window | Stale Action |
|---|---|---|---|---|
| IMD Daily Manual Gauge | 24 hours ($08:30\text{ IST}$) | $4\text{ hours}$ | $36\text{ hours}$ | Return `status: "stale"`, fail closed |
| AWS Automatic Gauge | 1 hour | $30\text{ minutes}$ | $3\text{ hours}$ | Return `status: "stale"`, fail closed |
| Doppler Weather Radar | 15 minutes | $15\text{ minutes}$ | $45\text{ minutes}$ | Return `status: "stale"`, fail closed |
| NASA GPM IMERG Early | 30 minutes | $4\text{ hours}$ | $6\text{ hours}$ | Return `status: "stale"`, fail closed |
