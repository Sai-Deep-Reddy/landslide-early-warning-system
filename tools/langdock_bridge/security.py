"""
Security subsystem for TerraSentinel Langdock Development Access Bridge.
Enforces filesystem containment, deny-listing of sensitive files,
command allowlisting, secret redaction, and argument sanitization.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

from tools.langdock_bridge.config import config

# Deny patterns: Any file/directory matching these patterns is blocked from read/write/inspect
DENY_FILENAME_PATTERNS = [
    re.compile(r"^\.env(\..+)?$", re.IGNORECASE),               # .env, .env.local, .env.production, etc.
    re.compile(r".*\.(key|pem|pfx|p12|keystore)$", re.IGNORECASE), # Certificates & private keys
    re.compile(r"^(id_rsa|id_ed25519|id_dsa|id_ecdsa)(\..+)?$", re.IGNORECASE), # SSH keys
    re.compile(r".*\.(db|sqlite|sqlite3)$", re.IGNORECASE),      # SQLite databases
    re.compile(r".*password.*", re.IGNORECASE),                  # Password files
    re.compile(r".*(credential|secret|token).*\.(json|yaml|yml|txt|env)$", re.IGNORECASE), # Secret config files
    re.compile(r".*\.(joblib|pkl|onnx)$", re.IGNORECASE),        # ML Model artifacts
]

# Deny path segment patterns: Blocks traversal into personal, system, or sensitive directories
DENY_PATH_SEGMENTS = [
    ".git",                                                      # Raw git database internals
    ".ssh",
    "AppData",
    "User Data",
    "Chrome",
    "Edge",
    "Mozilla",
    "Windows",
    "System32",
    "Program Files",
    "uploads",                                                   # Private community uploads
    "private_photos",
    "community_uploads",
]

# Sensitive project-specific relative paths that must never be modified or deleted
PROTECTED_PROJECT_PATHS = [
    "terrasentinel.db",
    "artifacts",
    "data",
    "backend/app/data/dem",
    "backend/app/data/models",
    "backend/app/data/gsi_landslides.json",
    "backend/app/data/sikkim_susceptibility.geojson",
]

# Patterns for secret redaction in output text
SECRET_PATTERNS = [
    (re.compile(r"(X-API-Key|api[_-]?key|secret|token|password|bearer|auth[_-]?token)\s*[:=]\s*['\"]?([A-Za-z0-9_\-\.]{8,})['\"]?", re.IGNORECASE), r"\1: [REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z0-9_-]+ PRIVATE KEY-----[\s\S]+?-----END [A-Z0-9_-]+ PRIVATE KEY-----"), "[REDACTED PRIVATE KEY]"),
    (re.compile(r"ghp_[A-Za-z0-9]{36}"), "[REDACTED GITHUB TOKEN]"),
    (re.compile(r"glpat-[A-Za-z0-9_\-]{20}"), "[REDACTED GITLAB TOKEN]"),
]


def redact_secrets(val: Any) -> Any:
    """Redact sensitive patterns (tokens, passwords, keys) recursively from text, dicts, and lists."""
    if val is None:
        return None
    if isinstance(val, dict):
        return {k: redact_secrets(v) for k, v in val.items()}
    if isinstance(val, list):
        return [redact_secrets(item) for item in val]
    if isinstance(val, (int, float, bool)):
        return val

    text = str(val)
    if not text:
        return text
    # Also explicitly redact the current active bridge API key
    if config.api_key and len(config.api_key) > 6:
        text = text.replace(config.api_key, "[REDACTED_API_KEY]")
    for pattern, repl in SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def is_path_denied(path: Path) -> bool:
    """Check if a path matches any denied security patterns."""
    name = path.name
    # Check filename patterns
    for pat in DENY_FILENAME_PATTERNS:
        if pat.match(name):
            return True

    # Check path segments
    parts = path.parts
    for seg in DENY_PATH_SEGMENTS:
        if seg in parts:
            return True

    return False


def is_item_protected(path: Path) -> tuple[bool, str]:
    """
    Check if a file or directory is protected against deletion, modification, or exposure.
    Returns (is_protected, reason).
    """
    ws_resolved = config.workspace_root.resolve()
    try:
        resolved = path.resolve()
    except Exception:
        resolved = path

    # 1. Workspace root cannot be modified or deleted
    if resolved == ws_resolved:
        return True, "Protected: Workspace root directory cannot be modified or deleted."

    # 2. Check general deny rules (.env, *.db, keys, passwords, models)
    if is_path_denied(resolved):
        return True, f"Protected: File or directory '{resolved.name}' matches restricted security pattern."

    # 3. Check relative protected paths inside workspace
    try:
        rel = resolved.relative_to(ws_resolved).as_posix()
        for prot in PROTECTED_PROJECT_PATHS:
            if rel == prot or rel.startswith(prot + "/"):
                return True, f"Protected: '{rel}' is an essential TerraSentinel dataset, model artifact, or database."
            # Also prevent deleting parent folders that contain protected paths
            if (ws_resolved / prot).is_relative_to(resolved):
                return True, f"Protected: Directory '{rel}' contains essential TerraSentinel protected data ('{prot}')."
    except Exception:
        pass

    # 4. If directory, recursively check if any protected item exists inside it
    if resolved.is_dir():
        for prot_name in (".git", ".env"):
            if (resolved / prot_name).exists():
                return True, f"Protected: Directory contains protected '{prot_name}' item."

    return False, ""


def validate_workspace_path(path_str: str, allow_missing: bool = False) -> Path:
    """
    Validate that path_str points strictly inside the TerraSentinel workspace root.
    Protects against directory traversal, symlink escapes, and Windows reparse points.
    """
    if not path_str or not path_str.strip():
        return config.workspace_root

    # Clean input
    clean_str = path_str.strip()
    
    # Check for obvious traversal sequences
    if ".." in clean_str.replace("\\", "/").split("/"):
        # Check if it attempts to escape
        pass

    target = Path(clean_str)
    if not target.is_absolute():
        target = config.workspace_root / target

    # Resolve canonical path (resolves symlinks, reparse points, relative dots)
    try:
        resolved = target.resolve()
    except Exception as e:
        raise PermissionError(f"Security violation: Cannot resolve path '{path_str}': {e}")

    ws_resolved = config.workspace_root.resolve()

    # Containment check
    try:
        is_contained = resolved.is_relative_to(ws_resolved)
    except AttributeError:
        # Fallback for older python if needed
        is_contained = str(resolved).lower().startswith(str(ws_resolved).lower())

    if not is_contained:
        raise PermissionError(
            f"Security violation: Path '{path_str}' escapes TerraSentinel workspace '{ws_resolved}'."
        )

    # Check existence if required
    if not allow_missing and not resolved.exists():
        raise FileNotFoundError(f"File or directory not found: '{path_str}'")

    # Check deny rules
    if is_path_denied(resolved):
        raise PermissionError(
            f"Security violation: Access to protected file or pattern '{resolved.name}' is strictly denied."
        )

    return resolved


# Allowlisted base commands and their allowed argument patterns
ALLOWLISTED_COMMANDS = {
    "python": [
        re.compile(r"^pytest(\s+.*)?$"),
        re.compile(r"^compileall(\s+.*)?$"),
        re.compile(r"^pip\s+install\s+-r\s+[A-Za-z0-9_\-\.\/\\]+(\.txt)?$"),
    ],
    "git": [
        re.compile(r"^status(\s+.*)?$"),
        re.compile(r"^diff(\s+.*)?$"),
        re.compile(r"^log(\s+.*)?$"),
    ],
    "docker": [
        re.compile(r"^compose\s+config(\s+.*)?$"),
        re.compile(r"^compose\s+build(\s+.*)?$"),
        re.compile(r"^build(\s+.*)?$"),
        re.compile(r"^ps(\s+.*)?$"),
        re.compile(r"^--version$"),
        re.compile(r"^version$"),
    ],
    "docker-compose": [
        re.compile(r"^(-f\s+[A-Za-z0-9_\-\.\/\\]+\s+)?config(\s+.*)?$"),
        re.compile(r"^(-f\s+[A-Za-z0-9_\-\.\/\\]+\s+)?build(\s+.*)?$"),
        re.compile(r"^(-f\s+[A-Za-z0-9_\-\.\/\\]+\s+)?ps(\s+.*)?$"),
        re.compile(r"^(-f\s+[A-Za-z0-9_\-\.\/\\]+\s+)?up(\s+.*)?$"),
        re.compile(r"^(-f\s+[A-Za-z0-9_\-\.\/\\]+\s+)?down(\s+.*)?$"),
        re.compile(r"^version(\s+.*)?$"),
        re.compile(r"^--version$"),
    ]
}


def sanitize_and_validate_command(cmd_args: List[str]) -> List[str]:
    """
    Ensure the command matches strict project allowlist.
    Disallows shell execution, arbitrary commands, and command injection characters.
    """
    if not cmd_args:
        raise ValueError("Empty command list.")

    prog = Path(cmd_args[0]).name.lower()
    if prog.endswith(".exe"):
        prog = prog[:-4]

    # Map python variations
    if prog.startswith("python"):
        prog = "python"

    if prog not in ALLOWLISTED_COMMANDS:
        raise PermissionError(
            f"Command execution denied: Executable '{prog}' is not allowlisted. "
            f"Allowed: {list(ALLOWLISTED_COMMANDS.keys())}"
        )

    # Build argument string for pattern check
    subargs = cmd_args[1:]
    # If python -m ..., skip -m for matching
    if prog == "python" and len(subargs) >= 2 and subargs[0] == "-m":
        arg_check = " ".join(subargs[1:])
    else:
        arg_check = " ".join(subargs)

    allowed = False
    for pat in ALLOWLISTED_COMMANDS[prog]:
        if pat.match(arg_check):
            allowed = True
            break

    if not allowed:
        raise PermissionError(
            f"Command execution denied: Arguments '{arg_check}' for '{prog}' do not match allowed operations."
        )

    # Disallow injection characters in all arguments
    injection_chars = [";", "&", "|", "`", "$", "\n", "\r"]
    for arg in subargs:
        for ch in injection_chars:
            if ch in arg:
                raise PermissionError(f"Command execution denied: Prohibited character '{ch}' in argument '{arg}'")

    return cmd_args


def run_contained_command(
    cmd_args: List[str],
    cwd: Optional[Path] = None,
    timeout: int = 60,
    max_output_size: int = 65536
) -> Dict[str, Any]:
    """
    Run an allowlisted command safely with shell=False, timeout, output limit, and secret redaction.
    """
    validated_cmd = sanitize_and_validate_command(cmd_args)
    target_cwd = cwd or config.workspace_root

    # Ensure no environment variables containing secrets are leaked
    env = os.environ.copy()
    # Strip any potential sensitive environment variables
    for k in list(env.keys()):
        if any(x in k.lower() for x in ["secret", "token", "password", "aws_", "api_key", "ssh_"]):
            env.pop(k, None)

    try:
        proc = subprocess.run(
            validated_cmd,
            cwd=str(target_cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=False,
            timeout=timeout,
            env=env
        )
        stdout = redact_secrets(proc.stdout)
        stderr = redact_secrets(proc.stderr)

        # Output truncation
        truncated = False
        if len(stdout) > max_output_size:
            stdout = stdout[:max_output_size] + f"\n... [Output truncated after {max_output_size} characters]"
            truncated = True
        if len(stderr) > max_output_size:
            stderr = stderr[:max_output_size] + f"\n... [Error output truncated after {max_output_size} characters]"
            truncated = True

        return {
            "exit_code": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "truncated": truncated,
            "success": proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout} seconds.",
            "truncated": False,
            "success": False
        }
    except Exception as e:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Execution error: {redact_secrets(str(e))}",
            "truncated": False,
            "success": False
        }
