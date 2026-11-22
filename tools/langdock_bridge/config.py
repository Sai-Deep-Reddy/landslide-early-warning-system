"""
Configuration manager for TerraSentinel Langdock Development Access Bridge.
Handles secure API key loading, workspace paths, and server binding parameters.
"""

import os
import secrets
from pathlib import Path
from typing import Optional

# Canonical workspace root is the landslide-early-warning-system directory
DEFAULT_WORKSPACE = Path(__file__).resolve().parent.parent.parent
GLOBAL_CONFIG_DIR = Path.home() / ".terrasentinel"
GLOBAL_ENV_FILE = GLOBAL_CONFIG_DIR / "bridge.env"


def generate_secure_api_key() -> str:
    """Generate a 64-character cryptographically secure hex key."""
    return secrets.token_hex(32)


def mask_key(key: Optional[str]) -> str:
    """Mask key for safe logging/display. Never prints complete key."""
    if not key:
        return "<NOT_SET>"
    if len(key) <= 8:
        return "****"
    return f"{key[:4]}...{key[-4:]}"


class BridgeConfig:
    def __init__(self):
        self.config_dir = GLOBAL_CONFIG_DIR
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.env_file = GLOBAL_ENV_FILE

        # Load values from env or global config file
        self._load_from_env_file()

        # Workspace path
        ws_env = os.environ.get("TERRASENTINEL_WORKSPACE")
        self.workspace_root = Path(ws_env).resolve() if ws_env else DEFAULT_WORKSPACE.resolve()

        # Binding configuration
        raw_host = os.environ.get("TERRASENTINEL_MCP_HOST", "127.0.0.1")
        if raw_host in ("0.0.0.0", "::", "*"):
            raise ValueError("Binding to 0.0.0.0 or wildcard is strictly prohibited for security reasons.")
        self.host = "127.0.0.1"
        self.port = int(os.environ.get("TERRASENTINEL_MCP_PORT", "8010"))

        # API key
        self.api_key = os.environ.get("TERRASENTINEL_API_KEY")
        if not self.api_key:
            self.api_key = self._get_or_create_key()

        # Project python executable (defaults to python on PATH or active venv)
        self.project_python = os.environ.get("TERRASENTINEL_PROJECT_PYTHON") or "python"

        # Runtime logs and background job persistence directory (strictly outside source repository)
        self.runtime_dir = self.config_dir / "runtime"
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_dir = self.config_dir / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.quarantine_dir = self.config_dir / "quarantine"
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.backend_log_file = self.runtime_dir / "backend_runtime.log"
        self.backend_pid_file = self.runtime_dir / "backend.pid"
        self.server_pid_file = self.runtime_dir / "mcp_server.pid"
        self.tunnel_url_file = self.runtime_dir / "tunnel_url.txt"

    def _load_from_env_file(self):
        if self.env_file.is_file():
            try:
                for line in self.env_file.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k not in os.environ:
                            os.environ[k] = v
            except Exception:
                pass

    def _get_or_create_key(self) -> str:
        new_key = generate_secure_api_key()
        os.environ["TERRASENTINEL_API_KEY"] = new_key
        # Save to global env file outside git repository
        try:
            content = (
                "# TerraSentinel Langdock Access Bridge Environment File\n"
                "# This file contains secret credentials and MUST NEVER be checked into git.\n"
                f"TERRASENTINEL_API_KEY={new_key}\n"
                f"TERRASENTINEL_MCP_HOST={self.host}\n"
                f"TERRASENTINEL_MCP_PORT={self.port}\n"
                f"TERRASENTINEL_WORKSPACE={self.workspace_root}\n"
            )
            self.env_file.write_text(content, encoding="utf-8")
        except Exception as e:
            print(f"Warning: Failed to persist API key to {self.env_file}: {e}")
        return new_key


config = BridgeConfig()
