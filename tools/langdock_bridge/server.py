"""
Main MCP Server for TerraSentinel Langdock Development Access Bridge.
Uses the official Model Context Protocol (MCP 2.x) Python SDK.
Configured with Streamable HTTP transport and Stateless HTTP mode.
Exposes endpoint at /mcp with X-API-Key authentication.
Binds strictly to 127.0.0.1.
Includes full background job management, deep Docker inspection,
FastAPI lifecycle controls, and repository hygiene tools.
"""

import os
import sys
import uvicorn
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from mcp.server.mcpserver import MCPServer
from mcp.server.streamable_http import TransportSecuritySettings

from tools.langdock_bridge.config import config
from tools.langdock_bridge.tools_read import (
    list_workspace,
    read_file,
    search_workspace,
    inspect_project,
    git_status,
    git_diff,
    get_file_metadata
)
from tools.langdock_bridge.tools_write import (
    write_file,
    apply_patch,
    create_directory
)
from tools.langdock_bridge.tools_file_mgmt import (
    create_file,
    edit_file,
    create_folder,
    list_directory,
    preview_deletion,
    delete_file,
    delete_folder,
    restore_deleted_item,
    permanently_delete_item
)
from tools.langdock_bridge.tools_exec import (
    run_tests,
    start_background_tests,
    run_python_checks,
    install_project_dependencies,
    start_backend,
    stop_backend,
    backend_status,
    inspect_backend_logs,
    run_http_smoke_tests
)
from tools.langdock_bridge.jobs import (
    start_background_job,
    get_job_status,
    get_job_output,
    get_job_logs,
    stop_job,
    list_active_jobs
)
from tools.langdock_bridge.tools_docker import (
    docker_status,
    docker_compose_config,
    docker_validate,
    docker_build,
    docker_start,
    docker_stop,
    docker_logs,
    docker_container_status,
    docker_volume_inspection
)
from tools.langdock_bridge.tools_hygiene import (
    inspect_workspace_hygiene,
    find_duplicate_files,
    find_unused_generated_files,
    plan_workspace_cleanup,
    quarantine_workspace_items,
    restore_quarantined_items,
    compare_files,
    git_log
)
from tools.langdock_bridge.tools_rebuild import (
    fetch_dataset,
    list_provenance,
    inspect_dataset,
    build_event_table,
    build_negative_samples,
    extract_rainfall_features,
    extract_terrain_features,
    train_xgboost_model,
    evaluate_model,
    score_location,
    list_jobs,
    quarantine_manifest_entries,
    update_provenance,
    fetch_imd_rainfall,
    fetch_gsi_inventory,
    filter_events_scope,
    fetch_dem,
    check_rebuild_environment,
)

# 1. Initialize official MCP server instance
server = MCPServer(name="terrasentinel-langdock-bridge")

# 2. Register all tools with strict signatures and clear docstrings

# --- READ OPERATIONS ---
server.tool(name="list_workspace")(list_workspace)
server.tool(name="list_directory")(list_directory)
server.tool(name="read_file")(read_file)
server.tool(name="search_workspace")(search_workspace)
server.tool(name="inspect_project")(inspect_project)
server.tool(name="git_status")(git_status)
server.tool(name="git_diff")(git_diff)
server.tool(name="git_log")(git_log)
server.tool(name="get_file_metadata")(get_file_metadata)
server.tool(name="compare_files")(compare_files)
server.tool(name="preview_deletion")(preview_deletion)
server.tool(name="inspect_backend_logs")(inspect_backend_logs)
server.tool(name="backend_status")(backend_status)
server.tool(name="inspect_workspace_hygiene")(inspect_workspace_hygiene)
server.tool(name="find_duplicate_files")(find_duplicate_files)
server.tool(name="find_unused_generated_files")(find_unused_generated_files)
server.tool(name="plan_workspace_cleanup")(plan_workspace_cleanup)

# --- BACKGROUND JOBS (READ & STATUS) ---
server.tool(name="get_job_status")(get_job_status)
server.tool(name="get_job_output")(get_job_output)
server.tool(name="get_job_logs")(get_job_logs)
server.tool(name="list_active_jobs")(list_active_jobs)

# --- DOCKER DIAGNOSTICS & READ TOOLS ---
server.tool(name="docker_status")(docker_status)
server.tool(name="docker_compose_config")(docker_compose_config)
server.tool(name="docker_validate")(docker_validate)
server.tool(name="docker_logs")(docker_logs)
server.tool(name="docker_container_status")(docker_container_status)
server.tool(name="docker_volume_inspection")(docker_volume_inspection)

# --- WRITE & REPOSITORY OPERATIONS ---
server.tool(name="create_file")(create_file)
server.tool(name="edit_file")(edit_file)
server.tool(name="create_folder")(create_folder)
server.tool(name="delete_file")(delete_file)
server.tool(name="delete_folder")(delete_folder)
server.tool(name="restore_deleted_item")(restore_deleted_item)
server.tool(name="permanently_delete_item")(permanently_delete_item)
server.tool(name="write_file")(write_file)
server.tool(name="apply_patch")(apply_patch)
server.tool(name="create_directory")(create_directory)
server.tool(name="quarantine_workspace_items")(quarantine_workspace_items)
server.tool(name="restore_quarantined_items")(restore_quarantined_items)

# --- EXECUTION OPERATIONS ---
server.tool(name="run_tests")(run_tests)
server.tool(name="start_background_tests")(start_background_tests)
server.tool(name="run_python_checks")(run_python_checks)
server.tool(name="install_project_dependencies")(install_project_dependencies)
server.tool(name="start_backend")(start_backend)
server.tool(name="stop_backend")(stop_backend)
server.tool(name="run_http_smoke_tests")(run_http_smoke_tests)
server.tool(name="start_background_job")(start_background_job)
server.tool(name="stop_job")(stop_job)
server.tool(name="docker_build")(docker_build)
server.tool(name="docker_start")(docker_start)
server.tool(name="docker_stop")(docker_stop)

# --- RESEARCH REBUILD MODELING TOOLS (terrasentinel-rebuild/) ---
server.tool(name="fetch_dataset")(fetch_dataset)
server.tool(name="list_provenance")(list_provenance)
server.tool(name="inspect_dataset")(inspect_dataset)
server.tool(name="build_event_table")(build_event_table)
server.tool(name="build_negative_samples")(build_negative_samples)
server.tool(name="extract_rainfall_features")(extract_rainfall_features)
server.tool(name="extract_terrain_features")(extract_terrain_features)
server.tool(name="train_xgboost_model")(train_xgboost_model)
server.tool(name="evaluate_model")(evaluate_model)
server.tool(name="score_location")(score_location)
server.tool(name="list_jobs")(list_jobs)
server.tool(name="quarantine_manifest_entries")(quarantine_manifest_entries)
server.tool(name="update_provenance")(update_provenance)
server.tool(name="fetch_imd_rainfall")(fetch_imd_rainfall)
server.tool(name="fetch_gsi_inventory")(fetch_gsi_inventory)
server.tool(name="filter_events_scope")(filter_events_scope)
server.tool(name="fetch_dem")(fetch_dem)
server.tool(name="check_rebuild_environment")(check_rebuild_environment)


# 3. Security Authentication Middleware for Starlette
class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        # Allow CORS preflight requests
        if request.method == "OPTIONS":
            return await call_next(request)

        # Health check endpoint for automated status checkers
        if request.url.path in ("/health", "/"):
            return JSONResponse({
                "status": "healthy",
                "service": "terrasentinel-langdock-bridge",
                "mcp_endpoint": "/mcp",
                "authentication": "enabled",
                "workspace": str(config.workspace_root)
            })

        # Enforce X-API-Key header on MCP endpoints
        key = request.headers.get("X-API-Key")
        if not key or key != config.api_key:
            return JSONResponse(
                {"error": "Unauthorized: Valid X-API-Key header required."},
                status_code=401
            )

        return await call_next(request)


# 4. Construct Streamable HTTP Application
app = server.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
        allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*", "*"],
        allowed_origins=["*"]
    ),
    host=config.host
)

class NormalizeHostMiddleware:
    """Ensure incoming Host headers from reverse proxies/tunnels never trigger 421."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = []
            for k, v in scope.get("headers", []):
                if k.lower() == b"host":
                    headers.append((b"host", b"127.0.0.1:8010"))
                else:
                    headers.append((k, v))
            scope["headers"] = headers
        await self.app(scope, receive, send)

# Add CORS, Authentication, and Host Normalization Middlewares
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)
app.add_middleware(APIKeyAuthMiddleware)
app.add_middleware(NormalizeHostMiddleware)


def main():
    # Record PID
    config.server_pid_file.write_text(str(os.getpid()))

    print("=" * 70)
    print("  TERRASENTINEL — LANGDOCK DEVELOPMENT ACCESS BRIDGE UPGRADE")
    print("=" * 70)
    print(f"  MCP Server:      RUNNING")
    print(f"  Local Endpoint:  http://{config.host}:{config.port}/mcp")
    print(f"  Transport:       Streamable HTTP (Stateless)")
    print(f"  Workspace:       {config.workspace_root}")
    print(f"  Authentication:  ENABLED (X-API-Key enforced)")
    print("=" * 70)

    try:
        uvicorn.run(app, host=config.host, port=config.port, log_level="info")
    finally:
        config.server_pid_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
