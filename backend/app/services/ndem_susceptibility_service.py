"""Live, bounded NDEM susceptibility-layer discovery and WFS streaming.

This module never downloads a complete susceptibility layer.  It discovers the
provider's advertised layers from GetCapabilities, verifies the schema for each
layer selected by a caller's bounding box, and requests only that bounding box.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import math
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree

import httpx


NDEM_OWS = "https://ndem.nrsc.gov.in/geoserver_v3_50d/ows"
CATALOG_CACHE_TTL = timedelta(minutes=15)
CATALOG_ERROR_CACHE_TTL = timedelta(minutes=5)
CATALOG_TIMEOUT_SECONDS = 3.5
FEATURE_LIMIT = 2000


def _text(element: ElementTree.Element, local_name: str) -> Optional[str]:
    for child in element:
        if child.tag.rsplit("}", 1)[-1] == local_name and child.text:
            return child.text.strip()
    return None


def _bbox(element: ElementTree.Element) -> Optional[Tuple[float, float, float, float]]:
    for child in element.iter():
        if child.tag.rsplit("}", 1)[-1] != "WGS84BoundingBox":
            continue
        lower = _text(child, "LowerCorner")
        upper = _text(child, "UpperCorner")
        if not lower or not upper:
            return None
        try:
            west, south = (float(value) for value in lower.split())
            east, north = (float(value) for value in upper.split())
        except (TypeError, ValueError):
            return None
        if west < east and south < north:
            return west, south, east, north
    return None


def _intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    west_a, south_a, east_a, north_a = a
    west_b, south_b, east_b, north_b = b
    return not (east_a <= west_b or east_b <= west_a or north_a <= south_b or north_b <= south_a)


class NdemSusceptibilityService:
    """Discovers and streams only currently provider-advertised WFS polygons."""

    def __init__(self, service_url: str = NDEM_OWS) -> None:
        self.service_url = service_url
        self._catalog: List[Dict[str, Any]] = []
        self._catalog_retrieved_at: Optional[datetime] = None
        self._catalog_error: Optional[str] = None
        self._catalog_error_at: Optional[datetime] = None
        self._schema_cache: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def catalog(self) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        if self._catalog_retrieved_at and now - self._catalog_retrieved_at < CATALOG_CACHE_TTL:
            return self._catalog_response(cached=True)
        if self._catalog_error_at and now - self._catalog_error_at < CATALOG_ERROR_CACHE_TTL:
            return self._unavailable(self._catalog_error or "NDEM discovery recently failed (cached)")

        async with self._lock:
            now = datetime.now(timezone.utc)
            if self._catalog_retrieved_at and now - self._catalog_retrieved_at < CATALOG_CACHE_TTL:
                return self._catalog_response(cached=True)
            if self._catalog_error_at and now - self._catalog_error_at < CATALOG_ERROR_CACHE_TTL:
                return self._unavailable(self._catalog_error or "NDEM discovery recently failed (cached)")
            params = {"service": "WFS", "version": "2.0.0", "request": "GetCapabilities"}
            try:
                async with httpx.AsyncClient(timeout=CATALOG_TIMEOUT_SECONDS) as client:
                    response = await client.get(self.service_url, params=params)
                    response.raise_for_status()
                root = ElementTree.fromstring(response.content)
            except (httpx.HTTPError, ElementTree.ParseError) as error:
                self._catalog_error = f"NDEM discovery failed: {type(error).__name__}: {error}"
                self._catalog_error_at = now
                return self._unavailable(self._catalog_error)

            discovered: List[Dict[str, Any]] = []
            for feature_type in root.iter():
                if feature_type.tag.rsplit("}", 1)[-1] != "FeatureType":
                    continue
                layer = _text(feature_type, "Name")
                extent = _bbox(feature_type)
                if not layer or not extent:
                    continue
                # Discovery is provider-driven: no NER state names, static extents,
                # or assumed layers are embedded in the application.
                if not layer.lower().startswith("ndem50d:") or "susceptibility" not in layer.lower():
                    continue
                discovered.append({
                    "layer": layer,
                    "title": _text(feature_type, "Title"),
                    "extent": {"west": extent[0], "south": extent[1], "east": extent[2], "north": extent[3]},
                    "crs": _text(feature_type, "DefaultCRS"),
                    "schema_status": "not_checked",
                    "provenance_status": "live_ndem_layer_name_claims_gsi2022",
                })

            self._catalog = discovered
            self._catalog_retrieved_at = now
            return self._catalog_response(cached=False)

    def _catalog_response(self, cached: bool) -> Dict[str, Any]:
        return {
            "status": "available" if self._catalog else "no_susceptibility_layers_advertised",
            "service": self.service_url,
            "retrieved_at": self._catalog_retrieved_at.isoformat() if self._catalog_retrieved_at else None,
            "cached": cached,
            "layers": self._catalog,
            "provenance_notice": (
                "NDEM discovery confirms a live service and provider-advertised layer names. "
                "The name may contain 'gsi2022', but formal source/license attribution must be retained "
                "from an official GSI/NRSC record before operational use."
            ),
        }

    def _unavailable(self, reason: str) -> Dict[str, Any]:
        return {
            "status": "unavailable",
            "service": self.service_url,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "cached": False,
            "layers": [],
            "reason": reason,
        }

    async def validate_schema(self, layer: str) -> Dict[str, Any]:
        if layer in self._schema_cache:
            return self._schema_cache[layer]
        params = {
            "service": "WFS", "version": "2.0.0", "request": "DescribeFeatureType",
            "typeNames": layer, "outputFormat": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(self.service_url, params=params)
                response.raise_for_status()
            payload = response.json()
            feature_types = payload.get("featureTypes", [])
            properties = feature_types[0].get("properties", []) if feature_types else []
            names = {str(prop.get("name", "")).lower() for prop in properties}
            geometry_types = {str(prop.get("type", "")).lower() for prop in properties}
            valid = "gridcode" in names and any("polygon" in value or "surface" in value for value in geometry_types)
            result = {
                "status": "valid" if valid else "invalid",
                "properties": properties,
                "reason": None if valid else "Expected gridcode and polygon/surface geometry are absent.",
                "validated_at": datetime.now(timezone.utc).isoformat(),
            }
        except (httpx.HTTPError, ValueError, IndexError) as error:
            result = {"status": "unavailable", "properties": [], "reason": str(error), "validated_at": datetime.now(timezone.utc).isoformat()}
        self._schema_cache[layer] = result
        return result

    async def stream_bbox(self, bbox: Tuple[float, float, float, float], requested_layer: Optional[str] = None) -> Dict[str, Any]:
        if not all(math.isfinite(value) for value in bbox):
            return {"status": "invalid_request", "reason": "Bounding box values must be finite."}
        west, south, east, north = bbox
        if west >= east or south >= north or west < -180 or east > 180 or south < -90 or north > 90:
            return {"status": "invalid_request", "reason": "Bounding box must be ordered EPSG:4326 coordinates."}

        catalog = await self.catalog()
        if catalog["status"] != "available":
            return {"status": "source_unavailable", "catalog": catalog, "features": []}

        requested_extent = (west, south, east, north)
        candidates = [
            item for item in catalog["layers"]
            if requested_layer in (None, item["layer"])
            and _intersects(requested_extent, (
                item["extent"]["west"], item["extent"]["south"], item["extent"]["east"], item["extent"]["north"]
            ))
        ]
        if requested_layer and not candidates:
            return {"status": "layer_unavailable", "reason": "Requested layer is not currently advertised for this bounding box.", "features": []}

        merged: List[Dict[str, Any]] = []
        layer_results: List[Dict[str, Any]] = []
        for item in candidates:
            schema = await self.validate_schema(item["layer"])
            if schema["status"] != "valid":
                layer_results.append({"layer": item["layer"], "status": "schema_unavailable", "schema": schema})
                continue
            params = {
                "service": "WFS", "version": "2.0.0", "request": "GetFeature",
                "typeNames": item["layer"], "outputFormat": "application/json", "srsName": "EPSG:4326",
                "count": str(FEATURE_LIMIT),
                "CQL_FILTER": f"BBOX(geom,{west},{south},{east},{north},'EPSG:4326')",
            }
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.get(self.service_url, params=params, headers={"Accept": "application/json"})
                    response.raise_for_status()
                collection = response.json()
            except (httpx.HTTPError, ValueError) as error:
                layer_results.append({"layer": item["layer"], "status": "query_unavailable", "reason": str(error)})
                continue

            features = collection.get("features", [])
            for feature in features:
                properties = dict(feature.get("properties") or {})
                properties["_terrasentinel_source_layer"] = item["layer"]
                feature["properties"] = properties
                merged.append(feature)
            matched = collection.get("numberMatched", collection.get("totalFeatures"))
            layer_results.append({
                "layer": item["layer"], "status": "streamed", "returned": len(features),
                "matched": matched, "feature_limit": FEATURE_LIMIT, "schema": schema,
            })

        return {
            "status": "streamed" if any(result["status"] == "streamed" for result in layer_results) else "no_streamable_layer",
            "type": "FeatureCollection",
            "features": merged,
            "query_extent": {"west": west, "south": south, "east": east, "north": north},
            "layers": layer_results,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "service": self.service_url,
            "provenance_notice": catalog.get("provenance_notice"),
        }


ndem_susceptibility_service = NdemSusceptibilityService()
