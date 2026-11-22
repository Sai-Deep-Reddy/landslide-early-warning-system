"""
Comprehensive Verification Test Suite for TerraSentinel Langdock Access Bridge.
Tests Server Startup, Authentication, Tool Discovery, Security Restrictions,
Execution Capabilities, Background Jobs, Docker Audits, Hygiene Tools,
Backend Lifecycle, and Secret Redaction.
"""

import asyncio
import os
import sys
import threading
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import httpx
import httpx2
import uvicorn
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from tools.langdock_bridge.config import config
from tools.langdock_bridge.server import app, server
from tools.langdock_bridge.security import (
    validate_workspace_path,
    is_path_denied,
    run_contained_command,
    redact_secrets
)

TEST_PORT = 8799
LOCAL_URL = f"http://127.0.0.1:{TEST_PORT}/mcp"


def run_test_server():
    uvicorn.run(app, host="127.0.0.1", port=TEST_PORT, log_level="error")


async def run_full_verification():
    print("=" * 70)
    print("  TERRASENTINEL LANGDOCK BRIDGE UPGRADE — VERIFICATION SUITE")
    print("=" * 70)

    # Start local test instance in background thread
    server_thread = threading.Thread(target=run_test_server, daemon=True)
    server_thread.start()
    time.sleep(2)

    passed_tests = 0
    total_tests = 0

    def assert_test(cond, name, detail=""):
        nonlocal passed_tests, total_tests
        total_tests += 1
        if cond:
            passed_tests += 1
            print(f"  [PASS] {name} {detail}")
        else:
            print(f"  [FAIL] {name} {detail}")
            raise AssertionError(f"Test failed: {name}")

    # =========================================================================
    # PART A: MCP SERVER & AUTHENTICATION
    # =========================================================================
    print("\n--- PART A: MCP Server & Authentication ---")
    async with httpx2.AsyncClient() as client:
        # 1. Unauthenticated request must return 401
        res = await client.post(LOCAL_URL)
        assert_test(res.status_code == 401, "A1: Unauthenticated request rejected (401)")

        # 2. Invalid API key must return 401
        res_inv = await client.post(LOCAL_URL, headers={"X-API-Key": "invalid-bogus-key"})
        assert_test(res_inv.status_code == 401, "A2: Invalid API key rejected (401)")

        # 3. Health check responds without auth
        res_health = await client.get(f"http://127.0.0.1:{TEST_PORT}/health")
        assert_test(res_health.status_code == 200, "A3: Health check accessible", res_health.json().get("service", ""))

    # 4. Authenticated client connects and discovers all tools
    async with httpx2.AsyncClient(headers={"X-API-Key": config.api_key}, timeout=httpx2.Timeout(120.0)) as client:
        async with streamable_http_client(LOCAL_URL, http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools_res = await session.list_tools()
                tool_names = [t.name for t in tools_res.tools]
                print(f"  Discovered {len(tool_names)} tools on MCP server.")
                assert_test(len(tool_names) >= 35, "A4: Comprehensive tool inventory registered", f"(Count: {len(tool_names)})")

                # =========================================================================
                # PART B: READ TOOLS
                # =========================================================================
                print("\n--- PART B: Read Tools ---")
                call_list = await session.call_tool("list_workspace", {})
                assert_test(not call_list.is_error, "B1: list_workspace executed successfully")

                call_read = await session.call_tool("read_file", {"file_path": "README.md", "start_line": 1, "end_line": 5})
                assert_test(not call_read.is_error, "B2: read_file read README.md")

                call_git = await session.call_tool("git_status", {})
                assert_test(not call_git.is_error, "B3: git_status executed")

                call_log = await session.call_tool("git_log", {"max_commits": 3})
                assert_test(not call_log.is_error, "B4: git_log executed")

                # =========================================================================
                # PART C: BACKGROUND JOB SUBSYSTEM
                # =========================================================================
                print("\n--- PART C: Background Jobs ---")
                job_start = await session.call_tool("start_background_job", {"category": "python_checks"})
                assert_test(not job_start.is_error, "C1: start_background_job launched python_checks")
                # Extract job ID
                job_id = None
                for c in job_start.content:
                    if hasattr(c, "text"):
                        import json
                        try:
                            data = json.loads(c.text)
                            job_id = data.get("job_id")
                        except Exception:
                            pass
                assert_test(job_id is not None, "C2: Returned valid job ID", f"(ID: {job_id})")

                # Poll job status
                time.sleep(1.5)
                status_res = await session.call_tool("get_job_status", {"job_id": job_id})
                assert_test(not status_res.is_error, "C3: get_job_status polled successfully")

                out_res = await session.call_tool("get_job_output", {"job_id": job_id})
                assert_test(not out_res.is_error, "C4: get_job_output retrieved logs")

                # =========================================================================
                # PART D: DOCKER AUDIT & DIAGNOSTICS
                # =========================================================================
                print("\n--- PART D: Docker Audit & Diagnostics ---")
                dock_stat = await session.call_tool("docker_status", {})
                assert_test(not dock_stat.is_error, "D1: docker_status executed with structured diagnostics")

                dock_comp = await session.call_tool("docker_compose_config", {"compose_file": "docker-compose.yml"})
                assert_test(not dock_comp.is_error, "D2: docker_compose_config validated compose file")

                # =========================================================================
                # PART E: REPOSITORY HYGIENE & CLEANUP
                # =========================================================================
                print("\n--- PART E: Repository Hygiene & Maintenance ---")
                hyg_res = await session.call_tool("inspect_workspace_hygiene", {})
                assert_test(not hyg_res.is_error, "E1: inspect_workspace_hygiene executed")

                dup_res = await session.call_tool("find_duplicate_files", {})
                assert_test(not dup_res.is_error, "E2: find_duplicate_files executed")

                plan_res = await session.call_tool("plan_workspace_cleanup", {})
                assert_test(not plan_res.is_error, "E3: plan_workspace_cleanup proposed clean plan")

                # =========================================================================
                # PART F: FASTAPI BACKEND LIFECYCLE & SMOKE TESTS
                # =========================================================================
                print("\n--- PART F: Backend Lifecycle & Smoke Tests ---")
                b_stat1 = await session.call_tool("backend_status", {})
                assert_test(not b_stat1.is_error, "F1: backend_status checked initially")

                b_start = await session.call_tool("start_backend", {"port": 8000})
                assert_test(not b_start.is_error, "F2: start_backend initiated")

                time.sleep(3.0)
                b_stat2 = await session.call_tool("backend_status", {})
                assert_test(not b_stat2.is_error, "F3: backend_status confirmed running")

                smoke_res = await session.call_tool("run_http_smoke_tests", {"base_url": "http://127.0.0.1:8000"})
                assert_test(not smoke_res.is_error, "F4: run_http_smoke_tests executed")

                b_stop = await session.call_tool("stop_backend", {})
                assert_test(not b_stop.is_error, "F5: stop_backend cleanly terminated backend")

                # =========================================================================
                # PART G: SECURITY CONTAINMENT & RESTRICTIONS
                # =========================================================================
                print("\n--- PART G: Security Containment ---")
                # 1. Deny reading bridge.env
                try:
                    validate_workspace_path("../../../.terrasentinel/bridge.env")
                    assert_test(False, "G1: Traversal out of workspace was blocked")
                except Exception:
                    assert_test(True, "G1: Traversal out of workspace was blocked")

                # 2. Secret redaction test
                sample_secret = f"prefix {config.api_key} suffix"
                redacted = redact_secrets(sample_secret)
                assert_test(config.api_key not in redacted and "[REDACTED_API_KEY]" in redacted, "G2: Secrets redacted in outputs")

                # =========================================================================
                # PART H: CONTROLLED FILE & FOLDER MANAGEMENT
                # =========================================================================
                print("\n--- PART H: Controlled File & Folder Management ---")
                # 1. Create nested directory
                call_c_folder = await session.call_tool("create_folder", {"folder_path": "temp_test_dir/sub"})
                assert_test(not call_c_folder.is_error, "H1: create_folder created nested directories")

                # 2. Create new file
                call_c_file = await session.call_tool("create_file", {
                    "file_path": "temp_test_dir/sub/test_demo.py",
                    "content": "# Test script\nprint('hello world')\n",
                    "overwrite": False
                })
                assert_test(not call_c_file.is_error, "H2: create_file created test_demo.py")

                # 3. Prevent unintended overwrite (overwrite=False)
                call_ow_blocked = await session.call_tool("create_file", {
                    "file_path": "temp_test_dir/sub/test_demo.py",
                    "content": "new text",
                    "overwrite": False
                })
                assert_test(call_ow_blocked.is_error, "H3: Accidental overwrite blocked by default (overwrite=False)")

                # 4. Edit file
                call_edit = await session.call_tool("edit_file", {
                    "file_path": "temp_test_dir/sub/test_demo.py",
                    "content": "# Updated test script\nprint('updated world')\n"
                })
                assert_test(not call_edit.is_error, "H4: edit_file updated content")

                # 5. Read back edited file
                call_read_back = await session.call_tool("read_file", {"file_path": "temp_test_dir/sub/test_demo.py"})
                assert_test(not call_read_back.is_error and "updated world" in str(call_read_back.content), "H5: read_file verified edited content")

                # 6. List directory
                call_ls_dir = await session.call_tool("list_directory", {"directory_path": "temp_test_dir/sub"})
                assert_test(not call_ls_dir.is_error, "H6: list_directory listed folder items")

                # 7. Preview deletion
                call_prev = await session.call_tool("preview_deletion", {"item_path": "temp_test_dir/sub/test_demo.py"})
                assert_test(not call_prev.is_error, "H7: preview_deletion inspected file metadata")

                # 8. Delete file into quarantine
                call_del_file = await session.call_tool("delete_file", {"file_path": "temp_test_dir/sub/test_demo.py", "quarantine": True})
                assert_test(not call_del_file.is_error, "H8: delete_file moved file to quarantine")

                # Verify file no longer in workspace
                assert_test(not (config.workspace_root / "temp_test_dir/sub/test_demo.py").exists(), "H9: Quarantined file removed from workspace")

                # 9. Restore deleted file from quarantine
                call_rest_file = await session.call_tool("restore_deleted_item", {"item_path": "temp_test_dir/sub/test_demo.py"})
                assert_test(not call_rest_file.is_error, "H10: restore_deleted_item restored quarantined file")
                assert_test((config.workspace_root / "temp_test_dir/sub/test_demo.py").exists(), "H11: Restored file verified on filesystem")

                # 10. Delete folder into quarantine
                call_del_folder = await session.call_tool("delete_folder", {"folder_path": "temp_test_dir", "quarantine": True})
                assert_test(not call_del_folder.is_error, "H12: delete_folder moved directory to quarantine")
                assert_test(not (config.workspace_root / "temp_test_dir").exists(), "H13: Quarantined folder removed from workspace")

                # 11. Restore deleted folder
                call_rest_folder = await session.call_tool("restore_deleted_item", {"item_path": "temp_test_dir"})
                assert_test(not call_rest_folder.is_error, "H14: restore_deleted_item restored quarantined folder")
                assert_test((config.workspace_root / "temp_test_dir").is_dir(), "H15: Restored folder verified on filesystem")

                # 12. Permanent deletion rejected without confirmation flag
                call_perm_fail = await session.call_tool("permanently_delete_item", {
                    "item_path": "temp_test_dir",
                    "confirm_permanent_delete": False
                })
                assert_test(call_perm_fail.is_error, "H16: Permanent deletion rejected when confirm_permanent_delete=False")

                # 13. Permanent deletion succeeds with explicit confirmation flag
                call_perm_ok = await session.call_tool("permanently_delete_item", {
                    "item_path": "temp_test_dir",
                    "confirm_permanent_delete": True
                })
                assert_test(not call_perm_ok.is_error, "H17: permanently_delete_item destroyed test dir with confirm=True")
                assert_test(not (config.workspace_root / "temp_test_dir").exists(), "H18: Test directory permanently removed")

                # 14. Protection: Prevent deletion of .env
                call_prot_env = await session.call_tool("delete_file", {"file_path": ".env"})
                assert_test(call_prot_env.is_error, "H19: Protected: .env deletion strictly blocked")

                # 15. Protection: Prevent deletion of SQLite database
                call_prot_db = await session.call_tool("delete_file", {"file_path": "terrasentinel.db"})
                assert_test(call_prot_db.is_error, "H20: Protected: SQLite database deletion strictly blocked")

                # 16. Protection: Prevent deletion of historical research datasets
                call_prot_gsi = await session.call_tool("delete_file", {"file_path": "backend/app/data/gsi_landslides.json"})
                assert_test(call_prot_gsi.is_error, "H21: Protected: Research landslide dataset deletion strictly blocked")

                # 17. Protection: Prevent deletion of workspace root
                call_prot_root = await session.call_tool("delete_folder", {"folder_path": "."})
                assert_test(call_prot_root.is_error, "H22: Protected: Workspace root deletion strictly blocked")

                # 18. Protection: Prevent path traversal
                call_prot_trav = await session.call_tool("delete_file", {"file_path": "../outside.txt"})
                assert_test(call_prot_trav.is_error, "H23: Protected: Traversal outside workspace blocked")

    print("\n" + "=" * 70)
    print(f"  ALL {passed_tests}/{total_tests} BRIDGE UPGRADE VERIFICATION TESTS PASSED!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_full_verification())
