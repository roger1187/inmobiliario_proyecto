# Instala (la primera vez) y arranca el portal. Uso desde version_1\:  .\iniciar.ps1
# Requiere Python 3.12 o superior. Es repetible: lo ya instalado no se vuelve a crear.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "backend")

if (-not (Test-Path ".venv")) {
    Write-Host "Creando el entorno de Python (solo la primera vez)..."
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno: revisa que Python 3.12+ esté instalado." }
}
& .\.venv\Scripts\Activate.ps1
if (-not (Test-Path "dkasa_portal.egg-info")) {
    Write-Host "Instalando dependencias (solo la primera vez)..."
    python -m pip install -e ".[dev]" --quiet
    if ($LASTEXITCODE -ne 0) { throw "Falló la instalación de dependencias." }
}

python -m scripts.setup_local
if ($LASTEXITCODE -ne 0) { throw "Falló la preparación inicial." }

Write-Host "`nAbre http://localhost:8000 (Ctrl+C para detener)."
python -m uvicorn app.main:app --port 8000
