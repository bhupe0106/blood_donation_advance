$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$api = Join-Path $root "apps\api"
$out = Join-Path $root "packages\api-contracts\openapi.json"

if (-not (Test-Path $python)) {
    throw "Python virtual environment not found at $python."
}

Push-Location $api
try {
    & $python manage.py spectacular --file $out --format openapi-json
    if ($LASTEXITCODE -ne 0) { throw "OpenAPI generation failed" }
    Write-Host "Wrote $out" -ForegroundColor Green
}
finally {
    Pop-Location
}
