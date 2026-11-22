# TerraSentinel — Milestone 3: Transient Infiltration Hydrology & Geotechnical Physics Engine

**Document:** `docs/phase-0/05-transient-infiltration-physics-engine.md`  
**Milestone:** Milestone 3 — Transient Infiltration Hydrology and Geotechnical Physics Engine (Version 1.4.0 Final Audit)  
**Status:** `RESEARCH & NUMERICAL ENGINE SPECIFICATION — INCOMPLETE RESEARCH CANDIDATE / BENCHMARK STATUS ONLY`  
**Operational Warning Eligibility:** `FALSE` (strictly locked pending site-specific geotechnical borehole, laboratory direct shear, and piezometric validation)  
**Date:** 2026-11-19 (Revised v1.4.0)  

---

## 1. Executive Summary & Scientific Foundation

Milestone 3 implements a rigorous, dimensionally verified, and physically coupled geotechnical physics engine for the TerraSentinel early-warning decision-support architecture. 

It implements the analytical transient infiltration model of **Iverson (2000)** coupled to infinite-slope limit-equilibrium stability.

### Primary Scientific Reference
> **Iverson, R. M. (2000).** *Landslide triggering by rain infiltration.*  
> **Water Resources Research**, 36(7), 1897–1910. DOI: [10.1029/2000WR900090](https://doi.org/10.1029/2000WR900090).

### Key Scientific Invariants & Milestone 3 Final Audit Corrections (v1.4.0)
1. **NOT TRIGRS:** This engine is a standalone, vectorized Python 1D analytical infiltration and infinite-slope limit-equilibrium engine implementing the exact equations of Iverson (2000). It must **not** be referred to as "TRIGRS" (USGS Fortran multi-layer code).
2. **DEM Slope Uncertainty & Horn (1981) Analytical Error Propagation:**
   - On unverified DEM sources where elevation error standard deviation $\sigma_z$ and spatial error autocorrelation $\rho$ are unmeasured, setting a universal assumption of $\sigma_S = 2.0^\circ$ is scientifically indefensible. The honest classification is `geometry_uncertainty_status: "unknown"` with `slope_uncertainty_deg: null`.
   - When verified DEM error models are available, angular uncertainty is propagated analytically through the 8-neighbor Horn (1981) central-difference kernel:
     $$\sigma_S = \cos^2 S \cdot \frac{\sqrt{3(1-\rho)} \sigma_z}{4 \Delta x}$$
   - Slopes below $2.0^\circ$ on unverified terrain sources fail closed returning `status: "not_evaluable"` and `model_applicability: "unverified_terrain_uncertainty_limit"`. Fabricating zero exceedance is strictly prohibited.
3. **Validated Geometry Quality Contract (Replaces Arbitrary Booleans):**
   - Arbitrary caller Booleans (such as `high_precision_geometry = True`) are strictly ignored.
   - High-precision terrain evaluation requires an independently validated `GeometryQualityContract` certifying sub-5m resolution, explicit vertical error model ($\sigma_z$), horizontal and vertical CRSs, and field GNSS or certified airborne LiDAR ground validation.
4. **Purge of Legacy Profile Alias (`sikkim_gneiss_residual_soil_candidate`):**
   - In accordance with the audit finding that Gneiss residual soil cannot be conflated with Mangan overburden, this profile is completely removed. Calling this identifier strictly returns `status: "deprecated_profile_id"` and `mechanical_exceedance_fraction: None`. No silent substitution or mapping occurs.
5. **Separation of SSDMA 2018 Table 4 Mechanical Design Inputs from Assumed Regional Hydraulics:**
   - Table 4 of the official July 2018 Mangan DPR provides project-specific engineering design values for mechanical parameters:
     - **Overburden:** $\gamma_s = 19\text{ kN/m}^3, c' = 5\text{–}7\text{ kPa}, \phi' = 20\text{–}22^\circ$.
     - **Highly weathered / crusted bedrock:** $\gamma_s = 20\text{ kN/m}^3, c' = 30\text{–}50\text{ kPa}, \phi' = 24\text{–}26^\circ$.
     - **Fresh bedrock:** $\gamma_s = 18\text{ kN/m}^3, c' = 120\text{–}160\text{ kPa}, \phi' = 36\text{–}42^\circ$.
   - Hydraulic parameters ($K_{\text{sat}}, C_0$) and failure depth ($Z$) are not provided in the DPR and are strictly classified as `assumed_sensitivity_distribution` with `calibration_status: "uncalibrated_regional_estimate"`, `sample_count: null`, and `empirical_evidence: false`.
6. **Unamalgamated Uncertainty Breakdown:**
   - Evaluated outputs provide a structured 4-part uncertainty breakdown separating DEM slope uncertainty, parameter uncertainty, model numerical uncertainty, and research/source uncertainty. Amalgamated single-score metrics are strictly prohibited.
7. **Dry-Soil Domain Boundaries:** Iverson's linear diffusion approximation strictly assumes initially wet, near-saturated soil conditions ($K_Z \approx K_{\text{sat}}$, $C \approx C_0$). Dry or unverified initial states without calibrated Soil-Water Retention Curves (SWRC) return `status: "not_evaluable"` with `model_applicability: "initial_state_outside_model_domain"`.
8. **Diffusivity Coupling Validator:** Hydraulic diffusivity $D_0$ is derived at runtime from saturated conductivity $K_{\text{sat}}$ and soil-water capacity $C_0$ ($D_0 = K_{\text{sat}} / C_0$). A runtime Python validator enforces $|D_0 - K_{\text{sat}} / C_0| < \epsilon$ and rejects inconsistent or independent sampling.
9. **Rainfall Infiltration Boundary & Runoff:** Vertical conductivity $K_Z$ is approximated as $K_{\text{sat}}$ under near-saturated conditions. Observed rainfall, effective infiltration ($I_{Z, \text{eff}} = \min(I_Z, K_{\text{sat}})$), and rainfall excess ($I_{\text{excess}} = \max(0, I_Z - K_{\text{sat}})$) are preserved and reported as separate quantities. Excess is explicitly designated as unrouted surface runoff.
10. **Semantic Integrity:** The failure metric is strictly named **`mechanical_exceedance_fraction`**. The legacy key `p_failure` is removed from all result dictionaries and key listings. Operational early warning eligibility is locked to `FALSE`.

---

## 2. Coordinate System and Depth Definitions

Physical consistency requires strict adherence to Iverson's orthogonal Cartesian coordinate frame adapted to an inclined hillslope.

```
Ground Surface  ~~~~~~~~~~~~~~~~~~\ (Slope angle alpha)
                \                 \
                 \                 \
                  \                 \  z = slope-normal depth
                   \                 \  Z = vertical depth
                    \                 \
Failure Plane        ==================\
```

### Coordinate Definitions
1. $\alpha$: Local hillslope inclination angle (radians, converted from degrees $0 \le \alpha < 90^\circ$).
2. $Z$: **Vertical depth** measured vertically downward from the ground surface to the prospective failure surface (metres).
3. $z$: **Slope-normal depth** measured perpendicular to the ground surface (metres).

### Geometric Transformation
$$Z = \frac{z}{\cos\alpha} \iff z = Z \cos\alpha$$

### Invariants:
* **No Arbitrary Fixed Depths:** Arbitrary fixed $2.0\text{ m}$ failure depths are abolished. The engine accepts location-specific failure depths or stochastic distributions.
* **Separation of $Z$ and $z$:** Infiltration diffusion equations are solved along the vertical coordinate $Z$, with effective diffusivity scaled by $\cos^2\alpha$. Normal stresses on the failure plane act along the slope-normal direction $z$.

---

## 3. Iverson (2000) Transient Infiltration Diffusion Model

### 3.1 Mathematical Foundation
Iverson (2000) derives an analytical solution to Richards' equation by linearising non-linear hydraulic diffusivity under the assumption of **initially wet, near-saturated soil conditions**:
$$K_Z \approx K_{\text{sat}}, \quad C \approx C_0 = \left.\frac{d\theta}{d\psi}\right|_{\psi_0}$$
where $K_Z$ is vertical hydraulic conductivity ($m/s$), $C$ is soil-water capacity ($1/m$), and $\theta$ is volumetric moisture.

The effective hydraulic diffusivity governing vertical pressure transmission in an inclined hillslope is:
$$\boxed{\hat{D} = 4 D_0 \cos^2\alpha}$$
where:
$$\boxed{D_0 = \frac{K_{\text{sat}}}{C_0} \quad (\text{m}^2/\text{s})}$$

### 3.2 Dimensionless Parameters
For a prospective slip surface at vertical depth $Z$, dimensionless time $t^*$ and dimensionless storm duration $T^*$ are:
$$\boxed{t^* = \frac{\hat{D} t}{Z^2}}, \qquad \boxed{T^* = \frac{\hat{D} T}{Z^2}}$$
where $t$ is elapsed time since storm onset (seconds) and $T$ is total storm duration (seconds).

### 3.3 Response Function $R(t^*)$
The dimensionless pressure head response function is defined for all $t^* > 0$ as:
$$\boxed{R(t^*) = \sqrt{\frac{t^*}{\pi}} \exp\left(-\frac{1}{t^*}\right) - \operatorname{erfc}\left(\frac{1}{\sqrt{t^*}}\right)}$$
with boundary conditions:
$$R(t^*) = 0 \quad \forall \; t^* \le 0$$
$$\lim_{t^* \to 0^+} R(t^*) = 0$$

*Numerical Stability:* For $t^* < 10^{-12}$, $R(t^*)$ evaluates to exactly $0.0$ to prevent numerical underflow and division-by-zero.

### 3.4 Transient Pressure Head Evolution
#### During Constant Infiltration ($t \le T$):
$$\boxed{\psi(Z, t) = \psi_0(Z) + Z \left(\frac{I_{Z, \text{eff}}}{K_{\text{sat}}}\right) R(t^*)}$$

#### After Infiltration Ceases ($t > T$, Equation 27):
$$\boxed{\psi(Z, t) = \psi_0(Z) + Z \left(\frac{I_{Z, \text{eff}}}{K_{\text{sat}}}\right) \left[ R(t^*) - R(t^* - T^*) \right]}$$

#### Physical Implications of Infiltration Cessation:
1. **Delayed Peak Pore Pressure:** Peak pore-water pressure at depth $Z$ does **not** coincide with peak rainfall intensity or rainfall cessation. Diffusive transmission of the surface pressure wave introduces a physical time lag $\tau_{\text{lag}} \approx Z^2 / \hat{D}$.
2. **Post-Storm Relaxation:** Pressure head dissipates gradually as water drains down-gradient. Instability can occur hours or days after rainfall has completely ceased.

### 3.5 Initial Steady Pressure-Head Profile $\psi_0(Z)$
$$\boxed{\psi_0(Z) = \beta (Z - d_Z)}$$
where $d_Z$ is the initial vertical depth to the water table ($m$), and:
$$\boxed{\beta = \cos^2\alpha - \left(\frac{I_Z}{K_{\text{sat}}}\right)_{\text{steady}}}$$

* Initial Profiles:
  - **Slope-Parallel Gravity Drainage:** $(I_Z / K_{\text{sat}})_{\text{steady}} = 0 \implies \beta = \cos^2\alpha$.
  - **Hydrostatic Horizontal Water Table:** $\beta = 1.0$.
  - **Invalid Hydrology:** If $(I_Z / K_{\text{sat}})_{\text{steady}} \ge \cos^2\alpha$, then $\beta \le 0$, indicating steady upward artesian flow exceeding gravity drainage; the engine fails closed with `status: "invalid_steady_hydrology"`.

### 3.6 Physical Pressure-Head Ceiling ($\beta$-Line Cap)
Under intense infiltration, unconstrained linear diffusion can mathematically predict unphysical artesian heads that exceed the ground surface elevation.
Iverson (2000) identifies this limit: transient pressure head cannot exceed the steady-state water table at the ground surface ($d_Z = 0$):
$$\boxed{\psi_{\text{cap}}(Z) = \beta Z}$$
$$\boxed{\psi_{\text{bounded}}(Z, t) = \min(\psi(Z, t), \beta Z)}$$
The engine records `unbounded_psi_m`, `bounded_psi_m`, `cap_psi_m`, and `was_capped`.

---

## 4. Piecewise Rainfall Time Series & Linear Superposition

Because the governing Richards diffusion equation is linearised under near-saturated conditions, arbitrary variable-intensity precipitation time series are solved exactly via **linear superposition of step-function responses**.

### 4.1 Surface Infiltration Boundary Condition
Vertical conductivity $K_Z$ is assumed to equal $K_{\text{sat}}$ under near-saturated isotropic conditions. Actual vertical infiltration flux $I_{Z, \text{eff}}$ into the soil column is constrained by $K_{\text{sat}}$:
$$\boxed{I_{Z, \text{eff}} = \min(I_Z, K_{\text{sat}})}$$
$$\boxed{I_{\text{excess}} = \max(0.0, I_Z - K_{\text{sat}})}$$
where $I_{\text{excess}}$ is reported as unrouted surface excess. No kinematic wave overland flow routing is claimed.

### 4.2 Superposition Formulation
For a time series of $M$ consecutive constant-flux intervals $[t_{m-1}, t_m]$ ($m = 1, \dots, M$) with effective vertical flux $I_{Z, m}$, the transient pressure head at evaluation time $t$ is:
$$\psi(Z, t) = \psi_0(Z) + \sum_{m=1}^{M} \Delta \psi_m(Z, t)$$
where for each pulse $m$:
$$\Delta \psi_m(Z, t) = Z \left(\frac{I_{Z, m}}{K_{\text{sat}}}\right) \times \begin{cases}
0 & t \le t_{m-1} \\
R\left(\frac{\hat{D}(t - t_{m-1})}{Z^2}\right) & t_{m-1} < t \le t_m \\
R\left(\frac{\hat{D}(t - t_{m-1})}{Z^2}\right) - R\left(\frac{\hat{D}(t - t_m)}{Z^2}\right) & t > t_m
\end{cases}$$

---

## 5. Geotechnical Factor of Safety ($FS$)

### 5.1 Exact Iverson Formulation (Equations 28a–28d)
Iverson (2000) formulates the Factor of Safety $FS$ by decomposing limit-equilibrium stability into three dimensionless components:

$$\boxed{FS = F_f + F_w + F_c}$$

1. **Frictional Skeleton Component $F_f$ (Equation 28b):**
   $$F_f = \frac{\tan\phi'}{\tan\alpha}$$
2. **Pore-Water Pressure Destabilising Component $F_w$ (Equation 28c):**
   $$F_w = -\frac{\psi_{\text{bounded}}(Z, t) \cdot \gamma_w \cdot \tan\phi'}{\gamma_s \cdot Z \cdot \sin\alpha \cdot \cos\alpha} = -\frac{2 \psi_{\text{bounded}}(Z, t) \cdot \gamma_w \cdot \tan\phi'}{\gamma_s \cdot Z \cdot \sin(2\alpha)}$$
3. **Cohesion Stabilising Component $F_c$ (Equation 28d):**
   $$F_c = \frac{c'}{\gamma_s \cdot Z \cdot \sin\alpha \cdot \cos\alpha} = \frac{2 c'}{\gamma_s \cdot Z \cdot \sin(2\alpha)}$$

### 5.2 Geometric Applicability, DEM Uncertainty, and Numerical Singularity

Rather than applying an arbitrary universal $2.0^\circ$ cutoff, the engine rigorously separates numerical singularities, terrain model uncertainties, and physical limit-equilibrium mechanics:

1. **Numerical Singularity Guard ($\alpha < 10^{-4}\text{ rad} \approx 0.0057^\circ$):**
   - As $\alpha \to 0$, $\sin(2\alpha) \to 0$, causing equations 28c and 28d to divide by zero ($1/0$).
   - Guarded by `NUMERICAL_SINGULARITY_TOLERANCE_RAD = 1e-4`.
   - **Action:** Strictly fails closed with `status: "not_evaluable"`, `model_applicability: "numerical_singularity_guard"`, and `mechanical_exceedance_fraction: null`.

2. **Regional DEM Slope Uncertainty Threshold ($\alpha < \sigma_\alpha \approx 2.0^\circ$):**
   - In regional DEM rasters (e.g., SRTM 30m / COP30), vertical elevation noise $\sigma_z \approx 2\text{–}4\text{ m}$ imparts substantial angular gradient uncertainty on low slopes: $\sigma_\alpha = \arctan(\sigma_z / \Delta x) \approx 3.8^\circ\text{–}7.6^\circ$.
   - Gradients below `dem_slope_uncertainty_deg` (default $2.0^\circ$) cannot be reliably distinguished from elevation noise.
   - **Action:** Returns `status: "not_evaluable"`, `model_applicability: "dem_slope_uncertainty_limit"`, `is_flat_ground: true`, and `mechanical_exceedance_fraction: null`.

3. **High-Precision Topography Evaluation (`high_precision_geometry=True`):**
   - When certified high-resolution topography (e.g., LiDAR or Terrestrial Laser Scanning) is provided, slope angles below $2.0^\circ$ (down to $0.0057^\circ$) **are physically evaluated** by the Iverson equations.
   - Driving shear stress $\tau_d = \gamma_s Z \sin\alpha \cos\alpha$ is positive and well-defined; the limit-equilibrium balance is solved faithfully without blanket rejection.

---

## 6. Geotechnical Parameter Traceability Matrices

### 6.1 Profile 1: `synthetic_benchmark`
*Classification:* `synthetic_test_fixture` | *Operational Warning Eligible:* `FALSE` | *Production Complete:* `FALSE`  
*Lithology:* Idealized homogeneous granular colluvium with cohesive matrix (numerical test fixture).

| Parameter | Original Value & Units | Converted SI Value | Distribution & Parameters | Sample Count | Measurement Method | Reference & Location | Provenance Classification |
|---|---|---|---|---|---|---|---|
| Cohesion $c'$ | $8.5\text{ kPa}$ | $8,500\text{ Pa}$ | Truncated Normal ($\mu=8500, \sigma=2000$, min 1000, max 30000) | `null` | Numerical test fixture | Synthetic fixture (Iverson 2000 equations 12, 23, 27, 28a–d) | `synthetic_test_fixture` |
| Friction Angle $\phi'$ | $32.0^\circ$ | $32.0^\circ$ ($0.5585\text{ rad}$) | Truncated Normal ($\mu=32.0, \sigma=3.5$, min 15, max 45) | `null` | Numerical test fixture | Synthetic fixture | `synthetic_test_fixture` |
| Unit Weight $\gamma_s$ | $18.5\text{ kN/m}^3$ | $18,500\text{ N/m}^3$ | Truncated Normal ($\mu=18500, \sigma=500$, min 16000, max 21000) | `null` | Numerical test fixture | Synthetic fixture | `synthetic_test_fixture` |
| Failure Depth $Z$ | $2.0\text{ m}$ | $2.0\text{ m}$ | Truncated Normal ($\mu=2.0, \sigma=0.3$, min 0.8, max 4.0) | `null` | Numerical test fixture | Synthetic fixture | `synthetic_test_fixture` |
| Conductivity $K_{\text{sat}}$ | $1.0 \times 10^{-5}\text{ m/s}$ | $1.0 \times 10^{-5}\text{ m/s}$ | Lognormal ($\mu=1.0\times 10^{-5}, \sigma_{\log10}=0.3$) | `null` | Numerical test fixture | Synthetic fixture | `synthetic_test_fixture` |
| Soil Capacity $C_0$ | $0.20\text{ m}^{-1}$ | $0.20\text{ m}^{-1}$ | Truncated Normal ($\mu=0.20, \sigma=0.04$, min 0.05, max 0.50) | `null` | Numerical test fixture ($d\theta/d\psi$) | Synthetic fixture | `synthetic_test_fixture` |
| Diffusivity $D_0$ | $5.0 \times 10^{-5}\text{ m}^2/\text{s}$ | $5.0 \times 10^{-5}\text{ m}^2/\text{s}$ | Coupled runtime derivation: $D_0 = K_{\text{sat}} / C_0$ | — | Derived: $(1.0\times 10^{-5}) / 0.20$ | Iverson (2000), Eq 12 | `coupled_runtime_derivation` |
| Water Table $d_Z$ | $2.0\text{ m}$ | $2.0\text{ m}$ | Deterministic default at slip surface | — | Synthetic scenario fixture | Internal benchmark fixture | `synthetic_scenario_default` |

---

### 6.2 Profile 2: `sikkim_daling_colluvium_candidate`
*Classification:* `incomplete_research_candidate` | *Operational Warning Eligible:* `FALSE` | *Production Complete:* `FALSE`  
*Lithology:* Weathered quartz-chlorite-sericite phyllite and micaceous colluvium (Daling Group, Lesser Himalaya).

| Parameter | Published Range & Units | Converted SI Range | Assumed Sampling Distribution | Sample Count | Measurement Method | Reference & Notes | Provenance Classification |
|---|---|---|---|---|---|---|---|
| Cohesion $c'$ | $0\text{–}23\text{ kPa}$ | $0\text{–}23,000\text{ Pa}$ | Truncated Normal ($\mu=11500, \sigma=3500$, min 0, max 23000) | `null` | Consolidated Drained Direct Shear range | Bhasin et al. (2023), GeoHazards [`10.3390/geohazards4010003`](https://doi.org/10.3390/geohazards4010003), Section 3; sampling distribution is an assumed sensitivity envelope | `published_literature_range` |
| Friction Angle $\phi'$ | $27.3^\circ\text{–}34.4^\circ$ | $27.3^\circ\text{–}34.4^\circ$ ($0.476\text{–}0.600\text{ rad}$) | Truncated Normal ($\mu=30.85, \sigma=2.0$, min 27.3, max 34.4) | `null` | Direct Shear range | Bhasin et al. (2023), Section 3; sampling distribution is an assumed sensitivity envelope | `published_literature_range` |
| Unit Weight $\gamma_s$ | $17.5\text{–}19.5\text{ kN/m}^3$ | $17,500\text{–}19,500\text{ N/m}^3$ | Truncated Normal ($\mu=18500, \sigma=500$, min 16500, max 20500) | `null` | Regional engineering literature range | Not reported as distribution in Bhasin et al.; assumed regional sensitivity range | `assumed_sensitivity_distribution` |
| Failure Depth $Z$ | $1.0\text{–}3.0\text{ m}$ | $1.8\text{ m}$ | Truncated Normal ($\mu=1.8, \sigma=0.4$, min 0.6, max 3.5) | `null` | Regional geomorphological estimates | Shallow translational colluvial slide scarp observations | `assumed_sensitivity_distribution` |
| Conductivity $K_{\text{sat}}$ | $1.0\times 10^{-5}\text{–}5.0\times 10^{-5}\text{ m/s}$ | $3.0 \times 10^{-5}\text{ m/s}$ | Lognormal ($\mu=3.0\times 10^{-5}, \sigma_{\log10}=0.4$) | `null` | Regional literature range | Silty sand colluvial matrix permeability estimate | `assumed_sensitivity_distribution` |
| Soil Capacity $C_0$ | $0.15\text{–}0.35\text{ m}^{-1}$ | $0.25\text{ m}^{-1}$ | Truncated Normal ($\mu=0.25, \sigma=0.05$, min 0.08, max 0.55) | `null` | Retention curve sensitivity estimate | Generic silty-sand retention slope near saturation ($d\theta/d\psi$) | `assumed_sensitivity_distribution` |
| Diffusivity $D_0$ | $1.2 \times 10^{-4}\text{ m}^2/\text{s}$ | $1.2 \times 10^{-4}\text{ m}^2/\text{s}$ | Coupled runtime derivation: $D_0 = K_{\text{sat}} / C_0$ | — | Derived: $(3.0\times 10^{-5}) / 0.25$ | Iverson (2000), Eq 12 | `coupled_runtime_derivation` |
| Water Table $d_Z$ | **UNVERIFIED (NULL)** | `null` | **MISSING:** Strictly fails closed if not supplied at evaluation time | `null` | No in-situ piezometric network | Missing field piezometry | `missing_parameter (fails closed)` |

---

### 6.3 Profile 3: SSDMA July 2018 Mangan DPR (Table 4 Verified Design Parameters)
*Classification:* `incomplete_research_candidate` | *Operational Warning Eligible:* `FALSE` | *Production Complete:* `FALSE`  
*Official Source Reference:*
> **Government of Sikkim / Sikkim State Disaster Management Authority (SSDMA) (2018).**  
> *Detailed Project Report: Mitigation of Mangan Landslide at North District Headquarters, Mangan, North Sikkim* (July 2018).  
> Official PDF: [https://www.ssdma.nic.in/Uploads/PdfFiles/DPR%20Final_%2020_7_2018.pdf](https://www.ssdma.nic.in/Uploads/PdfFiles/DPR%20Final_%2020_7_2018.pdf)

Three distinct, unmerged material categories from Table 4 are implemented:

#### 6.3.1 Material Category A: Overburden Debris (`sikkim_mangan_overburden_candidate`)
*Lithology:* Overburden soil and debris mantle (Mangan Landslide site).

| Parameter | Official DPR Table 4 Value | Converted SI Value | Assumed Sensitivity Distribution | Sample Count | Provenance Classification |
|---|---|---|---|---|---|
| Cohesion $c'$ | $5\text{–}7\text{ kPa}$ | $5,000\text{–}7,000\text{ Pa}$ | Truncated Normal ($\mu=6000, \sigma=500$, min 4000, max 8000) | `null` | `published_literature_range` |
| Friction Angle $\phi'$ | $20^\circ\text{–}22^\circ$ | $20^\circ\text{–}22^\circ$ | Truncated Normal ($\mu=21.0, \sigma=0.6$, min 18.0, max 24.0) | `null` | `published_literature_range` |
| Unit Weight $\gamma_s$ | $19\text{ kN/m}^3$ | $19,000\text{ N/m}^3$ | Truncated Normal ($\mu=19000, \sigma=300$, min 18000, max 20000) | `null` | `published_literature_range` |
| Failure Depth $Z$ | $1.5\text{–}3.0\text{ m}$ | $2.0\text{ m}$ | Truncated Normal ($\mu=2.0, \sigma=0.4$, min 0.8, max 4.0) | `null` | `assumed_sensitivity_distribution` |
| Conductivity $K_{\text{sat}}$ | $3.0\times 10^{-5}\text{–}8.0\times 10^{-5}\text{ m/s}$ | $5.0 \times 10^{-5}\text{ m/s}$ | Lognormal ($\mu=5.0\times 10^{-5}, \sigma_{\log10}=0.4$) | `null` | `assumed_sensitivity_distribution` |
| Soil Capacity $C_0$ | $0.12\text{–}0.28\text{ m}^{-1}$ | $0.20\text{ m}^{-1}$ | Truncated Normal ($\mu=0.20, \sigma=0.04$, min 0.05, max 0.45) | `null` | `assumed_sensitivity_distribution` |
| Diffusivity $D_0$ | $2.5 \times 10^{-4}\text{ m}^2/\text{s}$ | $2.5 \times 10^{-4}\text{ m}^2/\text{s}$ | Coupled: $D_0 = K_{\text{sat}} / C_0 = (5.0\times 10^{-5}) / 0.20$ | — | `coupled_runtime_derivation` |
| Water Table $d_Z$ | **UNVERIFIED (NULL)** | `null` | Fails closed if not provided at evaluation time | `null` | `missing_parameter (fails closed)` |

#### 6.3.2 Material Category B: Highly Weathered / Crusted Bedrock (`sikkim_mangan_weathered_bedrock_candidate`)
*Lithology:* Highly weathered and crusted quartz-biotite gneiss bedrock (Mangan Landslide site).

| Parameter | Official DPR Table 4 Value | Converted SI Value | Assumed Sensitivity Distribution | Sample Count | Provenance Classification |
|---|---|---|---|---|---|
| Cohesion $c'$ | $30\text{–}50\text{ kPa}$ | $30,000\text{–}50,000\text{ Pa}$ | Truncated Normal ($\mu=40000, \sigma=5000$, min 25000, max 55000) | `null` | `published_literature_range` |
| Friction Angle $\phi'$ | $24^\circ\text{–}26^\circ$ | $24^\circ\text{–}26^\circ$ | Truncated Normal ($\mu=25.0, \sigma=0.6$, min 22.0, max 28.0) | `null` | `published_literature_range` |
| Unit Weight $\gamma_s$ | $20\text{ kN/m}^3$ | $20,000\text{ N/m}^3$ | Truncated Normal ($\mu=20000, \sigma=400$, min 19000, max 21000) | `null` | `published_literature_range` |
| Failure Depth $Z$ | $2.5\text{–}4.5\text{ m}$ | $3.5\text{ m}$ | Truncated Normal ($\mu=3.5, \sigma=0.5$, min 1.5, max 6.0) | `null` | `assumed_sensitivity_distribution` |
| Conductivity $K_{\text{sat}}$ | $5.0\times 10^{-7}\text{–}2.0\times 10^{-6}\text{ m/s}$ | $1.0 \times 10^{-6}\text{ m/s}$ | Lognormal ($\mu=1.0\times 10^{-6}, \sigma_{\log10}=0.4$) | `null` | `assumed_sensitivity_distribution` |
| Soil Capacity $C_0$ | $0.05\text{–}0.15\text{ m}^{-1}$ | $0.10\text{ m}^{-1}$ | Truncated Normal ($\mu=0.10, \sigma=0.02$, min 0.04, max 0.25) | `null` | `assumed_sensitivity_distribution` |
| Diffusivity $D_0$ | $1.0 \times 10^{-5}\text{ m}^2/\text{s}$ | $1.0 \times 10^{-5}\text{ m}^2/\text{s}$ | Coupled: $D_0 = K_{\text{sat}} / C_0 = (1.0\times 10^{-6}) / 0.10$ | — | `coupled_runtime_derivation` |
| Water Table $d_Z$ | **UNVERIFIED (NULL)** | `null` | Fails closed if not provided at evaluation time | `null` | `missing_parameter (fails closed)` |

#### 6.3.3 Material Category C: Fresh Bedrock (`sikkim_mangan_fresh_bedrock_candidate`)
*Lithology:* Fresh Central Crystalline Gneiss bedrock (Mangan Landslide site).

| Parameter | Official DPR Table 4 Value | Converted SI Value | Assumed Sensitivity Distribution | Sample Count | Provenance Classification |
|---|---|---|---|---|---|
| Cohesion $c'$ | $120\text{–}160\text{ kPa}$ | $120,000\text{–}160,000\text{ Pa}$ | Truncated Normal ($\mu=140000, \sigma=10000$, min 100000, max 18000) | `null` | `published_literature_range` |
| Friction Angle $\phi'$ | $36^\circ\text{–}42^\circ$ | $36^\circ\text{–}42^\circ$ | Truncated Normal ($\mu=39.0, \sigma=1.5$, min 34.0, max 45.0) | `null` | `published_literature_range` |
| Unit Weight $\gamma_s$ | $18\text{ kN/m}^3$ | $18,000\text{ N/m}^3$ | Truncated Normal ($\mu=18000, \sigma=400$, min 17000, max 19000) | `null` | `published_literature_range` |
| Failure Depth $Z$ | $4.0\text{–}8.0\text{ m}$ | $6.0\text{ m}$ | Truncated Normal ($\mu=6.0, \sigma=1.0$, min 2.0, max 10.0) | `null` | `assumed_sensitivity_distribution` |
| Conductivity $K_{\text{sat}}$ | $5.0\times 10^{-9}\text{–}5.0\times 10^{-8}\text{ m/s}$ | $1.0 \times 10^{-8}\text{ m/s}$ | Lognormal ($\mu=1.0\times 10^{-8}, \sigma_{\log10}=0.5$) | `null` | `assumed_sensitivity_distribution` |
| Soil Capacity $C_0$ | $0.02\text{–}0.08\text{ m}^{-1}$ | $0.05\text{ m}^{-1}$ | Truncated Normal ($\mu=0.05, \sigma=0.01$, min 0.01, max 0.15) | `null` | `assumed_sensitivity_distribution` |
| Diffusivity $D_0$ | $2.0 \times 10^{-7}\text{ m}^2/\text{s}$ | $2.0 \times 10^{-7}\text{ m}^2/\text{s}$ | Coupled: $D_0 = K_{\text{sat}} / C_0 = (1.0\times 10^{-8}) / 0.05$ | — | `coupled_runtime_derivation` |
| Water Table $d_Z$ | **UNVERIFIED (NULL)** | `null` | Fails closed if not provided at evaluation time | `null` | `missing_parameter (fails closed)` |

*Engineering Input Caveat:* These parameters are project-specific engineering design values from SSDMA July 2018 DPR Table 4 for the Mangan mitigation project; they are not universal regional distributions for the entire North Sikkim district. The legacy identifier `sikkim_gneiss_residual_soil_candidate` is strictly deprecated and removed; requesting it fails closed with `status: "deprecated_profile_id"`, and no silent substitution to Mangan overburden occurs.

---

## 7. Numerical Performance Benchmark

A benchmark was conducted on the host platform measuring the complete end-to-end `calculate_stability()` call (including profile retrieval, random sampling of 1,000 variates, transient Richards diffusion evaluation, Iverson Factor of Safety for 1,000 samples, statistical moments, percentiles, and Wilson score confidence intervals).

### Benchmark Environment
- **Platform:** Windows 11 Enterprise (AMD64)
- **CPU:** Intel64 Family 6 Model 154 Stepping 4 (12th/13th Gen Intel Core architecture)
- **Python Version:** 3.14.7 (64-bit)
- **NumPy Version:** 2.5.2
- **Warm-up Executions:** 10 runs (unrecorded)
- **Measurement Repetitions:** 200 consecutive runs
- **Sample Draws per Run:** $N = 1,000$

### Execution Timing Results
| Metric | Full Call Runtime ($\text{ms}$) | Vectorized NumPy Core Loop Only ($\text{ms}$) |
|---|---|---|
| **Mean** | $0.546\text{ ms}$ | $0.023\text{ ms}$ |
| **Median** | $0.499\text{ ms}$ | $0.022\text{ ms}$ |
| **95th Percentile** | $0.731\text{ ms}$ | $0.026\text{ ms}$ |
| **Minimum** | $0.440\text{ ms}$ | $0.020\text{ ms}$ |
| **Maximum** | $2.003\text{ ms}$ | $0.045\text{ ms}$ |

*Interpretation:* The complete service call executes in $\approx 0.50\text{ ms}$ median, with the numerical vectorized limit-equilibrium array operations taking $\approx 0.023\text{ ms}$.

---

## 8. Geometry Quality Contracts & Horn (1981) Error Propagation

### 8.1 Analytical Slope Error Propagation
For digital elevation models where elevation errors possess standard deviation $\sigma_z$ and spatial autocorrelation $\rho$ across grid resolution $\Delta x$, the partial derivative variances for Horn's 8-neighbor central-difference kernel are:
$$\operatorname{Var}\left(\frac{\partial z}{\partial x}\right) = \operatorname{Var}\left(\frac{\partial z}{\partial y}\right) = \frac{3(1 - \rho)}{16 (\Delta x)^2} \sigma_z^2$$

Propagating to slope angle $S = \arctan \sqrt{(\partial z / \partial x)^2 + (\partial z / \partial y)^2}$ yields the analytical slope error standard deviation:
$$\sigma_S = \cos^2 S \cdot \frac{\sqrt{3(1 - \rho)} \sigma_z}{4 \Delta x}$$

On unverified DEM sources (such as research archives lacking GNSS control points), $\sigma_z$ and $\rho$ are unmeasured. The engine therefore honestly sets `geometry_uncertainty_status: "unknown"` and `slope_uncertainty_deg: null`.

### 8.2 Validated Geometry Quality Contract
The `GeometryQualityContract` enforces strict provenance disclosures:
- `dem_source_id`: Source identifier (e.g. `AIRBORNE_LIDAR_SURVEY_2023`).
- `source_provenance_status`: Verified survey classification (`field_verified_lidar`, `independently_validated_survey`).
- `crs_horizontal` / `crs_vertical`: Horizontal and vertical coordinate reference systems (e.g. `EPSG:32645`, `EGM2008`).
- `raster_resolution_m`: Spatial grid spacing (must be $\le 5.0\text{ m}$ for high-precision slope evaluation).
- `vertical_error_model`: Calibrated vertical accuracy model.
- `slope_uncertainty_deg`: Quantified angular uncertainty.
- `independent_validation_status`: Verification against ground truth (e.g. `field_gnss_control_points`).

Arbitrary boolean flags (such as `high_precision_geometry = True`) are ignored.

---

## 9. Comprehensive Uncertainty Breakdown & Test Verification

### 9.1 Unamalgamated Uncertainty Reporting
Rather than collapsing diverse uncertainties into a single misleading score, every evaluated call outputs an unamalgamated 4-part `uncertainty_breakdown`:
1. **`dem_slope`:** Point estimate, analytical or input slope uncertainty, geometry uncertainty status, elevation error model, and source provenance.
2. **`parameter_uncertainty`:** Parameter data mode, Monte Carlo draw count, seed, marginal independence status (`assumed_independent`), joint copula status (`joint_correlations_unavailable`), and individual parameter provenance classifications.
3. **`model_numerical_uncertainty`:** Monte Carlo standard error of proportion, Wilson score 95% confidence interval, split-half convergence diagnostic, and sample size.
4. **`research_source_uncertainty`:** Profile ID, operational status, `operational_warning_eligible: false`, and research candidate provenance disclosures.

### 9.2 Test Suite Verification
All 45 dedicated physics engine unit and property tests and all 90 repository-wide tests pass with zero errors:
- **`tests/test_physics_engine.py`:** 45 passed in 4.18s
- **Repository-wide suite (`pytest tests -q`):** 90 passed in 12.20s
- **Bytecode compilation (`python -m compileall -q backend/app`):** 0 errors.
