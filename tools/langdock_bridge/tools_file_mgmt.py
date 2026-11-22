"""
Controlled File and Folder Management MCP Tools for TerraSentinel Langdock Bridge.
Provides fine-grained file creation, complete editing, directory listing,
quarantine-first deletion, item restoration, and separate-approval permanent deletion.
All operations strictly respect workspace containment, git preservation, and protected data.
"""

import hashlib
import json
import os
import shutil
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    is_path_denied,
    is_item_protected,
    redact_secrets
)


def _log_audit(action: str, details: Dict[str, Any]):
    """Log all file management operations to an audit file outside the git repository."""
    audit_file = config.runtime_dir / "file_management_audit.log"
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "details": details
    }
    try:
        with open(audit_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


def _is_tracked_by_git(path: Path) -> bool:
    """Check if a path is actively tracked by Git in the workspace."""
    try:
        rel = path.relative_to(config.workspace_root).as_posix()
        res = subprocess.run(
            ["git", "ls-files", "--error-unmatch", rel],
            cwd=str(config.workspace_root),
            capture_output=True,
            text=True,
            timeout=5
        )
        return res.returncode == 0
    except Exception:
        return False


def _get_deletion_preview(target: Path) -> Dict[str, Any]:
    """Inspect a file or folder and return detailed preview metadata prior to deletion."""
    rel_path = target.relative_to(config.workspace_root).as_posix()
    is_dir = target.is_dir()
    is_prot, prot_reason = is_item_protected(target)
    is_git = _is_tracked_by_git(target)

    if is_dir:
        files_count = 0
        subdirs_count = 0
        total_size = 0
        for item in target.rglob("*"):
            if item.is_file():
                files_count += 1
                try:
                    total_size += item.stat().st_size
                except Exception:
                    pass
            elif item.is_dir():
                subdirs_count += 1
        return {
            "exact_path": rel_path,
            "item_name": target.name,
            "is_directory": True,
            "total_size_bytes": total_size,
            "affected_files_count": files_count,
            "affected_subdirs_count": subdirs_count,
            "is_tracked_by_git": is_git,
            "contains_protected_data": is_prot,
            "protection_reason": prot_reason
        }
    else:
        size_bytes = 0
        try:
            size_bytes = target.stat().st_size
        except Exception:
            pass
        return {
            "exact_path": rel_path,
            "item_name": target.name,
            "is_directory": False,
            "total_size_bytes": size_bytes,
            "affected_files_count": 1,
            "affected_subdirs_count": 0,
            "is_tracked_by_git": is_git,
            "contains_protected_data": is_prot,
            "protection_reason": prot_reason
        }


# =========================================================================
# 1. FILE CREATION & EDITING
# =========================================================================

def create_file(file_path: str, content: str = "", overwrite: bool = False) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Create a new file at a specified workspace path.
    Supports text, JSON, Python, JavaScript, HTML, CSS, Markdown, and configuration files.
    Accidental overwrites are strictly blocked unless overwrite=True is explicitly set.
    
    Args:
        file_path: Relative path to destination file within workspace.
        content: Text content to write into the file.
        overwrite: Allow overwriting existing file only with explicit confirmation (default: False).
    """
    target = validate_workspace_path(file_path, allow_missing=True)

    is_prot, reason = is_item_protected(target)
    if is_prot:
        raise PermissionError(f"Security violation: Cannot create protected file. {reason}")

    if target.exists():
        if not overwrite:
            raise FileExistsError(
                f"File '{file_path}' already exists. Overwrite requires explicit confirmation (overwrite=True)."
            )
        if target.is_dir():
            raise IsADirectoryError(f"Cannot create file: '{file_path}' is an existing directory.")

    # Create parent folders if necessary
    target.parent.mkdir(parents=True, exist_ok=True)

    # Write content as UTF-8
    target.write_text(content, encoding="utf-8")
    content_bytes = content.encode("utf-8")
    sha256 = hashlib.sha256(content_bytes).hexdigest()

    rel_str = target.relative_to(config.workspace_root).as_posix()
    result = {
        "file_path": rel_str,
        "filename": target.name,
        "bytes_written": len(content_bytes),
        "sha256": sha256,
        "action": "overwritten" if overwrite and target.exists() else "created",
        "status": "success"
    }
    _log_audit("create_file", result)
    return result


def edit_file(file_path: str, content: str) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Update an existing permitted file in the workspace with complete content replacement.
    Preserves UTF-8 encoding. Non-existent files must be created via create_file.
    
    Args:
        file_path: Relative path to existing file within workspace.
        content: New content to write to the file.
    """
    target = validate_workspace_path(file_path, allow_missing=False)

    is_prot, reason = is_item_protected(target)
    if is_prot:
        raise PermissionError(f"Security violation: Cannot edit protected file. {reason}")

    if not target.is_file():
        raise ValueError(f"Path '{file_path}' is a directory, not a file.")

    prev_size = target.stat().st_size
    target.write_text(content, encoding="utf-8")
    new_bytes = content.encode("utf-8")
    sha256 = hashlib.sha256(new_bytes).hexdigest()

    rel_str = target.relative_to(config.workspace_root).as_posix()
    result = {
        "file_path": rel_str,
        "filename": target.name,
        "previous_size_bytes": prev_size,
        "new_size_bytes": len(new_bytes),
        "sha256": sha256,
        "status": "success"
    }
    _log_audit("edit_file", result)
    return result


def create_folder(folder_path: str) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Create a new directory at the specified workspace path with nested directory support.
    
    Args:
        folder_path: Relative path of directory to create within workspace.
    """
    target = validate_workspace_path(folder_path, allow_missing=True)

    is_prot, reason = is_item_protected(target)
    if is_prot:
        raise PermissionError(f"Security violation: Cannot create protected folder. {reason}")

    created = not target.exists()
    target.mkdir(parents=True, exist_ok=True)

    rel_str = target.relative_to(config.workspace_root).as_posix()
    result = {
        "folder_path": rel_str or ".",
        "created": created,
        "status": "success",
        "message": f"Directory '{rel_str}' is ready."
    }
    _log_audit("create_folder", result)
    return result


def list_directory(
    directory_path: str = "",
    filter: Optional[str] = None,
    pattern: Optional[str] = None
) -> Dict[str, Any]:
    """
    [READ-ONLY] List files and folders at any permitted workspace location.
    
    Args:
        directory_path: Optional relative directory path to list. Defaults to workspace root.
        filter: Optional name pattern or substring to filter entries (e.g. '*.parquet', 'glc').
        pattern: Alias for filter.
    """
    import fnmatch

    target = validate_workspace_path(directory_path, allow_missing=False)
    if not target.is_dir():
        raise NotADirectoryError(f"Path '{directory_path}' is not a directory.")

    match_pat = filter or pattern
    entries = []
    for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if match_pat:
            name_lower = item.name.lower()
            pat_lower = match_pat.lower()
            if not (fnmatch.fnmatch(name_lower, pat_lower) or pat_lower in name_lower):
                continue

        is_prot, _ = is_item_protected(item)
        rel_str = item.relative_to(config.workspace_root).as_posix()
        try:
            st = item.stat()
            entries.append({
                "name": item.name,
                "relative_path": rel_str,
                "is_directory": item.is_dir(),
                "size_bytes": st.st_size if item.is_file() else None,
                "modified_time": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(),
                "is_protected": is_prot
            })
        except Exception:
            continue

    rel_dir = target.relative_to(config.workspace_root).as_posix()
    return {
        "directory": rel_dir or ".",
        "filter": match_pat,
        "total_items": len(entries),
        "items": entries
    }


def preview_deletion(item_path: str) -> Dict[str, Any]:
    """
    [READ-ONLY] Return a comprehensive deletion preview for any workspace file or folder prior to deletion.
    Inspects affected counts, size, git tracking status, and data protection rules.
    
    Args:
        item_path: Relative path to file or folder to preview.
    """
    target = validate_workspace_path(item_path, allow_missing=False)
    return _get_deletion_preview(target)


# =========================================================================
# 2. FILE AND FOLDER DELETION & QUARANTINE
# =========================================================================

def delete_file(file_path: str, quarantine: bool = True) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Delete a specified file. Defaults to moving the file into quarantine for safe recovery.
    Permanent deletion without quarantine is prohibited through this tool; use permanently_delete_item.
    
    Args:
        file_path: Relative path to the file to delete.
        quarantine: Move file to quarantine instead of permanent deletion (default: True).
    """
    target = validate_workspace_path(file_path, allow_missing=False)

    if not target.is_file():
        raise ValueError(f"Path '{file_path}' is a directory. Use delete_folder instead.")

    is_prot, reason = is_item_protected(target)
    if is_prot:
        raise PermissionError(f"Security violation: Cannot delete protected file. {reason}")

    if not quarantine:
        raise PermissionError(
            "Security violation: Direct permanent deletion is prohibited. "
            "Files must be moved to quarantine by default, or deleted with explicit approval via 'permanently_delete_item'."
        )

    # 1. Preview
    preview = _get_deletion_preview(target)

    # 2. Quarantine
    quarantine_id = f"quarantine_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    q_dir = config.quarantine_dir / quarantine_id
    q_dir.mkdir(parents=True, exist_ok=True)

    rel_str = target.relative_to(config.workspace_root).as_posix()
    q_dest = q_dir / target.name
    shutil.move(str(target), str(q_dest))

    manifest = {
        "quarantine_id": quarantine_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "item_type": "file",
        "original_path": rel_str,
        "item_name": target.name,
        "total_files": 1,
        "total_size_bytes": preview["total_size_bytes"],
        "quarantine_rel_path": target.name,
        "status": "quarantined"
    }
    (q_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    result = {
        "status": "quarantined",
        "quarantine_id": quarantine_id,
        "preview": preview,
        "message": f"File '{rel_str}' was moved to quarantine. Restore anytime using restore_deleted_item('{quarantine_id}')."
    }
    _log_audit("delete_file", result)
    return result


def delete_folder(folder_path: str, quarantine: bool = True) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Remove a specified directory. Inspects all affected subdirectories and files before deletion.
    Defaults to moving the entire directory into quarantine for complete recovery.
    
    Args:
        folder_path: Relative path to the folder to delete.
        quarantine: Move folder to quarantine instead of permanent deletion (default: True).
    """
    target = validate_workspace_path(folder_path, allow_missing=False)

    if not target.is_dir():
        raise ValueError(f"Path '{folder_path}' is a file. Use delete_file instead.")

    # Never delete workspace root
    if target.resolve() == config.workspace_root.resolve():
        raise PermissionError("Security violation: Accidental deletion of entire repository/workspace root is strictly blocked.")

    is_prot, reason = is_item_protected(target)
    if is_prot:
        raise PermissionError(f"Security violation: Cannot delete protected folder. {reason}")

    if not quarantine:
        raise PermissionError(
            "Security violation: Direct permanent deletion is prohibited. "
            "Folders must be moved to quarantine by default, or deleted with explicit approval via 'permanently_delete_item'."
        )

    # 1. Preview
    preview = _get_deletion_preview(target)
    if preview["contains_protected_data"]:
        raise PermissionError(f"Security violation: Directory contains protected data: {preview['protection_reason']}")

    # 2. Quarantine
    quarantine_id = f"quarantine_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    q_dir = config.quarantine_dir / quarantine_id
    q_dir.mkdir(parents=True, exist_ok=True)

    rel_str = target.relative_to(config.workspace_root).as_posix()
    q_dest = q_dir / target.name
    shutil.move(str(target), str(q_dest))

    manifest = {
        "quarantine_id": quarantine_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "item_type": "folder",
        "original_path": rel_str,
        "item_name": target.name,
        "total_files": preview["affected_files_count"],
        "total_subdirs": preview["affected_subdirs_count"],
        "total_size_bytes": preview["total_size_bytes"],
        "quarantine_rel_path": target.name,
        "status": "quarantined"
    }
    (q_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    result = {
        "status": "quarantined",
        "quarantine_id": quarantine_id,
        "preview": preview,
        "message": f"Folder '{rel_str}' ({preview['affected_files_count']} files) moved to quarantine. Restore using restore_deleted_item('{quarantine_id}')."
    }
    _log_audit("delete_folder", result)
    return result


def restore_deleted_item(quarantine_id: str = "", item_path: str = "") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Restore previously quarantined files or folders back to their exact original workspace locations.
    
    Args:
        quarantine_id: Identifier of the quarantine session (e.g. 'quarantine_20261122_154500_abc123').
        item_path: Optional original relative path to find the latest quarantine session for.
    """
    q_dir = None

    if quarantine_id and quarantine_id.strip():
        clean_id = "".join(c for c in quarantine_id.strip() if c.isalnum() or c in ("-", "_"))
        target_q = config.quarantine_dir / clean_id
        if target_q.is_dir() and (target_q / "manifest.json").is_file():
            q_dir = target_q
    elif item_path and item_path.strip():
        # Search backwards through quarantine sessions for matching original path
        clean_item = item_path.strip().replace("\\", "/")
        sessions = sorted(config.quarantine_dir.iterdir(), reverse=True)
        for s in sessions:
            if s.is_dir() and (s / "manifest.json").is_file():
                try:
                    m = json.loads((s / "manifest.json").read_text(encoding="utf-8"))
                    if m.get("original_path") == clean_item and m.get("status") == "quarantined":
                        q_dir = s
                        break
                except Exception:
                    pass

    if not q_dir:
        raise FileNotFoundError(
            f"No matching active quarantine session found for ID '{quarantine_id}' or path '{item_path}'."
        )

    manifest_file = q_dir / "manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))

    orig_rel = manifest.get("original_path")
    q_rel = manifest.get("quarantine_rel_path")
    if not orig_rel or not q_rel:
        raise ValueError("Corrupt quarantine manifest: missing path fields.")

    src = q_dir / q_rel
    dest = config.workspace_root / orig_rel

    if not src.exists():
        raise FileNotFoundError(f"Quarantined source item not found in {src}.")

    if dest.exists():
        raise FileExistsError(f"Cannot restore: Target location '{orig_rel}' already exists in workspace.")

    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))

    manifest["status"] = "restored"
    manifest["restored_at"] = datetime.now(timezone.utc).isoformat()
    manifest_file.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    result = {
        "status": "restored",
        "quarantine_id": manifest.get("quarantine_id"),
        "restored_path": orig_rel,
        "item_type": manifest.get("item_type"),
        "total_files_restored": manifest.get("total_files", 1),
        "message": f"Successfully restored '{orig_rel}' back into the workspace."
    }
    _log_audit("restore_deleted_item", result)
    return result


def permanently_delete_item(item_path: str, confirm_permanent_delete: bool = False) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Permanently delete a file or folder ONLY with explicit, separate human approval.
    Never permanent by default. Protected files, databases, datasets, and repository root are strictly blocked.
    
    Args:
        item_path: Relative path to file or folder to permanently delete.
        confirm_permanent_delete: Explicit confirmation flag (must be True).
    """
    if not confirm_permanent_delete:
        raise PermissionError(
            "Permanent deletion rejected. You must explicitly set 'confirm_permanent_delete=True' "
            "to approve irreversible destruction."
        )

    target = validate_workspace_path(item_path, allow_missing=False)

    # Never delete workspace root
    if target.resolve() == config.workspace_root.resolve():
        raise PermissionError("Security violation: Permanent deletion of workspace root is strictly blocked.")

    is_prot, reason = is_item_protected(target)
    if is_prot:
        raise PermissionError(f"Security violation: Cannot permanently delete protected item. {reason}")

    preview = _get_deletion_preview(target)
    if preview["contains_protected_data"]:
        raise PermissionError(f"Security violation: Item contains protected data: {preview['protection_reason']}")

    rel_str = target.relative_to(config.workspace_root).as_posix()

    if target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(str(target))

    result = {
        "status": "permanently_deleted",
        "path": rel_str,
        "preview": preview,
        "message": f"Item '{rel_str}' has been PERMANENTLY deleted from the filesystem."
    }
    _log_audit("permanently_delete_item", result)
    return result
