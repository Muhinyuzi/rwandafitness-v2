param(
    [switch]$MakeMigrations,
    [switch]$PlanOnly
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot/../..").Path
$Python = Join-Path $ProjectRoot "env/Scripts/python.exe"

if (-not (Test-Path $Python)) {
    throw "Python virtual environment not found: $Python"
}

function Invoke-Django {
    & $Python manage.py @args

    if ($LASTEXITCODE -ne 0) {
        throw "Django command failed: $args"
    }
}

Push-Location $ProjectRoot

try {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host " RwandaFitness - Database Migrations"
    Write-Host "========================================" -ForegroundColor Cyan

    Write-Host "`n[1/4] Django system check" -ForegroundColor Yellow
    Invoke-Django check

    if ($PlanOnly) {
        Write-Host "`nMigration plan:" -ForegroundColor Yellow
        Invoke-Django migrate --plan
        return
    }

    Write-Host "`n[2/4] Migration consistency" -ForegroundColor Yellow

    if ($MakeMigrations) {
        Invoke-Django makemigrations
    }

    Invoke-Django makemigrations --check --dry-run

    Write-Host "`n[3/4] Applying migrations" -ForegroundColor Yellow
    Invoke-Django migrate --noinput

    Write-Host "`n[4/4] Final verification" -ForegroundColor Yellow
    Invoke-Django migrate --check
    Invoke-Django check

    Write-Host "`nMigrations completed successfully." -ForegroundColor Green
}
finally {
    Pop-Location
}