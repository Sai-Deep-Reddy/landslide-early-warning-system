"""One-off repair check: rebuild only the derived event catalogue from verified sources.

Run explicitly with pytest. Source files are read-only; intermediate exports stay in
pytest's temporary directory. The served canonical JSON is replaced atomically only
after the full inventory reconciliation check succeeds.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.atomic_json import atomic_write_json
from app.services.landslide_inventory_service import LandslideInventoryService

MANIFEST = ROOT / "backend" / "app" / "data" / "landslides" / "manifests" / "source_manifests_index.json"
CANONICAL = ROOT / "backend" / "app" / "data" / "landslides" / "processed" / "canonical_events.json"


def test_rebuild_canonical_catalog_from_manifest_verified_sources(tmp_path):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for source in manifest["sources"].values():
        relative_path = source.get("original_file_path")
        if not relative_path:
            continue
        source_path = ROOT / relative_path
        assert source_path.is_file(), f"Missing source: {relative_path}"
        assert source_path.stat().st_size == source["file_size_bytes"], f"Size mismatch: {relative_path}"
        digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
        assert digest == source["original_file_hash_sha256"], f"Hash mismatch: {relative_path}"

    staging = tmp_path / "derived"
    service = LandslideInventoryService(output_dir=str(staging))
    report = service.build_and_export_canonical_inventory()
    invariant = report["reconciliation_invariant"]
    assert invariant["invariant_satisfied"] is True
    assert invariant["total_raw_records_ingested"] == 11055

    generated_path = staging / "canonical_events.json"
    events = json.loads(generated_path.read_text(encoding="utf-8"))
    assert isinstance(events, list)
    assert len(events) == 11055
    assert all(isinstance(event, dict) for event in events)

    atomic_write_json(CANONICAL, events)
    restored = json.loads(CANONICAL.read_text(encoding="utf-8"))
    assert len(restored) == 11055
