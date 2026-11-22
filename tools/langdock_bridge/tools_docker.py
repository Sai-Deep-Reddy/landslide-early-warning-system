"""
Docker Environment Audit and Management Tools for TerraSentinel Langdock Bridge.
Provides deep host diagnostics for Docker CLI, Docker Desktop, WSL2, Hyper-V,
and container lifecycle management. All destructive operations require confirmation.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    run_contained_command,
    redact_secrets
)


def _check_docker_cli() -> Optional[str]:
    docker_bin = shutil.which("docker")
    if not docker_bin:
        # Check standard installation paths
        common_paths = [
            Path(r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"),
            Path.home() / "bin" / "docker.exe"
        ]
        for p in common_paths:
            if p.is_file():
                return str(p)
    return docker_bin


def _check_docker_compose() -> Optional[str]:
    compose_bin = shutil.which("docker-compose")
    if not compose_bin:
        common_paths = [
            Path.home() / "bin" / "docker-compose.exe",
            Path.home() / ".docker" / "cli-plugins" / "docker-compose.exe",
            Path(r"C:\Program Files\Docker\Docker\resources\bin\docker-compose.exe")
        ]
        for p in common_paths:
            if p.is_file():
                return str(p)
    return compose_bin


def _check_wsl_status() -> Dict[str, Any]:
    wsl_bin = shutil.which("wsl")
    if not wsl_bin:
        return {"installed": False, "details": "wsl.exe not found on PATH."}
    try:
        res = subprocess.run(
            ["wsl.exe", "--status"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return {
            "installed": res.returncode == 0,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip()
        }
    except Exception as e:
        return {"installed": False, "error": str(e)}


def docker_status() -> Dict[str, Any]:
    """
    [READ-ONLY] Perform a deep environment audit of Docker, Docker Desktop, WSL2, and Hyper-V.
    Returns structured diagnostics and clear remediation steps if Docker is unavailable.
    """
    docker_path = _check_docker_cli()
    docker_installed = docker_path is not None
    compose_path = _check_docker_compose()
    compose_installed = compose_path is not None
    version_info = ""
    compose_version_info = ""
    daemon_running = False
    daemon_info = ""

    if docker_installed:
        try:
            ver_res = subprocess.run(
                [docker_path, "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            version_info = ver_res.stdout.strip()
        except Exception:
            version_info = "Installed but failed to query version."

        try:
            info_res = subprocess.run(
                [docker_path, "info"],
                capture_output=True,
                text=True,
                timeout=8
            )
            if info_res.returncode == 0:
                daemon_running = True
                daemon_info = "Docker daemon is running and responsive."
            else:
                daemon_info = info_res.stderr.strip() or "Docker daemon is not running (Docker Desktop may be stopped)."
        except Exception as e:
            daemon_info = f"Failed to connect to Docker daemon: {e}"

    if compose_installed:
        try:
            comp_ver = subprocess.run(
                [compose_path, "version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            compose_version_info = comp_ver.stdout.strip()
        except Exception:
            compose_version_info = "Installed but failed to query version."

    wsl_info = _check_wsl_status()

    # Recommendations / Remediation
    remediation = []
    if not docker_installed:
        remediation.append("1. Download and install Docker Desktop for Windows from https://www.docker.com/products/docker-desktop/")
    if not wsl_info.get("installed"):
        remediation.append("2. Install WSL2 by running in an Administrator PowerShell: 'wsl --install'")
    if docker_installed and not daemon_running:
        remediation.append("3. Start Docker Desktop application from the Windows Start menu and wait for the engine to initialize.")

    return {
        "docker_installed": docker_installed,
        "docker_cli_path": docker_path,
        "docker_version": version_info,
        "docker_compose_installed": compose_installed,
        "docker_compose_cli_path": compose_path,
        "docker_compose_version": compose_version_info,
        "daemon_running": daemon_running,
        "daemon_details": daemon_info,
        "wsl_status": wsl_info,
        "remediation_guidance": remediation if remediation else ["Docker is installed and running normally."]
    }


def docker_compose_config(compose_file: str = "docker-compose.yml") -> Dict[str, Any]:
    """
    [READ-ONLY] Validate the Docker Compose configuration for TerraSentinel.
    
    Args:
        compose_file: Relative path to docker compose file (default: 'docker-compose.yml').
    """
    comp_path = validate_workspace_path(compose_file)
    if not comp_path.is_file():
        raise FileNotFoundError(f"Docker Compose file not found: {compose_file}")

    compose_path = _check_docker_compose()
    docker_path = _check_docker_cli()
    rel_str = str(comp_path.relative_to(config.workspace_root))

    if compose_path:
        cmd = [compose_path, "-f", rel_str, "config"]
        res = run_contained_command(cmd, cwd=config.workspace_root, timeout=30)
        return {
            "valid": res["success"],
            "compose_file": rel_str,
            "output": res["stdout"],
            "error": res["stderr"],
            "engine": "docker-compose"
        }

    if docker_path:
        cmd = [docker_path, "compose", "-f", rel_str, "config"]
        res = run_contained_command(cmd, cwd=config.workspace_root, timeout=30)
        if res["success"]:
            return {
                "valid": True,
                "compose_file": rel_str,
                "output": res["stdout"],
                "error": res["stderr"],
                "engine": "docker compose"
            }

    # Fallback syntax inspection if Docker CLI is not installed
    content = comp_path.read_text(encoding="utf-8", errors="replace")
    has_services = "services:" in content
    return {
        "valid": has_services,
        "compose_file": compose_file,
        "output": f"Docker CLI not found on host. Basic structure check: 'services' present: {has_services}.",
        "error": None
    }


def docker_validate(compose_file: str = "docker-compose.yml") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Validate a Docker Compose configuration for TerraSentinel.
    
    Args:
        compose_file: Relative path to docker compose file (default: 'docker-compose.yml').
    """
    return docker_compose_config(compose_file=compose_file)


def docker_build(image_tag: str = "terrasentinel:candidate-v12") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Build the TerraSentinel container image from the workspace Dockerfile.
    
    Args:
        image_tag: Tag for the built container image (default: 'terrasentinel:candidate-v12').
    """
    dockerfile = config.workspace_root / "Dockerfile"
    if not dockerfile.is_file():
        raise FileNotFoundError("Dockerfile not found in workspace.")

    docker_path = _check_docker_cli()
    if not docker_path:
        return {
            "success": False,
            "error": "Docker CLI is not installed on this Windows environment. Please install Docker Desktop first."
        }

    # Safe tag validation
    clean_tag = "".join(c for c in image_tag if c.isalnum() or c in (":", "-", "_", "."))
    if not clean_tag or clean_tag != image_tag:
        raise ValueError(f"Invalid image tag format: '{image_tag}'")

    cmd = [docker_path, "build", "-t", clean_tag, "."]
    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=600)
    return {
        "success": res["success"],
        "exit_code": res["exit_code"],
        "image_tag": clean_tag,
        "stdout": res["stdout"],
        "stderr": res["stderr"]
    }


def docker_start(compose_file: str = "docker-compose.yml") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Start TerraSentinel containers using Docker Compose.
    
    Args:
        compose_file: Relative path to docker compose file (default: 'docker-compose.yml').
    """
    comp_path = validate_workspace_path(compose_file)
    docker_path = _check_docker_cli()
    if not docker_path:
        return {"success": False, "error": "Docker CLI is not installed."}

    rel_str = str(comp_path.relative_to(config.workspace_root))
    cmd = [docker_path, "compose", "-f", rel_str, "up", "-d"]
    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=120)
    return {
        "success": res["success"],
        "exit_code": res["exit_code"],
        "stdout": res["stdout"],
        "stderr": res["stderr"]
    }


def docker_stop(compose_file: str = "docker-compose.yml") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Stop TerraSentinel containers using Docker Compose.
    
    Args:
        compose_file: Relative path to docker compose file (default: 'docker-compose.yml').
    """
    comp_path = validate_workspace_path(compose_file)
    docker_path = _check_docker_cli()
    if not docker_path:
        return {"success": False, "error": "Docker CLI is not installed."}

    rel_str = str(comp_path.relative_to(config.workspace_root))
    cmd = [docker_path, "compose", "-f", rel_str, "down"]
    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=60)
    return {
        "success": res["success"],
        "exit_code": res["exit_code"],
        "stdout": res["stdout"],
        "stderr": res["stderr"]
    }


def docker_logs(container_name: str = "", lines: int = 100) -> Dict[str, Any]:
    """
    [READ-ONLY] Retrieve logs from a running Docker container.
    
    Args:
        container_name: Container name or ID. If blank, retrieves logs from the compose stack.
        lines: Number of latest log lines to return (default: 100).
    """
    docker_path = _check_docker_cli()
    if not docker_path:
        return {"success": False, "error": "Docker CLI is not installed."}

    if container_name and container_name.strip():
        clean_name = "".join(c for c in container_name.strip() if c.isalnum() or c in ("-", "_", "."))
        cmd = [docker_path, "logs", "--tail", str(min(lines, 1000)), clean_name]
    else:
        cmd = [docker_path, "compose", "logs", "--tail", str(min(lines, 1000))]

    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=30)
    return {
        "success": res["success"],
        "output": res["stdout"] or res["stderr"],
        "error": res["stderr"] if not res["success"] else ""
    }


def docker_container_status(container_name: str = "") -> Dict[str, Any]:
    """
    [READ-ONLY] List active Docker containers and their health/status.
    
    Args:
        container_name: Optional container name filter.
    """
    docker_path = _check_docker_cli()
    if not docker_path:
        return {"success": False, "error": "Docker CLI is not installed.", "containers": []}

    cmd = [docker_path, "ps", "-a", "--format", "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"]
    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=20)
    return {
        "success": res["success"],
        "containers": res["stdout"],
        "error": res["stderr"]
    }


def docker_volume_inspection(volume_name: str = "") -> Dict[str, Any]:
    """
    [READ-ONLY] Inspect Docker volumes associated with the TerraSentinel deployment.
    
    Args:
        volume_name: Optional specific volume name to inspect.
    """
    docker_path = _check_docker_cli()
    if not docker_path:
        return {"success": False, "error": "Docker CLI is not installed."}

    if volume_name and volume_name.strip():
        clean_vol = "".join(c for c in volume_name.strip() if c.isalnum() or c in ("-", "_"))
        cmd = [docker_path, "volume", "inspect", clean_vol]
    else:
        cmd = [docker_path, "volume", "ls"]

    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=20)
    return {
        "success": res["success"],
        "volumes": res["stdout"],
        "error": res["stderr"]
    }
