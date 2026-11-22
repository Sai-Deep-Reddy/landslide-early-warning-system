<#
.SYNOPSIS
    Copies the secret TerraSentinel Langdock Bridge API key to the Windows clipboard.
    Never prints or logs the complete API key to the console or logs.
#>

$EnvFile = "$HOME\.terrasentinel\bridge.env"

if (-not (Test-Path $EnvFile)) {
    Write-Host "[ERROR] Environment file not found at: $EnvFile" -ForegroundColor Red
    Write-Host "Please run .\setup-langdock-bridge.ps1 first to generate your API key." -ForegroundColor Yellow
    exit 1
}

$Line = Get-Content $EnvFile | Where-Object { $_ -match "^TERRASENTINEL_API_KEY=(.+)$" }
if (-not $Line) {
    Write-Host "[ERROR] TERRASENTINEL_API_KEY not found in $EnvFile" -ForegroundColor Red
    exit 1
}

$Key = $Matches[1].Trim()
Set-Clipboard -Value $Key

Write-Host "======================================================================" -ForegroundColor Green
Write-Host "  [SUCCESS] API KEY COPIED TO CLIPBOARD!" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Green
Write-Host "  The secret key is now in your Windows clipboard." -ForegroundColor White
Write-Host "  Paste it directly into Langdock under:" -ForegroundColor White
Write-Host "    -> Header:  X-API-Key" -ForegroundColor Yellow
Write-Host "    -> Value:   (Ctrl+V)" -ForegroundColor Yellow
Write-Host "  (Secret value has been kept private and was not printed to console)." -ForegroundColor DarkGray
Write-Host "======================================================================`n" -ForegroundColor Green
