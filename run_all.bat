@echo off
echo ========================================================
echo   Launching TerraSentinel AI LEWS (Full Stack)
echo ========================================================
start "TerraSentinel Backend" run_backend.bat
timeout /t 3 >nul
start run_frontend.bat
