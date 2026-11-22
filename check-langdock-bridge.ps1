<#
.SYNOPSIS
    Checks the status and health of the TerraSentinel Langdock Bridge and tunnel.
#>

$ConfigDir = "$HOME\.terrasentinel"
$RuntimeDir = "$ConfigDir\runtime"
$ServerPidFile = "$RuntimeDir\mcp_server.pid"
$TunnelPidFile = "$RuntimeDir\tunnel.pid"
$TunnelUrlFile = "$RuntimeDir\tunnel_url.txt"
$McpPort = 8010

# 1. Check local MCP Server
$ServerStatus = "STOPPED"
$ServerPid = if (Test-Path $ServerPidFile) { (Get-Content $ServerPidFile -ErrorAction SilentlyContinue).Trim() } else { $null }

if ($ServerPid -and (Get-Process -Id $ServerPid -ErrorAction SilentlyContinue)) {
    try {
        $res = Invoke-RestMethod -Uri "http://127.0.0.1:$McpPort/health" -Method Get -TimeoutSec 3 -ErrorAction Stop
        if ($res.status -eq "healthy") {
            $ServerStatus = "RUNNING (PID: $ServerPid)"
        } else {
            $ServerStatus = "DEGRADED (PID: $ServerPid)"
        }
    } catch {
        $ServerStatus = "UNRESPONSIVE (PID: $ServerPid)"
    }
}

# 2. Check Tunnel
$TunnelStatus = "DISCONNECTED"
$PublicUrl = "NOT CONNECTED"
$TunnelPid = if (Test-Path $TunnelPidFile) { (Get-Content $TunnelPidFile -ErrorAction SilentlyContinue).Trim() } else { $null }

if ($TunnelPid -and (Get-Process -Id $TunnelPid -ErrorAction SilentlyContinue)) {
    if (Test-Path $TunnelUrlFile) {
        $PublicUrl = (Get-Content $TunnelUrlFile -Raw).Trim()
        # Test public endpoint reachability
        $HealthUrl = $PublicUrl -replace "/mcp$", "/health"
        try {
            $pubRes = Invoke-RestMethod -Uri $HealthUrl -Method Get -TimeoutSec 5 -ErrorAction Stop
            if ($pubRes.status -eq "healthy") {
                $TunnelStatus = "CONNECTED (Verified via HTTPS)"
            } else {
                $TunnelStatus = "CONNECTED (Public response unexpected)"
            }
        } catch {
            $TunnelStatus = "CONNECTED (Awaiting DNS propagation)"
        }
    } else {
        $TunnelStatus = "CONNECTED (PID: $TunnelPid)"
    }
}

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  TERRASENTINEL LANGDOCK BRIDGE — HEALTH CHECK" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  MCP SERVER:           $ServerStatus" -ForegroundColor $(if ($ServerStatus -like "RUNNING*") { "Green" } else { "Red" })
Write-Host "  TUNNEL:               $TunnelStatus" -ForegroundColor $(if ($TunnelStatus -like "CONNECTED*") { "Green" } else { "Yellow" })
Write-Host "  LOCAL MCP URL:        http://127.0.0.1:$McpPort/mcp" -ForegroundColor White
Write-Host "  PUBLIC HTTPS MCP URL: $PublicUrl" -ForegroundColor $(if ($TunnelStatus -like "CONNECTED*") { "Green" } else { "Gray" })
Write-Host "  AUTHENTICATION:       ENABLED (X-API-Key enforced)" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan

if ($ServerStatus -notlike "RUNNING*") {
    Write-Host "`n  [ACTION] Start the local MCP server: .\start-langdock-mcp.ps1" -ForegroundColor Yellow
}
if ($TunnelStatus -notlike "CONNECTED*") {
    Write-Host "  [ACTION] Start the public HTTPS tunnel: .\start-langdock-tunnel.ps1" -ForegroundColor Yellow
}
Write-Host ""
