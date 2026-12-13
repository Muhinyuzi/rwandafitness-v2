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
    Write-Host " RwandaFitness - Newsletter Worker"
    Write-Host "========================================" -ForegroundColor Cyan

    Write-Host "`nChecking configuration..." -ForegroundColor Yellow

    $Preflight = @'
from django.db import connection
from django.conf import settings

if connection.vendor != "postgresql":
    raise SystemExit("PostgreSQL is required for Procrastinate.")

if not settings.DEBUG:
    raise SystemExit("This script is for development only.")

if not getattr(settings, "NEWSLETTER_SENDING_ENABLED", False):
    raise SystemExit("NEWSLETTER_SENDING_ENABLED is disabled.")

if settings.EMAIL_BACKEND not in (
    "django.core.mail.backends.console.EmailBackend",
    "django.core.mail.backends.locmem.EmailBackend",
    "django.core.mail.backends.dummy.EmailBackend",
):
    raise SystemExit("External email sending is blocked by this development script.")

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

    Write-Host "`nStarting Newsletter worker..." -ForegroundColor Green
    Write-Host "Queue: newsletter"
    Write-Host "Concurrency: $Concurrency"
    Write-Host "Press Ctrl+C to stop."

    & $Python manage.py procrastinate worker `
        --name newsletter-dev-worker `
        --queues newsletter `
        --concurrency $Concurrency `
        --wait

    if ($LASTEXITCODE -ne 0) {
        throw "Newsletter worker exited with an error."
    }
}
finally {
    Pop-Location
}