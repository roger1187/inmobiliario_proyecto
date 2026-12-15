"""Ejecuta un comando con el Python del entorno virtual del backend.

Lo usan los ganchos de pre-commit para no depender de que el entorno esté
activado ni de qué ``python`` haya en el PATH (en Windows suele ser el acceso
directo de la Microsoft Store). Solo usa la biblioteca estándar, así que puede
arrancarlo cualquier intérprete.

Uso: ``python version_1/backend/scripts/venv_run.py -m ruff check``
"""

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
VENV_DIR = BACKEND_DIR / ".venv"
VENV_PYTHON_CANDIDATES = (
    VENV_DIR / "Scripts" / "python.exe",  # Windows
    VENV_DIR / "bin" / "python",  # Linux y macOS
)
MISSING_VENV_EXIT_CODE = 1
MISSING_VENV_MESSAGE = (
    f"No se encontró el entorno virtual en {VENV_DIR}. "
    "Créalo e instala las dependencias (ver version_1/backend/README.md)."
)


def venv_python() -> Path | None:
    """Devuelve la ruta del Python del entorno virtual, o None si no existe."""
    return next((path for path in VENV_PYTHON_CANDIDATES if path.is_file()), None)


def main(args: list[str]) -> int:
    """Ejecuta ``args`` con el Python del entorno virtual.

    Args:
        args: argumentos para el intérprete, por ejemplo ``["-m", "pytest"]``.

    Returns:
        El código de salida del comando, o 1 si no hay entorno virtual.
    """
    python = venv_python()
    if python is None:
        print(MISSING_VENV_MESSAGE, file=sys.stderr)
        return MISSING_VENV_EXIT_CODE
    return subprocess.run([str(python), *args], check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
