param(
    [ValidateRange(1, 10)]
    [int]$Concurrency = 2
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot/../..").Path
$Python = Join-Path $ProjectRoot "env/Scripts/python.exe"

if (-not (Test-Path $Python)) {
    throw "Python virtual environment not found: $Python"
}

Push-Location $ProjectRoot

try {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host " RwandaFitness - Contests Worker"
    Write-Host "========================================" -ForegroundColor Cyan

    Write-Host "`nChecking configuration..." -ForegroundColor Yellow

    $Preflight = @'
from django.db import connection
from django.conf import settings

if connection.vendor != "postgresql":
    raise SystemExit("PostgreSQL is required for Procrastinate.")

if not settings.DEBUG:
    raise SystemExit("This script is for development only.")

if not getattr(settings, "CONTESTS_AUTOMATION_ENABLED", False):
    raise SystemExit("CONTESTS_AUTOMATION_ENABLED is disabled.")

print("Worker configuration is valid.")
'@

    & $Python manage.py shell -c $Preflight

    if ($LASTEXITCODE -ne 0) {
        throw "Worker configuration check failed."
    }

    & $Python manage.py migrate --check

    if ($LASTEXITCODE -ne 0) {
        throw "Pending migrations detected."
    }

    Write-Host "`nStarting Contests worker..." -ForegroundColor Green
    Write-Host "Queue: contests"
    Write-Host "Concurrency: $Concurrency"
    Write-Host "Press Ctrl+C to stop."

    & $Python manage.py procrastinate worker `
        --name contests-dev-worker `
        --queues contests `
        --concurrency $Concurrency `
        --wait

    if ($LASTEXITCODE -ne 0) {
        throw "Contests worker exited with an error."
    }
}
finally {
    Pop-Location
}