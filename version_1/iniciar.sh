#!/usr/bin/env bash
# Instala (la primera vez) y arranca el portal. Uso desde version_1/:  ./iniciar.sh
# Requiere Python 3.12 o superior. Es repetible: lo ya instalado no se vuelve a crear.
set -euo pipefail
cd "$(dirname "$0")/backend"

if [ ! -d .venv ]; then
  echo "Creando el entorno de Python (solo la primera vez)..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
if [ ! -d dkasa_portal.egg-info ]; then
  echo "Instalando dependencias (solo la primera vez)..."
  python -m pip install -e ".[dev]" --quiet
fi

python -m scripts.setup_local

echo
echo "Abre http://localhost:8000 (Ctrl+C para detener)."
exec python -m uvicorn app.main:app --port 8000
