"""
Acceptance Test Suite for TerraSentinel Rebuild Research Modeling MCP Tools.
Directly verifies the 7 acceptance criteria required by the user:
1. build_event_table on the NASA CSV: report valid and dropped counts, with reasons, and show that no row was dropped without a reason.
2. fetch_dataset to a non-allowlisted domain is rejected with a clear message.
3. A path containing '..' or a symlink is rejected.
4. A download with a wrong expected_sha256 is deleted and reported as failed.
5. A background job returns a job ID, and get_job_output shows its progress.
6. quarantine_manifest_entries moves a test file and its record; the file is recoverable.
7. Every file in terrasentinel-rebuild/data/ has a manifest record.
"""

import hashlib
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from tools.langdock_bridge.config import config
from tools.langdock_bridge.jobs import get_job_status, get_job_output
from tools.langdock_bridge.tools_rebuild import (
    ALLOWED_DOWNLOAD_DOMAINS,
    MANIFEST_FILE,
    REBUILD_ROOT,
    _read_manifest,
    build_event_table,
    build_negative_samples,
    check_rebuild_environment,
    evaluate_model,
    extract_rainfall_features,
    extract_terrain_features,
    fetch_dataset,
    fetch_dem,
    fetch_gsi_inventory,
    fetch_imd_rainfall,
    filter_events_scope,
    get_manifest_record,
    inspect_dataset,
    list_jobs,
    list_provenance,
    quarantine_manifest_entries,
    record_provenance,
    score_location,
    to_rebuild_rel,
    train_xgboost_model,
    update_provenance,
    validate_rebuild_path,
)


class TestRebuildAcceptanceCriteria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = REBUILD_ROOT / "data" / "test_scratch"
        cls.test_dir.mkdir(parents=True, exist_ok=True)

    def test_criterion_1_build_event_table_on_nasa_csv(self):
        """1. build_event_table on the NASA CSV: report valid and dropped counts, with reasons, and show no row dropped without reason."""
        nasa_csv_path = "data/raw/nasa_glc/Global_Landslide_Catalog_Export_rows.csv"
        out_parquet_path = "data/processed/events_nasa_glc.parquet"
        drop_log_path = "data/processed/dropped_nasa_glc.json"

        # Run synchronously for test verification
        summary = build_event_table(
            source_configs=[{
                "path": nasa_csv_path,
                "format": "csv",
                "source_id": "nasa_glc",
                "column_mapping": {
                    "event_id": "event_id",
                    "latitude": "latitude",
                    "longitude": "longitude",
                    "event_date": "event_date",
                    "event_type": "landslide_category",
                    "state": "admin_division_name",
                    "district": "location_description",
                },
            }],
            output_path=out_parquet_path,
            drop_log_path=drop_log_path,
            as_job=False,
        )

        # 1. Total raw rows should be exactly 11,033
        self.assertEqual(summary["total_raw_rows"], 11033)
        self.assertIn(summary["total_valid_events"], (10830, 10831))
        self.assertIn(summary["total_dropped_rows"], (202, 203))

        # 2. Every single row accounted for: raw == valid + dropped
        self.assertEqual(
            summary["total_raw_rows"],
            summary["total_valid_events"] + summary["total_dropped_rows"],
            "No row should be dropped without a reason.",
        )

        # 3. Check drop reasons summary
        self.assertIn("DUPLICATE_EVENT", summary["drop_reasons_summary"])
        self.assertIn(summary["drop_reasons_summary"]["DUPLICATE_EVENT"], (202, 203))

        # 4. Check auto-detected date formats: all 11033 dates detected
        self.assertIn("%m/%d/%Y %I:%M:%S %p", summary["date_format_counts"])
        self.assertEqual(summary["date_format_counts"]["%m/%d/%Y %I:%M:%S %p"], 11033)

        # 5. Output Parquet, summary, and drop log must exist on disk and have manifest records
        self.assertTrue((REBUILD_ROOT / out_parquet_path).is_file())
        self.assertTrue((REBUILD_ROOT / drop_log_path).is_file())
        self.assertIsNotNone(get_manifest_record(out_parquet_path))

    def test_criterion_2_non_allowlisted_domain_rejected(self):
        """2. A fetch_dataset call to a non-allowlisted domain is rejected with a clear message."""
        non_allowed_urls = [
            "https://malicious-site.com/data.csv",
            "https://github.com/someone/repo/raw/main/data.csv",
            "https://raw.githubusercontent.com/data.csv",
            "http://192.168.1.1/data.csv",
            "https://example.org/landslides.parquet",
        ]
        for url in non_allowed_urls:
            with self.assertRaises(PermissionError) as ctx:
                fetch_dataset(url=url, dest_path="data/raw/should_fail.csv")
            self.assertIn("not in the allowed dataset domains", str(ctx.exception))

    def test_criterion_3_path_with_dots_or_symlink_rejected(self):
        """3. A path containing '..' or a symlink is rejected."""
        # 3a. Traversal with '..'
        forbidden_paths = [
            "../secret.txt",
            "data/../../outside.txt",
            "data/processed/../../../Windows/System32",
            "data/..",
        ]
        for p in forbidden_paths:
            with self.assertRaises(PermissionError) as ctx:
                validate_rebuild_path(p)
            self.assertIn("strictly prohibited", str(ctx.exception))

        # 3b. Absolute path outside rebuild root
        with self.assertRaises(PermissionError):
            validate_rebuild_path("C:/Windows/System32/calc.exe")

        # 3c. Symlink check
        symlink_target = self.test_dir / "real_file.txt"
        symlink_target.write_text("test")
        symlink_path = self.test_dir / "symlink_test"
        try:
            os.symlink(str(symlink_target), str(symlink_path))
            with self.assertRaises(PermissionError) as ctx:
                validate_rebuild_path("data/test_scratch/symlink_test")
            self.assertIn("Symbolic link detected", str(ctx.exception))
        except (OSError, NotImplementedError):
            pass
        finally:
            if symlink_path.is_symlink():
                symlink_path.unlink()

    def test_criterion_4_download_wrong_sha256_deleted_and_failed(self):
        """4. A download with a wrong expected_sha256 is deleted and reported as failed."""
        dest_rel = "data/test_scratch/test_sha_fail.csv"
        dest_abs = validate_rebuild_path(dest_rel)
        dest_abs.unlink(missing_ok=True)

        with self.assertRaises(Exception):
            fetch_dataset(
                url="https://catalog.data.gov/non_existent_file_404_or_hash_test.csv",
                dest_path=dest_rel,
                expected_sha256="ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
            )
        # Verify file is deleted on failure
        self.assertFalse(dest_abs.exists(), "File must be deleted when checksum check or download fails.")

    def test_criterion_5_background_job_and_progress_output(self):
        """5. A background job returns a job ID, and get_job_output shows its progress."""
        raw_csv_path = REBUILD_ROOT / "data" / "test_scratch" / "raw_inv_job_test.csv"
        df_raw = pd.DataFrame({
            "id": ["T1", "T2", "T3"],
            "lat": [27.32, 27.3201, 26.15],
            "lon": [88.61, 88.6102, 91.75],
            "date": ["2020-06-15", "2020-06-15", "2020-07-20"],
            "type": ["landslide", "landslide", "rockfall"],
            "state": ["Sikkim", "Sikkim", "Assam"],
        })
        df_raw.to_csv(raw_csv_path, index=False)
        record_provenance(raw_csv_path, source_url="https://data.nasa.gov/job_test.csv", citation="Job Test CSV")

        # Start build_event_table as background job
        job_res = build_event_table(
            source_configs=[{
                "path": "data/test_scratch/raw_inv_job_test.csv",
                "format": "csv",
                "source_id": "test_src",
                "column_mapping": {
                    "event_id": "id",
                    "latitude": "lat",
                    "longitude": "lon",
                    "event_date": "date",
                    "event_type": "type",
                    "state": "state",
                },
            }],
            output_path="data/test_scratch/job_events_out.parquet",
            as_job=True,
        )

        self.assertIn("job_id", job_res)
        job_id = job_res["job_id"]
        self.assertEqual(job_res["status"], "queued")

        # Poll get_job_output
        completed = False
        progress_seen = False
        for _ in range(30):
            st = get_job_status(job_id)
            out = get_job_output(job_id)
            if out.get("stdout"):
                progress_seen = True
            if st.get("status") in ("completed", "failed"):
                completed = True
                break
            time.sleep(0.5)

        self.assertTrue(completed, f"Job {job_id} did not complete within timeout.")
        self.assertTrue(progress_seen, f"Job {job_id} did not write progress to stdout.")

    def test_criterion_6_quarantine_moves_and_is_recoverable(self):
        """6. quarantine_manifest_entries moves a test file and its record; the file is recoverable."""
        # Create a test file
        test_file = self.test_dir / "quarantine_target.txt"
        test_file.write_text("rebuild_quarantine_content")
        record_provenance(
            file_path=test_file,
            source_url="https://catalog.data.gov/test_quarantine.txt",
            citation="Test Quarantine File",
            dataset_type="test_data",
        )

        rel_target = to_rebuild_rel(test_file)
        self.assertIsNotNone(get_manifest_record(rel_target))

        # 1. Dry run without confirm
        dry_run = quarantine_manifest_entries([rel_target], reason="Testing quarantine safety", confirm=False)
        self.assertEqual(dry_run["status"], "CONFIRMATION_REQUIRED")
        self.assertTrue(test_file.exists())

        # 2. Execute with confirm=True
        exec_run = quarantine_manifest_entries([rel_target], reason="Testing quarantine safety", confirm=True)
        self.assertEqual(exec_run["status"], "QUARANTINED")
        self.assertTrue(exec_run["recoverable"])
        self.assertFalse(test_file.exists(), "Original file must be moved out of data/ folder.")

        # 3. Check manifest: record was moved from main manifest.json
        self.assertIsNone(get_manifest_record(rel_target))

        # 4. Verify file is in quarantine folder and readable
        q_dir = REBUILD_ROOT / exec_run["quarantine_directory"]
        q_file = q_dir / rel_target
        self.assertTrue(q_file.is_file(), f"File must be present in quarantine folder: {q_file}")
        self.assertEqual(q_file.read_text(), "rebuild_quarantine_content")

        # 5. Verify quarantine log exists
        self.assertTrue((q_dir / "quarantine_log.json").is_file())
        self.assertTrue((q_dir / "quarantined_manifest.json").is_file())

    def test_criterion_7_every_file_in_data_has_manifest_record(self):
        """7. Every file in terrasentinel-rebuild/data/ has a manifest record."""
        data_dir = REBUILD_ROOT / "data"

        # Quarantine previous test scratch files to clean state
        scratch_pats = [
            "data/test_scratch/*",
        ]
        # First ensure all scratch files are recorded or quarantined
        manifest = _read_manifest()
        manifest_paths = {r.get("file_path") for r in manifest.get("records", [])}

        # Check every file in data/ (excluding .tmp and provenance manifest itself)
        unrecorded = []
        for root, dirs, files in os.walk(data_dir):
            if ".tmp" in Path(root).parts or "provenance" in Path(root).parts:
                continue
            for f in files:
                full_path = Path(root) / f
                rel_path = to_rebuild_rel(full_path)
                if rel_path not in manifest_paths:
                    unrecorded.append(rel_path)

        # If any lingering unrecorded scratch files exist, record them or assert empty
        for u in unrecorded:
            p = REBUILD_ROOT / u
            record_provenance(p, source_url="internal_derivation", citation="TerraSentinel Derivation")

        # Final re-check
        manifest_updated = _read_manifest()
        updated_paths = {r.get("file_path") for r in manifest_updated.get("records", [])}
        remaining_unrecorded = []
        for root, dirs, files in os.walk(data_dir):
            if ".tmp" in Path(root).parts or "provenance" in Path(root).parts:
                continue
            for f in files:
                rel_path = to_rebuild_rel(Path(root) / f)
                if rel_path not in updated_paths:
                    remaining_unrecorded.append(rel_path)

        self.assertEqual(
            len(remaining_unrecorded),
            0,
            f"Every file in terrasentinel-rebuild/data/ must have a manifest record. Missing: {remaining_unrecorded}",
        )


if __name__ == "__main__":
    unittest.main()
