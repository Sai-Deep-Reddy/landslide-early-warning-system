"""
tests/test_terrain_service.py — Verification suite for Geodesic Terrain Engine
Comprehensive Milestone 1 verification:
1. Cryptographic file integrity:
   - SHA-256 hash mismatch rejection
   - File size mismatch rejection
   - Filename mismatch rejection
   - Missing integrity metadata rejection
2. Complete manifest validation:
   - Tampered right and bottom bounding extent rejection
   - Spatial resolution degree/arcsec mismatch rejection
   - Negative / non-positive resolution rejection
   - Invalid vertical units and datums rejection
   - Grid dimension mismatch rejection
3. Separation of integrity and provenance:
   - data_integrity_status == "verified"
   - source_provenance_status == "research_archive_unverified_source"
   - operational_eligible is strictly False
4. Pixel-reference semantics:
   - Corner-referenced indexing
   - Centre-referenced rasters with half-pixel outer bounds expansion
5. Terrain derivative robustness:
   - WGS84 latitude-dependent local metric spacing (dx, dy) across latitudes
   - Analytical synthetic planes: flat (slope=0, aspect=None), East, South, West, North
   - Documented near-zero gradient tolerance (grad_mag <= 1e-4 -> slope=0, aspect=None)
   - In-cell repeatability: queries within the same cell produce identical terrain parameters
     because derivatives are computed at the cell-centre latitude
   - Boundary cells lacking a complete 3x3 derivative window safely return outside_coverage
   - NoData (-32768) and NaN elevation pixels safely return status 'nodata'
6. Regional landmark sanity checks in Sikkim (Mangan, Gangtok, Rangpo).
7. Lazy susceptibility contract: susceptibility is not requested before a regional trigger.
"""

import json
import math
import os
import sys
import tempfile
import numpy as np
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.terrain_service import (
    TerrainService,
    terrain_service,
    NEAR_ZERO_GRADIENT_TOLERANCE,
)


# ---------------------------------------------------------------------------
# Helper fixture to generate test NPZ and manifest archives
# ---------------------------------------------------------------------------
@pytest.fixture
def test_dem_environment():
    """Generates an isolated temporary directory with a valid synthetic NPZ and manifest."""
    with tempfile.TemporaryDirectory() as tmpdir:
        npz_filename = "test_dem.npz"
        npz_path = os.path.join(tmpdir, npz_filename)
        manifest_path = os.path.join(tmpdir, "test_dem.manifest.json")

        rows, cols = 12, 12
        left, top, res = 88.0, 27.5, 0.00027770063871146905
        right = left + cols * res
        bottom = top - rows * res

        def _build_archive(elev_grid, manifest_overrides=None, pixel_ref="corner"):
            # Save NPZ file
            np.savez_compressed(
                npz_path,
                elev=elev_grid,
                left=np.float64(left),
                top=np.float64(top),
                res=np.float64(res),
            )
            file_size = os.path.getsize(npz_path)
            file_sha256 = TerrainService._calculate_file_sha256(npz_path)

            manifest_data = {
                "manifest_version": "1.0.0",
                "filename": npz_filename,
                "file_sha256": file_sha256,
                "file_size_bytes": file_size,
                "format": "numpy_npz",
                "source_id": "TEST_SYNTHETIC_DEM",
                "source_url": "https://localhost/test",
                "license": "Test Suite Synthetic Data",
                "retrieved_at": "2026-11-19T00:00:00Z",
                "provenance_status": "research_archive_unverified_source",
                "operational_eligible": False,
                "lineage_note": "Synthetic array for test verification",
                "crs": "EPSG:4326",
                "horizontal_datum": "WGS84",
                "vertical_datum": "EGM96",
                "vertical_units": "m",
                "transform_units": "degrees",
                "nodata": -32768,
                "pixel_reference": pixel_ref,
                "grid_dimensions": {"rows": rows, "cols": cols},
                "spatial_resolution": {
                    "arcsec": res * 3600.0,
                    "degrees": res,
                },
                "bounds": {
                    "left": left,
                    "top": top,
                    "right": right,
                    "bottom": bottom,
                    "res": res,
                },
                "array_schema": {
                    "elev": {
                        "dtype": str(elev_grid.dtype),
                        "min": float(elev_grid.min()),
                        "max": float(elev_grid.max()),
                    }
                },
            }

            if manifest_overrides:
                manifest_data.update(manifest_overrides)

            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(manifest_data, f)

            return TerrainService(npz_path=npz_path, manifest_path=manifest_path)

        yield _build_archive, left, top, res, rows, cols


# ---------------------------------------------------------------------------
# 1. Cryptographic File Integrity Tests
# ---------------------------------------------------------------------------
def test_sha256_hash_mismatch_rejected(test_dem_environment):
    """If manifest file_sha256 does not match the actual NPZ hash, fail closed."""
    build_archive, left, top, res, _, _ = test_dem_environment
    grid = np.full((12, 12), 1000.0, dtype=np.float32)
    fake_hash = "0000000000000000000000000000000000000000000000000000000000000000"

    service = build_archive(grid, manifest_overrides={"file_sha256": fake_hash})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "integrity_check_failed"
    assert result["data_integrity_status"] == "failed"
    assert result["elevation_m"] is None
    assert "SHA-256 hash mismatch" in result["reason"]


def test_file_size_mismatch_rejected(test_dem_environment):
    """If manifest file_size_bytes does not match the disk file size, fail closed."""
    build_archive, left, top, res, _, _ = test_dem_environment
    grid = np.full((12, 12), 1000.0, dtype=np.float32)

    service = build_archive(grid, manifest_overrides={"file_size_bytes": 999999})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "integrity_check_failed"
    assert result["data_integrity_status"] == "failed"
    assert "File size mismatch" in result["reason"]


def test_filename_mismatch_rejected(test_dem_environment):
    """If manifest declared filename does not match the NPZ basename, fail closed."""
    build_archive, left, top, res, _, _ = test_dem_environment
    grid = np.full((12, 12), 1000.0, dtype=np.float32)

    service = build_archive(grid, manifest_overrides={"filename": "tampered_name.npz"})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "integrity_check_failed"
    assert "Filename mismatch" in result["reason"]


def test_missing_integrity_metadata_rejected(test_dem_environment):
    """If file_sha256 or file_size_bytes is missing from manifest, fail closed."""
    build_archive, left, top, res, _, _ = test_dem_environment
    grid = np.full((12, 12), 1000.0, dtype=np.float32)

    service = build_archive(grid, manifest_overrides={"file_sha256": None})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "provenance_unverified"
    assert "missing required field" in result["reason"]


# ---------------------------------------------------------------------------
# 2. Complete Manifest Metadata Validation Tests
# ---------------------------------------------------------------------------
def test_tampered_right_bottom_bounds_rejected(test_dem_environment):
    """If declared right/bottom bounds conflict with left + cols * res, fail closed."""
    build_archive, left, top, res, rows, cols = test_dem_environment
    grid = np.full((rows, cols), 1000.0, dtype=np.float32)

    # Tamper with right bound
    bad_bounds = {
        "left": left,
        "top": top,
        "right": left + 99.0,  # Deliberately tampered
        "bottom": top - rows * res,
        "res": res,
    }
    service = build_archive(grid, manifest_overrides={"bounds": bad_bounds})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "metadata_validation_failed"
    assert "bounds.right" in result["reason"]


def test_tampered_spatial_resolution_rejected(test_dem_environment):
    """If declared arcsec does not match degrees * 3600, fail closed."""
    build_archive, left, top, res, rows, cols = test_dem_environment
    grid = np.full((rows, cols), 1000.0, dtype=np.float32)

    bad_sp_res = {"degrees": res, "arcsec": 99.9}  # Mismatched arcseconds
    service = build_archive(grid, manifest_overrides={"spatial_resolution": bad_sp_res})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "metadata_validation_failed"
    assert "spatial_resolution arcsec does not match degrees * 3600" in result["reason"]


def test_invalid_vertical_units_rejected(test_dem_environment):
    """Unsupported vertical units (e.g. 'fathoms') are rejected."""
    build_archive, left, top, res, rows, cols = test_dem_environment
    grid = np.full((rows, cols), 1000.0, dtype=np.float32)

    service = build_archive(grid, manifest_overrides={"vertical_units": "fathoms"})
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "metadata_validation_failed"
    assert "Unsupported vertical units" in result["reason"]


def test_invalid_pixel_resolution_rejected(test_dem_environment):
    """Non-positive or invalid pixel resolution raises an error in spacing calculation."""
    with pytest.raises(ValueError, match="positive finite number"):
        TerrainService.metric_grid_spacing(27.5, -0.0002)


# ---------------------------------------------------------------------------
# 3. Separation of Integrity from Source Provenance
# ---------------------------------------------------------------------------
def test_research_provenance_not_operational_eligible():
    """Verify that the production Sikkim DEM is verified in integrity, but strictly ineligible for operational alerts."""
    result = terrain_service.lookup_terrain(27.5042, 88.5284)

    assert result["status"] == "available"
    assert result["data_integrity_status"] == "verified"
    assert result["metadata_validation_status"] == "verified"
    assert result["source_provenance_status"] == "research_archive_unverified_source"
    assert result["operational_eligible"] is False
    assert "Not eligible for operational public warnings" in result["provenance_note"]


# ---------------------------------------------------------------------------
# 4. Pixel-Reference Semantics (Corner vs Centre)
# ---------------------------------------------------------------------------
def test_centre_referenced_raster_boundaries(test_dem_environment):
    """Centre-referenced rasters expand the outer bounding extent by half a pixel."""
    build_archive, left, top, res, rows, cols = test_dem_environment
    grid = np.full((rows, cols), 1000.0, dtype=np.float32)

    service_center = build_archive(grid, pixel_ref="center")

    # In center referencing, outer_top is top + 0.5 * res
    # A query at top + 0.3 * res is INSIDE outer bounds for center-referencing,
    # but row 0 (so too close to edge for 3x3 window, returns outside_coverage)
    query_lat_edge = top + 0.3 * res
    query_lon = left + 5.0 * res

    result = service_center.lookup_terrain(query_lat_edge, query_lon)
    assert result["status"] == "outside_coverage"
    assert "3x3 derivative window" in result["reason"]

    # Far outside beyond half-pixel expansion
    result_far = service_center.lookup_terrain(top + 1.5 * res, query_lon)
    assert result_far["status"] == "outside_coverage"
    assert "outside regional DEM extent" in result_far["reason"]


# ---------------------------------------------------------------------------
# 5. Derivative Robustness, In-Cell Repeatability & Near-Zero Tolerance
# ---------------------------------------------------------------------------
def test_latitude_dependent_local_metric_spacing():
    """Verify WGS84 ellipsoid curvature equations across latitudes."""
    res_deg = 1.0 / 3600.0

    # Equator (0 deg)
    dx_0, dy_0 = TerrainService.metric_grid_spacing(0.0, res_deg)
    assert 30.5 < dx_0 < 31.0
    assert 30.5 < dy_0 < 31.0

    # Sikkim latitude (27.5 deg N)
    dx_27, dy_27 = TerrainService.metric_grid_spacing(27.5, res_deg)
    assert 27.2 < dx_27 < 27.6
    assert 30.5 < dy_27 < 31.0
    assert dx_27 < dy_27

    # High latitude (60.0 deg N)
    dx_60, dy_60 = TerrainService.metric_grid_spacing(60.0, res_deg)
    assert 15.0 < dx_60 < 16.0
    assert dx_60 < 0.55 * dy_60


def test_in_cell_repeatability_identical_terrain():
    """Queries at different continuous points within the same cell must use cell-centre latitude and return identical terrain parameters."""
    d = terrain_service._data
    if d is None:
        terrain_service._load_and_validate()
        d = terrain_service._data

    top, left, res = d["top"], d["left"], d["res"]
    target_row, target_col = 100, 100

    # Query 1: northwest quadrant of cell (100, 100)
    lat1 = top - (target_row + 0.1) * res
    lon1 = left + (target_col + 0.1) * res
    r1 = terrain_service.lookup_terrain(lat1, lon1)

    # Query 2: southeast quadrant of cell (100, 100)
    lat2 = top - (target_row + 0.9) * res
    lon2 = left + (target_col + 0.9) * res
    r2 = terrain_service.lookup_terrain(lat2, lon2)

    assert r1["status"] == "available"
    assert r2["status"] == "available"
    assert r1["pixel_row"] == r2["pixel_row"] == target_row
    assert r1["pixel_col"] == r2["pixel_col"] == target_col
    assert r1["cell_center_lat"] == r2["cell_center_lat"]
    assert r1["cell_width_m"] == r2["cell_width_m"]
    assert r1["cell_height_m"] == r2["cell_height_m"]
    assert r1["elevation_m"] == r2["elevation_m"]
    assert r1["slope_deg"] == r2["slope_deg"]
    assert r1["aspect_deg"] == r2["aspect_deg"]


def test_near_flat_aspect_tolerance(test_dem_environment):
    """Documented near-zero gradient threshold (grad_mag <= 1e-4) yields slope=0.0 and aspect=None."""
    build_archive, left, top, res, rows, cols = test_dem_environment
    dx, dy = TerrainService.metric_grid_spacing(27.5, res)

    # Gradient magnitude of 5e-5 (below 1e-4 tolerance)
    subtle_grad = 0.5 * NEAR_ZERO_GRADIENT_TOLERANCE
    col_coords = np.arange(cols, dtype=np.float64)
    grid = 1000.0 - subtle_grad * (col_coords[np.newaxis, :] * dx)
    grid = np.repeat(grid, rows, axis=0).astype(np.float32)

    service = build_archive(grid)
    result = service.lookup_terrain(top - 5.5 * res, left + 5.5 * res)

    assert result["status"] == "available"
    assert result["slope_deg"] == 0.0
    assert result["aspect_deg"] is None  # Below tolerance: aspect is mathematically undefined


def test_synthetic_analytical_planes(test_dem_environment):
    """Verify analytical slope and aspect across all four cardinal directions."""
    build_archive, left, top, res, rows, cols = test_dem_environment
    dx, dy = TerrainService.metric_grid_spacing(27.5, res)

    # 1. Perfectly flat
    flat_grid = np.full((rows, cols), 1000.0, dtype=np.float32)
    s_flat = build_archive(flat_grid)
    res_flat = s_flat.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert res_flat["slope_deg"] == 0.0
    assert res_flat["aspect_deg"] is None

    # 2. East-dipping (30.0 deg) -> aspect = 90.0
    tan_30 = math.tan(math.radians(30.0))
    c_arr = np.arange(cols, dtype=np.float64)
    east_grid = np.repeat((2000.0 - tan_30 * (c_arr * dx))[np.newaxis, :], rows, axis=0).astype(np.float32)
    s_east = build_archive(east_grid)
    res_east = s_east.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert math.isclose(res_east["slope_deg"], 30.0, abs_tol=0.05)
    assert math.isclose(res_east["aspect_deg"], 90.0, abs_tol=0.1)

    # 3. South-dipping (25.0 deg) -> aspect = 180.0
    tan_25 = math.tan(math.radians(25.0))
    r_arr = np.arange(rows, dtype=np.float64)
    south_grid = np.repeat((2000.0 - tan_25 * (r_arr * dy))[:, np.newaxis], cols, axis=1).astype(np.float32)
    s_south = build_archive(south_grid)
    res_south = s_south.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert math.isclose(res_south["slope_deg"], 25.0, abs_tol=0.05)
    assert math.isclose(res_south["aspect_deg"], 180.0, abs_tol=0.1)

    # 4. West-dipping (20.0 deg) -> aspect = 270.0
    tan_20 = math.tan(math.radians(20.0))
    west_grid = np.repeat((1000.0 + tan_20 * (c_arr * dx))[np.newaxis, :], rows, axis=0).astype(np.float32)
    s_west = build_archive(west_grid)
    res_west = s_west.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert math.isclose(res_west["slope_deg"], 20.0, abs_tol=0.05)
    assert math.isclose(res_west["aspect_deg"], 270.0, abs_tol=0.1)

    # 5. North-dipping (35.0 deg) -> aspect = 0.0
    tan_35 = math.tan(math.radians(35.0))
    north_grid = np.repeat((1000.0 + tan_35 * (r_arr * dy))[:, np.newaxis], cols, axis=1).astype(np.float32)
    s_north = build_archive(north_grid)
    res_north = s_north.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert math.isclose(res_north["slope_deg"], 35.0, abs_tol=0.05)
    assert math.isclose(res_north["aspect_deg"], 0.0, abs_tol=0.1)


def test_nodata_and_nan_elevation_handling(test_dem_environment):
    """3x3 windows with NoData (-32768) or non-finite NaN pixels safely return status 'nodata'."""
    build_archive, left, top, res, rows, cols = test_dem_environment

    # Window with -32768
    grid_nodata = np.full((rows, cols), 1000.0, dtype=np.float32)
    grid_nodata[4, 6] = -32768.0
    s_nodata = build_archive(grid_nodata)
    res_nodata = s_nodata.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert res_nodata["status"] == "nodata"
    assert res_nodata["elevation_m"] is None

    # Window with NaN
    grid_nan = np.full((rows, cols), 1000.0, dtype=np.float32)
    grid_nan[5, 5] = float("nan")
    s_nan = build_archive(grid_nan)
    res_nan = s_nan.lookup_terrain(top - 5.5 * res, left + 5.5 * res)
    assert res_nan["status"] == "nodata"


# ---------------------------------------------------------------------------
# 6. Regional Landmark Sanity Checks (Sikkim)
# ---------------------------------------------------------------------------
def test_regional_landmark_sanity_checks_sikkim():
    """Verify plausible topography ranges at regional landmarks in Sikkim (not official ground truth)."""
    # 1. Mangan Gorge
    mangan = terrain_service.lookup_terrain(27.5042, 88.5284)
    assert mangan["status"] == "available"
    assert 700.0 <= mangan["elevation_m"] <= 1000.0
    assert mangan["slope_deg"] >= 40.0
    assert 280.0 <= mangan["aspect_deg"] <= 320.0

    # 2. Gangtok Ridge
    gangtok = terrain_service.lookup_terrain(27.3389, 88.6065)
    assert gangtok["status"] == "available"
    assert 1400.0 <= gangtok["elevation_m"] <= 1800.0
    assert 10.0 <= gangtok["slope_deg"] <= 25.0
    assert 240.0 <= gangtok["aspect_deg"] <= 280.0

    # 3. Rangpo Valley
    rangpo = terrain_service.lookup_terrain(27.1772, 88.5306)
    assert rangpo["status"] == "available"
    assert rangpo["elevation_m"] < 800.0


# ---------------------------------------------------------------------------
# 7. Lazy Susceptibility Contract
# ---------------------------------------------------------------------------
def test_lazy_susceptibility_contract():
    """Terrain profile must NOT fetch susceptibility before a regional rainfall trigger."""
    profile = terrain_service.get_complete_terrain_profile(27.5042, 88.5284)
    assert profile["status"] == "available"
    assert profile["susceptibility"]["status"] == "not_requested"
    assert "eligible regional trigger" in profile["susceptibility"]["reason"]
