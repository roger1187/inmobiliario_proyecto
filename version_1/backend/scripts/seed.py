"""Carga el catálogo de Magna (el de ``js/data.js`` del mockup) en la base de datos.

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.seed

Es repetible: reemplaza el catálogo que hubiera. La base debe estar migrada
(``alembic upgrade head``).
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy.orm import sessionmaker

from app.config import VERSION_DIR, get_settings
from app.infrastructure.db.catalog_seeder import CatalogSeeder
from app.infrastructure.db.engine import create_db_engine
from scripts.js_catalog import load_js_catalog

MOCKUP_DATA_JS = VERSION_DIR.parent / "js" / "data.js"


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el seed.

    Args:
        argv: argumentos de línea de comandos; por omisión, los del proceso.

    Returns:
        Código de salida: 0 si se cargó el catálogo.
    """
    parser = argparse.ArgumentParser(description="Carga el catálogo de Magna en la base de datos.")
    parser.add_argument("--source", type=Path, default=MOCKUP_DATA_JS, help="archivo data.js")
    args = parser.parse_args(argv)

    engine = create_db_engine(get_settings().database_url)
    try:
        with sessionmaker(engine)() as session, session.begin():
            summary = CatalogSeeder(session).seed(load_js_catalog(args.source))
    finally:
        engine.dispose()
    print(
        f"Catálogo cargado: {summary.typologies} tipologías, {summary.rooms} ambientes, "
        f"{summary.palettes} paletas, {summary.room_uses} usos."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
