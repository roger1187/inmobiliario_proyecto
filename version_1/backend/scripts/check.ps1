# Ejecuta las comprobaciones de calidad: formato, análisis, tipos y pruebas.
# Uso (con el entorno virtual activo, desde version_1\backend): .\scripts\check.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

ruff format --check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
mypy app tests scripts alembic
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pytest
exit $LASTEXITCODE
