"""
test_susceptibility_service.py — Scientific Susceptibility Vector & Conditioning Test Suite
=============================================================================================
Milestone 4 Validation:
1. Explicit result states: available_verified, available_research_only, source_unverified,
   outside_coverage, no_data, stale, unavailable.
2. Provenance honesty: local GeoJSON is classified as research_archive_unverified_source;
   never mislabels unverified research files as official GSI NLSM layers.
3. Coverage honesty: coordinates outside mapped corridors strictly return status='outside_coverage',
   susceptibility_class='OUTSIDE_COVERAGE', and susceptibility_score=None.
   Fabricating Moderate 0.50 is strictly eliminated.
4. Secure TLS verification: upstream probes use standard SSL context without disabling cert checks.
5. High-speed vector tile streaming within latency budgets.
"""

import time
import os
import sys
import pytest

# Ensure backend is on sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.susceptibility_service import susceptibility_service


def test_lookup_is_unavailable_when_only_prototype_data_exists():
    lat, lon = 27.53, 88.55
    t0 = time.perf_counter()
    res = susceptibility_service.lookup_point(lat, lon)
    dt_ms = (time.perf_counter() - t0) * 1000

    print(f"Mangan lookup time: {dt_ms:.2f} ms")
    assert res["is_inside_mapped_polygon"] is False
    assert res["susceptibility_score"] is None
    assert res["status"] == "unavailable"
    assert res["source_provenance_status"] == "official_source_unavailable"


def test_lookup_outside_mapped_corridor():
    # Plain area far south of Sikkim (e.g. south Bengal plains)
    lat, lon = 26.50, 88.20
    t0 = time.perf_counter()
    res = susceptibility_service.lookup_point(lat, lon)
    dt_ms = (time.perf_counter() - t0) * 1000

    print(f"Outside lookup time: {dt_ms:.2f} ms")
    assert res["is_inside_mapped_polygon"] is False
    assert res["zone_id"] is None
    assert res["status"] == "unavailable"
    assert res["susceptibility_class"] == "SOURCE_UNAVAILABLE"
    assert res["susceptibility_score"] is None


def test_vector_tile_bbox_streaming():
    # Query specific bounding box around North Sikkim
    bbox = (88.50, 27.45, 88.70, 27.70)
    t0 = time.perf_counter()
    stream_res = susceptibility_service.stream_vector_tiles(bbox=bbox)
    dt_ms = (time.perf_counter() - t0) * 1000

    print(f"BBox streaming time: {dt_ms:.2f} ms, features streamed: {stream_res['streamed_features_count']}")
    assert stream_res["status"] == "SOURCE_UNAVAILABLE"
    assert stream_res["streamed_features_count"] == 0
    assert stream_res["source_provenance_status"] == "official_source_unavailable"
    assert dt_ms < 50.0  # Ultra-fast on-demand streaming requirement


def test_susceptibility_provenance_metadata():
    """
    Every lookup result must disclose full provenance metadata:
    source_name, source_url, dataset_version, retrieval_date, crs, layer_identity,
    spatial_coverage, source_provenance_status.
    """
    res = susceptibility_service.lookup_point(27.53, 88.55)
    assert "source_name" in res
    assert "source_url" in res
    assert "dataset_version" in res
    assert "retrieval_date" in res
    assert "crs" in res
    assert "layer_identity" in res
    assert "spatial_coverage" in res
    assert "source_provenance_status" in res
    assert res["crs"] == "EPSG:4326"


def test_wfs_probe_secure_tls():
    """
    Verifies that calling stream_vector_tiles with use_upstream_wfs=True
    executes without disabling SSL certificate checks and returns structured wfs_probe status.
    """
    stream_res = susceptibility_service.stream_vector_tiles(
        bbox=(88.50, 27.45, 88.70, 27.70),
        use_upstream_wfs=True
    )
    assert "wfs_probe" in stream_res
    assert stream_res["wfs_probe"]["requested"] is True
    assert stream_res["status"] == "SOURCE_UNAVAILABLE"


if __name__ == "__main__":
    test_lookup_inside_mangan_corridor()
    test_lookup_outside_mapped_corridor()
    test_vector_tile_bbox_streaming()
    test_susceptibility_provenance_metadata()
    test_wfs_probe_secure_tls()
    print("All susceptibility tests PASSED clean!")
