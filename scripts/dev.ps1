param(
    [switch]$ApiOnly,
    [switch]$WebOnly
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$api = Join-Path $root "apps\api"
$web = Join-Path $root "apps\web"

if (-not $ApiOnly -and -not (Test-Path $web)) {
    throw "Frontend directory not found: $web"
}

if (-not $WebOnly) {
    if (-not (Test-Path $python)) {
        throw "Python virtual environment not found at $python. Create it first (see docs/operations/setup.md)."
    }
    Write-Host "Starting Django on http://localhost:8000 ..." -ForegroundColor Cyan
    Start-Process -FilePath $python `
        -ArgumentList "manage.py", "runserver", "127.0.0.1:8000" `
        -WorkingDirectory $api
}

if (-not $ApiOnly) {
    Write-Host "Starting Next.js on http://localhost:3000 ..." -ForegroundColor Cyan
    Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory $web
}

Write-Host "Started. Close the spawned terminals to stop the servers." -ForegroundColor Green
