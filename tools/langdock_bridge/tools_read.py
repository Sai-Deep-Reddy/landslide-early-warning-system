"""
Read-Only MCP Tools for TerraSentinel Langdock Bridge.
All operations are read-only and strictly contained within the TerraSentinel workspace.
"""

import fnmatch
import hashlib
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    is_path_denied,
    run_contained_command,
    redact_secrets
)

# File extensions to ignore during recursive text searches
IGNORE_SEARCH_EXTENSIONS = {
    ".npz", ".npy", ".parquet", ".zip", ".tar", ".gz", ".7z",
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".pdf", ".pptx",
    ".pyc", ".pyo", ".pyd", ".so", ".dll", ".exe"
}


def list_workspace(subpath: str = "") -> Dict[str, Any]:
    """
    [READ-ONLY] List project files and directories within the TerraSentinel workspace.
    
    Args:
        subpath: Optional relative directory path inside the workspace to list. Defaults to workspace root.
    """
    target_dir = validate_workspace_path(subpath)
    if not target_dir.is_dir():
        raise ValueError(f"Path '{subpath}' is not a directory.")

    entries = []
    for item in sorted(target_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        # Skip denied paths and internal directories
        if is_path_denied(item) or item.name in (".git", "__pycache__"):
            continue

        rel_path = str(item.relative_to(config.workspace_root)).replace("\\", "/")
        try:
            stat = item.stat()
            entries.append({
                "name": item.name,
                "relative_path": rel_path,
                "is_directory": item.is_dir(),
                "size_bytes": stat.st_size if item.is_file() else None,
                "modified_time": stat.st_mtime
            })
        except Exception:
            continue

    return {
        "workspace_root": str(config.workspace_root),
        "listed_directory": str(target_dir.relative_to(config.workspace_root)).replace("\\", "/") or ".",
        "item_count": len(entries),
        "items": entries
    }


def _is_binary_file(path: Path) -> bool:
    """Check if file has binary signature or null bytes."""
    binary_suffixes = {".parquet", ".nc", ".nc4", ".tif", ".tiff", ".grd", ".zip", ".tar", ".gz", ".db", ".sqlite", ".exe", ".bin", ".joblib", ".pkl", ".pyc"}
    if path.suffix.lower() in binary_suffixes:
        return True
    try:
        with open(path, "rb") as f:
            chunk = f.read(8192)
            return b"\x00" in chunk
    except Exception:
        return False


def read_file(file_path: str, start_line: int = 1, end_line: int = -1) -> Dict[str, Any]:
    """
    [READ-ONLY] Read contents of a permitted text file inside the TerraSentinel workspace.
    Returns text for files under 1 MB or line ranges for larger files, with a clear error for binary files.
    
    Args:
        file_path: Relative path to the file inside workspace.
        start_line: 1-based start line number (inclusive). Defaults to 1.
        end_line: 1-based end line number (inclusive). -1 reads until end of file (or first 500 lines for large files).
    """
    target_file = validate_workspace_path(file_path)
    if not target_file.is_file():
        raise ValueError(f"Path '{file_path}' is not a file.")

    if _is_binary_file(target_file):
        raise ValueError(
            f"File '{file_path}' is a binary file and cannot be read as text. "
            f"Use 'inspect_dataset' for binary geospatial datasets (Parquet, NetCDF, GeoTIFF)."
        )

    file_size = target_file.stat().st_size
    one_mb = 1024 * 1024

    # If under 1 MB, full read is fast and safe
    if file_size <= one_mb:
        try:
            content = target_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            try:
                content = target_file.read_text(encoding="latin-1")
            except Exception as e:
                raise ValueError(f"Unable to decode text file '{file_path}': {e}")

        lines = content.splitlines()
        total_lines = len(lines)
        start_idx = max(0, start_line - 1)
        end_idx = total_lines if end_line == -1 else min(total_lines, max(start_idx, end_line))
        selected_lines = lines[start_idx:end_idx]
        output_content = "\n".join(selected_lines)

        return {
            "file_path": str(target_file.relative_to(config.workspace_root)).replace("\\", "/"),
            "total_lines": total_lines,
            "start_line": start_idx + 1,
            "end_line": end_idx,
            "content": redact_secrets(output_content),
            "size_bytes": file_size
        }

    # For files over 1 MB, read with streaming line slicing to prevent memory exhaustion
    actual_end = (start_line + 499) if end_line == -1 else end_line
    selected_lines = []
    line_count = 0
    with open(target_file, "r", encoding="utf-8", errors="replace") as f:
        for idx, line in enumerate(f, start=1):
            line_count = idx
            if idx >= start_line and (actual_end == -1 or idx <= actual_end):
                selected_lines.append(line.rstrip("\r\n"))
            if actual_end != -1 and idx > actual_end + 10000:
                # Count remaining lines cheaply without loading
                for _ in f:
                    line_count += 1
                break

    output_content = "\n".join(selected_lines)
    msg = None
    if end_line == -1:
        msg = f"File exceeds 1 MB ({file_size} bytes). Returning first 500 lines. Specify start_line and end_line to inspect specific ranges."

    return {
        "file_path": str(target_file.relative_to(config.workspace_root)).replace("\\", "/"),
        "total_lines": line_count,
        "start_line": start_line,
        "end_line": min(actual_end, line_count),
        "content": redact_secrets(output_content),
        "size_bytes": file_size,
        "note": msg
    }


def search_workspace(query: str, file_pattern: str = "*", max_results: int = 50) -> Dict[str, Any]:
    """
    [READ-ONLY] Search source code, functions, classes and symbols inside the workspace.
    
    Args:
        query: String or symbol to search for across text/code files.
        file_pattern: Optional glob pattern for filtering files (e.g., '*.py', '*.json').
        max_results: Maximum number of matches to return (default: 50).
    """
    if not query or len(query.strip()) < 2:
        raise ValueError("Search query must be at least 2 characters.")

    search_term = query.strip()
    matches = []
    scanned_files = 0

    ws = config.workspace_root
    for root, dirs, files in os.walk(ws):
        # Prune hidden or denied directories
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("__pycache__", "node_modules", "uploads", "artifacts")]
        
        for file in files:
            file_path = Path(root) / file
            if is_path_denied(file_path):
                continue
            if file_path.suffix.lower() in IGNORE_SEARCH_EXTENSIONS:
                continue
            if file_pattern != "*" and not fnmatch.fnmatch(file, file_pattern):
                continue

            # Skip files larger than 1MB for fast search
            try:
                if file_path.stat().st_size > 1024 * 1024:
                    continue
            except Exception:
                continue

            scanned_files += 1
            try:
                text = file_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            rel_str = str(file_path.relative_to(ws)).replace("\\", "/")
            for line_no, line in enumerate(text.splitlines(), start=1):
                if search_term.lower() in line.lower():
                    matches.append({
                        "file": rel_str,
                        "line_number": line_no,
                        "content": redact_secrets(line.strip()[:200])
                    })
                    if len(matches) >= max_results:
                        break
            if len(matches) >= max_results:
                break
        if len(matches) >= max_results:
            break

    return {
        "query": query,
        "scanned_files": scanned_files,
        "match_count": len(matches),
        "max_results_reached": len(matches) >= max_results,
        "matches": matches
    }


def inspect_project() -> Dict[str, Any]:
    """
    [READ-ONLY] Return TerraSentinel project structure, dependencies, git commit, and configuration.
    """
    ws = config.workspace_root
    req_file = ws / "requirements.txt"
    requirements = []
    if req_file.is_file():
        try:
            requirements = [
                line.strip()
                for line in req_file.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("#")
            ]
        except Exception:
            pass

    # Inspect git
    git_info = run_contained_command(["git", "log", "-1", "--oneline"], cwd=ws)
    last_commit = "No git history found"
    if git_info["success"] and git_info["stdout"].strip():
        last_commit = git_info["stdout"].strip()

    # Key project directories
    subdirs = [d.name for d in ws.iterdir() if d.is_dir() and not d.name.startswith(".")]

    return {
        "project_name": "TerraSentinel (Landslide Early-Warning System)",
        "workspace_root": str(ws),
        "key_directories": sorted(subdirs),
        "backend_entrypoint": "main.py" if (ws / "main.py").is_file() else "run.py",
        "fastapi_app": "backend.app.main:app",
        "declared_dependencies": requirements,
        "latest_git_commit": last_commit,
        "tests_directory": "tests" if (ws / "tests").is_dir() else None
    }


def git_status() -> Dict[str, Any]:
    """
    [READ-ONLY] Show Git working-tree status for TerraSentinel.
    """
    res = run_contained_command(["git", "status", "--porcelain=v1", "-b"], cwd=config.workspace_root)
    full_res = run_contained_command(["git", "status"], cwd=config.workspace_root)
    return {
        "success": res["success"],
        "short_status": res["stdout"],
        "full_status": full_res["stdout"],
        "error": res["stderr"] if not res["success"] else None
    }


def git_diff(cached: bool = False, file_path: str = "") -> Dict[str, Any]:
    """
    [READ-ONLY] Inspect current changes in the TerraSentinel working tree.
    
    Args:
        cached: If True, inspect staged changes (--cached).
        file_path: Optional specific file path inside workspace to diff.
    """
    args = ["git", "diff"]
    if cached:
        args.append("--cached")
    if file_path:
        target = validate_workspace_path(file_path)
        rel_str = str(target.relative_to(config.workspace_root))
        args.append(rel_str)

    res = run_contained_command(args, cwd=config.workspace_root)
    return {
        "cached": cached,
        "file_filter": file_path or "all",
        "diff": res["stdout"] or "(No changes detected)",
        "success": res["success"],
        "error": res["stderr"] if not res["success"] else None
    }


def get_file_metadata(file_path: str) -> Dict[str, Any]:
    """
    [READ-ONLY] Return file size, timestamps, permissions, and SHA-256 hash.
    
    Args:
        file_path: Relative path to the file inside workspace.
    """
    target_file = validate_workspace_path(file_path)
    stat = target_file.stat()

    # Calculate sha256
    sha256 = hashlib.sha256()
    with open(target_file, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha256.update(chunk)

    return {
        "file_path": str(target_file.relative_to(config.workspace_root)).replace("\\", "/"),
        "size_bytes": stat.st_size,
        "sha256": sha256.hexdigest(),
        "created_time": stat.st_ctime,
        "modified_time": stat.st_mtime,
        "is_file": target_file.is_file(),
        "is_directory": target_file.is_dir()
    }


def inspect_backend_logs(lines: int = 100) -> Dict[str, Any]:
    """
    [READ-ONLY] Read backend startup and runtime logs generated by start_backend.
    
    Args:
        lines: Number of latest log lines to return (default: 100).
    """
    log_file = config.backend_log_file
    if not log_file.is_file():
        return {
            "log_exists": False,
            "message": "No backend logs found. Has the backend been started via start_backend?",
            "lines": []
        }

    try:
        content = log_file.read_text(encoding="utf-8", errors="replace")
        all_lines = content.splitlines()
        selected = all_lines[-max(1, lines):]
        return {
            "log_exists": True,
            "total_lines": len(all_lines),
            "returned_lines": len(selected),
            "log_output": redact_secrets("\n".join(selected))
        }
    except Exception as e:
        return {
            "log_exists": True,
            "error": f"Failed to read backend log file: {e}"
        }
