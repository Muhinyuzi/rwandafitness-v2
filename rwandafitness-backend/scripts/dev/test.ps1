param(
    [string[]]$Apps = @(),

    [ValidateRange(0, 3)]
    [int]$Verbosity = 2,

    [switch]$KeepDb,

    [switch]$FailFast
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot/../..").Path
$Python = Join-Path $ProjectRoot "env/Scripts/python.exe"

if (-not (Test-Path $Python)) {
    throw "Python virtual environment not found: $Python"
}

$PreviousNewsletter = $env:NEWSLETTER_SENDING_ENABLED
$PreviousContests = $env:CONTESTS_AUTOMATION_ENABLED
$PreviousEmailBackend = $env:EMAIL_BACKEND

Push-Location $ProjectRoot

try {
    # Disable external sending and background automation.
    $env:NEWSLETTER_SENDING_ENABLED = "false"
    $env:CONTESTS_AUTOMATION_ENABLED = "false"
    $env:EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host " RwandaFitness - Automated Tests"
    Write-Host "========================================" -ForegroundColor Cyan

    $TestArgs = @(
        "manage.py",
        "test",
        "--verbosity=$Verbosity",
        "--noinput"
    )

    if ($Apps.Count -gt 0) {
        $TestArgs += $Apps
        Write-Host "Modules: $($Apps -join ', ')"
    }
    else {
        Write-Host "Modules: All"
    }

    if ($KeepDb) {
        $TestArgs += "--keepdb"
    }

    if ($FailFast) {
        $TestArgs += "--failfast"
    }

    Write-Host "`nRunning tests..." -ForegroundColor Yellow

    & $Python @TestArgs

    if ($LASTEXITCODE -ne 0) {
        throw "Automated tests failed."
    }

    Write-Host "`nAll tests passed." -ForegroundColor Green
}
finally {
    $env:NEWSLETTER_SENDING_ENABLED = $PreviousNewsletter
    $env:CONTESTS_AUTOMATION_ENABLED = $PreviousContests
    $env:EMAIL_BACKEND = $PreviousEmailBackend

    Pop-Location
}