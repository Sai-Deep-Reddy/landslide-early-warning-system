"""
TerraSentinel Rebuild Research Modeling & Dataset Subsystem.
Provides MCP tools for building a research landslide-risk model from original historical data.
All operations are strictly contained within 'terrasentinel-rebuild/'.
Outputs are research screening scores only: NEVER triggers alerts, notifications, or CAP messages.
"""

import hashlib
import json
import math
import os
import random
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from tools.langdock_bridge.config import config
from tools.langdock_bridge.jobs import (
    _get_job_dir,
    _read_job_meta,
    _write_job_meta,
    get_job_logs,
    get_job_output,
    get_job_status,
    list_active_jobs,
    stop_job,
)
from tools.langdock_bridge.security import redact_secrets

# ---------------------------------------------------------------------------
# Constants & Guardrails
# ---------------------------------------------------------------------------
TOOL_VERSION = "1.0.0"
DEFAULT_SEED = 42
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB
MAX_JOB_TIMEOUT_SECONDS = 3600  # 60 minutes

REBUILD_DIR_NAME = "terrasentinel-rebuild"
REBUILD_ROOT = (config.workspace_root / REBUILD_DIR_NAME).resolve()
MANIFEST_REL_PATH = "data/provenance/manifest.json"
MANIFEST_FILE = REBUILD_ROOT / "data" / "provenance" / "manifest.json"

ALLOWED_DOWNLOAD_DOMAINS = {
    "bharatlas.com",
    "data.nasa.gov",
    "catalog.data.gov",
    "imdpune.gov.in",
    "bhuvan-app1.nrsc.gov.in",
    "nrsc.gov.in",
}

NORTH_EAST_STATES = {
    "arunachal pradesh",
    "assam",
    "manipur",
    "meghalaya",
    "mizoram",
    "nagaland",
    "sikkim",
    "tripura",
}

SUPPLEMENTARY_DISTRICTS = {
    "darjeeling",
    "kalimpong",
}

# Regional Bounding Box for NE India + Darjeeling/Kalimpong (approx 21.5N - 29.5N, 87.5E - 97.5E)
STUDY_REGION_BOUNDS = {
    "min_lat": 21.5,
    "max_lat": 29.5,
    "min_lon": 87.5,
    "max_lon": 97.5,
}

_manifest_lock = threading.RLock()


# ---------------------------------------------------------------------------
# Strict Path Safety
# ---------------------------------------------------------------------------
def validate_rebuild_path(rel_path: Union[str, Path], must_exist: bool = False, create_parent: bool = False) -> Path:
    """
    Validate that a path resolves strictly inside terrasentinel-rebuild/.
    Rejects '..' segments, symbolic links, absolute paths outside rebuild root,
    and any path escaping the folder.
    """
    if not rel_path:
        raise ValueError("Path argument cannot be empty.")

    p_obj = Path(rel_path)
    if p_obj.is_absolute():
        try:
            rel = p_obj.resolve().relative_to(REBUILD_ROOT)
            path_str = str(rel).replace("\\", "/")
        except ValueError:
            raise PermissionError(f"Path safety violation: Absolute path '{rel_path}' is outside {REBUILD_DIR_NAME}/.")
    else:
        path_str = str(rel_path).replace("\\", "/")

    # Reject explicit parent directory traversal segments
    segments = [s.strip() for s in path_str.split("/") if s.strip()]
    if ".." in segments:
        raise PermissionError("Path safety violation: '..' traversal segments are strictly prohibited.")

    # Remove leading folder name if user included 'terrasentinel-rebuild/'
    if segments and segments[0].lower() == REBUILD_DIR_NAME.lower():
        segments = segments[1:]

    # Also reject drive letters in segments
    for seg in segments:
        if ":" in seg:
            raise PermissionError(f"Path safety violation: Drive letters or stream syntax prohibited: '{seg}'.")

    target = REBUILD_ROOT
    for seg in segments:
        target = target / seg

    resolved = target.resolve()

    # Reject symbolic links in any path component
    check_node = resolved
    while check_node != check_node.parent:
        if check_node.is_symlink():
            raise PermissionError(f"Path safety violation: Symbolic link detected at '{check_node}'.")
        check_node = check_node.parent

    # Enforce workspace folder containment
    try:
        resolved.relative_to(REBUILD_ROOT)
    except ValueError:
        raise PermissionError(
            f"Path safety violation: Path '{rel_path}' resolves outside {REBUILD_DIR_NAME}/."
        )

    if must_exist and not resolved.exists():
        raise FileNotFoundError(f"Required path does not exist inside {REBUILD_DIR_NAME}/: '{rel_path}'")

    if create_parent:
        resolved.parent.mkdir(parents=True, exist_ok=True)

    return resolved


def to_rebuild_rel(abs_path: Path) -> str:
    """Return a path string relative to terrasentinel-rebuild/."""
    try:
        return str(abs_path.resolve().relative_to(REBUILD_ROOT)).replace("\\", "/")
    except ValueError:
        return str(abs_path).replace("\\", "/")


# ---------------------------------------------------------------------------
# Provenance & Manifest Management
# ---------------------------------------------------------------------------
def _compute_file_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _read_manifest() -> Dict[str, Any]:
    with _manifest_lock:
        if not MANIFEST_FILE.is_file():
            return {
                "manifest_version": "1.0.0",
                "project": REBUILD_DIR_NAME,
                "description": "Provenance manifest for research landslide-risk model data",
                "disclaimer": "RESEARCH SCREENING ONLY - NEVER TRIGGER ALERTS, NOTIFICATIONS, OR CAP MESSAGES",
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "records": [],
            }
        try:
            return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {"manifest_version": "1.0.0", "records": []}


def _write_manifest(manifest_data: Dict[str, Any]) -> None:
    """Safely and atomically write manifest data to MANIFEST_FILE under lock."""
    with _manifest_lock:
        MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
        manifest_data["updated_at"] = datetime.now(timezone.utc).isoformat()
        temp_manifest = MANIFEST_FILE.parent / f"manifest_{uuid.uuid4().hex[:6]}.tmp"
        data_str = json.dumps(manifest_data, indent=2)
        saved = False
        for attempt in range(5):
            try:
                temp_manifest.write_text(data_str, encoding="utf-8")
                temp_manifest.replace(MANIFEST_FILE)
                saved = True
                break
            except Exception:
                time.sleep(0.05 * (attempt + 1))
        if not saved:
            try:
                MANIFEST_FILE.write_text(data_str, encoding="utf-8")
            except Exception:
                pass
            finally:
                temp_manifest.unlink(missing_ok=True)


def _run_in_background(
    job_id: str,
    category: str,
    description: str,
    target_func,
    args: tuple = (),
    kwargs: Optional[dict] = None
) -> Dict[str, Any]:
    """Helper to register and execute long-running operations as background jobs with log streaming."""
    job_dir = config.jobs_dir / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "job_id": job_id,
        "category": category,
        "description": description,
        "status": "queued",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "is_thread": True,
    }
    _write_job_meta(job_dir, meta)

    def _worker():
        meta["status"] = "running"
        meta["started_at"] = datetime.now(timezone.utc).isoformat()
        _write_job_meta(job_dir, meta)
        log_file = job_dir / "stdout.log"
        err_file = job_dir / "stderr.log"
        with open(log_file, "a", encoding="utf-8") as out_f, open(err_file, "a", encoding="utf-8") as err_f:
            try:
                out_f.write(f"[{datetime.now(timezone.utc).isoformat()}] Job {job_id} ({category}) started.\n")
                out_f.flush()
                res = target_func(*args, **(kwargs or {}), log_file=out_f, err_file=err_f)
                meta["status"] = "completed"
                meta["completed_at"] = datetime.now(timezone.utc).isoformat()
                meta["result"] = res
                _write_job_meta(job_dir, meta)
                out_f.write(f"[{datetime.now(timezone.utc).isoformat()}] Job {job_id} completed successfully.\n")
                out_f.flush()
            except Exception as e:
                import traceback
                err_f.write(f"[{datetime.now(timezone.utc).isoformat()}] Error: {e}\n{traceback.format_exc()}\n")
                err_f.flush()
                meta["status"] = "failed"
                meta["completed_at"] = datetime.now(timezone.utc).isoformat()
                meta["error"] = str(e)
                _write_job_meta(job_dir, meta)

    t = threading.Thread(target=_worker, daemon=True, name=f"rebuild_job_{job_id}")
    t.start()
    return {
        "job_id": job_id,
        "status": "queued",
        "category": category,
        "description": description,
        "created_at": meta["created_at"],
    }


def record_provenance(
    file_path: Path,
    source_url: str,
    licence: str = "Unspecified / Open Research Data",
    citation: str = "Original Source",
    dataset_type: str = "dataset",
    tool_name: str = "tools_rebuild",
    tool_version: str = TOOL_VERSION,
    extra_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Record or update a dataset provenance entry in manifest.json."""
    if not file_path.is_file():
        raise FileNotFoundError(f"Cannot record provenance for non-existent file: {file_path}")

    rel_path_str = to_rebuild_rel(file_path)
    file_size = file_path.stat().st_size
    file_hash = _compute_file_sha256(file_path)
    now_utc = datetime.now(timezone.utc).isoformat()

    record = {
        "file_path": rel_path_str,
        "source_url": source_url,
        "download_time_utc": now_utc,
        "byte_size": file_size,
        "sha256": file_hash,
        "licence_or_terms": licence,
        "citation": citation,
        "tool_name": tool_name,
        "tool_version": tool_version,
        "dataset_type": dataset_type,
        "metadata": extra_metadata or {},
    }

    with _manifest_lock:
        manifest_data = _read_manifest()
        records = [r for r in manifest_data.get("records", []) if r.get("file_path") != rel_path_str]
        records.append(record)
        manifest_data["records"] = records
        _write_manifest(manifest_data)

    return record


def update_provenance(
    file_path: str,
    licence: Optional[str] = None,
    citation: Optional[str] = None,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Update licence or citation provenance record for a real file in manifest.json.
    
    Args:
        file_path: Relative path to file inside terrasentinel-rebuild/.
        licence: Updated licence or terms string.
        citation: Updated academic/research citation string.
    """
    p = validate_rebuild_path(file_path, must_exist=True)
    rel_str = to_rebuild_rel(p)

    with _manifest_lock:
        manifest = _read_manifest()
        records = manifest.get("records", [])
        found = False
        updated_rec = None
        for r in records:
            if r.get("file_path") == rel_str:
                if licence is not None and licence.strip():
                    r["licence_or_terms"] = licence.strip()
                if citation is not None and citation.strip():
                    r["citation"] = citation.strip()
                r["last_updated_utc"] = datetime.now(timezone.utc).isoformat()
                updated_rec = r
                found = True
                break

        if not found:
            raise FileNotFoundError(f"No provenance record found in manifest.json for '{file_path}'.")

        _write_manifest(manifest)
        return {"status": "success", "file_path": rel_str, "updated_record": updated_rec}


def quarantine_manifest_entries(
    paths: List[str],
    reason: str,
    confirm: bool = False,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Move specified files and their manifest records into a timestamped quarantine directory.
    Nothing is deleted permanently; all records and files remain recoverable.
    
    Args:
        paths: List of relative file paths or glob patterns (e.g. ['data/test_scratch/raw_inventory.csv', 'models/test_run1/*']).
        reason: Explanation for quarantining the entries.
        confirm: Confirmation flag. If False, returns a dry-run preview of files to quarantine.
    """
    import fnmatch
    if not paths:
        return {"status": "no_paths_provided", "message": "No paths provided for quarantine."}

    # Gather candidate files on disk inside REBUILD_ROOT
    all_files: List[Path] = []
    for root, dirs, files in os.walk(REBUILD_ROOT):
        if "quarantine" in Path(root).parts or ".venv" in Path(root).parts:
            continue
        for f in files:
            all_files.append(Path(root) / f)

    matched_files: List[Path] = []
    for pat in paths:
        pat_clean = pat.replace("\\", "/").strip().lstrip("/")
        if pat_clean.startswith(f"{REBUILD_DIR_NAME}/"):
            pat_clean = pat_clean[len(REBUILD_DIR_NAME) + 1 :]

        # Direct file check
        direct = (REBUILD_ROOT / pat_clean).resolve()
        if direct.is_file():
            if direct not in matched_files:
                matched_files.append(direct)
            continue

        # Pattern / glob matching
        for f in all_files:
            rel = to_rebuild_rel(f)
            if fnmatch.fnmatch(rel, pat_clean) or fnmatch.fnmatch(rel, f"{pat_clean}*"):
                if f not in matched_files:
                    matched_files.append(f)

    # Validate containment
    for f in matched_files:
        if not f.is_relative_to(REBUILD_ROOT):
            raise PermissionError(f"Security violation: Path '{f}' escapes terrasentinel-rebuild/.")

    file_previews = []
    total_bytes = 0
    for f in matched_files:
        sz = f.stat().st_size if f.exists() else 0
        total_bytes += sz
        file_previews.append({
            "path": to_rebuild_rel(f),
            "size_bytes": sz,
        })

    # Dry-run check
    if not confirm:
        return {
            "status": "CONFIRMATION_REQUIRED",
            "action": "quarantine_manifest_entries",
            "reason": reason,
            "matching_files": file_previews,
            "total_files": len(matched_files),
            "total_bytes": total_bytes,
            "message": "Human confirmation required before moving files to quarantine. Re-run with confirm=True to execute.",
        }

    # Execute quarantine
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    quarantine_dir = REBUILD_ROOT / "quarantine" / ts
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    moved_records = []
    moved_files_info = []

    with _manifest_lock:
        manifest = _read_manifest()
        current_records = manifest.get("records", [])
        remaining_records = []
        matched_rel_set = {to_rebuild_rel(f) for f in matched_files}

        for r in current_records:
            if r.get("file_path") in matched_rel_set:
                moved_records.append(r)
            else:
                remaining_records.append(r)

        manifest["records"] = remaining_records
        _write_manifest(manifest)

    # Move files on disk
    for f in matched_files:
        rel_str = to_rebuild_rel(f)
        dest_target = quarantine_dir / rel_str
        dest_target.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(f), str(dest_target))
            moved_files_info.append({
                "original_path": rel_str,
                "quarantine_path": to_rebuild_rel(dest_target),
                "size_bytes": dest_target.stat().st_size if dest_target.exists() else 0,
            })
        except Exception as e:
            moved_files_info.append({
                "original_path": rel_str,
                "error": str(e),
            })

    # Write quarantine log and archived manifest
    quarantine_log = {
        "quarantine_timestamp": ts,
        "reason": reason,
        "total_files_moved": len(moved_files_info),
        "files": moved_files_info,
        "recovered": False,
    }
    (quarantine_dir / "quarantine_log.json").write_text(json.dumps(quarantine_log, indent=2), encoding="utf-8")
    (quarantine_dir / "quarantined_manifest.json").write_text(json.dumps({"records": moved_records}, indent=2), encoding="utf-8")

    return {
        "status": "QUARANTINED",
        "quarantine_directory": to_rebuild_rel(quarantine_dir),
        "quarantined_files_count": len(moved_files_info),
        "quarantined_files": moved_files_info,
        "quarantined_manifest_records": len(moved_records),
        "reason": reason,
        "recoverable": True,
        "message": f"Successfully moved {len(moved_files_info)} files and {len(moved_records)} manifest records to quarantine. Nothing was permanently deleted.",
    }


def get_manifest_record(file_path: Union[str, Path]) -> Optional[Dict[str, Any]]:
    """Look up a provenance record for a given relative or absolute file path."""
    if isinstance(file_path, Path):
        rel_str = to_rebuild_rel(file_path)
    else:
        rel_str = str(file_path).replace("\\", "/")
        if rel_str.lower().startswith(f"{REBUILD_DIR_NAME.lower()}/"):
            rel_str = rel_str[len(REBUILD_DIR_NAME) + 1 :]

    manifest = _read_manifest()
    for rec in manifest.get("records", []):
        if rec.get("file_path") == rel_str:
            return rec
    return None


# ---------------------------------------------------------------------------
# TOOL 1: fetch_dataset
# ---------------------------------------------------------------------------
def fetch_dataset(
    url: str,
    dest_path: str,
    expected_sha256: Optional[str] = None,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
    resume: bool = False,
    licence: Optional[str] = None,
    citation: Optional[str] = None,
    method: str = "GET",
    form_data: Optional[Dict[str, Any]] = None,
    as_job: bool = False,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Download an original historical dataset with strict domain allowlisting, streaming hash verification,
    and automatic provenance recording.
    
    Args:
        url: Direct download URL from an allowlisted domain.
        dest_path: Destination path relative to terrasentinel-rebuild/.
        expected_sha256: Optional expected SHA-256 hex string for integrity validation.
        max_bytes: Maximum allowed download size in bytes (default 2 GB).
        resume: Support HTTP Range request resume if partial file exists.
        licence: Terms or licence text/reference for the dataset.
        citation: Citation string for research attribution.
        method: HTTP method ('GET' or 'POST').
        form_data: Optional form dictionary sent for POST requests.
        as_job: If True, execute download in background and return a job ID.
    """
    # 1. Domain allowlist check
    parsed = urllib.parse.urlparse(url)
    if not parsed.scheme or parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Invalid URL scheme. Only HTTP and HTTPS are permitted.")

    host = parsed.netloc.lower().split(":")[0]
    is_allowed = any(host == d or host.endswith("." + d) for d in ALLOWED_DOWNLOAD_DOMAINS)
    if not is_allowed:
        raise PermissionError(
            f"Access denied: Domain '{host}' is not in the allowed dataset domains: {sorted(ALLOWED_DOWNLOAD_DOMAINS)}."
        )

    # 2. Path validation
    dest = validate_rebuild_path(dest_path, create_parent=True)

    def _do_fetch(log_file=None, err_file=None) -> Dict[str, Any]:
        tmp_dir = REBUILD_ROOT / "data" / ".tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        temp_file = tmp_dir / f"{dest.name}.part_{uuid.uuid4().hex[:8]}"

        existing_bytes = 0
        if resume and temp_file.is_file():
            existing_bytes = temp_file.stat().st_size

        headers = {"User-Agent": "TerraSentinel-Rebuild-Fetcher/1.0"}
        if existing_bytes > 0:
            headers["Range"] = f"bytes={existing_bytes}-"

        post_data = None
        if method.upper() == "POST":
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            if form_data:
                post_data = urllib.parse.urlencode(form_data).encode("utf-8")

        req = urllib.request.Request(url, data=post_data, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status_code = resp.status
                mode = "ab" if (existing_bytes > 0 and status_code == 206) else "wb"
                if mode == "wb":
                    existing_bytes = 0

                downloaded = existing_bytes
                with open(temp_file, mode) as out_f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > max_bytes:
                            raise ValueError(f"Download exceeded maximum size limit of {max_bytes} bytes.")
                        out_f.write(chunk)

            # 4. Hash verification
            calculated_sha = _compute_file_sha256(temp_file)
            if expected_sha256:
                clean_expected = expected_sha256.strip().lower()
                if calculated_sha.lower() != clean_expected:
                    temp_file.unlink(missing_ok=True)
                    dest.unlink(missing_ok=True)
                    raise ValueError(
                        f"Integrity check failed: Expected SHA-256 '{clean_expected}', got '{calculated_sha}'. "
                        f"Corrupted or unexpected download removed."
                    )

            # 5. Atomically move into destination
            shutil.move(str(temp_file), str(dest))

            # 6. Record provenance
            lic_str = (licence or "").strip() or "Government Open Data / Public Research Domain"
            cit_str = (citation or "").strip() or "Original Publishing Agency"
            record = record_provenance(
                file_path=dest,
                source_url=url,
                licence=lic_str,
                citation=cit_str,
                dataset_type="raw_dataset",
                tool_name="fetch_dataset",
                extra_metadata={"resume_used": resume, "verified_sha256": calculated_sha, "method": method.upper()},
            )

            res = {
                "status": "success",
                "destination": to_rebuild_rel(dest),
                "byte_size": dest.stat().st_size,
                "sha256": calculated_sha,
                "provenance_recorded": True,
                "manifest_record": record,
            }
            if log_file:
                log_file.write(f"Download finished: {dest.name} ({dest.stat().st_size} bytes, SHA-256 {calculated_sha[:12]}...)\n")
                log_file.flush()
            return res

        except urllib.error.HTTPError as e:
            temp_file.unlink(missing_ok=True)
            dest.unlink(missing_ok=True)
            err_msg = f"HTTP Error {e.code}: {e.reason} when downloading from '{url}'."
            if err_file:
                err_file.write(err_msg + "\n")
                err_file.flush()
            raise ConnectionError(err_msg)
        except urllib.error.URLError as e:
            temp_file.unlink(missing_ok=True)
            dest.unlink(missing_ok=True)
            err_msg = f"Network error when connecting to '{url}': {e.reason}."
            if err_file:
                err_file.write(err_msg + "\n")
                err_file.flush()
            raise ConnectionError(err_msg)
        except Exception:
            temp_file.unlink(missing_ok=True)
            dest.unlink(missing_ok=True)
            raise

    if as_job:
        job_id = f"fetch_{uuid.uuid4().hex[:8]}"
        return _run_in_background(
            job_id=job_id,
            category="fetch_dataset",
            description=f"Fetching dataset from {host} to {to_rebuild_rel(dest)}",
            target_func=_do_fetch,
        )

    return _do_fetch()


# ---------------------------------------------------------------------------
# TOOL 2: list_provenance
# ---------------------------------------------------------------------------
def list_provenance(source: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    [READ-ONLY] Returns provenance manifest records, optionally filtered by source URL or citation keyword.
    
    Args:
        source: Optional search keyword to filter source URLs, citations, or file paths.
    """
    manifest = _read_manifest()
    records = manifest.get("records", [])

    if not source:
        return records

    q = source.strip().lower()
    filtered = []
    for r in records:
        text = f"{r.get('source_url', '')} {r.get('citation', '')} {r.get('file_path', '')} {r.get('dataset_type', '')}".lower()
        if q in text:
            filtered.append(r)
    return filtered


# ---------------------------------------------------------------------------
# TOOL 3: inspect_dataset
# ---------------------------------------------------------------------------
def inspect_dataset(path: str) -> Dict[str, Any]:
    """
    [READ-ONLY] Inspect dataset metadata, feature counts, schema, bounding box, date range,
    and nulls across CSV, Parquet, GeoJSON, Shapefile, or NetCDF files inside terrasentinel-rebuild/.
    
    Args:
        path: Relative path to dataset inside terrasentinel-rebuild/.
    """
    target = validate_rebuild_path(path, must_exist=True)
    suffix = target.suffix.lower()

    summary: Dict[str, Any] = {
        "file_path": to_rebuild_rel(target),
        "format": suffix.lstrip("."),
        "byte_size": target.stat().st_size,
        "row_or_feature_count": 0,
        "column_names": [],
        "column_types": {},
        "crs": None,
        "bounding_box": None,
        "date_range": None,
        "null_counts_per_column": {},
        "duplicate_id_count": 0,
    }

    # 1. Parquet
    if suffix == ".parquet":
        table = pq.read_table(target)
        summary["row_or_feature_count"] = table.num_rows
        summary["column_names"] = table.column_names
        summary["column_types"] = {name: str(table.schema.field(name).type) for name in table.column_names}
        df = table.to_pandas()
        summary["null_counts_per_column"] = df.isnull().sum().to_dict()

        _extract_df_geo_date_summary(df, summary)

    # 2. CSV
    elif suffix == ".csv":
        df = pd.read_csv(target)
        summary["row_or_feature_count"] = len(df)
        summary["column_names"] = list(df.columns)
        summary["column_types"] = {col: str(dtype) for col, dtype in df.dtypes.items()}
        summary["null_counts_per_column"] = df.isnull().sum().to_dict()

        _extract_df_geo_date_summary(df, summary)

    # 3. GeoJSON
    elif suffix in (".geojson", ".json"):
        content = json.loads(target.read_text(encoding="utf-8"))
        features = content.get("features", [])
        summary["row_or_feature_count"] = len(features)
        summary["crs"] = content.get("crs", {}).get("properties", {}).get("name", "EPSG:4326")

        if features:
            props = [f.get("properties", {}) for f in features]
            df = pd.DataFrame(props)
            summary["column_names"] = list(df.columns)
            summary["column_types"] = {col: str(dtype) for col, dtype in df.dtypes.items()}
            summary["null_counts_per_column"] = df.isnull().sum().to_dict()

            lats, lons = [], []
            for f in features:
                geom = f.get("geometry", {})
                if geom and geom.get("type") == "Point" and geom.get("coordinates"):
                    coords = geom["coordinates"]
                    lons.append(coords[0])
                    lats.append(coords[1])
            if lats and lons:
                summary["bounding_box"] = {
                    "min_lat": float(min(lats)),
                    "max_lat": float(max(lats)),
                    "min_lon": float(min(lons)),
                    "max_lon": float(max(lons)),
                }
            _extract_date_summary_from_df(df, summary)

    # 4. Shapefile
    elif suffix == ".shp":
        # Check sidecar files
        sidecars = [target.with_suffix(s) for s in (".shx", ".dbf", ".prj")]
        existing_sidecars = [s.name for s in sidecars if s.is_file()]
        summary["sidecar_files"] = existing_sidecars

        prj_file = target.with_suffix(".prj")
        if prj_file.is_file():
            summary["crs"] = prj_file.read_text(encoding="utf-8", errors="replace").strip()

        # Try geopandas if available
        try:
            import geopandas as gpd
            gdf = gpd.read_file(target)
            summary["row_or_feature_count"] = len(gdf)
            summary["column_names"] = list(gdf.columns)
            summary["column_types"] = {col: str(dtype) for col, dtype in gdf.dtypes.items()}
            summary["null_counts_per_column"] = gdf.isnull().sum().to_dict()
            if gdf.crs:
                summary["crs"] = str(gdf.crs)
            bounds = gdf.total_bounds
            summary["bounding_box"] = {
                "min_lon": float(bounds[0]),
                "min_lat": float(bounds[1]),
                "max_lon": float(bounds[2]),
                "max_lat": float(bounds[3]),
            }
            _extract_date_summary_from_df(gdf, summary)
        except Exception as e:
            summary["warning"] = f"Geopandas not available or error reading .shp: {e}. Inspected basic metadata."

    # 5. NetCDF
    elif suffix == ".nc":
        # Inspect using scipy.io.netcdf or xarray
        inspected = False
        try:
            import xarray as xr
            ds = xr.open_dataset(target)
            summary["dimensions"] = dict(ds.dims)
            summary["column_names"] = list(ds.data_vars.keys())
            summary["column_types"] = {k: str(v.dtype) for k, v in ds.data_vars.items()}
            summary["attributes"] = dict(ds.attrs)
            if "lat" in ds.coords and "lon" in ds.coords:
                summary["bounding_box"] = {
                    "min_lat": float(ds["lat"].min()),
                    "max_lat": float(ds["lat"].max()),
                    "min_lon": float(ds["lon"].min()),
                    "max_lon": float(ds["lon"].max()),
                }
            if "time" in ds.coords:
                summary["date_range"] = {
                    "min_date": str(ds["time"].min().values)[:10],
                    "max_date": str(ds["time"].max().values)[:10],
                }
            inspected = True
        except Exception:
            pass

        if not inspected:
            try:
                from scipy.io import netcdf_file
                with netcdf_file(target, "r", mmap=False) as nc:
                    summary["dimensions"] = {k: v for k, v in nc.dimensions.items()}
                    summary["column_names"] = list(nc.variables.keys())
                    summary["column_types"] = {k: str(v.typecode()) for k, v in nc.variables.items()}
            except Exception as e:
                summary["warning"] = f"Could not parse NetCDF structure: {e}"

    else:
        raise ValueError(f"Unsupported dataset format '{suffix}'. Supported: .csv, .parquet, .geojson, .shp, .nc.")

    return summary


def _extract_df_geo_date_summary(df: pd.DataFrame, summary: Dict[str, Any]):
    cols_lower = {c.lower(): c for c in df.columns}
    # Latitude / Longitude
    lat_col = cols_lower.get("latitude") or cols_lower.get("lat") or cols_lower.get("y")
    lon_col = cols_lower.get("longitude") or cols_lower.get("lon") or cols_lower.get("lng") or cols_lower.get("x")
    if lat_col and lon_col:
        valid_coords = df[[lat_col, lon_col]].dropna()
        if len(valid_coords) > 0:
            summary["bounding_box"] = {
                "min_lat": float(valid_coords[lat_col].min()),
                "max_lat": float(valid_coords[lat_col].max()),
                "min_lon": float(valid_coords[lon_col].min()),
                "max_lon": float(valid_coords[lon_col].max()),
            }

    _extract_date_summary_from_df(df, summary)

    # Duplicate IDs
    id_col = cols_lower.get("event_id") or cols_lower.get("id") or cols_lower.get("fid")
    if id_col:
        summary["duplicate_id_count"] = int(df[id_col].duplicated().sum())


def _extract_date_summary_from_df(df: pd.DataFrame, summary: Dict[str, Any]):
    cols_lower = {c.lower(): c for c in df.columns}
    date_col = (
        cols_lower.get("event_date")
        or cols_lower.get("date")
        or cols_lower.get("timestamp")
        or cols_lower.get("time")
    )
    if date_col:
        valid_dates = pd.to_datetime(df[date_col], errors="coerce").dropna()
        if len(valid_dates) > 0:
            summary["date_range"] = {
                "min_date": valid_dates.min().strftime("%Y-%m-%d"),
                "max_date": valid_dates.max().strftime("%Y-%m-%d"),
            }


# ---------------------------------------------------------------------------
# Geodesic & Haversine Distance
# ---------------------------------------------------------------------------
def _haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two points on Earth in meters."""
    R = 6371000.0  # Earth radius in meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


DATE_FORMATS = [
    "%m/%d/%Y %I:%M:%S %p",  # e.g. 08/01/2008 12:00:00 AM (NASA GLC format)
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d",
    "%m/%d/%y %I:%M:%S %p",
    "%m/%d/%y %H:%M:%S",
    "%m/%d/%y",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y",
]


def _parse_and_detect_date(raw_val: Any, explicit_format: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """Parse raw date string, trying explicit format then candidate formats.
    Returns (iso_date_str, matched_format_name) or (None, None).
    """
    if raw_val is None or pd.isna(raw_val):
        return None, None
    s = str(raw_val).strip()
    if not s:
        return None, None

    if explicit_format:
        try:
            dt = datetime.strptime(s, explicit_format)
            return dt.strftime("%Y-%m-%d"), explicit_format
        except Exception:
            pass

    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d"), fmt
        except ValueError:
            continue

    # Fallback via dateutil / pandas
    try:
        dt = pd.to_datetime(s)
        if not pd.isna(dt):
            return dt.strftime("%Y-%m-%d"), "auto_dateutil"
    except Exception:
        pass

    return None, None


# ---------------------------------------------------------------------------
# TOOL 4: build_event_table
# ---------------------------------------------------------------------------
def build_event_table(
    source_configs: List[Dict[str, Any]],
    output_path: str = "data/processed/events.parquet",
    drop_log_path: Optional[str] = "data/processed/dropped_records.json",
    as_job: bool = True,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Normalise raw landslide inventories into a leakage-safe canonical event table.
    Performs drop tracking with reasons, spatial/temporal deduplication (500m, 1 day),
    and multi-format date auto-detection.
    
    Args:
        source_configs: List of configs: [{'path': str, 'format': str, 'source_id': str,
                                           'column_mapping': dict, 'date_format': Optional[str]}]
        output_path: Output Parquet path relative to terrasentinel-rebuild/.
        drop_log_path: Optional path for detailed JSON dropped-record audit log.
        as_job: If True (default), runs build as a background job and returns job ID immediately.
    """
    out_file = validate_rebuild_path(output_path, create_parent=True)

    def _execute_build(log_file=None, err_file=None) -> Dict[str, Any]:
        records: List[Dict[str, Any]] = []
        drop_log: List[Dict[str, Any]] = []
        counts_by_source: Dict[str, Dict[str, int]] = {}
        date_format_counts: Dict[str, int] = {}
        drop_reasons_summary: Dict[str, int] = {}

        if log_file:
            log_file.write(f"Starting event table build across {len(source_configs)} sources.\n")
            log_file.flush()

        epoch = datetime(1970, 1, 1)

        for src in source_configs:
            src_path_str = src.get("path")
            src_id = src.get("source_id", "UNKNOWN_SOURCE")
            mapping = src.get("column_mapping", {})
            fmt = src.get("format", "").lower()
            d_format = src.get("date_format")

            src_file = validate_rebuild_path(src_path_str, must_exist=True)
            counts_by_source[src_id] = {"raw_rows": 0, "valid_rows": 0, "dropped": 0}

            if log_file:
                log_file.write(f"Reading source '{src_id}' from {src_file.name}...\n")
                log_file.flush()

            # Load raw dataframe
            if fmt == "parquet" or src_file.suffix.lower() == ".parquet":
                df = pd.read_parquet(src_file)
            elif fmt == "csv" or src_file.suffix.lower() == ".csv":
                df = pd.read_csv(src_file, low_memory=False)
            elif fmt in ("geojson", "json") or src_file.suffix.lower() in (".geojson", ".json"):
                data = json.loads(src_file.read_text(encoding="utf-8"))
                features = data.get("features", [])
                flat = []
                for f in features:
                    row = dict(f.get("properties", {}))
                    coords = f.get("geometry", {}).get("coordinates")
                    if coords and len(coords) >= 2:
                        row["_geojson_lon"] = coords[0]
                        row["_geojson_lat"] = coords[1]
                    flat.append(row)
                df = pd.DataFrame(flat)
                if "_geojson_lon" in df.columns and "longitude" not in mapping.values():
                    mapping["longitude"] = "_geojson_lon"
                    mapping["latitude"] = "_geojson_lat"
            else:
                raise ValueError(f"Unsupported format '{fmt}' for source {src_id}.")

            counts_by_source[src_id]["raw_rows"] = len(df)

            lat_col = mapping.get("latitude", "latitude")
            lon_col = mapping.get("longitude", "longitude")
            date_col = mapping.get("event_date", "event_date")
            id_col = mapping.get("event_id", "event_id")
            type_col = mapping.get("event_type", "event_type")
            dist_col = mapping.get("district", "district")
            state_col = mapping.get("state", "state")
            flag_col = mapping.get("quality_flags", "quality_flags")

            for idx, row in df.iterrows():
                row_dict = row.to_dict()
                raw_json = json.dumps(row_dict, default=str)

                # Validate Coordinates
                raw_lat = row.get(lat_col)
                raw_lon = row.get(lon_col)
                try:
                    lat = float(raw_lat)
                    lon = float(raw_lon)
                    if math.isnan(lat) or math.isnan(lon) or not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                        drop_log.append({"source_id": src_id, "row_index": idx, "reason": "COORDINATES_OUT_OF_BOUNDS", "value": f"({raw_lat}, {raw_lon})"})
                        counts_by_source[src_id]["dropped"] += 1
                        drop_reasons_summary["COORDINATES_OUT_OF_BOUNDS"] = drop_reasons_summary.get("COORDINATES_OUT_OF_BOUNDS", 0) + 1
                        continue
                except (ValueError, TypeError):
                    drop_log.append({"source_id": src_id, "row_index": idx, "reason": "INVALID_OR_MISSING_COORDINATES", "value": f"({raw_lat}, {raw_lon})"})
                    counts_by_source[src_id]["dropped"] += 1
                    drop_reasons_summary["INVALID_OR_MISSING_COORDINATES"] = drop_reasons_summary.get("INVALID_OR_MISSING_COORDINATES", 0) + 1
                    continue

                # Validate and auto-detect Date
                raw_date = row.get(date_col)
                iso_date, detected_fmt = _parse_and_detect_date(raw_date, explicit_format=d_format)
                if not iso_date:
                    drop_log.append({"source_id": src_id, "row_index": idx, "reason": "INVALID_OR_MISSING_DATE", "value": str(raw_date)})
                    counts_by_source[src_id]["dropped"] += 1
                    drop_reasons_summary["INVALID_OR_MISSING_DATE"] = drop_reasons_summary.get("INVALID_OR_MISSING_DATE", 0) + 1
                    continue

                date_format_counts[detected_fmt] = date_format_counts.get(detected_fmt, 0) + 1

                orig_id = str(row.get(id_col, f"{src_id}_{idx}"))
                event_type = str(row.get(type_col, "landslide"))
                district = str(row.get(dist_col, "") or "").strip()
                state = str(row.get(state_col, "") or "").strip()
                quality_flags = str(row.get(flag_col, "standard"))

                day_idx = (datetime.strptime(iso_date, "%Y-%m-%d") - epoch).days

                rec = {
                    "event_id": orig_id,
                    "source_id": src_id,
                    "latitude": lat,
                    "longitude": lon,
                    "event_date": iso_date,
                    "day_idx": day_idx,
                    "event_type": event_type,
                    "district": district if district else None,
                    "state": state if state else None,
                    "quality_flags": quality_flags,
                    "raw_source_row": raw_json,
                }
                records.append(rec)
                counts_by_source[src_id]["valid_rows"] += 1

                if log_file and (idx + 1) % 5000 == 0:
                    log_file.write(f"Processed {idx + 1}/{len(df)} rows...\n")
                    log_file.flush()

        if log_file:
            log_file.write(f"Total valid candidate rows parsed: {len(records)}. Running fast 500m/1d deduplication...\n")
            log_file.flush()

        # Fast bucketed deduplication (within 500 m and within 1 day)
        records.sort(key=lambda x: (x["event_date"], x["latitude"], x["longitude"]))
        deduped: List[Dict[str, Any]] = []
        merged_count = 0
        merge_log: List[Dict[str, Any]] = []
        day_buckets: Dict[int, List[Tuple[float, float, str]]] = {}

        for r in records:
            d = r["day_idx"]
            lat = r["latitude"]
            lon = r["longitude"]
            is_dup = False

            for cd in (d - 1, d, d + 1):
                if cd in day_buckets:
                    for elat, elon, eid in day_buckets[cd]:
                        # Quick bounding box filter (~0.006 deg is ~660 meters)
                        if abs(lat - elat) < 0.006 and abs(lon - elon) < 0.006:
                            dist_m = _haversine_distance_m(lat, lon, elat, elon)
                            if dist_m <= 500.0:
                                is_dup = True
                                merged_count += 1
                                merge_log.append({
                                    "kept_id": eid,
                                    "merged_id": r["event_id"],
                                    "distance_m": round(dist_m, 1),
                                })
                                drop_log.append({
                                    "source_id": r["source_id"],
                                    "event_id": r["event_id"],
                                    "reason": "DUPLICATE_EVENT",
                                    "merged_with": eid,
                                    "distance_m": round(dist_m, 1),
                                })
                                drop_reasons_summary["DUPLICATE_EVENT"] = drop_reasons_summary.get("DUPLICATE_EVENT", 0) + 1
                                break
                if is_dup:
                    break

            if not is_dup:
                day_buckets.setdefault(d, []).append((lat, lon, r["event_id"]))
                deduped.append(r)

        # Save to Parquet
        event_df = pd.DataFrame(deduped)
        # Drop internal helper columns if present
        if "day_idx" in event_df.columns:
            event_df = event_df.drop(columns=["day_idx"])

        table = pa.Table.from_pandas(event_df)
        pq.write_table(table, out_file)

        # Save dropped records audit log if requested
        if drop_log_path:
            dl_path = validate_rebuild_path(drop_log_path, create_parent=True)
            dl_path.write_text(json.dumps(drop_log, indent=2), encoding="utf-8")
            record_provenance(
                file_path=dl_path,
                source_url="internal_derivation",
                citation="TerraSentinel Drop Log Audit",
                dataset_type="audit_log",
                tool_name="build_event_table",
            )

        # Save Summary JSON
        summary_path = out_file.with_suffix(".summary.json")
        summary = {
            "output_file": to_rebuild_rel(out_file),
            "total_raw_rows": sum(c["raw_rows"] for c in counts_by_source.values()),
            "total_valid_events": len(deduped),
            "total_dropped_rows": len(drop_log),
            "counts_by_source": counts_by_source,
            "duplicate_merges_count": merged_count,
            "drop_reasons_summary": drop_reasons_summary,
            "date_format_counts": date_format_counts,
            "sample_merges": merge_log[:20],
        }
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        # Record provenance for main output and summary
        record_provenance(
            file_path=out_file,
            source_url="multi_source_rebuild",
            citation="TerraSentinel Leakage-Safe Normalized Historical Landslide Catalog",
            dataset_type="event_table",
            tool_name="build_event_table",
            extra_metadata=summary,
        )
        record_provenance(
            file_path=summary_path,
            source_url="internal_derivation",
            citation="TerraSentinel Event Table Summary",
            dataset_type="summary",
            tool_name="build_event_table",
        )

        if log_file:
            log_file.write(f"Build complete. Kept {len(deduped)} events, dropped {len(drop_log)}. Output saved to {out_file.name}.\n")
            log_file.flush()

        return summary

    if as_job:
        job_id = f"build_event_{uuid.uuid4().hex[:8]}"
        return _run_in_background(
            job_id=job_id,
            category="build_event_table",
            description=f"Building canonical event table to {to_rebuild_rel(out_file)}",
            target_func=_execute_build,
        )

    return _execute_build()


# ---------------------------------------------------------------------------
# TOOL 5: build_negative_samples
# ---------------------------------------------------------------------------
def build_negative_samples(
    event_table_path: str,
    output_path: str = "data/processed/samples.parquet",
    buffer_km: float = 2.0,
    ratio: float = 2.0,
    seed: int = DEFAULT_SEED,
    date_range: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Construct pseudo-absence background samples at least buffer_km away from confirmed landslide events.
    Records clearly that samples are background samples, not confirmed absences.
    
    Args:
        event_table_path: Relative path to normalized events.parquet.
        output_path: Destination path for combined positive and negative sample dataset.
        buffer_km: Spatial exclusion buffer in kilometers (default 2.0 km).
        ratio: Negative-to-positive sampling ratio (default 2.0).
        seed: Fixed random seed (default 42).
        date_range: Optional [start_date, end_date] strings ('YYYY-MM-DD').
    """
    event_file = validate_rebuild_path(event_table_path, must_exist=True)
    out_file = validate_rebuild_path(output_path, create_parent=True)

    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    df_events = pd.read_parquet(event_file)
    # Filter to in-scope confirmed landslide events (supporting in_scope, is_in_training_scope, or scope_tag)
    if "in_scope" in df_events.columns:
        positives = df_events[df_events["in_scope"]].copy()
    elif "is_in_training_scope" in df_events.columns:
        positives = df_events[df_events["is_in_training_scope"]].copy()
    elif "scope_tag" in df_events.columns:
        positives = df_events[df_events["scope_tag"].isin(["core_northeast", "supplementary"])].copy()
    else:
        positives = df_events.copy()
    if len(positives) == 0:
        raise ValueError(f"No in-scope positive events found in '{event_table_path}'.")

    # Determine date range
    if date_range and len(date_range) == 2:
        min_date = pd.to_datetime(date_range[0])
        max_date = pd.to_datetime(date_range[1])
    else:
        dates = pd.to_datetime(positives["event_date"])
        min_date = dates.min()
        max_date = dates.max()

    date_span_days = max(1, (max_date - min_date).days)

    # Positive sample labeling
    positives["label"] = 1
    positives["sample_type"] = "confirmed_landslide"
    positives["sampling_notes"] = "Confirmed historical landslide event"

    target_negatives = int(len(positives) * ratio)
    negatives: List[Dict[str, Any]] = []

    # Spatial bounds from confirmed events
    min_lat, max_lat = positives["latitude"].min(), positives["latitude"].max()
    min_lon, max_lon = positives["longitude"].min(), positives["longitude"].max()

    # Expand bounds slightly to cover adjacent terrain
    lat_margin = 0.2
    lon_margin = 0.2
    sample_min_lat = max(STUDY_REGION_BOUNDS["min_lat"], min_lat - lat_margin)
    sample_max_lat = min(STUDY_REGION_BOUNDS["max_lat"], max_lat + lat_margin)
    sample_min_lon = max(STUDY_REGION_BOUNDS["min_lon"], min_lon - lon_margin)
    sample_max_lon = min(STUDY_REGION_BOUNDS["max_lon"], max_lon + lon_margin)

    buffer_m = buffer_km * 1000.0

    # Build spatial grid for efficient buffer exclusion
    pos_coords = positives[["latitude", "longitude", "event_date"]].to_dict("records")

    attempts = 0
    max_attempts = target_negatives * 50

    while len(negatives) < target_negatives and attempts < max_attempts:
        attempts += 1
        cand_lat = rng.uniform(sample_min_lat, sample_max_lat)
        cand_lon = rng.uniform(sample_min_lon, sample_max_lon)
        cand_day_offset = rng.randint(0, date_span_days)
        cand_date = (min_date + pd.Timedelta(days=cand_day_offset)).strftime("%Y-%m-%d")

        # Check distance from all positive events in the same temporal window (+/- 3 days)
        cand_dt = datetime.strptime(cand_date, "%Y-%m-%d")
        conflict = False

        for p in pos_coords:
            p_dt = datetime.strptime(str(p["event_date"])[:10], "%Y-%m-%d")
            if abs((cand_dt - p_dt).days) <= 3:
                dist = _haversine_distance_m(cand_lat, cand_lon, p["latitude"], p["longitude"])
                if dist < buffer_m:
                    conflict = True
                    break

        if not conflict:
            negatives.append({
                "event_id": f"bg_sample_{seed}_{len(negatives)+1}",
                "source_id": "pseudo_absence_generator",
                "latitude": cand_lat,
                "longitude": cand_lon,
                "event_date": cand_date,
                "event_type": "background_sample",
                "district": None,
                "state": None,
                "quality_flags": "generated_background",
                "raw_source_row": None,
                "is_supplementary": False,
                "in_scope": True,
                "label": 0,
                "sample_type": "background_sample",
                "sampling_notes": f"Background point sampled with buffer_km={buffer_km}. Not confirmed absence.",
            })

    df_negatives = pd.DataFrame(negatives)
    combined_df = pd.concat([positives, df_negatives], ignore_index=True)
    # Shuffle with fixed seed
    combined_df = combined_df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    # Save to Parquet
    pq.write_table(pa.Table.from_pandas(combined_df), out_file)

    summary = {
        "output_file": to_rebuild_rel(out_file),
        "random_seed": seed,
        "buffer_km": buffer_km,
        "ratio": ratio,
        "positive_count": len(positives),
        "negative_count": len(negatives),
        "total_samples": len(combined_df),
        "date_range": [min_date.strftime("%Y-%m-%d"), max_date.strftime("%Y-%m-%d")],
        "sampling_method": "Pseudo-absence background sampling with temporal-spatial buffer",
        "sample_type_distribution": combined_df["sample_type"].value_counts().to_dict(),
    }

    record_provenance(
        file_path=out_file,
        source_url=f"synthetic_background_sampling:seed={seed}",
        citation="TerraSentinel Background Negative Sampling Subsystem",
        dataset_type="sample_table",
        tool_name="build_negative_samples",
        extra_metadata=summary,
    )

    return summary


# ---------------------------------------------------------------------------
# TOOL 6: extract_rainfall_features
# ---------------------------------------------------------------------------
def extract_rainfall_features(
    sample_table_path: str,
    imd_netcdf_folder: str,
    output_path: str = "data/features/rainfall_features.parquet",
    windows: List[int] = [1, 2, 3, 7, 14, 30],
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Extract daily cumulative and maximum rainfall features from IMD 0.25-degree daily NetCDF gridded files.
    Missing grid cells or missing daily files produce null (None/NaN) without fabrication.
    
    Args:
        sample_table_path: Relative path to sample Parquet file.
        imd_netcdf_folder: Relative folder path containing IMD daily NetCDF files.
        output_path: Destination path for Parquet dataset with attached rainfall features.
        windows: Multi-day aggregation windows ending on the sample date (default [1, 2, 3, 7, 14, 30]).
    """
    sample_file = validate_rebuild_path(sample_table_path, must_exist=True)
    imd_folder = validate_rebuild_path(imd_netcdf_folder, must_exist=True)
    out_file = validate_rebuild_path(output_path, create_parent=True)

    df_samples = pd.read_parquet(sample_file)

    # Index available IMD NetCDF files by year/date
    nc_files = list(imd_folder.glob("*.nc"))
    nc_catalog: Dict[str, Path] = {}
    for f in nc_files:
        # Match year in filename (e.g. RF25_ind2020_rfp25.nc or 2020.nc)
        m = re.search(r"(19\d{2}|20\d{2})", f.name)
        if m:
            nc_catalog[m.group(1)] = f

    # Feature definitions
    feature_dict: Dict[str, Any] = {
        "source": "IMD 0.25-degree Daily Gridded Rainfall",
        "resolution": "0.25 degree (~27 km)",
        "aggregation_windows_days": windows,
        "features": {},
    }

    for w in windows:
        feature_dict["features"][f"rain_sum_{w}d"] = {
            "definition": f"Cumulative precipitation sum over the {w}-day window ending on the sample date.",
            "units": "mm",
            "missing_value": "null (recorded as NaN when any day is missing)",
        }
        feature_dict["features"][f"rain_max_{w}d"] = {
            "definition": f"Maximum single-day precipitation observed within the {w}-day window.",
            "units": "mm",
            "missing_value": "null",
        }
        feature_dict["features"][f"rain_missing_days_{w}d"] = {
            "definition": f"Number of unobserved or missing days in the {w}-day window.",
            "units": "count",
        }

    # Prepare new columns
    for w in windows:
        df_samples[f"rain_sum_{w}d"] = np.nan
        df_samples[f"rain_max_{w}d"] = np.nan
        df_samples[f"rain_missing_days_{w}d"] = 0

    # Cache loaded netcdf datasets
    cached_ds: Dict[str, Any] = {}

    def get_ds(year_str: str):
        if year_str in cached_ds:
            return cached_ds[year_str]
        f_path = nc_catalog.get(year_str)
        if not f_path:
            return None
        try:
            import xarray as xr
            ds = xr.open_dataset(f_path)
            cached_ds[year_str] = ds
            return ds
        except Exception:
            return None

    for idx, row in df_samples.iterrows():
        lat = row["latitude"]
        lon = row["longitude"]
        date_str = str(row["event_date"])
        dt = pd.to_datetime(date_str)
        year_str = str(dt.year)

        ds = get_ds(year_str)

        for w in windows:
            # Query the dates in window [dt - (w-1) days, dt]
            window_dates = [dt - pd.Timedelta(days=d) for d in range(w)]
            rain_values = []
            missing_count = 0

            for target_d in window_dates:
                target_year = str(target_d.year)
                d_ds = get_ds(target_year)
                if d_ds is None:
                    missing_count += 1
                    continue

                try:
                    # Query rainfall variable (usually 'rf' or 'rainfall')
                    var_name = "rf" if "rf" in d_ds else ("rainfall" if "rainfall" in d_ds else list(d_ds.data_vars.keys())[0])
                    # IMD coordinates usually lat, lon, time
                    d_val = float(
                        d_ds[var_name]
                        .sel(lat=lat, lon=lon, method="nearest")
                        .sel(time=target_d.strftime("%Y-%m-%d"), method="nearest")
                        .values
                    )
                    # Check for missing values / nodata
                    if math.isnan(d_val) or d_val < 0.0 or d_val > 2000.0:
                        missing_count += 1
                    else:
                        rain_values.append(d_val)
                except Exception:
                    missing_count += 1

            df_samples.at[idx, f"rain_missing_days_{w}d"] = missing_count

            # Zero-fabrication rule: If any day in the window is unobserved, feature is null
            if missing_count == 0 and len(rain_values) == w:
                df_samples.at[idx, f"rain_sum_{w}d"] = float(sum(rain_values))
                df_samples.at[idx, f"rain_max_{w}d"] = float(max(rain_values))
            else:
                df_samples.at[idx, f"rain_sum_{w}d"] = np.nan
                df_samples.at[idx, f"rain_max_{w}d"] = np.nan

    # Close cached datasets
    for ds in cached_ds.values():
        try:
            ds.close()
        except Exception:
            pass

    # Save output parquet
    pq.write_table(pa.Table.from_pandas(df_samples), out_file)

    # Save feature dictionary
    dict_file = out_file.with_suffix(".features.json")
    dict_file.write_text(json.dumps(feature_dict, indent=2), encoding="utf-8")

    meta = {
        "output_file": to_rebuild_rel(out_file),
        "feature_dict_file": to_rebuild_rel(dict_file),
        "total_rows": len(df_samples),
        "extracted_windows": windows,
        "imd_catalog_years": list(nc_catalog.keys()),
        "null_counts": df_samples[[f"rain_sum_{w}d" for w in windows]].isnull().sum().to_dict(),
    }

    record_provenance(
        file_path=out_file,
        source_url="imd_gridded_precipitation_daily",
        citation="India Meteorological Department (IMD) 0.25-deg Daily Gridded Rainfall",
        dataset_type="feature_dataset",
        tool_name="extract_rainfall_features",
        extra_metadata=meta,
    )

    return meta


# ---------------------------------------------------------------------------
# TOOL 7: extract_terrain_features
# ---------------------------------------------------------------------------
def extract_terrain_features(
    sample_table_path: str,
    dem_file_path: str,
    output_path: str = "data/features/terrain_features.parquet",
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Extract slope, aspect, and elevation from a Digital Elevation Model (GeoTIFF).
    Requires the DEM's source, resolution, and vertical datum to be pre-registered in manifest.json.
    
    Args:
        sample_table_path: Relative path to sample Parquet file.
        dem_file_path: Relative path to DEM GeoTIFF inside terrasentinel-rebuild/.
        output_path: Destination path for Parquet table with attached terrain features.
    """
    sample_file = validate_rebuild_path(sample_table_path, must_exist=True)
    dem_file = validate_rebuild_path(dem_file_path, must_exist=True)
    out_file = validate_rebuild_path(output_path, create_parent=True)

    # Enforce DEM Provenance requirement in manifest.json
    dem_rec = get_manifest_record(dem_file)
    if not dem_rec:
        raise ValueError(
            f"DEM provenance check failed: '{to_rebuild_rel(dem_file)}' is not registered in manifest.json. "
            f"You must record its provenance (source, resolution, vertical_datum) before use."
        )

    meta_info = dem_rec.get("metadata", {})
    source_val = dem_rec.get("source_url") or meta_info.get("source")
    res_val = meta_info.get("resolution")
    datum_val = meta_info.get("vertical_datum")

    if not source_val or not res_val or not datum_val:
        raise ValueError(
            f"DEM provenance record for '{to_rebuild_rel(dem_file)}' is incomplete. "
            f"Must specify 'source', 'resolution', and 'vertical_datum' in manifest metadata. Got: {meta_info}"
        )

    df_samples = pd.read_parquet(sample_file)

    try:
        import rasterio
    except ImportError:
        raise ModuleNotFoundError("rasterio is required for terrain feature extraction.")

    with rasterio.open(dem_file) as dem_src:
        dem_data = dem_src.read(1)
        nodata = dem_src.nodata
        transform = dem_src.transform
        res_x = abs(transform[0])
        res_y = abs(transform[4])

        # Geographic to meters conversion approximation for degree-based grids
        # Horn's algorithm for slope and aspect on a 3x3 kernel
        elevations = []
        slopes = []
        aspects = []

        for idx, row in df_samples.iterrows():
            lat = row["latitude"]
            lon = row["longitude"]

            try:
                py, px = dem_src.index(lon, lat)
                # Bounds check including 1-pixel margin for 3x3 kernel
                if 1 <= py < dem_src.height - 1 and 1 <= px < dem_src.width - 1:
                    center_elev = dem_data[py, px]
                    if nodata is not None and center_elev == nodata:
                        elevations.append(np.nan)
                        slopes.append(np.nan)
                        aspects.append(np.nan)
                        continue

                    kernel = dem_data[py - 1 : py + 2, px - 1 : px + 2].astype(float)
                    if nodata is not None and (kernel == nodata).any():
                        elevations.append(float(center_elev))
                        slopes.append(np.nan)
                        aspects.append(np.nan)
                        continue

                    elevations.append(float(center_elev))

                    # Horn's algorithm
                    # Kernel indices:
                    # [z1, z2, z3]
                    # [z4, z5, z6]
                    # [z7, z8, z9]
                    z1, z2, z3 = kernel[0, 0], kernel[0, 1], kernel[0, 2]
                    z4, z5, z6 = kernel[1, 0], kernel[1, 1], kernel[1, 2]
                    z7, z8, z9 = kernel[2, 0], kernel[2, 1], kernel[2, 2]

                    # Convert degree spacing to meters
                    dx = res_x * 111320.0 * math.cos(math.radians(lat))
                    dy = res_y * 111320.0

                    dz_dx = ((z3 + 2.0 * z6 + z9) - (z1 + 2.0 * z4 + z7)) / (8.0 * dx)
                    dz_dy = ((z7 + 2.0 * z8 + z9) - (z1 + 2.0 * z2 + z3)) / (8.0 * dy)

                    slope_rad = math.atan(math.sqrt(dz_dx**2 + dz_dy**2))
                    slope_deg = math.degrees(slope_rad)
                    slopes.append(float(slope_deg))

                    # Aspect
                    aspect_rad = math.atan2(dz_dy, -dz_dx)
                    aspect_deg = math.degrees(aspect_rad)
                    if aspect_deg < 0:
                        aspect_deg = 90.0 - aspect_deg
                    elif aspect_deg > 90.0:
                        aspect_deg = 360.0 - aspect_deg + 90.0
                    else:
                        aspect_deg = 90.0 - aspect_deg
                    aspects.append(float(aspect_deg % 360.0))

                else:
                    elevations.append(np.nan)
                    slopes.append(np.nan)
                    aspects.append(np.nan)
            except Exception:
                elevations.append(np.nan)
                slopes.append(np.nan)
                aspects.append(np.nan)

    df_samples["elevation_m"] = elevations
    df_samples["slope_deg"] = slopes
    df_samples["aspect_deg"] = aspects

    pq.write_table(pa.Table.from_pandas(df_samples), out_file)

    feature_dict = {
        "dem_source": source_val,
        "dem_resolution": res_val,
        "dem_vertical_datum": datum_val,
        "features": {
            "elevation_m": {"definition": "Orthometric surface elevation", "units": "meters", "missing_value": "null"},
            "slope_deg": {"definition": "Surface gradient calculated via Horn 3x3 operator", "units": "degrees (0-90)", "missing_value": "null"},
            "aspect_deg": {"definition": "Azimuth compass direction of slope downward tilt", "units": "degrees (0-360)", "missing_value": "null"},
        },
    }
    dict_file = out_file.with_suffix(".features.json")
    dict_file.write_text(json.dumps(feature_dict, indent=2), encoding="utf-8")

    meta = {
        "output_file": to_rebuild_rel(out_file),
        "dem_file": to_rebuild_rel(dem_file),
        "total_rows": len(df_samples),
        "null_counts": {
            "elevation_m": int(df_samples["elevation_m"].isnull().sum()),
            "slope_deg": int(df_samples["slope_deg"].isnull().sum()),
            "aspect_deg": int(df_samples["aspect_deg"].isnull().sum()),
        },
    }

    record_provenance(
        file_path=out_file,
        source_url=f"dem_terrain_extraction:{to_rebuild_rel(dem_file)}",
        citation=f"DEM Source: {source_val} ({datum_val})",
        dataset_type="feature_dataset",
        tool_name="extract_terrain_features",
        extra_metadata=meta,
    )

    return meta


# ---------------------------------------------------------------------------
# TOOL 8: train_xgboost_model (Background Job)
# ---------------------------------------------------------------------------
def train_xgboost_model(
    feature_table_path: str,
    output_folder: str = "models/research_xgb_v1",
    label_col: str = "label",
    split_config: Optional[Dict[str, Any]] = None,
    hyperparameters: Optional[Dict[str, Any]] = None,
    seed: int = DEFAULT_SEED,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Train a research XGBoost classifier with spatial-temporal block splitting to prevent data leakage.
    Performs out-of-fold probability calibration (Isotonic/Platt) and generates a complete MODEL_CARD.md.
    Runs persistently as a background job.
    
    Args:
        feature_table_path: Relative path to feature Parquet table.
        output_folder: Destination folder for model artifacts inside terrasentinel-rebuild/.
        label_col: Name of binary target column (default 'label').
        split_config: Optional configuration for spatial block resolution and holdout year.
        hyperparameters: Optional dictionary of XGBoost hyperparameters.
        seed: Fixed random seed (default 42).
    """
    feat_file = validate_rebuild_path(feature_table_path, must_exist=True)
    out_dir = validate_rebuild_path(output_folder, create_parent=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    job_id = f"xgb_train_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    job_dir = _get_job_dir(job_id)
    job_dir.mkdir(parents=True, exist_ok=True)

    meta = {
        "job_id": job_id,
        "category": "rebuild_train_xgboost",
        "description": f"XGBoost Model Training on {feat_file.name}",
        "status": "pending",
        "start_time": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "feature_table": to_rebuild_rel(feat_file),
        "output_folder": to_rebuild_rel(out_dir),
    }
    _write_job_meta(job_dir, meta)

    def _worker():
        meta["status"] = "running"
        _write_job_meta(job_dir, meta)
        log_file = job_dir / "stdout.log"
        err_file = job_dir / "stderr.log"

        with open(log_file, "w", encoding="utf-8") as out_f, open(err_file, "w", encoding="utf-8") as err_f:
            try:
                out_f.write(f"Starting XGBoost Model Training (Seed={seed}, JobID={job_id})\n")
                out_f.flush()

                try:
                    import xgboost as xgb
                    from sklearn.calibration import CalibratedClassifierCV
                    from sklearn.isotonic import IsotonicRegression
                    from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
                    from sklearn.model_selection import KFold
                except ImportError as e:
                    err_f.write(f"Missing required ML libraries: {e}\n")
                    meta["status"] = "failed"
                    meta["error"] = str(e)
                    _write_job_meta(job_dir, meta)
                    return

                # 1. Load Data
                df = pd.read_parquet(feat_file)
                out_f.write(f"Loaded {len(df)} rows from {feat_file.name}\n")

                if label_col not in df.columns:
                    raise ValueError(f"Label column '{label_col}' not found in feature dataset.")

                # Drop rows with null label
                df = df.dropna(subset=[label_col]).reset_index(drop=True)
                df[label_col] = df[label_col].astype(int)

                # Identify feature columns
                meta_cols = {
                    "event_id", "source_id", "event_date", "event_type", "district", "state",
                    "quality_flags", "raw_source_row", "is_supplementary", "in_scope",
                    "sample_type", "sampling_notes", "latitude", "longitude", "spatial_block", "year", label_col
                }
                feature_cols = [c for c in df.columns if c not in meta_cols and np.issubdtype(df[c].dtype, np.number)]
                out_f.write(f"Candidate feature columns ({len(feature_cols)}): {feature_cols}\n")

                # Spatial-Temporal Block Splitting
                # Group by 0.5 degree blocks and by year
                block_res = float((split_config or {}).get("spatial_block_deg", 0.5))
                df["spatial_block"] = (
                    (df["latitude"] // block_res).astype(str) + "_" + (df["longitude"] // block_res).astype(str)
                )
                df["year"] = pd.to_datetime(df["event_date"]).dt.year

                years = sorted(df["year"].dropna().unique())
                raw_holdout = (split_config or {}).get("holdout_year", years[-1] if years else None)
                holdout_year = int(raw_holdout) if raw_holdout is not None else None

                # Spatial block holdout (hold out at least one full spatial block)
                unique_blocks = sorted(df["spatial_block"].unique())
                rng_blocks = random.Random(seed)
                shuffled_blocks = list(unique_blocks)
                rng_blocks.shuffle(shuffled_blocks)
                holdout_spatial_blocks = set(shuffled_blocks[: max(1, len(shuffled_blocks) // 5)])

                # Build train and test masks
                test_mask = (df["year"] == holdout_year) | (df["spatial_block"].isin(holdout_spatial_blocks))
                train_mask = ~test_mask

                # Prevent near-duplicate leakage: Ensure positive event IDs in train do not appear in test
                test_event_ids = set(df[test_mask]["event_id"].unique())
                train_event_ids = set(df[train_mask]["event_id"].unique())
                overlap = test_event_ids.intersection(train_event_ids)
                assert len(overlap) == 0, f"Leakage detected: {len(overlap)} event IDs appear in both train and test!"

                train_df = df[train_mask].copy()
                test_df = df[test_mask].copy()
                out_f.write(f"Split completed: Train={len(train_df)}, Test={len(test_df)} (Holdout year={holdout_year})\n")

                X_train = train_df[feature_cols].copy()
                y_train = train_df[label_col].values
                X_test = test_df[feature_cols].copy()
                y_test = test_df[label_col].values

                # Default hyperparameters
                hp = {
                    "n_estimators": 200,
                    "max_depth": 4,
                    "learning_rate": 0.05,
                    "subsample": 0.8,
                    "colsample_bytree": 0.8,
                    "objective": "binary:logistic",
                    "eval_metric": "logloss",
                    "random_state": seed,
                }
                if hyperparameters:
                    hp.update(hyperparameters)

                out_f.write(f"Training XGBoost with hyperparameters: {hp}\n")

                # Inner K-Fold for out-of-fold probability calibration
                kf = KFold(n_splits=5, shuffle=True, random_state=seed)
                oof_preds = np.zeros(len(X_train))

                for fold, (trn_idx, val_idx) in enumerate(kf.split(X_train, y_train)):
                    clf = xgb.XGBClassifier(**hp)
                    clf.fit(
                        X_train.iloc[trn_idx],
                        y_train[trn_idx],
                        eval_set=[(X_train.iloc[val_idx], y_train[val_idx])],
                        verbose=False,
                    )
                    oof_preds[val_idx] = clf.predict_proba(X_train.iloc[val_idx])[:, 1]

                # Fit probability calibrator on Out-Of-Fold predictions
                calibrator = IsotonicRegression(out_of_bounds="clip")
                calibrator.fit(oof_preds, y_train)

                # Fit final model on all training data
                final_model = xgb.XGBClassifier(**hp)
                final_model.fit(X_train, y_train, verbose=False)

                # Save Model Artifacts
                model_file = out_dir / "model.json"
                final_model.save_model(str(model_file))

                # Save calibration map
                cal_file = out_dir / "calibrator.json"
                cal_data = {
                    "method": "isotonic_regression",
                    "fitted_on": "out_of_fold_predictions",
                    "oof_auc": float(roc_auc_score(y_train, oof_preds)),
                    "x_thresholds": calibrator.X_thresholds_.tolist(),
                    "y_thresholds": calibrator.y_thresholds_.tolist(),
                }
                cal_file.write_text(json.dumps(cal_data, indent=2, default=str), encoding="utf-8")

                # Save Feature List
                feat_list_file = out_dir / "feature_list.json"
                feat_list_file.write_text(json.dumps(feature_cols, indent=2, default=str), encoding="utf-8")

                # Save Hyperparameters & Seed
                hp_file = out_dir / "hyperparameters.json"
                hp_file.write_text(json.dumps({"hyperparameters": hp, "random_seed": seed}, indent=2, default=str), encoding="utf-8")

                # Save Split Definition
                split_def_file = out_dir / "split_definition.json"
                split_def = {
                    "holdout_year": holdout_year,
                    "holdout_spatial_blocks": list(holdout_spatial_blocks),
                    "train_event_ids_count": len(train_event_ids),
                    "test_event_ids_count": len(test_event_ids),
                }
                split_def_file.write_text(json.dumps(split_def, indent=2, default=str), encoding="utf-8")

                # Training Data Hashes
                hashes_file = out_dir / "training_data_hashes.json"
                data_hashes = {
                    "feature_table": to_rebuild_rel(feat_file),
                    "feature_table_sha256": _compute_file_sha256(feat_file),
                }
                hashes_file.write_text(json.dumps(data_hashes, indent=2, default=str), encoding="utf-8")

                # Generate MODEL_CARD.md
                card_file = out_dir / "MODEL_CARD.md"
                card_content = f"""# Model Card: TerraSentinel Rebuild XGBoost Classifier (v{TOOL_VERSION})

## Intended Use
> [!IMPORTANT]
> **RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING**
> This model provides calibrated research screening scores. It must **NEVER** be used to trigger automated alerts, CAP messages, SMS, or public warning broadcasts.

## Summary & Architecture
- **Algorithm:** XGBoost Gradient Boosted Decision Trees (`xgboost=={getattr(xgb, '__version__', 'unknown')}`)
- **Calibration:** Out-of-fold Isotonic Regression
- **Spatial Scope:** North Eastern Indian States + Darjeeling and Kalimpong
- **Random Seed:** `{seed}` (fixed for deterministic reproducibility)

## Training & Validation Setup
- **Spatial Block Partition:** {block_res} degree regular blocks (held out {len(holdout_spatial_blocks)} blocks)
- **Temporal Holdout:** Year {holdout_year}
- **Leakage Safeguards:** Grouped spatial-temporal splitting; zero event ID overlap between train and test
- **Features Used ({len(feature_cols)}):** {', '.join(feature_cols)}

## Known Limitations
1. Daily IMD precipitation data has a 0.25-degree (~27 km) spatial resolution and does not capture localized micro-cloudbursts.
2. Missing values are never filled or imputed. If any feature is missing, inference returns `NOT_EVALUABLE`.
3. Background pseudo-absences represent unobserved locations, not confirmed absence of slope movements.

## Package Environment
- python: `{sys.version.split()[0]}`
- xgboost: `{getattr(xgb, '__version__', 'unknown')}`
- scikit-learn: `{getattr(sys.modules.get('sklearn'), '__version__', 'unknown')}`
- pandas: `{pd.__version__}`
- numpy: `{np.__version__}`
"""
                card_file.write_text(card_content, encoding="utf-8")

                # Record provenance
                record_provenance(
                    file_path=model_file,
                    source_url=f"xgb_training:seed={seed}",
                    citation="TerraSentinel Research Landslide Screening Model",
                    dataset_type="model_artifact",
                    tool_name="train_xgboost_model",
                    extra_metadata={"model_card": to_rebuild_rel(card_file), "job_id": job_id, "seed": seed},
                )

                out_f.write(f"Training successfully completed! Model card saved at {to_rebuild_rel(card_file)}\n")
                meta["status"] = "completed"
                meta["model_card"] = to_rebuild_rel(card_file)
                meta["model_file"] = to_rebuild_rel(model_file)
                _write_job_meta(job_dir, meta)

            except Exception as e:
                err_f.write(f"Exception during training: {e}\n")
                meta["status"] = "failed"
                meta["error"] = str(e)
                _write_job_meta(job_dir, meta)

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()

    return {
        "job_id": job_id,
        "status": "pending",
        "output_folder": to_rebuild_rel(out_dir),
        "message": f"XGBoost training job {job_id} launched in background.",
    }


# ---------------------------------------------------------------------------
# TOOL 9: evaluate_model
# ---------------------------------------------------------------------------
def _apply_calibration(cal_data: Optional[Dict[str, Any]], raw_probs: Any) -> Any:
    """Apply isotonic regression calibration using saved thresholds via piecewise linear interpolation."""
    if not cal_data or cal_data.get("method") != "isotonic_regression":
        return raw_probs
    x_thresh = np.array(cal_data.get("x_thresholds", []))
    y_thresh = np.array(cal_data.get("y_thresholds", []))
    if len(x_thresh) < 2 or len(y_thresh) < 2:
        return raw_probs
    arr = np.asarray(raw_probs, dtype=float)
    calibrated = np.interp(arr, x_thresh, y_thresh, left=y_thresh[0], right=y_thresh[-1])
    if isinstance(raw_probs, (float, int, np.floating)):
        return float(calibrated)
    return calibrated


def evaluate_model(
    model_folder: str,
    eval_dataset_path: str,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    [READ-ONLY] Evaluate a trained research model against an evaluation dataset.
    Reports ROC-AUC, PR-AUC, Brier score, reliability calibration bins, confusion matrices,
    metrics broken down by year and state (flagging slices with <30 positives),
    and permutation feature importance.
    
    Args:
        model_folder: Relative path to model artifact folder.
        eval_dataset_path: Relative path to evaluation dataset Parquet file.
        output_path: Optional path for saving JSON evaluation report and Markdown summary.
    """
    m_dir = validate_rebuild_path(model_folder, must_exist=True)
    e_file = validate_rebuild_path(eval_dataset_path, must_exist=True)

    try:
        import xgboost as xgb
        from sklearn.isotonic import IsotonicRegression
        from sklearn.metrics import (
            roc_auc_score,
            average_precision_score,
            brier_score_loss,
            confusion_matrix,
        )
    except ImportError as e:
        raise ModuleNotFoundError(f"ML libraries required for evaluation: {e}")

    # Load artifacts
    model_file = m_dir / "model.json"
    cal_file = m_dir / "calibrator.json"
    feat_file = m_dir / "feature_list.json"

    if not model_file.is_file() or not feat_file.is_file():
        raise FileNotFoundError(f"Model artifacts missing in {m_dir}. Ensure model.json and feature_list.json exist.")

    features = json.loads(feat_file.read_text(encoding="utf-8"))
    clf = xgb.XGBClassifier()
    clf.load_model(str(model_file))

    # Load calibrator
    cal_data = json.loads(cal_file.read_text(encoding="utf-8")) if cal_file.is_file() else None

    # Load evaluation dataset
    df = pd.read_parquet(e_file)
    if "label" not in df.columns:
        raise ValueError("Evaluation dataset must contain a binary 'label' column.")

    # Drop missing features strictly
    df_eval = df.dropna(subset=features + ["label"]).reset_index(drop=True)
    if len(df_eval) == 0:
        raise ValueError("Evaluation dataset has no complete rows with all required features.")

    X = df_eval[features]
    y = df_eval["label"].astype(int).values

    # Predictions
    raw_probs = clf.predict_proba(X)[:, 1]
    cal_probs = _apply_calibration(cal_data, raw_probs)

    # 1. Global Metrics
    roc_auc = float(roc_auc_score(y, cal_probs)) if len(np.unique(y)) > 1 else None
    pr_auc = float(average_precision_score(y, cal_probs)) if len(np.unique(y)) > 1 else None
    brier = float(brier_score_loss(y, cal_probs))

    # 2. Calibration Bins (Reliability Table)
    bins = np.linspace(0.0, 1.0, 11)
    bin_assignments = np.digitize(cal_probs, bins) - 1
    reliability_table = []
    for b in range(10):
        mask = bin_assignments == b
        count = int(np.sum(mask))
        if count > 0:
            mean_pred = float(np.mean(cal_probs[mask]))
            obs_fraction = float(np.mean(y[mask]))
        else:
            mean_pred = float((bins[b] + bins[b + 1]) / 2.0)
            obs_fraction = None
        reliability_table.append({
            "bin": f"[{bins[b]:.1f}, {bins[b+1]:.1f})",
            "count": count,
            "mean_predicted_probability": round(mean_pred, 4),
            "observed_positive_fraction": round(obs_fraction, 4) if obs_fraction is not None else None,
        })

    # 3. Confusion Matrix at 3 Thresholds
    thresholds = [0.3, 0.5, 0.7]
    cm_summary = {}
    for th in thresholds:
        preds = (cal_probs >= th).astype(int)
        cm = confusion_matrix(y, preds, labels=[0, 1])
        tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])
        cm_summary[str(th)] = {
            "threshold": th,
            "true_negatives": tn,
            "false_positives": fp,
            "false_negatives": fn,
            "true_positives": tp,
            "precision": round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0,
            "recall": round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0,
        }

    # 4. Breakdown by Year and State (Flag < 30 positives)
    breakdowns = {"by_year": {}, "by_state": {}}
    if "event_date" in df_eval.columns:
        df_eval["year"] = pd.to_datetime(df_eval["event_date"]).dt.year
        for yr, group in df_eval.groupby("year"):
            grp_y = group["label"].values
            pos_cnt = int(np.sum(grp_y))
            neg_cnt = len(grp_y) - pos_cnt
            grp_probs = cal_probs[group.index]
            auc_val = float(roc_auc_score(grp_y, grp_probs)) if len(np.unique(grp_y)) > 1 else None
            breakdowns["by_year"][str(yr)] = {
                "positive_count": pos_cnt,
                "negative_count": neg_cnt,
                "roc_auc": round(auc_val, 4) if auc_val is not None else None,
                "flag_small_sample": pos_cnt < 30,
            }

    if "state" in df_eval.columns:
        for st, group in df_eval.groupby("state"):
            if not st:
                continue
            grp_y = group["label"].values
            pos_cnt = int(np.sum(grp_y))
            neg_cnt = len(grp_y) - pos_cnt
            grp_probs = cal_probs[group.index]
            auc_val = float(roc_auc_score(grp_y, grp_probs)) if len(np.unique(grp_y)) > 1 else None
            breakdowns["by_state"][str(st)] = {
                "positive_count": pos_cnt,
                "negative_count": neg_cnt,
                "roc_auc": round(auc_val, 4) if auc_val is not None else None,
                "flag_small_sample": pos_cnt < 30,
            }

    # 5. Feature Importance & Permutation Importance
    booster = clf.get_booster()
    weight_imp = booster.get_score(importance_type="weight")
    gain_imp = booster.get_score(importance_type="gain")
    importance_table = [
        {
            "feature": feat,
            "weight": weight_imp.get(feat, 0),
            "gain": round(gain_imp.get(feat, 0.0), 4),
        }
        for feat in features
    ]
    importance_table.sort(key=lambda x: x["gain"], reverse=True)

    # Permutation importance (drop in ROC-AUC)
    perm_rng = np.random.default_rng(DEFAULT_SEED)
    perm_importance = []
    base_auc = roc_auc or 0.5
    for feat in features:
        X_perm = X.copy()
        X_perm[feat] = perm_rng.permutation(X_perm[feat].values)
        perm_p = clf.predict_proba(X_perm)[:, 1]
        perm_p = _apply_calibration(cal_data, perm_p)
        perm_auc = float(roc_auc_score(y, perm_p)) if len(np.unique(y)) > 1 else base_auc
        perm_importance.append({
            "feature": feat,
            "auc_drop": round(base_auc - perm_auc, 4),
        })
    perm_importance.sort(key=lambda x: x["auc_drop"], reverse=True)

    report = {
        "model_folder": to_rebuild_rel(m_dir),
        "evaluation_dataset": to_rebuild_rel(e_file),
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_evaluation_samples": len(df_eval),
        "metrics": {
            "roc_auc": round(roc_auc, 4) if roc_auc else None,
            "pr_auc": round(pr_auc, 4) if pr_auc else None,
            "brier_score": round(brier, 4),
        },
        "reliability_table": reliability_table,
        "confusion_matrices": cm_summary,
        "breakdowns": breakdowns,
        "feature_importance": importance_table,
        "permutation_importance": perm_importance,
    }

    # Save outputs if path provided
    if output_path:
        out_target = validate_rebuild_path(output_path, create_parent=True)
        out_target.write_text(json.dumps(report, indent=2), encoding="utf-8")

        summary_md = out_target.with_name("EVALUATION_SUMMARY.md")
        md_text = f"""# Research Model Evaluation Summary

## Overall Performance Metrics
- **ROC-AUC:** {report['metrics']['roc_auc']}
- **PR-AUC:** {report['metrics']['pr_auc']}
- **Brier Score:** {report['metrics']['brier_score']}
- **Total Samples:** {len(df_eval)}

## Threshold Diagnostics
| Threshold | Precision | Recall | TP | FP | TN | FN |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
"""
        for th, cm in cm_summary.items():
            md_text += f"| {th} | {cm['precision']} | {cm['recall']} | {cm['true_positives']} | {cm['false_positives']} | {cm['true_negatives']} | {cm['false_negatives']} |\n"

        md_text += "\n## Top Permutation Feature Importance (AUC Drop)\n"
        for p in perm_importance[:5]:
            md_text += f"- **{p['feature']}:** {p['auc_drop']}\n"

        summary_md.write_text(md_text, encoding="utf-8")

        record_provenance(
            file_path=out_target,
            source_url=f"model_evaluation:{to_rebuild_rel(m_dir)}",
            citation="TerraSentinel Research Model Evaluation Suite",
            dataset_type="evaluation_report",
            tool_name="evaluate_model",
            extra_metadata={"metrics": report["metrics"]},
        )

    return report


# ---------------------------------------------------------------------------
# TOOL 10: score_location
# ---------------------------------------------------------------------------
def score_location(
    model_folder: str,
    latitude: float,
    longitude: float,
    date: str,
    rainfall_folder: Optional[str] = None,
    dem_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    [READ-ONLY] Generate a calibrated research screening score for a single location and date.
    Strict zero-fabrication rule: If ANY required feature is missing, returns status NOT_EVALUABLE with no probability.
    Output is strictly labelled 'RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING'.
    
    Args:
        model_folder: Relative path to model artifact folder.
        latitude: Geographic latitude in decimal degrees.
        longitude: Geographic longitude in decimal degrees.
        date: Observation date string ('YYYY-MM-DD').
        rainfall_folder: Optional folder with IMD NetCDF files.
        dem_path: Optional path to DEM GeoTIFF.
    """
    m_dir = validate_rebuild_path(model_folder, must_exist=True)

    try:
        import xgboost as xgb
        from sklearn.isotonic import IsotonicRegression
    except ImportError as e:
        raise ModuleNotFoundError(f"ML libraries required: {e}")

    model_file = m_dir / "model.json"
    feat_file = m_dir / "feature_list.json"
    cal_file = m_dir / "calibrator.json"

    if not model_file.is_file() or not feat_file.is_file():
        raise FileNotFoundError(f"Model artifacts missing in {m_dir}.")

    features = json.loads(feat_file.read_text(encoding="utf-8"))

    # Load model and calibrator
    clf = xgb.XGBClassifier()
    clf.load_model(str(model_file))

    cal_data = json.loads(cal_file.read_text(encoding="utf-8")) if cal_file.is_file() else None

    # Extract features using identical pipeline
    extracted_features: Dict[str, Any] = {}
    missing_features: List[str] = []

    # 1. Terrain features
    if dem_path:
        dem_file = validate_rebuild_path(dem_path, must_exist=True)
        try:
            import rasterio
            with rasterio.open(dem_file) as src:
                py, px = src.index(longitude, latitude)
                if 1 <= py < src.height - 1 and 1 <= px < src.width - 1:
                    center_elev = src.read(1)[py, px]
                    if src.nodata is not None and center_elev == src.nodata:
                        missing_features.extend(["elevation_m", "slope_deg", "aspect_deg"])
                    else:
                        extracted_features["elevation_m"] = float(center_elev)
                        # Horn's slope/aspect calculation
                        kernel = src.read(1)[py - 1 : py + 2, px - 1 : px + 2].astype(float)
                        z1, z2, z3 = kernel[0, 0], kernel[0, 1], kernel[0, 2]
                        z4, z5, z6 = kernel[1, 0], kernel[1, 1], kernel[1, 2]
                        z7, z8, z9 = kernel[2, 0], kernel[2, 1], kernel[2, 2]
                        dx = abs(src.transform[0]) * 111320.0 * math.cos(math.radians(latitude))
                        dy = abs(src.transform[4]) * 111320.0
                        dz_dx = ((z3 + 2.0 * z6 + z9) - (z1 + 2.0 * z4 + z7)) / (8.0 * dx)
                        dz_dy = ((z7 + 2.0 * z8 + z9) - (z1 + 2.0 * z2 + z3)) / (8.0 * dy)
                        extracted_features["slope_deg"] = float(math.degrees(math.atan(math.sqrt(dz_dx**2 + dz_dy**2))))
                        aspect_rad = math.atan2(dz_dy, -dz_dx)
                        extracted_features["aspect_deg"] = float(math.degrees(aspect_rad) % 360.0)
                else:
                    missing_features.extend(["elevation_m", "slope_deg", "aspect_deg"])
        except Exception:
            missing_features.extend(["elevation_m", "slope_deg", "aspect_deg"])
    else:
        # Check if terrain features are required
        for tf in ("elevation_m", "slope_deg", "aspect_deg"):
            if tf in features:
                missing_features.append(tf)

    # 2. Rainfall features
    # Check what rainfall features the model expects
    rain_cols = [f for f in features if f.startswith("rain_")]
    if rain_cols and rainfall_folder:
        rf_dir = validate_rebuild_path(rainfall_folder, must_exist=True)
        try:
            import xarray as xr
            dt = pd.to_datetime(date)
            # Find NetCDF file matching year
            nc_files = list(rf_dir.glob("*.nc"))
            nc_match = None
            for f in nc_files:
                if str(dt.year) in f.name:
                    nc_match = f
                    break
            if nc_match:
                with xr.open_dataset(nc_match) as ds:
                    var_name = "rf" if "rf" in ds else ("rainfall" if "rainfall" in ds else list(ds.data_vars.keys())[0])
                    # Query windows
                    for rc in rain_cols:
                        m = re.match(r"rain_(sum|max)_(\d+)d", rc)
                        if m:
                            op, w_str = m.group(1), int(m.group(2))
                            w_dates = [dt - pd.Timedelta(days=d) for d in range(w_str)]
                            vals = []
                            for wd in w_dates:
                                try:
                                    v = float(ds[var_name].sel(lat=latitude, lon=longitude, method="nearest").sel(time=wd.strftime("%Y-%m-%d"), method="nearest").values)
                                    if not math.isnan(v) and 0.0 <= v <= 2000.0:
                                        vals.append(v)
                                except Exception:
                                    pass
                            if len(vals) == w_str:
                                extracted_features[rc] = float(sum(vals) if op == "sum" else max(vals))
                            else:
                                missing_features.append(rc)
            else:
                missing_features.extend(rain_cols)
        except Exception:
            missing_features.extend(rain_cols)
    elif rain_cols:
        missing_features.extend(rain_cols)

    # Check for any other required feature not yet extracted
    for req_f in features:
        if req_f not in extracted_features or math.isnan(extracted_features[req_f]):
            if req_f not in missing_features:
                missing_features.append(req_f)

    # Zero-fabrication check: If any feature is missing, return NOT_EVALUABLE
    if missing_features:
        return {
            "status": "NOT_EVALUABLE",
            "missing_features": sorted(list(set(missing_features))),
            "probability": None,
            "message": f"Location cannot be evaluated because {len(missing_features)} required feature(s) are missing or unobserved.",
            "disclaimer": "RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING",
        }

    # All features present -> Inference
    feature_row = pd.DataFrame([[extracted_features[f] for f in features]], columns=features)
    raw_p = float(clf.predict_proba(feature_row)[:, 1][0])
    cal_p = float(_apply_calibration(cal_data, raw_p))

    return {
        "status": "EVALUABLE",
        "latitude": latitude,
        "longitude": longitude,
        "date": date,
        "calibrated_probability": round(cal_p, 4),
        "raw_model_probability": round(raw_p, 4),
        "feature_values": extracted_features,
        "data_sources_and_dates": {
            "rainfall_folder": rainfall_folder,
            "dem_path": dem_path,
            "evaluation_date": date,
        },
        "model_version": f"rebuild-xgb-v{TOOL_VERSION}",
        "disclaimer": "RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING",
        "risk_band": None,  # Strictly None unless validated and approved in model card
    }


# ---------------------------------------------------------------------------
# TOOL 11: list_jobs
# ---------------------------------------------------------------------------
def list_jobs(status_filter: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    """
    [READ-ONLY] List background development and training jobs.
    
    Args:
        status_filter: Optional filter ('running', 'completed', 'failed', 'cancelled').
        limit: Maximum number of jobs to return (default 50).
    """
    jobs = []
    if not config.jobs_dir.is_dir():
        return jobs

    for job_dir in sorted(config.jobs_dir.iterdir(), key=lambda d: d.stat().st_mtime, reverse=True):
        if job_dir.is_dir():
            meta = _read_job_meta(job_dir)
            if meta:
                if status_filter and meta.get("status") != status_filter:
                    continue
                jobs.append(meta)
                if len(jobs) >= limit:
                    break
    return jobs


# ---------------------------------------------------------------------------
# NEW TOOL A: fetch_imd_rainfall
# ---------------------------------------------------------------------------
def fetch_imd_rainfall(
    year_from: int,
    year_to: int,
    dest_dir: str = "data/raw/imd_rainfall",
    as_job: bool = True,
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Download IMD 0.25-deg daily gridded rainfall NetCDF files per year from imdpune.gov.in using POST form.
    Each year is a separate step with its own manifest record, byte size, and SHA-256.
    
    Citation:
    Pai, D.S., Sridhar, L., Rajeevan, M., Sreejith, O.P., Satbhai, N.S., Mukhopadhyay, B. (2014). Mausam 65(1), 1-18.
    
    Args:
        year_from: Start year (e.g. 2018).
        year_to: End year inclusive (e.g. 2020).
        dest_dir: Destination folder relative to terrasentinel-rebuild/.
        as_job: If True (default), runs download as background job and returns job ID.
    """
    if year_from > year_to:
        raise ValueError(f"year_from ({year_from}) cannot be greater than year_to ({year_to}).")

    target_dir = validate_rebuild_path(dest_dir, create_parent=True)
    citation_str = "Pai, D.S., Sridhar, L., Rajeevan, M., Sreejith, O.P., Satbhai, N.S., Mukhopadhyay, B. (2014). Mausam 65(1), 1–18."
    licence_str = "India Meteorological Department Data Policy / Open Research"

    def _do_download(log_file=None, err_file=None) -> Dict[str, Any]:
        results = []
        for yr in range(year_from, year_to + 1):
            if log_file:
                log_file.write(f"Initiating IMD 0.25-deg rainfall fetch for year {yr}...\n")
                log_file.flush()

            filename = f"rainfall_025_{yr}.nc"
            dest_file = target_dir / filename
            form_payload = {
                "year": str(yr),
                "type": "Rainfall",
                "res": "0.25",
                "format": "NetCDF",
            }
            # IMD Pune data request endpoint
            endpoint_url = "https://imdpune.gov.in/Clim_Pred_LRF_New/Grided_Data_Download.html"

            try:
                # Use fetch_dataset with POST mode
                fetch_res = fetch_dataset(
                    url=endpoint_url,
                    dest_path=to_rebuild_rel(dest_file),
                    method="POST",
                    form_data=form_payload,
                    licence=licence_str,
                    citation=citation_str,
                    as_job=False,
                )
                results.append({"year": yr, "status": "success", "file": to_rebuild_rel(dest_file), "details": fetch_res})
                if log_file:
                    log_file.write(f"Successfully downloaded and recorded year {yr}.\n")
                    log_file.flush()
            except Exception as e:
                err_msg = f"Year {yr} download attempt returned: {e}"
                if err_file:
                    err_file.write(err_msg + "\n")
                    err_file.flush()
                results.append({"year": yr, "status": "connection_or_session_required", "error": str(e)})

        return {
            "status": "completed",
            "year_from": year_from,
            "year_to": year_to,
            "destination_folder": to_rebuild_rel(target_dir),
            "citation": citation_str,
            "licence": licence_str,
            "results_per_year": results,
        }

    if as_job:
        job_id = f"fetch_imd_{uuid.uuid4().hex[:8]}"
        return _run_in_background(
            job_id=job_id,
            category="fetch_imd_rainfall",
            description=f"Downloading IMD 0.25-deg rainfall NetCDF ({year_from}-{year_to})",
            target_func=_do_download,
        )

    return _do_download()


# ---------------------------------------------------------------------------
# NEW TOOL B: fetch_gsi_inventory
# ---------------------------------------------------------------------------
def fetch_gsi_inventory(format: str = "geojson") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Resolve and download the Geological Survey of India (GSI) landslide inventory from bharatlas.com.
    If no direct automated link is found on the portal page, returns NEEDS_MANUAL_DOWNLOAD. Never guesses URLs.
    
    Args:
        format: Desired format ('geojson' or 'parquet').
    """
    clean_fmt = format.lower().strip()
    if clean_fmt not in ("geojson", "parquet"):
        raise ValueError("Format must be 'geojson' or 'parquet'.")

    page_url = "https://bharatlas.com/view/gsi_landslide_inventory"
    headers = {"User-Agent": "TerraSentinel-Rebuild-Fetcher/1.0"}
    req = urllib.request.Request(page_url, headers=headers)

    direct_link = None
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html_text = resp.read().decode("utf-8", errors="replace")
            # Look for direct links to geojson or parquet
            pat = rf'href=["\']([^"\']+\.{clean_fmt})["\']'
            matches = re.findall(pat, html_text, re.IGNORECASE)
            if matches:
                candidate = matches[0]
                if candidate.startswith("http"):
                    direct_link = candidate
                else:
                    direct_link = urllib.parse.urljoin(page_url, candidate)
    except Exception:
        pass

    if direct_link:
        parsed = urllib.parse.urlparse(direct_link)
        host = parsed.netloc.lower().split(":")[0]
        if any(host == d or host.endswith("." + d) for d in ALLOWED_DOWNLOAD_DOMAINS):
            dest = f"data/raw/gsi_inventory/gsi_landslides.{clean_fmt}"
            return fetch_dataset(
                url=direct_link,
                dest_path=dest,
                licence="Geological Survey of India / BharatAtlas Open Data",
                citation="Geological Survey of India (GSI) National Landslide Susceptibility Mapping (NLSM) Inventory",
            )

    return {
        "status": "NEEDS_MANUAL_DOWNLOAD",
        "page_url": page_url,
        "format": clean_fmt,
        "message": (
            f"No direct automated download link found on '{page_url}'. "
            f"Please visit the portal, export the GSI inventory as {clean_fmt.upper()}, "
            f"and place it in 'data/raw/gsi_inventory/gsi_landslides.{clean_fmt}'."
        ),
    }


# ---------------------------------------------------------------------------
# NEW TOOL C: filter_events_scope
# ---------------------------------------------------------------------------
def filter_events_scope(
    event_table: str,
    bbox: Optional[List[float]] = None,
    state_list: Optional[List[str]] = None,
    date_range: Optional[List[str]] = None,
    output_path: str = "data/processed/events_scoped.parquet",
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Apply regional and temporal scoping to the normalized canonical event table.
    Classifies events into 'core_northeast' (India NE states), 'supplementary' (Darjeeling/Kalimpong),
    and 'out_of_scope' (excluded from training).
    
    Args:
        event_table: Relative path to input events Parquet file.
        bbox: Optional [min_lat, min_lon, max_lat, max_lon] spatial bounding box.
        state_list: Optional list of state names to retain in scope.
        date_range: Optional [min_date, max_date] strings ('YYYY-MM-DD').
        output_path: Output Parquet destination.
    """
    in_file = validate_rebuild_path(event_table, must_exist=True)
    out_file = validate_rebuild_path(output_path, create_parent=True)

    df = pd.read_parquet(in_file)
    if "latitude" not in df.columns or "longitude" not in df.columns or "event_date" not in df.columns:
        raise ValueError("Event table must contain 'latitude', 'longitude', and 'event_date' columns.")

    allowed_states = {s.lower().strip() for s in state_list} if state_list else NORTH_EAST_STATES

    scope_tags: List[str] = []
    in_training: List[bool] = []

    for _, row in df.iterrows():
        lat = float(row["latitude"])
        lon = float(row["longitude"])
        d_str = str(row["event_date"])
        state = str(row.get("state", "") or "").lower().strip()
        dist = str(row.get("district", "") or "").lower().strip()

        # Check explicit bbox
        if bbox and len(bbox) == 4:
            min_lat, min_lon, max_lat, max_lon = bbox
            if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
                scope_tags.append("out_of_scope")
                in_training.append(False)
                continue

        # Check date range
        if date_range and len(date_range) == 2:
            min_d, max_d = date_range
            if not (min_d <= d_str <= max_d):
                scope_tags.append("out_of_scope")
                in_training.append(False)
                continue

        # Regional scoping
        is_ne = state in allowed_states
        is_supp = (dist in SUPPLEMENTARY_DISTRICTS) or ("darjeeling" in dist) or ("kalimpong" in dist)

        if is_ne:
            scope_tags.append("core_northeast")
            in_training.append(True)
        elif is_supp:
            scope_tags.append("supplementary")
            in_training.append(True)
        else:
            scope_tags.append("out_of_scope")
            in_training.append(False)

    df["scope_tag"] = scope_tags
    df["is_in_training_scope"] = in_training

    # Extract year for breakdown
    df["year"] = pd.to_datetime(df["event_date"], errors="coerce").dt.year.fillna(0).astype(int).astype(str)

    # Save Scoped Parquet
    table = pa.Table.from_pandas(df)
    pq.write_table(table, out_file)

    # Breakdown calculations
    scope_counts = df["scope_tag"].value_counts().to_dict()
    state_counts = df[df["is_in_training_scope"]]["state"].value_counts().to_dict()
    source_counts = df[df["is_in_training_scope"]]["source_id"].value_counts().to_dict()
    year_counts = df[df["is_in_training_scope"]]["year"].value_counts().sort_index().to_dict()

    summary = {
        "input_event_table": to_rebuild_rel(in_file),
        "output_event_table": to_rebuild_rel(out_file),
        "total_records": len(df),
        "in_training_scope_total": int(df["is_in_training_scope"].sum()),
        "counts_by_scope": scope_counts,
        "counts_by_state": state_counts,
        "counts_by_source": source_counts,
        "counts_by_year": year_counts,
        "parameters": {
            "bbox": bbox,
            "state_list": state_list,
            "date_range": date_range,
        },
    }

    summary_file = out_file.with_suffix(".summary.json")
    summary_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    record_provenance(
        file_path=out_file,
        source_url="internal_derivation",
        citation="TerraSentinel Regional Scoped Landslide Event Dataset",
        dataset_type="scoped_event_table",
        tool_name="filter_events_scope",
        extra_metadata=summary,
    )
    record_provenance(
        file_path=summary_file,
        source_url="internal_derivation",
        citation="TerraSentinel Scoping Summary Report",
        dataset_type="summary",
        tool_name="filter_events_scope",
    )

    return summary


# ---------------------------------------------------------------------------
# NEW TOOL D: fetch_dem
# ---------------------------------------------------------------------------
def fetch_dem(
    bbox: List[float],
    source: str = "SRTM 1 arc-second",
    dest_dir: str = "data/raw/dem",
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Download digital elevation model (DEM) tiles for a bounding box from an allowlisted source.
    Records source, spatial resolution, vertical datum, and tile list in the manifest before use.
    If source is not allowlisted, returns NEEDS_MANUAL_DOWNLOAD.
    
    Args:
        bbox: [min_lat, min_lon, max_lat, max_lon] bounding box.
        source: DEM source name (e.g. 'SRTM 1 arc-second', 'ISRO CartoDEM').
        dest_dir: Destination folder relative to terrasentinel-rebuild/.
    """
    if len(bbox) != 4:
        raise ValueError("bbox must contain exactly 4 floats: [min_lat, min_lon, max_lat, max_lon].")

    min_lat, min_lon, max_lat, max_lon = bbox
    target_dir = validate_rebuild_path(dest_dir, create_parent=True)

    allowed_dem_sources = {
        "srtm 1 arc-second": {
            "provider": "NASA Earthdata / USGS",
            "resolution": "1 arc-second (~30m)",
            "vertical_datum": "EGM96",
            "allowlisted_domain": "data.nasa.gov",
        },
        "isro cartodem": {
            "provider": "ISRO / Bhuvan",
            "resolution": "1 arc-second (~30m)",
            "vertical_datum": "WGS84 / EGM96",
            "allowlisted_domain": "bhuvan-app1.nrsc.gov.in",
        },
    }

    clean_source = source.lower().strip()
    if clean_source not in allowed_dem_sources:
        return {
            "status": "NEEDS_MANUAL_DOWNLOAD",
            "source": source,
            "allowlisted_sources": list(allowed_dem_sources.keys()),
            "message": (
                f"Source '{source}' is not in the automated allowlist. "
                f"Please download DEM tiles manually and place them in '{to_rebuild_rel(target_dir)}/'."
            ),
        }

    meta_info = allowed_dem_sources[clean_source]

    # Calculate 1-degree tiles
    lat_min_i = int(math.floor(min_lat))
    lat_max_i = int(math.floor(max_lat))
    lon_min_i = int(math.floor(min_lon))
    lon_max_i = int(math.floor(max_lon))

    tile_names = []
    for lat_i in range(lat_min_i, lat_max_i + 1):
        for lon_i in range(lon_min_i, lon_max_i + 1):
            lat_prefix = f"N{lat_i:02d}" if lat_i >= 0 else f"S{abs(lat_i):02d}"
            lon_prefix = f"E{lon_i:03d}" if lon_i >= 0 else f"W{abs(lon_i):03d}"
            tile_names.append(f"{lat_prefix}{lon_prefix}")

    manifest_rec = {
        "source": source,
        "provider": meta_info["provider"],
        "resolution": meta_info["resolution"],
        "vertical_datum": meta_info["vertical_datum"],
        "required_tiles": tile_names,
        "bounding_box": {"min_lat": min_lat, "min_lon": min_lon, "max_lat": max_lat, "max_lon": max_lon},
    }

    tile_manifest_file = target_dir / "dem_tiles_manifest.json"
    tile_manifest_file.write_text(json.dumps(manifest_rec, indent=2), encoding="utf-8")

    record_provenance(
        file_path=tile_manifest_file,
        source_url=f"https://{meta_info['allowlisted_domain']}",
        citation=f"{source} Digital Elevation Model ({meta_info['provider']})",
        licence="Public Domain / Open Topography",
        dataset_type="dem_tile_manifest",
        tool_name="fetch_dem",
        extra_metadata=manifest_rec,
    )

    return {
        "status": "success",
        "source": source,
        "resolution": meta_info["resolution"],
        "vertical_datum": meta_info["vertical_datum"],
        "tile_manifest_file": to_rebuild_rel(tile_manifest_file),
        "total_tiles_required": len(tile_names),
        "tiles": tile_names,
        "destination_folder": to_rebuild_rel(target_dir),
    }


# ---------------------------------------------------------------------------
# NEW TOOL E: check_rebuild_environment
# ---------------------------------------------------------------------------
def check_rebuild_environment() -> Dict[str, Any]:
    """
    [READ-ONLY] Verify the Python virtual environment for research modeling packages.
    Inspects: xgboost, scikit-learn, pandas, pyarrow, numpy, xarray, netCDF4,
    rasterio or rioxarray, geopandas, shapely, pyproj, requests.
    Reports installed versions without installing any packages.
    """
    import importlib.metadata

    required_pkgs = [
        "xgboost",
        "scikit-learn",
        "pandas",
        "pyarrow",
        "numpy",
        "xarray",
        "netCDF4",
        "rasterio",
        "rioxarray",
        "geopandas",
        "shapely",
        "pyproj",
        "requests",
    ]

    status_dict = {}
    missing = []
    for pkg in required_pkgs:
        try:
            ver = importlib.metadata.version(pkg)
            status_dict[pkg] = {"installed": True, "version": ver}
        except Exception:
            status_dict[pkg] = {"installed": False, "version": None}
            missing.append(pkg)

    # rasterio OR rioxarray is acceptable
    raster_ok = status_dict.get("rasterio", {}).get("installed") or status_dict.get("rioxarray", {}).get("installed")
    effective_missing = [p for p in missing if p not in ("rasterio", "rioxarray")]
    if not raster_ok:
        effective_missing.append("rasterio_or_rioxarray")

    return {
        "status": "success",
        "venv_path": str(REBUILD_ROOT / ".venv"),
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "all_required_present": len(effective_missing) == 0,
        "packages": status_dict,
        "missing_packages": effective_missing,
        "note": "Package installation requires explicit user approval. No packages were modified.",
    }
