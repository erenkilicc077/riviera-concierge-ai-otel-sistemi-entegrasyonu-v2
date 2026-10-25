$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8088/health" -TimeoutSec 3
    if (-not $health.ok -or $health.version -notlike "2.*") {
        throw "Start the updated backend first: double-click START_DEMO.cmd."
    }
    # Capture privately; never print or save the launch credential.
    $launchUrl = & docker compose exec -T riviera-api python -m app.reception_access --url "http://127.0.0.1:8088/reception"
    if ($LASTEXITCODE -ne 0 -or $launchUrl -notmatch '^http://127\.0\.0\.1:8088/reception#token=[A-Za-z0-9_-]{43}$') {
        throw "Could not open the receptionist panel. Run START_DEMO.cmd and try again."
    }
    Start-Process $launchUrl
    $launchUrl = $null
    Write-Host "Reception panel opened: http://127.0.0.1:8088/reception" -ForegroundColor Green
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
