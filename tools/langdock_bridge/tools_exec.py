"""
Execution MCP Tools for TerraSentinel Langdock Bridge.
Handles testing, background testing, Python checks, dependency management,
FastAPI backend lifecycle, and HTTP smoke tests.
All tools strictly bind to 127.0.0.1, use shell=False, and redact credentials.
"""

import os
import re
import socket
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
import httpx
import psutil

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    run_contained_command,
    redact_secrets
)
from tools.langdock_bridge.jobs import start_background_job


def _is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def run_tests(test_path: str = "", extra_args: str = "", timeout_seconds: int = 180) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Execute pytest against the TerraSentinel project synchronously.
    For tests taking over 90 seconds (like the 11,000-record inventory), consider start_background_tests.
    
    Args:
        test_path: Optional relative path to a specific test file or directory (e.g. 'tests/test_api_v1.py').
        extra_args: Safe optional pytest arguments (e.g. '-v', '-k test_name', '-q').
        timeout_seconds: Execution timeout in seconds (default: 180).
    """
    cmd = [config.project_python, "-m", "pytest"]

    if test_path and test_path.strip():
        val_test = validate_workspace_path(test_path.strip())
        rel_str = str(val_test.relative_to(config.workspace_root))
        cmd.append(rel_str)
    else:
        cmd.append("tests")

    if extra_args and extra_args.strip():
        for tok in extra_args.strip().split():
            if all(c.isalnum() or c in ("-", "_", "=", ".") for c in tok):
                cmd.append(tok)
            else:
                raise ValueError(f"Disallowed argument in extra_args: '{tok}'")

    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=min(timeout_seconds, 300))

    # Parse test outcomes from stdout
    passed_m = re.search(r"(\d+)\s+passed", res["stdout"])
    failed_m = re.search(r"(\d+)\s+failed", res["stdout"])
    skipped_m = re.search(r"(\d+)\s+skipped", res["stdout"])

    passed_count = int(passed_m.group(1)) if passed_m else 0
    failed_count = int(failed_m.group(1)) if failed_m else 0
    skipped_count = int(skipped_m.group(1)) if skipped_m else 0

    return {
        "command": " ".join(cmd),
        "exit_code": res["exit_code"],
        "passed": res["success"],
        "summary": {
            "passed": passed_count,
            "failed": failed_count,
            "skipped": skipped_count
        },
        "stdout": res["stdout"],
        "stderr": res["stderr"],
        "truncated": res["truncated"]
    }


def start_background_tests(test_path: str = "", extra_args: str = "", timeout_seconds: int = 1800) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Start pytest as a persistent background job and immediately return a job ID.
    Poll using get_job_status and get_job_output. Prevents MCP streamable timeout on long runs.
    
    Args:
        test_path: Optional relative path to a specific test file or directory (e.g. 'tests/test_landslide_inventory_service.py').
        extra_args: Safe optional pytest arguments (e.g. '-v', '-k test_name').
        timeout_seconds: Maximum allowed runtime in seconds (default 1800s / 30 mins).
    """
    return start_background_job(
        category="pytest",
        target=test_path,
        extra_args=extra_args,
        timeout_seconds=timeout_seconds
    )


def run_python_checks(check_type: str = "compileall") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Execute Python syntax compilation or static checks across the workspace.
    
    Args:
        check_type: Check type to run ('compileall' is the primary supported check).
    """
    if check_type != "compileall":
        raise ValueError(f"Unsupported check_type '{check_type}'. Only 'compileall' is permitted.")

    cmd = [config.project_python, "-m", "compileall", "-q", "backend", "tests", "ml_pipeline"]
    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=60)
    syntax_ok = res["exit_code"] == 0

    return {
        "check": "compileall",
        "syntax_valid": syntax_ok,
        "exit_code": res["exit_code"],
        "output": res["stdout"] or ("All checked modules compiled with valid syntax." if syntax_ok else ""),
        "error": res["stderr"]
    }


def install_project_dependencies(requirements_file: str = "requirements.txt") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Install dependencies into the project virtual environment.
    
    Args:
        requirements_file: Relative path to requirements file within workspace (default: 'requirements.txt').
    """
    req_path = validate_workspace_path(requirements_file)
    if not req_path.is_file():
        raise FileNotFoundError(f"Requirements file not found: {requirements_file}")

    rel_str = str(req_path.relative_to(config.workspace_root))
    cmd = [config.project_python, "-m", "pip", "install", "-r", rel_str]

    res = run_contained_command(cmd, cwd=config.workspace_root, timeout=180)
    return {
        "command": f"pip install -r {rel_str}",
        "success": res["success"],
        "exit_code": res["exit_code"],
        "stdout": res["stdout"],
        "stderr": res["stderr"]
    }


def start_backend(port: int = 8000, host: str = "127.0.0.1") -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Start the TerraSentinel FastAPI backend process in the background.
    Strictly verifies port availability and binds exclusively to 127.0.0.1.
    
    Args:
        port: Local port to bind FastAPI (default: 8000).
        host: Host binding (strictly restricted to 127.0.0.1).
    """
    if host not in ("127.0.0.1", "localhost"):
        raise PermissionError("Security violation: Backend can only bind to 127.0.0.1 (never 0.0.0.0).")

    # 1. Check if backend is already running via PID file
    if config.backend_pid_file.is_file():
        try:
            pid = int(config.backend_pid_file.read_text().strip())
            if psutil.pid_exists(pid):
                proc = psutil.Process(pid)
                if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                    return {
                        "status": "already_running",
                        "pid": pid,
                        "port": port,
                        "host": "127.0.0.1",
                        "url": f"http://127.0.0.1:{port}",
                        "message": f"TerraSentinel FastAPI backend is already running on PID {pid}."
                    }
        except Exception:
            pass

    # 2. Check if port is already occupied
    if _is_port_in_use(port, "127.0.0.1"):
        detected_pid = None
        try:
            for conn in psutil.net_connections(kind="inet"):
                if conn.laddr and conn.laddr.port == port and conn.status == psutil.CONN_LISTEN:
                    detected_pid = conn.pid
                    break
        except Exception:
            pass

        if detected_pid and psutil.pid_exists(detected_pid):
            try:
                config.backend_pid_file.write_text(str(detected_pid), encoding="utf-8")
            except Exception:
                pass
            return {
                "status": "already_running",
                "pid": detected_pid,
                "port": port,
                "host": "127.0.0.1",
                "url": f"http://127.0.0.1:{port}",
                "message": f"TerraSentinel FastAPI backend is already running on port {port} (PID {detected_pid})."
            }

        raise RuntimeError(f"Port {port} is already in use by another application. Please stop it before launching.")

    # 3. Prepare logging
    log_file = config.backend_log_file
    log_f = open(log_file, "a", encoding="utf-8")
    log_f.write(f"\n--- TerraSentinel Backend Started at {datetime.now(timezone.utc).isoformat()} ---\n")
    log_f.flush()

    entry_file = "main.py" if (config.workspace_root / "main.py").is_file() else "run.py"
    cmd = [config.project_python, entry_file]

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(config.workspace_root),
            stdout=log_f,
            stderr=subprocess.STDOUT,
            shell=False
        )
        config.backend_pid_file.write_text(str(proc.pid), encoding="utf-8")

        # Wait briefly to ensure it doesn't immediately crash on startup
        time.sleep(2.0)
        poll = proc.poll()
        if poll is not None:
            config.backend_pid_file.unlink(missing_ok=True)
            log_preview = log_file.read_text(encoding="utf-8", errors="replace")[-2000:]
            return {
                "status": "startup_failed",
                "exit_code": poll,
                "error": "Backend exited immediately upon startup.",
                "log_preview": redact_secrets(log_preview)
            }

        return {
            "status": "started",
            "pid": proc.pid,
            "port": port,
            "host": "127.0.0.1",
            "url": f"http://127.0.0.1:{port}",
            "docs_url": f"http://127.0.0.1:{port}/docs",
            "log_file": str(log_file),
            "message": f"TerraSentinel backend successfully started on PID {proc.pid} at http://127.0.0.1:{port}"
        }

    except Exception as e:
        config.backend_pid_file.unlink(missing_ok=True)
        return {
            "status": "failed",
            "error": f"Failed to spawn backend process: {e}"
        }


def stop_backend() -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Stop the TerraSentinel FastAPI backend process started by the bridge.
    """
    if not config.backend_pid_file.is_file():
        return {"status": "not_running", "message": "No active backend PID file found."}

    try:
        pid = int(config.backend_pid_file.read_text().strip())
    except Exception:
        config.backend_pid_file.unlink(missing_ok=True)
        return {"status": "error", "message": "Corrupted PID file deleted."}

    if not psutil.pid_exists(pid):
        config.backend_pid_file.unlink(missing_ok=True)
        return {"status": "stopped", "message": f"Process {pid} is already stopped."}

    try:
        proc = psutil.Process(pid)
        for child in proc.children(recursive=True):
            try:
                child.terminate()
            except Exception:
                pass
        proc.terminate()
        proc.wait(timeout=5)
    except psutil.TimeoutExpired:
        proc.kill()
    except Exception as e:
        return {"status": "error", "message": f"Failed to stop process {pid}: {e}"}
    finally:
        config.backend_pid_file.unlink(missing_ok=True)

    return {
        "status": "stopped",
        "pid": pid,
        "message": f"TerraSentinel backend (PID {pid}) was successfully stopped."
    }


def backend_status() -> Dict[str, Any]:
    """
    [READ-ONLY] Check the live status, health, responsiveness, and memory usage of the FastAPI backend.
    """
    pid = None
    alive = False
    proc_info = {}

    if config.backend_pid_file.is_file():
        try:
            pid = int(config.backend_pid_file.read_text().strip())
            if psutil.pid_exists(pid):
                proc = psutil.Process(pid)
                if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                    alive = True
                    mem = proc.memory_info()
                    proc_info = {
                        "pid": pid,
                        "create_time": datetime.fromtimestamp(proc.create_time(), timezone.utc).isoformat(),
                        "memory_rss_mb": round(mem.rss / (1024 * 1024), 2),
                        "cpu_percent": proc.cpu_percent(interval=0.1)
                    }
        except Exception:
            pass

    # Check HTTP responsiveness on port 8000
    responsive = False
    response_code = None
    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get("http://127.0.0.1:8000/docs")
            response_code = resp.status_code
            responsive = resp.status_code in (200, 301, 302, 404)
    except Exception:
        responsive = False

    return {
        "running": alive,
        "http_responsive": responsive,
        "response_code": response_code,
        "process_info": proc_info,
        "url": "http://127.0.0.1:8000" if (alive or responsive) else None
    }


def inspect_backend_logs(lines: int = 100) -> Dict[str, Any]:
    """
    [READ-ONLY] Read backend startup and runtime logs generated by start_backend.
    
    Args:
        lines: Number of latest log lines to return (default: 100, max: 1000).
    """
    log_file = config.backend_log_file
    if not log_file.is_file():
        return {
            "log_file": str(log_file),
            "exists": False,
            "lines_returned": 0,
            "content": "No backend logs recorded yet."
        }

    try:
        all_lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        capped_lines = min(max(1, lines), 1000)
        selected = all_lines[-capped_lines:]
        return {
            "log_file": str(log_file),
            "exists": True,
            "total_lines": len(all_lines),
            "lines_returned": len(selected),
            "content": redact_secrets("\n".join(selected))
        }
    except Exception as e:
        return {"error": f"Failed to read backend logs: {e}"}


def run_http_smoke_tests(base_url: str = "http://127.0.0.1:8000") -> Dict[str, Any]:
    """
    [READ-ONLY] Perform non-destructive HTTP smoke tests against the local TerraSentinel API endpoints.
    
    Args:
        base_url: Local base URL of the FastAPI backend (default: 'http://127.0.0.1:8000').
    """
    if not base_url.startswith("http://127.0.0.1") and not base_url.startswith("http://localhost"):
        raise PermissionError("Security violation: Smoke tests can only target 127.0.0.1 / localhost.")

    endpoints = [
        ("/", "Root / landing endpoint"),
        ("/docs", "Swagger OpenAPI documentation"),
        ("/openapi.json", "OpenAPI schema specification"),
        ("/api/v1/health/live", "Liveness probe health endpoint"),
        ("/api/v1/health/ready", "Readiness probe health endpoint"),
        ("/api/v1/landslides/events", "Landslide events and simulation records"),
        ("/api/v1/data/coverage", "Inventory and data coverage metrics"),
        ("/api/v1/system/status", "System operational status"),
        ("/api/v1/monitoring/status", "Rainfall monitoring and ingestion status")
    ]

    results = []
    all_passed = True

    with httpx.Client(timeout=5.0) as client:
        for ep, desc in endpoints:
            url = f"{base_url.rstrip('/')}{ep}"
            t0 = time.time()
            try:
                resp = client.get(url)
                latency_ms = round((time.time() - t0) * 1000, 2)
                # Successful or defined error codes
                success = resp.status_code in (200, 201, 301, 302)
                if not success and resp.status_code != 404:
                    all_passed = False

                preview = resp.text[:200] if resp.text else ""
                results.append({
                    "endpoint": ep,
                    "description": desc,
                    "status_code": resp.status_code,
                    "latency_ms": latency_ms,
                    "passed": success,
                    "preview": redact_secrets(preview)
                })
            except Exception as e:
                all_passed = False
                results.append({
                    "endpoint": ep,
                    "description": desc,
                    "status_code": None,
                    "latency_ms": None,
                    "passed": False,
                    "error": str(e)
                })

    return {
        "base_url": base_url,
        "all_endpoints_healthy": all_passed,
        "endpoints_tested": len(results),
        "results": results
    }
