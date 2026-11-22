# Milestone 1 Refinement and Validation Report

**Date:** 2026-11-19  
**Scope:** Milestone 1 — Geodesic Terrain Engine and Cryptographic Manifest Validation  
**Status:** `MILESTONE 1 IMPLEMENTED AND VALIDATED; LATER MILESTONES REMAIN PHASE-0 SPECIFICATION ONLY`

---

## 1. Scope of Changes

In accordance with peer review recommendations, this change set strictly isolates and completes **Milestone 1 (Terrain Manifest & Geodesic Derivative Engine)**. No changes have been made to the rainfall threshold monitor, geotechnical physics engine, susceptibility service, machine learning inference engine, meta-learner fusion, or training pipeline.

---

## 2. Implementation Status by Component

| Component | Status | Implementation Detail |
|---|---|---|
| **Terrain Service & DEM Manifest** | **IMPLEMENTED & VERIFIED** | Consumes `terrain_sikkim.manifest.json`. Validates SHA-256 hash, file size, filename, format, CRS, datums, vertical units, nodata, spatial resolution, grid dimensions, and bounding extent against the NPZ file. Implements WGS84 latitude-dependent local metric spacing (dx, dy) evaluated at cell-centre latitude. Implements Horn derivatives with documented near-zero gradient tolerance (`NEAR_ZERO_GRADIENT_TOLERANCE = 1e-4`) where aspect is `None`. Strictly separates data integrity (`verified`) from source provenance (`research_archive_unverified_source`) and enforces `operational_eligible: false`. Handles both corner-referenced and center-referenced (half-pixel expanded) rasters. |
| **Rainfall Threshold Monitor** | **PENDING (Milestone 2)** | Documented in `02-scientific-parameter-audit.md` (Harilal 2019 native units, Monga & Ganguli 2026 E-D & CRI index, Koley 2019, Dikshit & Satyam 2018, Caine 1980). Source code has NOT been modified in this change set. |
| **Hydrology & Geotechnical Physics Engine** | **PENDING (Milestone 3)** | Theoretical formulation documented in audit (Iverson 2000 transient pressure head diffusion coupled to infinite-slope FoS). Source code has NOT been modified in this change set. |
| **Susceptibility Service** | **PENDING** | Upstream Bhuvan WFS endpoint confirmed disabled (`Service WFS is disabled`). Source code has NOT been modified in this change set. |
| **ML Engine & Meta-Learner** | **PENDING (Milestone 4 & 5)** | Constrained non-negative stacking and location-filtered training pipeline documented in audit. Existing prototype artifacts remain unpromoted; source code has NOT been modified in this change set. |
| **Autonomous Pipeline & Dashboard** | **PENDING (Milestone 6 & 7)** | Scheduler daemon, event bus, CAP v1.2 alerts, citizen complaints, and Leaflet dashboard documented in audit. Not yet implemented. |

---

## 3. Data Integrity and Source Provenance Separation

The DEM manifest and service explicitly distinguish between cryptographic data integrity and source provenance:
- **`data_integrity_status: "verified"`**: The NPZ file on disk matches its declared SHA-256 digest (`dd70e5556ca9353f37e95f3c031b4c9a89b9240a82796e9832fd47f774378b74`), file size (`29,468,025` bytes), grid dimensions ($4141 \times 3420$), and schema min/max ranges.
- **`metadata_validation_status: "verified"`**: The manifest schema, CRS (`EPSG:4326`), datums (`WGS84`, `EGM96`), and coordinate extents have been cross-checked and verified against array properties.
- **`source_provenance_status: "research_archive_unverified_source"`**: The original USGS/NASA HGT tiles, DTED headers, and processing lineage receipts are not packaged in the repository.
- **`operational_eligible: false`**: The DEM is approved for research and offline testing only; it must not be silently treated as an approved operational public-warning input.

---

## 4. Verification Performed

```text
python -m compileall -q backend/app/services
python -m pytest tests/test_terrain_service.py -v
python -m pytest tests -q
```

All terrain unit tests pass cleanly, covering:
1. Cryptographic SHA-256 hash validation and mismatch rejection.
2. File size mismatch rejection.
3. Filename mismatch rejection.
4. Tampered bounding extent rejection (right and bottom extent consistency).
5. Mismatched spatial resolution and negative resolution rejection.
6. Invalid vertical datum and units rejection.
7. WGS84 latitude-dependent local metric spacing across latitudes ($0^\circ$, $27.5^\circ\text{N}$, $60^\circ\text{N}$).
8. Analytical synthetic planes (flat with null aspect, east, south, west, north).
9. Documented near-zero gradient tolerance where aspect is undefined.
10. Corner vs. center pixel reference handling with deterministic indexing.
11. In-cell repeatability: queries within the same cell produce identical results using cell-centre latitude.
12. Boundary cells lacking complete 3x3 derivative window returning `outside_coverage`.
13. NoData and non-finite elevation pixels returning `nodata`.
14. Explicit research provenance maintaining `operational_eligible: false`.
15. Regional landmark sanity checks (Mangan, Gangtok, Rangpo).
16. Lazy susceptibility contract (susceptibility is `not_requested` before an active trigger).
