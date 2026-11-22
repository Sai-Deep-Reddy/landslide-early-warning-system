"""
terrain_service.py — Geodesic 30m SRTM Topography & Horn Derivative Engine
Implements Milestone 1 scientific & data integrity specifications:
- Cryptographic file integrity verification: requires matching SHA-256 hash, file size, format, and filename.
- Complete metadata validation: asserts CRS, datums, vertical units, nodata, spatial resolution, grid dimensions, declared value ranges, and extent bounds against actual arrays.
- Separates data integrity / metadata validation from source provenance: marks research archive data as operational_eligible=False.
- Deterministic pixel-reference handling for corner-referenced (and center-referenced with half-pixel expansion) rasters.
- Robust derivative calculation: computes WGS84 latitude-dependent local metric spacing (dx, dy) using the cell-centre latitude.
- Enforces documented near-zero gradient tolerance for undefined aspect.
- Fail-closed behavior: invalid hash, mismatched metadata, boundary cells, or NoData return explicit failure statuses.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from typing import Any, Dict, Optional, Tuple

import numpy as np

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DEM_NPZ_PATH = os.path.join(DATA_DIR, "dem", "terrain_sikkim.npz")

# WGS84 Ellipsoid constants (EPSG:4326)
WGS84_A_M = 6378137.0                      # Semi-major axis (meters)
WGS84_F = 1.0 / 298.257223563              # Flattening
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)       # First eccentricity squared (~0.00669437999014)

# Documented gradient magnitude below which terrain is considered flat
# and downslope aspect is mathematically undefined / unstable (slope < 0.0057 deg)
NEAR_ZERO_GRADIENT_TOLERANCE = 1e-4


class TerrainService:
    REQUIRED_MANIFEST_FIELDS = (
        "manifest_version", "filename", "file_sha256", "file_size_bytes", "format",
        "source_id", "source_url", "license", "retrieved_at", "provenance_status",
        "crs", "horizontal_datum", "vertical_datum", "vertical_units",
        "nodata", "pixel_reference", "transform_units",
        "grid_dimensions", "spatial_resolution", "bounds", "array_schema"
    )

    VALID_VERTICAL_DATUMS = ("EGM96", "WGS84", "WGS84_ELLIPSOIDAL", "NAVD88", "MSL")
    VALID_VERTICAL_UNITS = ("m", "ft")

    def __init__(self, npz_path: str = DEM_NPZ_PATH, manifest_path: Optional[str] = None):
        self.npz_path = npz_path
        self.manifest_path = manifest_path or os.path.splitext(npz_path)[0] + ".manifest.json"
        self._data: Optional[Dict[str, Any]] = None
        self._manifest: Optional[Dict[str, Any]] = None

        self._data_integrity_status: str = "unverified"
        self._metadata_validation_status: str = "unverified"
        self._source_provenance_status: str = "unverified"
        self._operational_eligible: bool = False

        self._load_error_state: Optional[str] = None
        self._load_error_reason: Optional[str] = None
        self._loaded: bool = False
        # Readiness validates disk artifacts independently of the calculation cache.
        self._readiness_signature = None
        self._readiness_report: Optional[Dict[str, Any]] = None

    @staticmethod
    def _calculate_file_sha256(filepath: str) -> str:
        """Stream file in 64KB chunks to calculate SHA-256 digest."""
        hasher = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _load_and_validate(self) -> None:
        if self._loaded:
            return

        self._loaded = True
        self._data = None
        self._manifest = None
        self._data_integrity_status = "failed"
        self._metadata_validation_status = "failed"
        self._source_provenance_status = "unverified"
        self._operational_eligible = False
        self._load_error_state = None
        self._load_error_reason = None

        # -------------------------------------------------------------------
        # 1. Manifest file existence and schema check
        # -------------------------------------------------------------------
        if not os.path.isfile(self.manifest_path):
            self._load_error_state = "provenance_unverified"
            self._load_error_reason = f"DEM manifest file missing: {self.manifest_path}"
            return

        try:
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                self._manifest = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            self._load_error_state = "provenance_unverified"
            self._load_error_reason = f"DEM manifest unreadable or invalid JSON: {exc}"
            return

        if not isinstance(self._manifest, dict):
            self._load_error_state = "provenance_unverified"
            self._load_error_reason = "DEM manifest root must be a JSON object"
            return

        for field in self.REQUIRED_MANIFEST_FIELDS:
            if field not in self._manifest or self._manifest[field] is None:
                self._load_error_state = "provenance_unverified"
                self._load_error_reason = f"DEM manifest missing required field: '{field}'"
                return

        # -------------------------------------------------------------------
        # 2. Cryptographic and filesystem file integrity verification
        # -------------------------------------------------------------------
        if not os.path.isfile(self.npz_path):
            self._load_error_state = "source_unavailable"
            self._load_error_reason = f"DEM array archive missing on disk: {self.npz_path}"
            return

        # Verify filename identity
        expected_filename = str(self._manifest.get("filename", "")).strip()
        actual_filename = os.path.basename(self.npz_path)
        if actual_filename != expected_filename:
            self._load_error_state = "integrity_check_failed"
            self._load_error_reason = (
                f"Filename mismatch: disk file is '{actual_filename}', "
                f"manifest specifies '{expected_filename}'"
            )
            return

        # Verify file size
        expected_size = self._manifest.get("file_size_bytes")
        try:
            actual_size = os.path.getsize(self.npz_path)
        except OSError as exc:
            self._load_error_state = "source_unavailable"
            self._load_error_reason = f"Cannot read DEM file size: {exc}"
            return

        if actual_size != expected_size:
            self._load_error_state = "integrity_check_failed"
            self._load_error_reason = (
                f"File size mismatch: disk file is {actual_size} bytes, "
                f"manifest specifies {expected_size} bytes"
            )
            return

        # Verify cryptographic SHA-256 hash
        expected_hash = str(self._manifest.get("file_sha256", "")).strip().lower()
        if len(expected_hash) != 64:
            self._load_error_state = "integrity_check_failed"
            self._load_error_reason = "Manifest file_sha256 must be a valid 64-character hex string"
            return

        actual_hash = self._calculate_file_sha256(self.npz_path).lower()
        if actual_hash != expected_hash:
            self._load_error_state = "integrity_check_failed"
            self._load_error_reason = (
                f"SHA-256 hash mismatch: disk file hash is '{actual_hash}', "
                f"manifest specifies '{expected_hash}'"
            )
            return

        # File integrity is strictly verified
        self._data_integrity_status = "verified"

        # -------------------------------------------------------------------
        # 3. Complete manifest metadata validation
        # -------------------------------------------------------------------
        if str(self._manifest.get("manifest_version", "")).strip() == "":
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "manifest_version must be a non-empty string"
            return

        if self._manifest.get("format") != "numpy_npz":
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Unsupported format '{self._manifest.get('format')}'; expected 'numpy_npz'"
            return

        if self._manifest.get("crs") != "EPSG:4326":
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Unsupported CRS '{self._manifest.get('crs')}'; expected EPSG:4326"
            return

        if self._manifest.get("horizontal_datum") != "WGS84":
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Unsupported horizontal datum '{self._manifest.get('horizontal_datum')}'; expected WGS84"
            return

        vdatum = str(self._manifest.get("vertical_datum", "")).upper()
        if vdatum not in self.VALID_VERTICAL_DATUMS:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Unsupported vertical datum '{self._manifest.get('vertical_datum')}'; expected one of {self.VALID_VERTICAL_DATUMS}"
            return

        vunits = str(self._manifest.get("vertical_units", "")).lower()
        if vunits not in self.VALID_VERTICAL_UNITS:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Unsupported vertical units '{self._manifest.get('vertical_units')}'; expected one of {self.VALID_VERTICAL_UNITS}"
            return

        if self._manifest.get("transform_units") != "degrees":
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Unsupported transform units '{self._manifest.get('transform_units')}'; expected 'degrees'"
            return

        pixel_ref = str(self._manifest.get("pixel_reference", "")).lower()
        if pixel_ref not in ("corner", "center"):
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"pixel_reference must be 'corner' or 'center', got '{pixel_ref}'"
            return

        # Nodata value check
        nodata_val = self._manifest.get("nodata")
        if nodata_val is None or not math.isfinite(float(nodata_val)):
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "nodata value must be a finite number"
            return

        # Grid dimensions check
        dims = self._manifest.get("grid_dimensions", {})
        m_rows = dims.get("rows")
        m_cols = dims.get("cols")
        if not isinstance(m_rows, int) or not isinstance(m_cols, int) or m_rows <= 0 or m_cols <= 0:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "grid_dimensions rows and cols must be positive integers"
            return

        # Spatial resolution check
        sp_res = self._manifest.get("spatial_resolution", {})
        res_deg = sp_res.get("degrees")
        res_arcsec = sp_res.get("arcsec")
        if res_deg is None or not math.isfinite(res_deg) or res_deg <= 0:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "spatial_resolution.degrees must be a positive finite float"
            return
        if res_arcsec is None or not math.isfinite(res_arcsec) or res_arcsec <= 0:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "spatial_resolution.arcsec must be a positive finite float"
            return
        if abs(res_deg * 3600.0 - res_arcsec) > 1e-3:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "spatial_resolution arcsec does not match degrees * 3600"
            return

        # Bounds check
        mbounds = self._manifest.get("bounds", {})
        m_left = mbounds.get("left")
        m_top = mbounds.get("top")
        m_right = mbounds.get("right")
        m_bottom = mbounds.get("bottom")
        m_b_res = mbounds.get("res")
        for k, v in [("left", m_left), ("top", m_top), ("right", m_right), ("bottom", m_bottom), ("res", m_b_res)]:
            if v is None or not math.isfinite(float(v)):
                self._load_error_state = "metadata_validation_failed"
                self._load_error_reason = f"bounds.{k} must be a finite float"
                return

        if abs(m_b_res - res_deg) > 1e-9:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = "bounds.res does not match spatial_resolution.degrees"
            return

        # Validate declared bounding extent against grid dimensions
        expected_right = m_left + m_cols * res_deg
        expected_bottom = m_top - m_rows * res_deg
        if abs(m_right - expected_right) > 1e-6:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = (
                f"Declared bounds.right ({m_right}) does not match "
                f"left + cols * res ({expected_right})"
            )
            return

        if abs(m_bottom - expected_bottom) > 1e-6:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = (
                f"Declared bounds.bottom ({m_bottom}) does not match "
                f"top - rows * res ({expected_bottom})"
            )
            return

        # -------------------------------------------------------------------
        # 4. Load NPZ arrays and cross-validate against manifest schema
        # -------------------------------------------------------------------
        try:
            with np.load(self.npz_path, allow_pickle=False) as archive:
                for k in ("elev", "left", "top", "res"):
                    if k not in archive:
                        self._load_error_state = "metadata_validation_failed"
                        self._load_error_reason = f"DEM archive missing required array key: '{k}'"
                        return

                elev = np.asarray(archive["elev"])
                if elev.ndim != 2:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = "DEM elev array must be 2-dimensional"
                    return

                # Validate dimensions
                if elev.shape[0] != m_rows or elev.shape[1] != m_cols:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = (
                        f"Grid dimension mismatch: array is {elev.shape}, "
                        f"manifest specifies ({m_rows}, {m_cols})"
                    )
                    return

                # Validate data type
                expected_dtype = self._manifest["array_schema"]["elev"].get("dtype")
                if str(elev.dtype) != expected_dtype:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = (
                        f"Array dtype mismatch: array is '{elev.dtype}', "
                        f"manifest specifies '{expected_dtype}'"
                    )
                    return

                # Validate declared elevation range
                dec_min = self._manifest["array_schema"]["elev"].get("min")
                dec_max = self._manifest["array_schema"]["elev"].get("max")
                actual_min = float(elev.min())
                actual_max = float(elev.max())
                if dec_min is not None and actual_min < dec_min:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = f"Actual elev min ({actual_min}) is below declared min ({dec_min})"
                    return
                if dec_max is not None and actual_max > dec_max:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = f"Actual elev max ({actual_max}) exceeds declared max ({dec_max})"
                    return

                # Validate array transform scalar attributes
                arr_left = float(archive["left"])
                arr_top = float(archive["top"])
                arr_res = float(archive["res"])

                if abs(arr_left - m_left) > 1e-6 or abs(arr_top - m_top) > 1e-6:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = "Array origin (left, top) does not match manifest bounds"
                    return

                if abs(arr_res - res_deg) > 1e-9:
                    self._load_error_state = "metadata_validation_failed"
                    self._load_error_reason = "Array resolution does not match manifest spatial resolution"
                    return

                # -----------------------------------------------------------
                # 5. Define raster geographic extent by pixel-reference convention
                # -----------------------------------------------------------
                if pixel_ref == "corner":
                    # (left, top) is outer corner of cell (0, 0)
                    outer_left = m_left
                    outer_right = expected_right
                    outer_top = m_top
                    outer_bottom = expected_bottom
                else:
                    # pixel_reference == "center": (left, top) is center of cell (0, 0)
                    # Outer raster boundary is expanded by half a pixel on all sides
                    outer_left = m_left - 0.5 * res_deg
                    outer_right = m_left + (m_cols - 0.5) * res_deg
                    outer_top = m_top + 0.5 * res_deg
                    outer_bottom = m_top - (m_rows - 0.5) * res_deg

                self._data = {
                    "elev": elev,
                    "left": m_left,
                    "top": m_top,
                    "res": res_deg,
                    "rows": m_rows,
                    "cols": m_cols,
                    "outer_left": outer_left,
                    "outer_right": outer_right,
                    "outer_top": outer_top,
                    "outer_bottom": outer_bottom,
                    "pixel_reference": pixel_ref,
                    "nodata": float(nodata_val),
                    "vertical_units": vunits,
                }

                # Metadata validation succeeded
                self._metadata_validation_status = "verified"

                # Provenance remains unverified as declared in manifest
                self._source_provenance_status = str(
                    self._manifest.get("provenance_status", "research_archive_unverified_source")
                )
                # Operational eligibility is strictly false for research data
                self._operational_eligible = False

        except Exception as exc:
            self._load_error_state = "metadata_validation_failed"
            self._load_error_reason = f"Failed to load NPZ array archive: {exc}"
            self._data = None

    def get_validation_status(self) -> Dict[str, Any]:
        """Report artifact validation, never operational terrain readiness.

        Reuse the existing validator without changing the arrays cached for terrain
        calculations. Hash both artifacts on each probe; cache the metadata/array
        validation report only while file identities and contents stay unchanged.
        """
        unavailable = {
            "status": "NOT_READY",
            "data_integrity_status": "unverified",
            "metadata_validation_status": "unverified",
            "source_provenance_status": "unverified",
            "operational_eligible": False,
            "validation_scope": "ON_DISK_ARTIFACTS_CONTENT_CHANGE_REVALIDATED",
        }

        def signature():
            result = []
            for path in (self.npz_path, self.manifest_path):
                stat = os.stat(path)
                result.append((os.path.abspath(path), stat.st_dev, stat.st_ino,
                               stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns,
                               self._calculate_file_sha256(path)))
            return tuple(result)

        try:
            before = signature()
        except OSError:
            return {**unavailable, "reason": "Terrain array archive or manifest is missing or inaccessible."}
        if before == self._readiness_signature and self._readiness_report is not None:
            return dict(self._readiness_report)

        validator = TerrainService(npz_path=self.npz_path, manifest_path=self.manifest_path)
        try:
            validator._load_and_validate()
            after = signature()
        except Exception as exc:
            return {**unavailable, "reason": f"Terrain validation could not complete ({type(exc).__name__})."}
        if before != after:
            return {**unavailable, "reason": "Terrain artifacts changed during validation; a new validation is required."}

        valid = (validator._data is not None and not validator._load_error_state
                 and validator._data_integrity_status == "verified"
                 and validator._metadata_validation_status == "verified")
        report = {
            **unavailable,
            "status": "RESEARCH_ONLY" if valid else "NOT_READY",
            "data_integrity_status": validator._data_integrity_status,
            "metadata_validation_status": validator._metadata_validation_status,
            "source_provenance_status": validator._source_provenance_status,
            "reason": (
                "Artifact integrity and metadata verified; these checks do not establish "
                "source authenticity, region-wide coverage or operational suitability."
                if valid else validator._load_error_reason or "Terrain artifact validation failed."
            ),
        }
        self._readiness_signature = after
        self._readiness_report = report
        return dict(report)

    def _unavailable(self, state: str, reason: str) -> Dict[str, Any]:
        return {
            "status": state,
            "reason": reason,
            "elevation_m": None,
            "slope_deg": None,
            "aspect_deg": None,
            "cell_width_m": None,
            "cell_height_m": None,
            "data_integrity_status": self._data_integrity_status,
            "metadata_validation_status": self._metadata_validation_status,
            "source_provenance_status": self._source_provenance_status,
            "operational_eligible": False,
            "provenance_note": (
                "Research-grade dataset; source lineage unverified against official agency manifest. "
                "Not eligible for operational public warnings."
            ),
            "source": None,
        }

    @staticmethod
    def metric_grid_spacing(lat_deg: float, delta_deg: float) -> Tuple[float, float]:
        """
        Calculates latitude-dependent local metric spacing (dx, dy) in meters
        at a given cell-centre latitude using the WGS84 reference ellipsoid.

        dx = N(phi) * cos(phi) * dlambda
        dy = M(phi) * dphi
        """
        if not math.isfinite(lat_deg) or not (-90.0 <= lat_deg <= 90.0):
            raise ValueError(f"Latitude must be a finite number between -90 and +90 degrees, got: {lat_deg}")
        if not math.isfinite(delta_deg) or delta_deg <= 0.0:
            raise ValueError(f"Grid resolution must be a positive finite number, got: {delta_deg}")

        phi = math.radians(lat_deg)
        dphi = math.radians(delta_deg)
        sin_phi = math.sin(phi)
        sin2_phi = sin_phi * sin_phi

        # Prime vertical radius of curvature (East-West)
        n = WGS84_A_M / math.sqrt(1.0 - WGS84_E2 * sin2_phi)

        # Meridian radius of curvature (North-South)
        m = WGS84_A_M * (1.0 - WGS84_E2) / math.pow(1.0 - WGS84_E2 * sin2_phi, 1.5)

        dx = n * math.cos(phi) * dphi
        dy = m * dphi
        return dx, dy

    def lookup_terrain(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Looks up elevation and computes geodesic slope and downslope aspect at (lat, lon).
        Returns status 'available' on success, or explicit fail-closed error statuses.
        """
        self._load_and_validate()

        if self._load_error_state is not None:
            return self._unavailable(self._load_error_state, self._load_error_reason or "DEM load failed")

        if self._data is None or self._manifest is None:
            return self._unavailable("source_unavailable", "DEM array or manifest not available")

        if not (math.isfinite(lat) and math.isfinite(lon) and -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return self._unavailable("invalid_coordinate", "Coordinate is not a finite geographic latitude/longitude")

        d = self._data
        res = d["res"]
        outer_left = d["outer_left"]
        outer_right = d["outer_right"]
        outer_top = d["outer_top"]
        outer_bottom = d["outer_bottom"]
        pixel_ref = d["pixel_reference"]
        n_rows, n_cols = d["rows"], d["cols"]

        # Check against outer bounding box
        if lon < outer_left or lon > outer_right or lat < outer_bottom or lat > outer_top:
            return self._unavailable("outside_coverage", "Coordinate falls outside regional DEM extent")

        # Map continuous coordinate to integer array row and column
        if pixel_ref == "corner":
            row = int(math.floor((outer_top - lat) / res))
            col = int(math.floor((lon - outer_left) / res))
            # Boundary edge clipping for exact outer edge
            if row == n_rows and math.isclose(lat, outer_bottom, abs_tol=1e-9):
                row = n_rows - 1
            if col == n_cols and math.isclose(lon, outer_right, abs_tol=1e-9):
                col = n_cols - 1
            cell_center_lat = outer_top - (row + 0.5) * res
        else:
            # pixel_reference == "center" (with half-pixel outer bounds expansion)
            row = int(math.floor((outer_top - lat) / res))
            col = int(math.floor((lon - outer_left) / res))
            if row == n_rows and math.isclose(lat, outer_bottom, abs_tol=1e-9):
                row = n_rows - 1
            if col == n_cols and math.isclose(lon, outer_right, abs_tol=1e-9):
                col = n_cols - 1
            cell_center_lat = d["top"] - row * res

        # Complete 3x3 neighborhood required for Horn derivatives
        if row < 1 or col < 1 or row >= n_rows - 1 or col >= n_cols - 1:
            return self._unavailable(
                "outside_coverage",
                "Point is too close to raster boundary to form a complete 3x3 derivative window"
            )

        elev = d["elev"]
        window = elev[row - 1 : row + 2, col - 1 : col + 2].astype(float)
        nodata_val = d["nodata"]

        # Check for NoData or non-finite pixels in 3x3 neighborhood
        if not np.isfinite(window).all() or np.any(window == nodata_val):
            return self._unavailable("nodata", "DEM 3x3 derivative neighborhood contains nodata or non-finite pixels")

        # Calculate latitude-dependent local metric spacing at the raster cell-centre latitude
        dx, dy = self.metric_grid_spacing(cell_center_lat, res)

        # Horn (1981) partial derivatives
        # Window layout:
        # [0,0]=z_nw, [0,1]=z_n, [0,2]=z_ne
        # [1,0]=z_w,  [1,1]=z_c, [1,2]=z_e
        # [2,0]=z_sw, [2,1]=z_s, [2,2]=z_se
        z_nw, z_n, z_ne = window[0]
        z_w,  z_c, z_e  = window[1]
        z_sw, z_s, z_se = window[2]

        dz_dx = ((z_ne + 2.0 * z_e + z_se) - (z_nw + 2.0 * z_w + z_sw)) / (8.0 * dx)
        dz_dy = ((z_nw + 2.0 * z_n + z_ne) - (z_sw + 2.0 * z_s + z_se)) / (8.0 * dy)

        grad_mag = math.hypot(dz_dx, dz_dy)

        # Documented near-zero gradient threshold for undefined aspect
        if grad_mag <= NEAR_ZERO_GRADIENT_TOLERANCE:
            slope_deg = 0.0
            aspect_deg = None
        else:
            slope_rad = math.atan(grad_mag)
            slope_deg = round(math.degrees(slope_rad), 2)
            # Downslope aspect: direction of steepest descent clockwise from true north
            # Downslope vector components: East = -dz_dx, North = -dz_dy
            aspect_deg = round((math.degrees(math.atan2(-dz_dx, -dz_dy)) + 360.0) % 360.0, 1)

        elev_m = float(window[1, 1])
        if d["vertical_units"] == "ft":
            elev_m *= 0.3048

        return {
            "status": "available",
            "reason": None,
            "elevation_m": round(elev_m, 1),
            "slope_deg": slope_deg,
            "aspect_deg": aspect_deg,
            "cell_width_m": round(dx, 2),
            "cell_height_m": round(dy, 2),
            "pixel_row": row,
            "pixel_col": col,
            "cell_center_lat": round(cell_center_lat, 7),
            "data_integrity_status": self._data_integrity_status,
            "metadata_validation_status": self._metadata_validation_status,
            "source_provenance_status": self._source_provenance_status,
            "operational_eligible": False,
            "provenance_note": (
                "Research-grade dataset; source lineage unverified against official agency manifest. "
                "Not eligible for operational public warnings."
            ),
            "source": {
                "source_id": self._manifest.get("source_id"),
                "source_url": self._manifest.get("source_url"),
                "license": self._manifest.get("license"),
                "retrieved_at": self._manifest.get("retrieved_at"),
                "crs": self._manifest.get("crs"),
                "horizontal_datum": self._manifest.get("horizontal_datum"),
                "vertical_datum": self._manifest.get("vertical_datum"),
                "vertical_units": self._manifest.get("vertical_units"),
                "nodata": self._manifest.get("nodata"),
                "pixel_reference": self._manifest.get("pixel_reference"),
                "manifest_version": self._manifest.get("manifest_version"),
            },
        }

    def get_complete_terrain_profile(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Synthesizes verified geodesic terrain parameters.
        Enforces that susceptibility is requested lazily only after an active regional trigger.
        """
        terrain = self.lookup_terrain(lat, lon)
        return {
            "lat": lat,
            "lon": lon,
            "terrain": terrain,
            "elevation_m": terrain.get("elevation_m"),
            "slope_deg": terrain.get("slope_deg"),
            "aspect_deg": terrain.get("aspect_deg"),
            "status": terrain.get("status"),
            "data_integrity_status": terrain.get("data_integrity_status"),
            "source_provenance_status": terrain.get("source_provenance_status"),
            "operational_eligible": terrain.get("operational_eligible", False),
            "dem_source": terrain.get("source_provenance_status"),
            "susceptibility": {
                "status": "not_requested",
                "reason": "request susceptibility only after an eligible regional trigger"
            }
        }


terrain_service = TerrainService()
