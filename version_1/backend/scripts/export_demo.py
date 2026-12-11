"""Genera la instantánea de demostración ``version_1/demo/`` que se sube a git.

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.export_demo

Copia la base actual a ``demo/portal-demo.db`` y la deja limpia (sin usuarios, sesiones,
bitácora ni chats, y solo con las opciones de diseño ya agregadas) y copia a ``demo/renders/``
y ``demo/plans/`` únicamente las imágenes que esa base usa. ``scripts.setup_local`` la restaura
en una computadora nueva. Nunca se copian ``.env``, claves ni datos de personas.
"""

import shutil
import sqlite3
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

from app.config import PLANS_URL_PATH, RENDERS_URL_PATH, VERSION_DIR, Settings, get_settings

DEMO_DIR = VERSION_DIR / "demo"
DEMO_DB = DEMO_DIR / "portal-demo.db"
DEMO_RENDERS_DIR = DEMO_DIR / "renders"
DEMO_PLANS_DIR = DEMO_DIR / "plans"
TABLES_TO_EMPTY = ("audit_log", "user_sessions", "room_chat_messages", "user_roles", "users")
IMAGE_QUERIES = {
    RENDERS_URL_PATH: "SELECT image_path FROM room_renders WHERE image_path IS NOT NULL",
    PLANS_URL_PATH: "SELECT image_path FROM typology_plans WHERE image_path IS NOT NULL",
}


def main(settings: Settings | None = None) -> int:
    """Genera la carpeta de demostración.

    Args:
        settings: ajustes a usar; por omisión, los del entorno y ``version_1/.env``.

    Returns:
        Código de salida: 0 si se generó; 1 si no hay base de datos SQLite que copiar.
    """
    settings = settings or get_settings()
    source = _sqlite_file(settings.database_url)
    if source is None or not source.is_file():
        print("No hay una base SQLite que copiar. Corre antes alembic y scripts.seed.")
        return 1
    _reset_demo_dir()
    _copy_database(source)
    sources = {RENDERS_URL_PATH: settings.renders_dir, PLANS_URL_PATH: settings.plans_dir}
    copied = _copy_images(sources)
    print(f"Listo: {DEMO_DB.relative_to(VERSION_DIR)} y {copied} imágenes en demo/.")
    return 0


def _sqlite_file(database_url: str) -> Path | None:
    """Ruta del archivo SQLite de la URL, o ``None`` si no es SQLite."""
    url = make_url(database_url)
    return Path(str(url.database)) if url.get_backend_name() == "sqlite" and url.database else None


def _reset_demo_dir() -> None:
    """Deja ``demo/`` vacía para regenerarla."""
    shutil.rmtree(DEMO_DIR, ignore_errors=True)
    for folder in (DEMO_DIR, DEMO_RENDERS_DIR, DEMO_PLANS_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def _copy_database(source: Path) -> None:
    """Copia la base de forma consistente y la limpia de datos de personas."""
    origin = sqlite3.connect(source)
    target = sqlite3.connect(DEMO_DB, isolation_level=None)
    try:
        origin.backup(target)
        _sanitize(target)
    finally:
        origin.close()
        target.close()


def _sanitize(connection: sqlite3.Connection) -> None:
    """Vacía usuarios, sesiones, bitácora y chats; conserva las opciones agregadas.

    Los triggers de la bitácora (solo inserción) se quitan un momento para poder vaciarla y se
    vuelven a crear tal cual.
    """
    triggers = connection.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"
    ).fetchall()
    for name, _ in triggers:
        connection.execute(f'DROP TRIGGER "{name}"')
    connection.execute("PRAGMA foreign_keys = OFF")
    for table in TABLES_TO_EMPTY:
        connection.execute(f"DELETE FROM {table}")
    connection.execute("DELETE FROM room_renders WHERE in_options = 0 OR status != 'ready'")
    connection.execute("UPDATE room_scenes SET validated_by = NULL")  # los usuarios se vacían
    for _, sql in triggers:
        connection.execute(sql)
    if connection.execute("PRAGMA foreign_key_check").fetchall():
        raise sqlite3.IntegrityError("la base de demostración quedó con referencias rotas")
    connection.execute("PRAGMA journal_mode = DELETE")
    connection.execute("VACUUM")


def _copy_images(sources: dict[str, Path]) -> int:
    """Copia a ``demo/`` las imágenes que usa la base de demostración.

    Args:
        sources: carpeta de origen de cada prefijo público (``media/renders``, ``media/planos``).

    Returns:
        Cuántas imágenes se copiaron.
    """
    destinations = {RENDERS_URL_PATH: DEMO_RENDERS_DIR, PLANS_URL_PATH: DEMO_PLANS_DIR}
    copied = 0
    connection = sqlite3.connect(DEMO_DB)
    try:
        for prefix, query in IMAGE_QUERIES.items():
            for (image_path,) in connection.execute(query):
                if not str(image_path).startswith(prefix + "/"):
                    continue
                name = Path(str(image_path)).name
                origin = sources[prefix] / name
                if origin.is_file():
                    shutil.copy2(origin, destinations[prefix] / name)
                    copied += 1
    finally:
        connection.close()
    return copied


if __name__ == "__main__":
    sys.exit(main())
