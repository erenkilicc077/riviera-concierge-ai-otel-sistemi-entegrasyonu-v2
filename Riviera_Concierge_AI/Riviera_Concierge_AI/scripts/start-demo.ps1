param([string]$N8nContainer = "n8n")
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
try {
    & docker info *> $null
    if ($LASTEXITCODE -ne 0) { throw "Open Docker Desktop and wait for Engine running." }
    $state = & docker inspect --format '{{.State.Running}}' $N8nContainer 2>$null
    if ($LASTEXITCODE -ne 0) { throw "Existing n8n container '$N8nContainer' was not found. Run docker ps -a and pass -N8nContainer NAME. See BASLA_BURADAN.md." }
    if ($state -ne "true") {
        & docker start $N8nContainer
        if ($LASTEXITCODE -ne 0) { throw "Could not start n8n." }
    }
    & docker compose up -d --build
    if ($LASTEXITCODE -ne 0) { throw "Backend startup failed. Check the Docker output above." }
    $networkJson = & docker inspect --format '{{json .NetworkSettings.Networks}}' $N8nContainer
    if ($LASTEXITCODE -ne 0) { throw "Could not inspect n8n network." }
    $networks = $networkJson | ConvertFrom-Json
    if ($networks.PSObject.Properties.Name -notcontains "riviera-concierge-net") {
        & docker network connect riviera-concierge-net $N8nContainer
        if ($LASTEXITCODE -ne 0) { throw "Could not connect n8n to the demo network." }
    }
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:8088/health" -TimeoutSec 2
            if ($health.ok) { $ready = $true; break }
        } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $ready) { throw "Backend health check failed. Run docker compose logs riviera-api." }
    Write-Host "READY: API http://localhost:8088/health" -ForegroundColor Green
    Write-Host "Next: import workflows/riviera-concierge-nvidia.json into a NEW n8n workflow, select your saved NVIDIA credential and test using Open Chat."
    Start-Process "http://localhost:8088/health"
    Start-Process "http://localhost:5678"
    & (Join-Path $PSScriptRoot "open-reception.ps1")
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
