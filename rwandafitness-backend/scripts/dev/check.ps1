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
    Write-Host " RwandaFitness - Development Checks"
    Write-Host "========================================" -ForegroundColor Cyan

    Write-Host "`n[1/4] Django system check" -ForegroundColor Yellow
    Invoke-Django check

    Write-Host "`n[2/4] Migration consistency" -ForegroundColor Yellow
    Invoke-Django makemigrations --check --dry-run

    Write-Host "`n[3/4] Pending migrations" -ForegroundColor Yellow
    Invoke-Django migrate --check

    Write-Host "`n[4/4] Procrastinate tasks" -ForegroundColor Yellow
    Invoke-Django shell -c "from procrastinate.contrib.django import app; print('\n'.join(sorted(app.tasks)))"

    Write-Host "`nAll checks passed." -ForegroundColor Green
}
finally {
    Pop-Location
}