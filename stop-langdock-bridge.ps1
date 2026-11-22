<#
.SYNOPSIS
    Stops the MCP server, Cloudflare tunnel, and backend bridge processes.
#>

$ConfigDir = "$HOME\.terrasentinel"
$RuntimeDir = "$ConfigDir\runtime"
$ServerPidFile = "$RuntimeDir\mcp_server.pid"
$TunnelPidFile = "$RuntimeDir\tunnel.pid"
$BackendPidFile = "$RuntimeDir\backend.pid"

function Stop-RecordedProcess($PidFile, $Name) {
    if (Test-Path $PidFile) {
        $pId = (Get-Content $PidFile -ErrorAction SilentlyContinue).Trim()
        if ($pId) {
            $p = Get-Process -Id $pId -ErrorAction SilentlyContinue
            if ($p) {
                Write-Host "Stopping $Name (PID: $pId)..." -ForegroundColor Yellow
                Stop-Process -Id $pId -Force -ErrorAction SilentlyContinue
            }
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
}

# Stop tunnel
Stop-RecordedProcess $TunnelPidFile "Cloudflare Tunnel"

# Stop MCP server
Stop-RecordedProcess $ServerPidFile "MCP Server"

# Stop backend if active
Stop-RecordedProcess $BackendPidFile "Backend Process"

# Clean tunnel URL file
Remove-Item "$RuntimeDir\tunnel_url.txt" -Force -ErrorAction SilentlyContinue

Write-Host "`n======================================================================" -ForegroundColor Cyan
Write-Host "  TERRASENTINEL LANGDOCK BRIDGE — STOPPED" -ForegroundColor Yellow
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  MCP SERVER:           STOPPED" -ForegroundColor Red
Write-Host "  TUNNEL:               DISCONNECTED" -ForegroundColor Red
Write-Host "  LOCAL MCP URL:        http://127.0.0.1:8010/mcp" -ForegroundColor Gray
Write-Host "  PUBLIC HTTPS MCP URL: DISCONNECTED" -ForegroundColor Gray
Write-Host "  AUTHENTICATION:       ENABLED" -ForegroundColor Green
Write-Host "======================================================================`n" -ForegroundColor Cyan
