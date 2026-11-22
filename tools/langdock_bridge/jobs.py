"""
Background Job Execution Subsystem for TerraSentinel Langdock Bridge.
Allows long-running development jobs (pytest suites, compiler checks, smoke tests, docker builds)
to run persistently in the background without HTTP timeout.
All job metadata and logs are persisted strictly outside the git repository in ~/.terrasentinel/jobs/.
"""

import json
import os
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
import psutil

from tools.langdock_bridge.config import config
from tools.langdock_bridge.security import (
    validate_workspace_path,
    redact_secrets
)

ALLOWED_JOB_CATEGORIES = {
    "pytest",
    "python_checks",
    "backend",
    "smoke_tests",
    "docker_validate",
    "docker_build"
}


def _get_job_dir(job_id: str) -> Path:
    # Ensure job_id has no path traversal
    clean_id = "".join(c for c in job_id if c.isalnum() or c in ("-", "_"))
    if not clean_id or clean_id != job_id:
        raise ValueError(f"Invalid job ID: '{job_id}'")
    return config.jobs_dir / clean_id


def _read_job_meta(job_dir: Path) -> Optional[Dict[str, Any]]:
    meta_path = job_dir / "meta.json"
    if not meta_path.is_file():
        return None
    for attempt in range(5):
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            time.sleep(0.05 * (attempt + 1))
    return None


def _write_job_meta(job_dir: Path, meta: Dict[str, Any]):
    meta_path = job_dir / "meta.json"
    temp_path = job_dir / f"meta_{uuid.uuid4().hex[:6]}.tmp"
    data = json.dumps(meta, indent=2)
    for attempt in range(5):
        try:
            temp_path.write_text(data, encoding="utf-8")
            temp_path.replace(meta_path)
            return
        except Exception:
            time.sleep(0.05 * (attempt + 1))
    try:
        meta_path.write_text(data, encoding="utf-8")
    except Exception:
        pass
    finally:
        temp_path.unlink(missing_ok=True)


def list_active_jobs() -> List[Dict[str, Any]]:
    """
    [READ-ONLY] List all currently running, queued, or pending background jobs.
    """
    active = []
    if not config.jobs_dir.is_dir():
        return active

    for job_dir in sorted(config.jobs_dir.iterdir(), key=lambda d: d.stat().st_mtime, reverse=True):
        if job_dir.is_dir():
            meta = _read_job_meta(job_dir)
            if meta and meta.get("status") in ("pending", "running", "queued"):
                pid = meta.get("pid")
                # If thread job running inside the current server process
                if pid and pid == os.getpid():
                    active.append(meta)
                    continue
                # If external subprocess
                if pid and psutil.pid_exists(pid):
                    try:
                        proc = psutil.Process(pid)
                        if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                            active.append(meta)
                            continue
                    except Exception:
                        pass
                # If neither, mark as failed if older than 30s
                created = meta.get("created_at")
                meta["status"] = "failed"
                meta["error"] = "Process terminated unexpectedly."
                _write_job_meta(job_dir, meta)

    return active


def get_job_status(job_id: str) -> Dict[str, Any]:
    """
    [READ-ONLY] Get status and execution metadata for a background job.
    
    Args:
        job_id: Unique background job ID.
    """
    job_dir = _get_job_dir(job_id)
    if not job_dir.is_dir():
        raise FileNotFoundError(f"Job not found: {job_id}")

    meta = _read_job_meta(job_dir)
    if not meta:
        raise FileNotFoundError(f"Metadata file missing for job: {job_id}")

    # Check if still running
    if meta.get("status") == "running" and meta.get("pid"):
        pid = meta["pid"]
        alive = False
        if psutil.pid_exists(pid):
            try:
                proc = psutil.Process(pid)
                if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                    alive = True
            except Exception:
                alive = False
        if not alive:
            # Finalize status from exit code if available
            code = meta.get("exit_code")
            meta["status"] = "completed" if code == 0 else "failed"
            _write_job_meta(job_dir, meta)

    return redact_secrets(meta)


def get_job_output(job_id: str, max_chars: int = 8192) -> Dict[str, Any]:
    """
    [READ-ONLY] Get standard output and standard error from a completed or running job.
    
    Args:
        job_id: Unique background job ID.
        max_chars: Maximum characters to return (default 8192).
    """
    job_dir = _get_job_dir(job_id)
    if not job_dir.is_dir():
        raise FileNotFoundError(f"Job not found: {job_id}")

    meta = _read_job_meta(job_dir) or {}
    stdout_file = job_dir / "stdout.log"
    stderr_file = job_dir / "stderr.log"

    stdout = stdout_file.read_text(encoding="utf-8", errors="replace") if stdout_file.is_file() else ""
    stderr = stderr_file.read_text(encoding="utf-8", errors="replace") if stderr_file.is_file() else ""

    stdout_trunc = len(stdout) > max_chars
    stderr_trunc = len(stderr) > max_chars

    return {
        "job_id": job_id,
        "status": meta.get("status", "unknown"),
        "exit_code": meta.get("exit_code"),
        "stdout": redact_secrets(stdout[-max_chars:] if stdout_trunc else stdout),
        "stderr": redact_secrets(stderr[-max_chars:] if stderr_trunc else stderr),
        "truncated": stdout_trunc or stderr_trunc,
        "total_stdout_chars": len(stdout),
        "total_stderr_chars": len(stderr)
    }


def get_job_logs(job_id: str, tail_lines: int = 100) -> Dict[str, Any]:
    """
    [READ-ONLY] Read the latest log lines from a background job.
    
    Args:
        job_id: Unique background job ID.
        tail_lines: Number of latest lines to return (default 100).
    """
    job_dir = _get_job_dir(job_id)
    if not job_dir.is_dir():
        raise FileNotFoundError(f"Job not found: {job_id}")

    meta = _read_job_meta(job_dir) or {}
    stdout_file = job_dir / "stdout.log"
    stderr_file = job_dir / "stderr.log"

    def tail(path: Path, n: int) -> List[str]:
        if not path.is_file():
            return []
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            return [redact_secrets(l) for l in lines[-n:]]
        except Exception:
            return []

    return {
        "job_id": job_id,
        "status": meta.get("status", "unknown"),
        "exit_code": meta.get("exit_code"),
        "stdout_tail": tail(stdout_file, tail_lines),
        "stderr_tail": tail(stderr_file, tail_lines)
    }


def stop_job(job_id: str) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Gracefully terminate or cancel an active background job.
    
    Args:
        job_id: Unique background job ID.
    """
    job_dir = _get_job_dir(job_id)
    if not job_dir.is_dir():
        raise FileNotFoundError(f"Job not found: {job_id}")

    meta = _read_job_meta(job_dir)
    if not meta:
        raise FileNotFoundError(f"Job metadata missing: {job_id}")

    if meta.get("status") not in ("pending", "running"):
        return {
            "job_id": job_id,
            "status": meta.get("status"),
            "message": f"Job is already finished with status '{meta.get('status')}'."
        }

    pid = meta.get("pid")
    killed = False
    if pid and psutil.pid_exists(pid):
        try:
            parent = psutil.Process(pid)
            # Terminate children first
            for child in parent.children(recursive=True):
                try:
                    child.terminate()
                except Exception:
                    pass
            parent.terminate()
            parent.wait(timeout=3)
            killed = True
        except Exception:
            try:
                parent.kill()
                killed = True
            except Exception:
                pass

    meta["status"] = "cancelled"
    meta["end_time"] = datetime.now(timezone.utc).isoformat()
    _write_job_meta(job_dir, meta)

    return {
        "job_id": job_id,
        "status": "cancelled",
        "process_killed": killed,
        "message": f"Background job {job_id} was successfully stopped."
    }


def _execute_job_worker(job_id: str, cmd: List[str], cwd: Path, timeout_seconds: int):
    job_dir = _get_job_dir(job_id)
    stdout_file = job_dir / "stdout.log"
    stderr_file = job_dir / "stderr.log"

    meta = _read_job_meta(job_dir) or {}
    start_t = time.time()

    with open(stdout_file, "a", encoding="utf-8", errors="replace") as out_f, \
         open(stderr_file, "a", encoding="utf-8", errors="replace") as err_f:

        out_f.write(f"=== Job {job_id} Started at {datetime.now(timezone.utc).isoformat()} ===\n")
        out_f.write(f"Command: {' '.join(cmd)}\n\n")
        out_f.flush()

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                stdout=out_f,
                stderr=err_f,
                shell=False
            )
            meta["pid"] = proc.pid
            meta["status"] = "running"
            _write_job_meta(job_dir, meta)

            try:
                exit_code = proc.wait(timeout=timeout_seconds)
                duration = time.time() - start_t
                meta["exit_code"] = exit_code
                meta["duration_seconds"] = round(duration, 2)
                meta["status"] = "completed" if exit_code == 0 else "failed"
                meta["end_time"] = datetime.now(timezone.utc).isoformat()
            except subprocess.TimeoutExpired:
                proc.kill()
                duration = time.time() - start_t
                meta["exit_code"] = -9
                meta["duration_seconds"] = round(duration, 2)
                meta["status"] = "timed_out"
                meta["end_time"] = datetime.now(timezone.utc).isoformat()
                err_f.write(f"\n[ERROR] Job execution exceeded timeout of {timeout_seconds} seconds and was killed.\n")

        except Exception as e:
            duration = time.time() - start_t
            meta["status"] = "failed"
            meta["error"] = str(e)
            meta["duration_seconds"] = round(duration, 2)
            meta["end_time"] = datetime.now(timezone.utc).isoformat()
            err_f.write(f"\n[ERROR] Exception spawning job: {e}\n")

    _write_job_meta(job_dir, meta)


def start_background_job(
    category: str,
    target: str = "",
    extra_args: str = "",
    timeout_seconds: int = 1800
) -> Dict[str, Any]:
    """
    [WRITE/EXECUTION - REQUIRES CONFIRMATION IN LANGDOCK]
    Start a persistent background development job and immediately return a unique job ID.
    The job runs detached without HTTP timeout. Polling tools (get_job_status, get_job_output)
    can be used to check execution progress.
    
    Args:
        category: Execution category ('pytest', 'python_checks', 'backend', 'smoke_tests', 'docker_validate', 'docker_build').
        target: Optional target path or specific test/file within workspace.
        extra_args: Safe optional arguments (e.g. '-v', '-k test_name').
        timeout_seconds: Maximum allowed runtime in seconds (default 1800s / 30 mins).
    """
    if category not in ALLOWED_JOB_CATEGORIES:
        raise ValueError(
            f"Unsupported category '{category}'. Allowed categories: {sorted(list(ALLOWED_JOB_CATEGORIES))}"
        )

    # Prevent duplicate active jobs in same category and target
    active = list_active_jobs()
    for j in active:
        if j.get("category") == category and j.get("target") == target:
            return {
                "status": "already_running",
                "job_id": j.get("job_id"),
                "category": category,
                "message": f"An active background job ({j.get('job_id')}) is already running for category '{category}' and target '{target}'."
            }

    # Build safe command based on category
    cmd: List[str] = []
    cwd = config.workspace_root

    if category == "pytest":
        cmd = [config.project_python, "-m", "pytest"]
        if target and target.strip():
            val_p = validate_workspace_path(target.strip())
            cmd.append(str(val_p.relative_to(config.workspace_root)))
        else:
            cmd.append("tests")
        if extra_args and extra_args.strip():
            for tok in extra_args.strip().split():
                if all(c.isalnum() or c in ("-", "_", "=", ".") for c in tok):
                    cmd.append(tok)
                else:
                    raise ValueError(f"Disallowed token in extra_args: '{tok}'")

    elif category == "python_checks":
        cmd = [config.project_python, "-m", "compileall", "-q"]
        if target and target.strip():
            val_p = validate_workspace_path(target.strip())
            cmd.append(str(val_p.relative_to(config.workspace_root)))
        else:
            cmd.extend(["backend", "tests", "ml_pipeline"])

    elif category == "backend":
        entry = "main.py" if (config.workspace_root / "main.py").is_file() else "run.py"
        cmd = [config.project_python, entry]

    elif category == "smoke_tests":
        # Internal test script or pytest against api
        cmd = [config.project_python, "-m", "pytest", "tests/test_api_v1.py", "-v"]

    elif category == "docker_validate":
        compose = config.workspace_root / "docker-compose.yml"
        if not compose.is_file():
            raise FileNotFoundError("docker-compose.yml not found in workspace.")
        cmd = ["docker", "compose", "config"]

    elif category == "docker_build":
        cmd = ["docker", "build", "-t", "terrasentinel:candidate-v12", "."]

    # Create job ID and job dir
    job_id = f"job_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    job_dir = _get_job_dir(job_id)
    job_dir.mkdir(parents=True, exist_ok=True)

    meta = {
        "job_id": job_id,
        "category": category,
        "target": target,
        "command": cmd,
        "status": "pending",
        "start_time": datetime.now(timezone.utc).isoformat(),
        "end_time": None,
        "duration_seconds": None,
        "timeout_seconds": timeout_seconds,
        "pid": None,
        "exit_code": None
    }
    _write_job_meta(job_dir, meta)

    # Launch worker in background thread
    worker = threading.Thread(
        target=_execute_job_worker,
        args=(job_id, cmd, cwd, timeout_seconds),
        daemon=True
    )
    worker.start()

    return {
        "job_id": job_id,
        "status": "started",
        "category": category,
        "target": target,
        "timeout_seconds": timeout_seconds,
        "message": f"Background job {job_id} launched. Use get_job_status('{job_id}') to poll progress."
    }
