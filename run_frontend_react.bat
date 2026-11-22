@echo off
REM Starts the TerraSentinel React frontend on http://localhost:5173
REM The FastAPI backend must be running on http://127.0.0.1:8000 (run_backend.bat).
cd /d "%~dp0frontend-react"
if not exist node_modules (
  echo Installing dependencies - first run only...
  call npm install
)
call npm run dev
