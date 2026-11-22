"""
Workspace Hygiene, File Comparison, and Safe Quarantine Tools for TerraSentinel Langdock Bridge.
Allows auditing, duplicate detection, unified diff comparisons, and non-destructive
quarantine operations. Never permanently deletes files without reversible quarantine.
"""

import difflib
import hashlib
import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    is_path_denied,
    run_contained_command,
    redact_secrets
)


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def inspect_workspace_hygiene() -> Dict[str, Any]:
    """
    [READ-ONLY] Audit the workspace for cache artifacts, temporary outputs, untracked files, and bloated directories.
    """
    root = config.workspace_root
    cache_dirs = []
    large_files = []
    pycache_count = 0
    total_cache_bytes = 0

    for item in root.rglob("*"):
        # Count pycache
        if item.is_dir() and item.name == "__pycache__":
            pycache_count += 1
            size = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
            total_cache_bytes += size
            cache_dirs.append(str(item.relative_to(root)))
        elif item.is_dir() and item.name in (".pytest_cache", ".vercel"):
            size = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
            total_cache_bytes += size
            cache_dirs.append(str(item.relative_to(root)))
        elif item.is_file():
            try:
                sz = item.stat().st_size
                if sz > 1_000_000:  # > 1 MB
                    large_files.append({
                        "path": str(item.relative_to(root)),
                        "size_mb": round(sz / (1024 * 1024), 2)
                    })
            except Exception:
                pass

    return {
        "workspace": str(root),
        "pycache_directories_count": pycache_count,
        "cache_directories": cache_dirs[:20],
        "total_cache_mb": round(total_cache_bytes / (1024 * 1024), 2),
        "large_files_count": len(large_files),
        "large_files": sorted(large_files, key=lambda x: x["size_mb"], reverse=True)[:15]
    }


def find_duplicate_files(subpath: str = "") -> Dict[str, Any]:
    """
    [READ-ONLY] Identify identical files by SHA-256 hash across the workspace.
    
    Args:
        subpath: Optional relative directory inside workspace to scan. Defaults to workspace root.
    """
    scan_dir = validate_workspace_path(subpath) if subpath else config.workspace_root
    if not scan_dir.is_dir():
        raise NotADirectoryError(f"Directory not found: {subpath}")

    size_map: Dict[int, List[Path]] = {}
    for p in scan_dir.rglob("*"):
        if p.is_file() and not is_path_denied(p):
            try:
                sz = p.stat().st_size
                if sz > 0:
                    size_map.setdefault(sz, []).append(p)
            except Exception:
                pass

    hash_map: Dict[str, List[str]] = {}
    duplicate_groups = []

    for sz, paths in size_map.items():
        if len(paths) > 1:
            for p in paths:
                try:
                    h = _file_hash(p)
                    rel = str(p.relative_to(config.workspace_root))
                    hash_map.setdefault(h, []).append(rel)
                except Exception:
                    pass

    for h, file_list in hash_map.items():
        if len(file_list) > 1:
            duplicate_groups.append({
                "sha256": h[:16] + "...",
                "count": len(file_list),
                "files": file_list
            })

    return {
        "scanned_directory": str(scan_dir.relative_to(config.workspace_root)) if scan_dir != config.workspace_root else ".",
        "duplicate_groups_found": len(duplicate_groups),
        "duplicate_groups": duplicate_groups[:25]
    }


def find_unused_generated_files() -> Dict[str, Any]:
    """
    [READ-ONLY] Identify temporary helper scripts, legacy test files, and presentation dumps.
    """
    root = config.workspace_root
    candidates = []

    candidate_patterns = [
        "check.py",
        "patch_html.py",
        "build_sih_presentation.py",
        "export_presentation.py",
        "generate_slide_graphics.py",
        "inspect_template.py",
        "SIH2026_PS26001_LEWS_Presentation.pptx",
        "tests/test_api.py",  # Legacy test superseded by test_api_v1.py
        "tests/test_model.py",  # Legacy test superseded by test_fusion_model.py
        "tests/test_dem.py",  # Legacy test superseded by test_terrain_service.py
        "tests/test_decision_fusion.py"
    ]

    for pat in candidate_patterns:
        p = root / pat
        if p.exists():
            candidates.append({
                "path": pat,
                "is_dir": p.is_dir(),
                "size_kb": round(p.stat().st_size / 1024, 2) if p.is_file() else 0,
                "note": "Legacy artifact or standalone generator script"
            })

    return {
        "candidates_count": len(candidates),
        "candidates": candidates
    }


def plan_workspace_cleanup() -> Dict[str, Any]:
    """
    [READ-ONLY] Generate a comprehensive non-destructive cleanup plan for the workspace.
    Does NOT modify or delete any file.
    """
    hygiene = inspect_workspace_hygiene()
    unused = find_unused_generated_files()

    plan = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "PROPOSED",
        "description": "Safe, non-destructive cleanup plan for TerraSentinel development workspace.",
        "recommended_quarantine_items": [
            item["path"] for item in unused["candidates"]
        ],
        "cache_cleanup_items": hygiene["cache_directories"][:15],
        "action_required": "To execute, review items and call 'quarantine_workspace_items' with the list of relative paths. Quarantined items can be completely restored using 'restore_quarantined_items'."
    }
    return plan


def quarantine_workspace_items(paths: List[str]) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Safely move selected workspace items to ~/.terrasentinel/quarantine/ with full reversibility.
    Never permanently deletes files.
    
    Args:
        paths: List of relative workspace paths to move to quarantine.
    """
    if not paths:
        return {"status": "no_paths_provided", "quarantined": []}

    quarantine_id = f"quarantine_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    q_dir = config.quarantine_dir / quarantine_id
    q_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "quarantine_id": quarantine_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workspace": str(config.workspace_root),
        "items": []
    }

    moved_count = 0
    for rel_path in paths:
        try:
            val_p = validate_workspace_path(rel_path)
            if not val_p.exists():
                continue
            dest_item = q_dir / val_p.relative_to(config.workspace_root)
            dest_item.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(val_p), str(dest_item))
            manifest["items"].append({
                "original_path": str(val_p.relative_to(config.workspace_root)),
                "quarantine_path": str(dest_item.relative_to(q_dir))
            })
            moved_count += 1
        except Exception as e:
            manifest["items"].append({
                "original_path": rel_path,
                "error": str(e)
            })

    (q_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "status": "success",
        "quarantine_id": quarantine_id,
        "items_moved": moved_count,
        "restore_instruction": f"Run restore_quarantined_items('{quarantine_id}') to undo this operation at any time."
    }


def restore_quarantined_items(quarantine_id: str) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Restore previously quarantined workspace items back to their original locations.
    
    Args:
        quarantine_id: Identifier of the quarantine session (e.g. 'quarantine_20261122_153000').
    """
    clean_id = "".join(c for c in quarantine_id if c.isalnum() or c in ("-", "_"))
    q_dir = config.quarantine_dir / clean_id
    manifest_path = q_dir / "manifest.json"

    if not manifest_path.is_file():
        raise FileNotFoundError(f"Quarantine session not found or manifest missing: {quarantine_id}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored_count = 0

    for item in manifest.get("items", []):
        orig_rel = item.get("original_path")
        q_rel = item.get("quarantine_path")
        if orig_rel and q_rel:
            src = q_dir / q_rel
            dest = config.workspace_root / orig_rel
            if src.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                restored_count += 1

    return {
        "status": "restored",
        "quarantine_id": quarantine_id,
        "items_restored": restored_count
    }


def compare_files(file_path_a: str, file_path_b: str) -> Dict[str, Any]:
    """
    [READ-ONLY] Compare two files in the workspace and generate a line-by-line unified diff.
    
    Args:
        file_path_a: Relative path to first file.
        file_path_b: Relative path to second file.
    """
    path_a = validate_workspace_path(file_path_a)
    path_b = validate_workspace_path(file_path_b)

    if not path_a.is_file():
        raise FileNotFoundError(f"File not found: {file_path_a}")
    if not path_b.is_file():
        raise FileNotFoundError(f"File not found: {file_path_b}")

    lines_a = path_a.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    lines_b = path_b.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)

    diff = list(difflib.unified_diff(
        lines_a, lines_b,
        fromfile=file_path_a,
        tofile=file_path_b,
        n=3
    ))

    identical = len(diff) == 0
    diff_text = "".join(diff[:200])  # Cap at 200 lines
    truncated = len(diff) > 200

    return {
        "file_a": file_path_a,
        "file_b": file_path_b,
        "identical": identical,
        "diff_lines_count": len(diff),
        "unified_diff": diff_text if not identical else "Files are identical.",
        "truncated": truncated
    }


def git_log(max_commits: int = 10) -> Dict[str, Any]:
    """
    [READ-ONLY] Show recent git commit history for TerraSentinel.
    
    Args:
        max_commits: Maximum number of recent commits to display (default: 10, max: 50).
    """
    cmd = ["git", "log", f"-n{min(max_commits, 50)}", "--oneline"]
    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=15)
    return {
        "success": res["success"],
        "commits": res["stdout"],
        "error": res["stderr"]
    }
