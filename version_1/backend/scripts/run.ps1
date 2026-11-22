# Levanta el servidor de desarrollo en http://localhost:8000
# Uso (con el entorno virtual activo, desde version_1\backend): .\scripts\run.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

uvicorn app.main:app --reload --port 8000
