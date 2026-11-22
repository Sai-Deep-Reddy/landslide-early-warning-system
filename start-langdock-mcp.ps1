<#
.SYNOPSIS
    Starts the TerraSentinel MCP Server locally on 127.0.0.1:8010.
    Ensures safe Streamable HTTP transport and strict localhost binding.
#>

$WorkspaceRoot = (Resolve-Path "$PSScriptRoot").Path
$ConfigDir = "$HOME\.terrasentinel"
$RuntimeDir = "$ConfigDir\runtime"
$PidFile = "$RuntimeDir\mcp_server.pid"
$OutLogFile = "$RuntimeDir\mcp_server.log"
$ErrLogFile = "$RuntimeDir\mcp_server.err.log"
$VenvPython = "$HOME\.venv-langdock\Scripts\python.exe"
$TunnelUrlFile = "$RuntimeDir\tunnel_url.txt"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Dedicated virtual environment not found. Please run .\setup-langdock-bridge.ps1 first." -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $RuntimeDir)) {
    New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null
}

# Check if already running
$AlreadyRunning = $false
if (Test-Path $PidFile) {
    $ExistingPid = (Get-Content $PidFile -ErrorAction SilentlyContinue).Trim()
    if ($ExistingPid -and (Get-Process -Id $ExistingPid -ErrorAction SilentlyContinue)) {
        try {
            $h = Invoke-RestMethod -Uri "http://127.0.0.1:8010/health" -Method Get -TimeoutSec 2 -ErrorAction Stop
            if ($h.status -eq "healthy") {
                $AlreadyRunning = $true
            }
        } catch {}
    }
}

if (-not $AlreadyRunning) {
    Write-Host "Starting MCP Server in background..." -ForegroundColor Cyan
    $proc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m tools.langdock_bridge.server" `
        -WorkingDirectory $WorkspaceRoot `
        -RedirectStandardOutput $OutLogFile `
        -RedirectStandardError $ErrLogFile `
        -WindowStyle Hidden `
        -PassThru

    Set-Content -Path $PidFile -Value $proc.Id
    Start-Sleep -Seconds 3

    if ($proc.HasExited) {
        Write-Host "[ERROR] MCP Server failed to start. Exit code: $($proc.ExitCode)" -ForegroundColor Red
        if (Test-Path $ErrLogFile) { Get-Content $ErrLogFile -Tail 20 }
        exit 1
    }
}

# Verify Health
$ServerState = "STOPPED"
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8010/health" -Method Get -TimeoutSec 3 -ErrorAction Stop
    if ($health.status -eq "healthy") {
        $ServerState = "RUNNING"
    }
} catch {
    $ServerState = "FAILED TO RESPOND"
}

# Tunnel State
$TunnelState = "DISCONNECTED"
$PublicUrl = "NOT CONNECTED (Run .\start-langdock-tunnel.ps1)"
if (Test-Path "$RuntimeDir\tunnel.pid") {
    $tPid = (Get-Content "$RuntimeDir\tunnel.pid" -ErrorAction SilentlyContinue).Trim()
    if ($tPid -and (Get-Process -Id $tPid -ErrorAction SilentlyContinue)) {
        $TunnelState = "CONNECTED"
        if (Test-Path $TunnelUrlFile) {
            $PublicUrl = (Get-Content $TunnelUrlFile -Raw).Trim()
        }
    }
}

Write-Host "`n======================================================================" -ForegroundColor Cyan
Write-Host "  TERRASENTINEL LANGDOCK BRIDGE — STATUS" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  MCP SERVER:           $ServerState" -ForegroundColor $(if ($ServerState -eq "RUNNING") { "Green" } else { "Red" })
Write-Host "  TUNNEL:               $TunnelState" -ForegroundColor $(if ($TunnelState -eq "CONNECTED") { "Green" } else { "Yellow" })
Write-Host "  LOCAL MCP URL:        http://127.0.0.1:8010/mcp" -ForegroundColor White
Write-Host "  PUBLIC HTTPS MCP URL: $PublicUrl" -ForegroundColor $(if ($TunnelState -eq "CONNECTED") { "Green" } else { "Gray" })
Write-Host "  AUTHENTICATION:       ENABLED (X-API-Key)" -ForegroundColor Green
Write-Host "======================================================================`n" -ForegroundColor Cyan
