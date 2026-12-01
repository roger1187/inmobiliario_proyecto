"""Genera las imágenes realistas que faltan (o que fallaron) de las tipologías.

Uso (con el entorno virtual activo, desde ``version_1/backend``):

    python -m scripts.generate_renders                # todas las tipologías
    python -m scripts.generate_renders --typology duplex

Crea el render referencial de cada ambiente visualizable que no tiene ninguno, reintenta los
que fallaron y genera todos los pendientes. Requiere ``GEMINI_API_KEY`` en ``.env`` (o
``IMAGE_PROVIDER=fake`` para probar sin costo).
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.core.render_jobs import build_render_service, generate_pending_renders
from app.domain.enums import RenderStatus
from app.infrastructure.db.engine import create_db_engine
from app.infrastructure.db.models import RenderModel, RoomModel, TypologyModel


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada del script.

    Args:
        argv: argumentos de la línea de comandos; por defecto, ``sys.argv``.

    Returns:
        ``0`` si todos los renders quedaron listos; ``1`` si alguno falló.
    """
    parser = argparse.ArgumentParser(description="Genera las imágenes realistas que faltan.")
    parser.add_argument("--typology", help="código de una tipología (por defecto, todas)")
    args = parser.parse_args(argv)

    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = sessionmaker(engine, expire_on_commit=False)
    try:
        with session_factory() as session, session.begin():
            queued = build_render_service(session, settings).queue_missing(args.typology)
        print(f"Renders por generar: {len(queued)}")
        generate_pending_renders(session_factory, settings, args.typology)
        return _report(session_factory, args.typology)
    finally:
        engine.dispose()


def _report(session_factory: sessionmaker[Session], typology_code: str | None) -> int:
    """Cuenta cuántos renders siguen sin estar listos e informa."""
    with session_factory() as session:
        query = select(RenderModel).join(RoomModel).join(TypologyModel)
        if typology_code is not None:
            query = query.where(TypologyModel.code == typology_code)
        renders = list(session.scalars(query))
    failed = [r for r in renders if r.status == RenderStatus.FAILED.value]
    ready = sum(1 for r in renders if r.status == RenderStatus.READY.value)
    print(f"Listos: {ready} · Fallidos: {len(failed)}")
    for render in failed:
        print(f"  - render {render.id}: {render.error}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
