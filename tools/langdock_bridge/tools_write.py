"""
Write MCP Tools for TerraSentinel Langdock Bridge.
All operations modify workspace source code and require confirmation in Langdock.
Strictly blocks access or overwrite of denied paths and sensitive files.
"""

import hashlib
from pathlib import Path
from typing import Dict, Any

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    is_path_denied
)


def write_file(file_path: str, content: str, overwrite: bool = True) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Create or update permitted project files inside the TerraSentinel workspace.
    
    Args:
        file_path: Relative path to destination file within workspace.
        content: Text content to write.
        overwrite: Whether to overwrite existing file if it exists. Default True.
    """
    target = validate_workspace_path(file_path, allow_missing=True)

    # Double check deny rules on destination target
    if is_path_denied(target):
        raise PermissionError(f"Security violation: Writing to protected file '{target.name}' is prohibited.")

    if target.exists() and not overwrite:
        raise FileExistsError(f"File '{file_path}' already exists and overwrite is set to False.")

    # Create parent directories safely
    target.parent.mkdir(parents=True, exist_ok=True)

    # Write content as UTF-8
    target.write_text(content, encoding="utf-8")

    # Compute hash of written file
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()

    return {
        "file_path": str(target.relative_to(config.workspace_root)).replace("\\", "/"),
        "bytes_written": len(content.encode("utf-8")),
        "sha256": sha256,
        "status": "success",
        "action": "overwritten" if target.exists() else "created"
    }


def apply_patch(file_path: str, target: str, replacement: str) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Apply targeted source-code changes to a permitted file by replacing an exact text block.
    
    Args:
        file_path: Relative path to existing file inside workspace.
        target: Exact string sequence to find and replace.
        replacement: Complete drop-in replacement text.
    """
    target_file = validate_workspace_path(file_path, allow_missing=False)

    if is_path_denied(target_file):
        raise PermissionError(f"Security violation: Patching protected file '{target_file.name}' is prohibited.")

    if not target_file.is_file():
        raise ValueError(f"Path '{file_path}' is not a file.")

    content = target_file.read_text(encoding="utf-8")

    if target not in content:
        raise ValueError(
            f"Patch failed: Target block not found in '{file_path}'. "
            "Ensure whitespace and indentation match the file exactly."
        )

    occurrences = content.count(target)
    new_content = content.replace(target, replacement)

    target_file.write_text(new_content, encoding="utf-8")

    return {
        "file_path": str(target_file.relative_to(config.workspace_root)).replace("\\", "/"),
        "replacements_made": occurrences,
        "status": "success",
        "new_size_bytes": len(new_content.encode("utf-8"))
    }


def create_directory(dir_path: str) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Create a new directory inside the TerraSentinel workspace.
    
    Args:
        dir_path: Relative path of directory to create within workspace.
    """
    target = validate_workspace_path(dir_path, allow_missing=True)

    if is_path_denied(target):
        raise PermissionError(f"Security violation: Creating directory with protected name '{target.name}' is prohibited.")

    if target.exists() and not target.is_dir():
        raise ValueError(f"Path '{dir_path}' already exists and is not a directory.")

    created = not target.exists()
    target.mkdir(parents=True, exist_ok=True)

    return {
        "directory_path": str(target.relative_to(config.workspace_root)).replace("\\", "/"),
        "created": created,
        "status": "success"
    }
