"""Guarda el logo de la inmobiliaria como archivo en disco."""

import secrets
from pathlib import Path

from app.config import BRAND_URL_PATH

TOKEN_BYTES = 4


class FileLogoStore:
    """Escribe y borra archivos de logo en una carpeta."""

    def __init__(self, brand_dir: Path) -> None:
        """Crea el almacén.

        Args:
            brand_dir: carpeta donde se escriben los logos (se crea si no existe).
        """
        self._dir = brand_dir

    def save(self, agency_slug: str, content: bytes, extension: str) -> str:
        """Guarda la imagen del logo con un nombre único.

        El nombre lleva un sufijo aleatorio para que el navegador no muestre un logo viejo
        desde su caché después de cambiarlo.

        Args:
            agency_slug: inmobiliaria dueña del logo, para nombrar el archivo.
            content: bytes de la imagen, ya validada.
            extension: extensión del archivo, sin punto (``png``, ``jpg`` o ``webp``).

        Returns:
            La ruta pública del archivo (relativa a la raíz del sitio).
        """
        self._dir.mkdir(parents=True, exist_ok=True)
        file_name = f"{agency_slug}-logo-{secrets.token_hex(TOKEN_BYTES)}.{extension}"
        (self._dir / file_name).write_bytes(content)
        return f"{BRAND_URL_PATH}/{file_name}"

    def discard(self, logo_path: str) -> None:
        """Borra un archivo de logo guardado antes (si ya no existe, no hace nada).

        Args:
            logo_path: ruta pública devuelta por :meth:`save`.
        """
        (self._dir / Path(logo_path).name).unlink(missing_ok=True)
