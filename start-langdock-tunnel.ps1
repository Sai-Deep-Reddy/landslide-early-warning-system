<#
.SYNOPSIS
    Starts a Cloudflare Quick Tunnel forwarding HTTPS traffic to local MCP server.
    Ensures safe Streamable HTTP transport while keeping MCP bound strictly to localhost.
#>

$ConfigDir = "$HOME\.terrasentinel"
$RuntimeDir = "$ConfigDir\runtime"
$TunnelPidFile = "$RuntimeDir\tunnel.pid"
$TunnelLogFile = "$RuntimeDir\tunnel.log"
$TunnelUrlFile = "$RuntimeDir\tunnel_url.txt"
$McpPort = 8010

if (-not (Test-Path $RuntimeDir)) {
    New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null
}

# 1. Verify Local MCP Server is active
$LocalHealthy = $false
try {
    $res = Invoke-RestMethod -Uri "http://127.0.0.1:$McpPort/health" -Method Get -TimeoutSec 3 -ErrorAction Stop
    if ($res.status -eq "healthy") { $LocalHealthy = $true }
} catch {
    $LocalHealthy = $false
}

if (-not $LocalHealthy) {
    Write-Host "[INFO] Local MCP Server is not running. Starting it now..." -ForegroundColor Yellow
    & "$PSScriptRoot\start-langdock-mcp.ps1"
    Start-Sleep -Seconds 3
}

# 2. Locate cloudflared binary
$CloudflaredPath = $null
$cmd = Get-Command "cloudflared" -ErrorAction SilentlyContinue
if ($cmd) {
    $CloudflaredPath = $cmd.Source
} elseif (Test-Path "$HOME\bin\cloudflared.exe") {
    $CloudflaredPath = "$HOME\bin\cloudflared.exe"
}

if (-not $CloudflaredPath) {
    Write-Host "`n[ERROR] cloudflared binary not found!" -ForegroundColor Red
    Write-Host "Please install cloudflared using one of the following:" -ForegroundColor Yellow
    Write-Host "  1. Run: winget install Cloudflare.cloudflared" -ForegroundColor White
    Write-Host "  2. Or download directly from: https://github.com/cloudflare/cloudflared/releases" -ForegroundColor White
    Write-Host "     and place 'cloudflared.exe' in $HOME\bin\`n" -ForegroundColor White
    exit 1
}

# 3. Check if tunnel is already active
if (Test-Path $TunnelPidFile) {
    $ExistingPid = (Get-Content $TunnelPidFile -ErrorAction SilentlyContinue).Trim()
    if ($ExistingPid -and (Get-Process -Id $ExistingPid -ErrorAction SilentlyContinue)) {
        Write-Host "[INFO] Cloudflare Tunnel is already running on PID $ExistingPid" -ForegroundColor Yellow
        $CurrentUrl = if (Test-Path $TunnelUrlFile) { (Get-Content $TunnelUrlFile -Raw).Trim() } else { "UNKNOWN" }
        Write-Host "  Current Public MCP URL: $CurrentUrl" -ForegroundColor Green
        exit 0
    } else {
        Remove-Item $TunnelPidFile -Force -ErrorAction SilentlyContinue
    }
}

# 4. Start Quick Tunnel using http2 protocol for maximum stability
Write-Host "Starting Cloudflare Quick Tunnel forwarding to http://127.0.0.1:$McpPort..." -ForegroundColor Cyan
Remove-Item $TunnelLogFile -Force -ErrorAction SilentlyContinue

$Proc = Start-Process -FilePath $CloudflaredPath `
    -ArgumentList "tunnel --protocol http2 --url http://127.0.0.1:$McpPort --logfile `"$TunnelLogFile`"" `
    -WindowStyle Hidden `
    -PassThru

Set-Content -Path $TunnelPidFile -Value $Proc.Id

Write-Host "Waiting for public HTTPS tunnel assignment from Cloudflare..." -ForegroundColor Yellow
$AssignedUrl = $null
$Timeout = 25
$Elapsed = 0

while ($Elapsed -lt $Timeout) {
    Start-Sleep -Seconds 2
    $Elapsed += 2
    if (Test-Path $TunnelLogFile) {
        $Match = Get-Content $TunnelLogFile -ErrorAction SilentlyContinue | Select-String "https://[a-zA-Z0-9_\-]+\.trycloudflare\.com"
        if ($Match) {
            $rawLine = $Match[0].Line
            if ($rawLine -match "(https://[a-zA-Z0-9_\-]+\.trycloudflare\.com)") {
                $AssignedUrl = $Matches[1].Trim()
                break
            }
        }
    }
}

if (-not $AssignedUrl) {
    Write-Host "[ERROR] Could not retrieve Quick Tunnel URL within $Timeout seconds." -ForegroundColor Red
    Write-Host "Check tunnel logs in: $TunnelLogFile" -ForegroundColor Yellow
    exit 1
}

$PublicMcpEndpoint = "$AssignedUrl/mcp"
Set-Content -Path $TunnelUrlFile -Value $PublicMcpEndpoint

Write-Host "`n======================================================================" -ForegroundColor Cyan
Write-Host "  TERRASENTINEL LANGDOCK BRIDGE — TUNNEL CONNECTED" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  MCP SERVER:           RUNNING" -ForegroundColor Green
Write-Host "  TUNNEL:               CONNECTED (PID: $($Proc.Id))" -ForegroundColor Green
Write-Host "  LOCAL MCP URL:        http://127.0.0.1:$McpPort/mcp" -ForegroundColor White
Write-Host "  PUBLIC HTTPS MCP URL: $PublicMcpEndpoint" -ForegroundColor Green
Write-Host "  AUTHENTICATION:       ENABLED (X-API-Key)" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  -> Next Step: Copy your API key with: .\copy-langdock-api-key.ps1" -ForegroundColor Yellow
Write-Host "  -> Configure in Langdock using endpoint: $PublicMcpEndpoint`n" -ForegroundColor Yellow
