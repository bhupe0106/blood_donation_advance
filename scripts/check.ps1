param(
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$api = Join-Path $root "apps\api"
$web = Join-Path $root "apps\web"

if (-not (Test-Path $python)) {
    throw "Python virtual environment not found at $python."
}

Push-Location $api
try {
    Write-Host "== Backend: ruff ==" -ForegroundColor Cyan
    & (Join-Path $root ".venv\Scripts\ruff.exe") check .
    if ($LASTEXITCODE -ne 0) { throw "ruff failed" }

    Write-Host "== Backend: django check ==" -ForegroundColor Cyan
    & $python manage.py check
    if ($LASTEXITCODE -ne 0) { throw "django check failed" }

    Write-Host "== Backend: migration drift ==" -ForegroundColor Cyan
    & $python manage.py makemigrations --check --dry-run
    if ($LASTEXITCODE -ne 0) { throw "migration drift detected" }

    Write-Host "== Backend: pytest ==" -ForegroundColor Cyan
    & $python -m pytest
    if ($LASTEXITCODE -ne 0) { throw "pytest failed" }
}
finally {
    Pop-Location
}

Push-Location $web
try {
    Write-Host "== Frontend: typecheck ==" -ForegroundColor Cyan
    & npm.cmd run typecheck
    if ($LASTEXITCODE -ne 0) { throw "typecheck failed" }

    Write-Host "== Frontend: lint ==" -ForegroundColor Cyan
    & npm.cmd run lint
    if ($LASTEXITCODE -ne 0) { throw "lint failed" }

    Write-Host "== Frontend: unit tests ==" -ForegroundColor Cyan
    & npm.cmd test
    if ($LASTEXITCODE -ne 0) { throw "frontend tests failed" }

    if (-not $SkipBuild) {
        Write-Host "== Frontend: production build ==" -ForegroundColor Cyan
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "frontend build failed" }
    }
}
finally {
    Pop-Location
}

Write-Host "All checks passed." -ForegroundColor Green
