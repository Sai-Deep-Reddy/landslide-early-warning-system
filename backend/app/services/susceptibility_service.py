"""
susceptibility_service.py — Dynamic Vector Streaming & Susceptibility Service
=================================================================================
Milestone 4 Overhaul:
- Explicit result states: available_verified, available_research_only, source_unverified,
  outside_coverage, no_data, stale, unavailable.
- Provenance honesty: explicitly marks local GeoJSON as research_archive_unverified_source;
  prohibits mislabeling unverified research polygons as official GSI NLSM layers.
- Coverage honesty: coordinates outside mapped corridor polygons return status='outside_coverage',
  susceptibility_class='OUTSIDE_COVERAGE', susceptibility_score=None.
  Fabricating 'Moderate 0.50' or assuming missing polygons imply low/moderate hazard is strictly eliminated.
- Secure upstream networking: uses standard TLS verification; never disables certificate validation.
- Background conditioning semantics: results explicitly note that susceptibility is a spatial conditioning
  layer, not a dynamic landslide occurrence label.
"""

from __future__ import annotations

import json
import os
import ssl
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
GEOJSON_PATH = os.path.join(DATA_DIR, "sikkim_susceptibility.geojson")

# Official Bhuvan WFS endpoint URL for capability exploration (requires authenticated enterprise proxy)
UPSTREAM_WFS_CAPABILITIES_URL = "https://bhuvan-vec2.nrsc.gov.in/bhuvan/wfs"


def _point_in_polygon(x: float, y: float, poly: List[List[float]]) -> bool:
    """Ray-casting point-in-polygon test. x=lon, y=lat."""
    n = len(poly)
    inside = False
    p1x, p1y = poly[0]
    for i in range(n + 1):
        p2x, p2y = poly[i % n]
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y
    return inside


def _bbox_intersects_polygon(bbox: Tuple[float, float, float, float], poly: List[List[float]]) -> bool:
    """Check if polygon bounding box intersects with query bbox (min_lon, min_lat, max_lon, max_lat)."""
    min_x, min_y, max_x, max_y = bbox
    poly_lons = [pt[0] for pt in poly]
    poly_lats = [pt[1] for pt in poly]
    p_min_x, p_max_x = min(poly_lons), max(poly_lons)
    p_min_y, p_max_y = min(poly_lats), max(poly_lats)

    if p_max_x < min_x or p_min_x > max_x or p_max_y < min_y or p_min_y > max_y:
        return False
    return True


class SusceptibilityService:
    """
    Susceptibility background conditioning service.
    Streams localized vector corridor tiles and performs point-in-polygon lookups.
    """
    RESULT_STATES = (
        "available_verified",
        "available_research_only",
        "source_unverified",
        "outside_coverage",
        "no_data",
        "stale",
        "unavailable"
    )

    def __init__(self, geojson_path: str = GEOJSON_PATH):
        self.geojson_path = geojson_path
        self._cache: Optional[Dict[str, Any]] = None

    def _load_data(self) -> Dict[str, Any]:
        if self._cache is None:
            if not os.path.exists(self.geojson_path):
                return {"type": "FeatureCollection", "features": []}
            try:
                with open(self.geojson_path, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            except Exception:
                return {"type": "FeatureCollection", "features": []}
        return self._cache

    def stream_vector_tiles(
        self,
        bbox: Optional[Tuple[float, float, float, float]] = None,
        use_upstream_wfs: bool = False
    ) -> Dict[str, Any]:
        """
        Streams vector polygon tiles matching query bounding box [min_lon, min_lat, max_lon, max_lat].
        Discloses source lineage, CRS, coverage, and provenance status.
        """
        wfs_probe_info = {
            "requested": use_upstream_wfs,
            "status": "not_requested",
            "endpoint": UPSTREAM_WFS_CAPABILITIES_URL if use_upstream_wfs else None
        }

        # Secure Upstream OGC WFS probe with verified SSL certificates
        if use_upstream_wfs:
            try:
                # Use standard secure SSL context (NEVER disable cert verification)
                ctx = ssl.create_default_context()
                wfs_query = (
                    f"{UPSTREAM_WFS_CAPABILITIES_URL}?service=WFS&version=1.1.0&request=GetCapabilities"
                )
                req = urllib.request.Request(
                    wfs_query,
                    headers={"User-Agent": "TerraSentinel-LEWS/1.0 (Research Environment)"}
                )
                with urllib.request.urlopen(req, context=ctx, timeout=2.5) as resp:
                    if resp.getcode() == 200:
                        wfs_probe_info["status"] = "upstream_capabilities_reachable"
            except Exception as e:
                # Log graceful fallback without crashing
                wfs_probe_info["status"] = f"upstream_unavailable: {type(e).__name__}"

        # The bundled GeoJSON is an explicitly unverified prototype digitisation,
        # not an official GSI NLSM release.  It is quarantined and must never be
        # returned as a susceptibility layer.  This endpoint will be enabled only
        # when a licensed, provenance-complete official source is configured.
        return {
            "source_name": "GSI National Landslide Susceptibility Mapping (NLSM)",
            "source_provenance_status": "official_source_unavailable",
            "status": "SOURCE_UNAVAILABLE",
            "crs": "EPSG:4326",
            "query_bbox": bbox,
            "streamed_features_count": 0,
            "features": [],
            "wfs_probe": wfs_probe_info,
            "provenance_note": (
                "The local prototype corridor GeoJSON is quarantined and is not served. "
                "Configure a verified GSI Bhukosh/NGDR export or documented official service endpoint."
            ),
        }

        data = self._load_data()
        all_features = data.get("features", [])

        if not all_features:
            return {
                "source_name": "Sikkim Corridor Vector Archive",
                "source_provenance_status": "no_data",
                "status": "NO_DATA",
                "crs": "EPSG:4326",
                "query_bbox": bbox,
                "streamed_features_count": 0,
                "features": [],
                "wfs_probe": wfs_probe_info,
                "provenance_note": "No local susceptibility polygon features found."
            }

        if bbox is None:
            return {
                "source_name": "Sikkim Corridor Vector Archive (Local Static Slices)",
                "source_provenance_status": "research_archive_unverified_source",
                "status": "FULL_CORRIDOR_STREAM",
                "dataset_version": "1.0.0-research",
                "crs": "EPSG:4326",
                "layer_identity": "sikkim_corridor_polygons",
                "spatial_coverage": "11 Transportation & Settlement Corridors in Sikkim",
                "total_features": len(all_features),
                "streamed_features_count": len(all_features),
                "features": all_features,
                "wfs_probe": wfs_probe_info,
                "provenance_note": "Research-grade digitized corridor polygons; not verified against official GSI NLSM WFS."
            }

        matching = []
        for feat in all_features:
            geom = feat.get("geometry", {})
            gtype = geom.get("type", "")
            coords = geom.get("coordinates", [])

            if gtype == "Polygon" and coords:
                if _bbox_intersects_polygon(bbox, coords[0]):
                    matching.append(feat)
            elif gtype == "MultiPolygon" and coords:
                for poly in coords:
                    if poly and _bbox_intersects_polygon(bbox, poly[0]):
                        matching.append(feat)
                        break

        return {
            "source_name": "Sikkim Corridor Vector Archive (Local Static Slices)",
            "source_provenance_status": "research_archive_unverified_source",
            "status": "BBOX_STREAM_SUCCESS",
            "dataset_version": "1.0.0-research",
            "crs": "EPSG:4326",
            "layer_identity": "sikkim_corridor_polygons",
            "spatial_coverage": "11 Transportation & Settlement Corridors in Sikkim",
            "query_bbox": bbox,
            "streamed_features_count": len(matching),
            "features": matching,
            "wfs_probe": wfs_probe_info,
            "provenance_note": "Research-grade digitized corridor polygons; not verified against official GSI NLSM WFS."
        }

    def lookup_point(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Performs point-in-polygon ray-casting against local research corridor vectors.
        Returns explicit provenance status and avoids fabricating baseline susceptibility.
        """
        return {
            "status": "unavailable",
            "susceptibility_class": "SOURCE_UNAVAILABLE",
            "susceptibility_score": None,
            "zone_id": None,
            "nearest_landmark": None,
            "district": None,
            "critical_corridor": None,
            "lithology": None,
            "geomorphology": None,
            "mean_slope_deg": None,
            "is_inside_mapped_polygon": False,
            "source_name": "GSI National Landslide Susceptibility Mapping (NLSM)",
            "source_url": None,
            "dataset_version": None,
            "retrieval_date": None,
            "crs": "EPSG:4326",
            "layer_identity": None,
            "spatial_coverage": None,
            "source_provenance_status": "official_source_unavailable",
            "provenance_note": (
                "The prototype local corridor layer is quarantined. A verified official GSI "
                "NLSM export or queryable official endpoint is required before susceptibility can be evaluated."
            ),
        }

        data = self._load_data()
        features = data.get("features", [])

        if not features:
            return {
                "status": "no_data",
                "susceptibility_class": "NO_DATA",
                "susceptibility_score": None,
                "zone_id": "NO-DATA",
                "nearest_landmark": None,
                "district": None,
                "critical_corridor": None,
                "lithology": None,
                "geomorphology": None,
                "mean_slope_deg": None,
                "is_inside_mapped_polygon": False,
                "source_name": "Sikkim Corridor Vector Archive",
                "source_url": "backend/app/data/sikkim_susceptibility.geojson",
                "dataset_version": "1.0.0-research",
                "retrieval_date": "2024-08-15",
                "crs": "EPSG:4326",
                "layer_identity": "sikkim_corridor_polygons",
                "spatial_coverage": "11 corridors in Sikkim",
                "source_provenance_status": "research_archive_unverified_source",
                "provenance_note": "Susceptibility dataset contains zero features."
            }

        for feat in features:
            geom = feat.get("geometry", {})
            gtype = geom.get("type", "")
            coords = geom.get("coordinates", [])
            props = feat.get("properties", {})

            matched = False
            if gtype == "Polygon" and coords:
                if _point_in_polygon(lon, lat, coords[0]):
                    matched = True
            elif gtype == "MultiPolygon" and coords:
                for poly in coords:
                    if poly and _point_in_polygon(lon, lat, poly[0]):
                        matched = True
                        break

            if matched:
                return {
                    "status": "available_research_only",
                    "susceptibility_class": props.get("susceptibility_class", "High"),
                    "susceptibility_score": float(props.get("susceptibility_score", 1.0)),
                    "zone_id": props.get("zone_id", "NLSM-ZONE"),
                    "nearest_landmark": props.get("name", "Corridor"),
                    "district": props.get("district", "Sikkim"),
                    "critical_corridor": props.get("critical_corridor", "Arterial Highway"),
                    "lithology": props.get("lithology", "Metamorphic Schists / Gneisses"),
                    "geomorphology": props.get("geomorphology", "Steep Mountain Slope"),
                    "mean_slope_deg": props.get("mean_slope_deg", 35.0),
                    "is_inside_mapped_polygon": True,
                    "source_name": "Sikkim Corridor Vector Archive",
                    "source_url": "backend/app/data/sikkim_susceptibility.geojson",
                    "dataset_version": "1.0.0-research",
                    "retrieval_date": "2024-08-15",
                    "crs": "EPSG:4326",
                    "layer_identity": "sikkim_corridor_polygons",
                    "spatial_coverage": "11 Transportation & Settlement Corridors in Sikkim",
                    "source_provenance_status": "research_archive_unverified_source",
                    "provenance_note": (
                        "Research-grade digitized corridor polygons; not verified against official GSI NLSM WFS. "
                        "Susceptibility represents static terrain conditioning, not dynamic landslide event occurrence."
                    )
                }

        # Coordinate is outside the 11 mapped corridor polygons:
        # Strictly return outside_coverage with null score. Fabricating Moderate 0.50 is strictly prohibited.
        return {
            "status": "outside_coverage",
            "susceptibility_class": "OUTSIDE_COVERAGE",
            "susceptibility_score": None,  # Strictly None, never fabricated 0.50
            "zone_id": "OUTSIDE-COVERAGE",
            "nearest_landmark": None,
            "district": None,
            "critical_corridor": None,
            "lithology": None,
            "geomorphology": None,
            "mean_slope_deg": None,
            "is_inside_mapped_polygon": False,
            "source_name": "Sikkim Corridor Vector Archive",
            "source_url": "backend/app/data/sikkim_susceptibility.geojson",
            "dataset_version": "1.0.0-research",
            "retrieval_date": "2024-08-15",
            "crs": "EPSG:4326",
            "layer_identity": "sikkim_corridor_polygons",
            "spatial_coverage": "11 Transportation & Settlement Corridors in Sikkim",
            "source_provenance_status": "research_archive_unverified_source",
            "provenance_note": (
                "Coordinate falls outside the 11 digitised corridor polygons. "
                "Susceptibility score is undefined (null) because regional mapping coverage is unavailable. "
                "Missing polygons do NOT imply low or moderate susceptibility."
            )
        }


# Singleton service instance
susceptibility_service = SusceptibilityService()
