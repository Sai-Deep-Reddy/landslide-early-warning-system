<#
.SYNOPSIS
    Setup script for TerraSentinel Langdock Development Access Bridge.
    Creates isolated virtual environment, installs MCP requirements,
    generates secure API key in outside env file, and validates the installation.
#>

$ErrorActionPreference = "Stop"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  TERRASENTINEL — LANGDOCK ACCESS BRIDGE SETUP" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

$WorkspaceRoot = (Resolve-Path "$PSScriptRoot").Path
$ConfigDir = "$HOME\.terrasentinel"
$EnvFile = "$ConfigDir\bridge.env"
$RuntimeDir = "$ConfigDir\runtime"
$VenvDir = "$HOME\.venv-langdock"
$RequirementsFile = "$WorkspaceRoot\tools\langdock_bridge\requirements.txt"

# 1. Create directory structures
Write-Host "[1/5] Creating configuration and runtime directories..." -ForegroundColor Yellow
if (-not (Test-Path $ConfigDir)) { New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null }
if (-not (Test-Path $RuntimeDir)) { New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null }

# 2. Setup isolated Python virtual environment
Write-Host "[2/5] Setting up dedicated Python virtual environment at $VenvDir..." -ForegroundColor Yellow
$PythonExe = "python"
if (-not (Test-Path "$VenvDir\Scripts\python.exe")) {
    & $PythonExe -m venv $VenvDir
}
$VenvPython = "$VenvDir\Scripts\python.exe"

# 3. Install requirements
Write-Host "[3/5] Installing Model Context Protocol SDK and dependencies..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip --quiet
& $VenvPython -m pip install -r $RequirementsFile --quiet

# 4. Generate or load secret API key (outside Git repository)
Write-Host "[4/5] Configuring cryptographic API key outside Git repository..." -ForegroundColor Yellow
$KeyExists = $false
if (Test-Path $EnvFile) {
    $existing = Get-Content $EnvFile | Where-Object { $_ -match "^TERRASENTINEL_API_KEY=(.+)$" }
    if ($existing) {
        $KeyExists = $true
    }
}

if (-not $KeyExists) {
    $Bytes = New-Object byte[] 32
    $Rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $Rng.GetBytes($Bytes)
    $GeneratedKey = ($Bytes | ForEach-Object { "{0:x2}" -f $_ }) -join ""
    
    $EnvContent = @"
# TerraSentinel Langdock Access Bridge Environment File
# This file contains secret credentials and MUST NEVER be checked into git.
TERRASENTINEL_API_KEY=$GeneratedKey
TERRASENTINEL_MCP_HOST=127.0.0.1
TERRASENTINEL_MCP_PORT=8010
TERRASENTINEL_WORKSPACE=$WorkspaceRoot
"@
    Set-Content -Path $EnvFile -Value $EnvContent -Encoding UTF8
    Write-Host "  Secret key generated and stored safely in: $EnvFile" -ForegroundColor Green
} else {
    Write-Host "  Existing secret key verified in: $EnvFile" -ForegroundColor Green
}

# 5. Check cloudflared availability
Write-Host "[5/5] Checking Cloudflare Tunnel binary..." -ForegroundColor Yellow
$CloudflaredBin = Get-Command "cloudflared" -ErrorAction SilentlyContinue
if (-not $CloudflaredBin -and (Test-Path "$HOME\bin\cloudflared.exe")) {
    $CloudflaredBin = "$HOME\bin\cloudflared.exe"
}

if ($CloudflaredBin) {
    Write-Host "  cloudflared is ready: $CloudflaredBin" -ForegroundColor Green
} else {
    Write-Host "  cloudflared is not found. You can install it via:" -ForegroundColor DarkYellow
    Write-Host "    winget install Cloudflare.cloudflared" -ForegroundColor White
    Write-Host "  or download from: https://github.com/cloudflare/cloudflared/releases" -ForegroundColor White
}

Write-Host "`n======================================================================" -ForegroundColor Cyan
Write-Host "  SETUP COMPLETE!" -ForegroundColor Green
Write-Host "  To start the MCP server:    .\start-langdock-mcp.ps1" -ForegroundColor White
Write-Host "  To start the HTTPS tunnel:  .\start-langdock-tunnel.ps1" -ForegroundColor White
Write-Host "  To copy API key:            .\copy-langdock-api-key.ps1" -ForegroundColor White
Write-Host "  To check bridge status:     .\check-langdock-bridge.ps1" -ForegroundColor White
Write-Host "======================================================================`n" -ForegroundColor Cyan
