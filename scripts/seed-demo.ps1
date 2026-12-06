param(
    [string]$Password = "LifeLinkDemo#2026",
    [switch]$SkipForecast
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$api = Join-Path $root "apps\api"

if (-not (Test-Path $python)) {
    throw "Python virtual environment not found at $python."
}

Push-Location $api
try {
    Write-Host "Applying migrations ..." -ForegroundColor Cyan
    & $python manage.py migrate
    if ($LASTEXITCODE -ne 0) { throw "migrate failed" }

    $env:DEMO_PASSWORD = $Password
    $args = @("manage.py", "seed_demo")
    if ($SkipForecast) { $args += "--skip-forecast" }

    Write-Host "Seeding synthetic demo data ..." -ForegroundColor Cyan
    & $python @args
    if ($LASTEXITCODE -ne 0) { throw "seed_demo failed" }

    Write-Host ""
    Write-Host "Demo login password: $Password" -ForegroundColor Yellow
    Write-Host "All seeded facilities and records are synthetic. Never seed production." -ForegroundColor Yellow
}
finally {
    Pop-Location
}
