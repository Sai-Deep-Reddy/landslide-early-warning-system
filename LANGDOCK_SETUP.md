# TerraSentinel — Langdock Development Access Bridge (File & Folder Management Edition)

This document provides connection parameters, security boundaries, and a complete tool inventory for connecting Langdock AI agents to the **TerraSentinel** development environment.

---

## 1. Connection Details

| Configuration Field | Value |
| :--- | :--- |
| **Integration Type** | **Connect remote MCP** |
| **Protocol Transport** | Streamable HTTP (Stateless) |
| **Remote MCP URL** | `https://ferry-games-mall-assessment.trycloudflare.com/mcp` |
| **Local Endpoint** | `http://127.0.0.1:8010/mcp` |
| **Authentication Type** | Custom Header |
| **Header Name** | `X-API-Key` |
| **Header Value** | Run `.\copy-langdock-api-key.ps1` to copy to clipboard |
| **Workspace Root** | `C:\Users\saide\.gemini\antigravity\scratch\landslide-early-warning-system` |

---

## 2. Controlled File & Folder Management Subsystem

The bridge provides fine-grained, safe file and directory lifecycle tools:

### A. Creation & Modification
* **`create_file`**: Creates a file with UTF-8 encoding. Accidental overwrites are strictly blocked (`overwrite=False` by default). Overwrite requires explicit confirmation (`overwrite=True`).
* **`edit_file`**: Replaces content of an existing permitted file while preserving encoding. Non-existent files must be created via `create_file`.
* **`create_folder`**: Creates directories with nested path support (`mkdir -p`).
* **`list_directory`**: Lists contents of any permitted workspace path, including file sizes, modification timestamps, and protection status flags.

### B. Safe Deletion & Quarantine
* **`preview_deletion`** (Read-Only): Generates a complete impact preview before deletion: exact path, item name, size, affected file/subfolder counts, whether tracked by Git, and whether protected data is present.
* **`delete_file`** (Requires Confirmation): Moves files to a persistent quarantine directory (`~/.terrasentinel/quarantine/<quarantine_id>/`) with an audit manifest. Direct permanent deletion is prohibited.
* **`delete_folder`** (Requires Confirmation): Recursively inspects folder contents, verifies no protected datasets exist, and safely moves the folder into quarantine.
* **`restore_deleted_item`** (Requires Confirmation): Restores quarantined files or folders back to their exact original workspace location using either `quarantine_id` or original `item_path`.
* **`permanently_delete_item`** (Requires Separate Explicit Confirmation): Irreversibly deletes an item from disk. Only executes if `confirm_permanent_delete=True` is explicitly passed.

### C. Protected Files and Directories (Strictly Denied)
The following are protected from modification, deletion, or exposure:
* `.env` files and credentials (`.env*`, `*.key`, `*.pem`, `*.pfx`, etc.)
* SQLite databases (`terrasentinel.db`, `*.db`, `*.sqlite`)
* Historical research datasets (`backend/app/data/gsi_landslides.json`, `backend/app/data/sikkim_susceptibility.geojson`, `data/`)
* DEM & terrain files (`backend/app/data/dem/`)
* ML model artifacts (`artifacts/`, `backend/app/data/models/`, `*.joblib`, `*.pkl`, `*.onnx`)
* Git internal history (`.git/`)
* Workspace root (`.` or `""` — accidental repository deletion is blocked)
* Directory traversal (`../`) and absolute paths outside the workspace
* Private uploads and community photos (`uploads/`, `private_photos/`)

---

## 3. Complete Inventory of Discovered MCP Tools (51 Tools)

### A. Read-Only Operations (No Confirmation Required)
1. `list_workspace`: List project files and directories from root.
2. `list_directory`: List files and folders at any specified permitted workspace path.
3. `read_file`: Read permitted source files with start/end line range support.
4. `search_workspace`: Search source code, functions, classes, and symbols across files.
5. `inspect_project`: Return project structure, dependencies, git commit, and configuration.
6. `git_status`: Show Git working-tree status.
7. `git_diff`: Inspect current changes in the working tree (staged or unstaged).
8. `git_log`: Show recent git commit history.
9. `get_file_metadata`: Return file size, timestamps, permissions, and SHA-256 hash.
10. `compare_files`: Compare two files line-by-line with unified diff.
11. `preview_deletion`: Inspect item size, affected counts, git tracking, and protection rules before deletion.
12. `inspect_backend_logs`: Read backend startup and runtime logs.
13. `backend_status`: Check running state, PID, port, responsiveness, and memory.
14. `inspect_workspace_hygiene`: Audit cache directories, temporary artifacts, and large files.
15. `find_duplicate_files`: Identify identical files by SHA-256 across directories.
16. `find_unused_generated_files`: Identify legacy scripts, tests, and temporary artifacts.
17. `plan_workspace_cleanup`: Generate a non-destructive cleanup plan.
18. `docker_status`: Deep audit of Docker CLI, Docker Desktop, WSL2, and virtualization.
19. `docker_compose_config`: Validate `docker-compose.yml` syntax.
20. `docker_validate`: Validate Docker Compose configuration (alias).
21. `docker_logs`: View Docker container or compose stack logs.
22. `docker_container_status`: List containers and health status.
23. `docker_volume_inspection`: Inspect Docker volumes.
24. `get_job_status`: Poll status and metadata for a background job.
25. `get_job_output`: Retrieve stdout and stderr for a background job.
26. `get_job_logs`: Tail the latest log lines of a background job.
27. `list_active_jobs`: List all active/pending background jobs.

### B. Controlled File & Folder Management (Requires Confirmation in Langdock)
28. `create_file`: Create new file at workspace path (blocks unintended overwrites by default).
29. `edit_file`: Complete content update of an existing permitted file.
30. `create_folder`: Create directory with nested subdirectory support.
31. `delete_file`: Delete file with quarantine-first safety.
32. `delete_folder`: Delete folder with content inspection and quarantine-first safety.
33. `restore_deleted_item`: Restore quarantined file or folder to its original workspace location.
34. `permanently_delete_item`: Irreversibly delete an item (requires separate `confirm_permanent_delete=True`).
35. `write_file`: Create or update permitted project source files.
36. `apply_patch`: Apply targeted replacements by exact text matching.
37. `create_directory`: Create directory inside workspace.
38. `quarantine_workspace_items`: Batch quarantine selected workspace paths.
39. `restore_quarantined_items`: Restore batch quarantine session.

### C. Execution & Runtime Operations (Requires Confirmation in Langdock)
40. `run_tests`: Run pytest synchronously.
41. `start_background_tests`: Launch pytest as persistent background job.
42. `run_python_checks`: Run Python syntax compilation (`compileall`).
43. `install_project_dependencies`: Install dependencies using `pip install -r requirements.txt`.
44. `start_backend`: Start the FastAPI backend on `127.0.0.1:8000`.
45. `stop_backend`: Terminate the FastAPI backend process tree.
46. `run_http_smoke_tests`: Test `/`, `/docs`, `/openapi.json`, `/api/events`, etc.
47. `start_background_job`: Launch persistent background job (`pytest`, `backend`, `docker_build`, etc.).
48. `stop_job`: Cancel or kill a running background job.
49. `docker_build`: Build the TerraSentinel container image.
50. `docker_start`: Start containers via `docker compose up -d`.
51. `docker_stop`: Stop containers via `docker compose down`.

---

## 4. How to Refresh in Langdock

1. Open your Langdock dashboard and go to **Settings** -> **Integrations**.
2. Select your **TerraSentinel** integration.
3. Click **"List Server Features"** or reload the page.
4. All **51 tools** will synchronize. Ensure the actions you wish to grant your agents are toggled **ON**.
