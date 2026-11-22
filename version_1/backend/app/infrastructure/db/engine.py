"""Creación del motor de base de datos y comprobación de disponibilidad."""

import logging
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


def create_db_engine(database_url: str) -> Engine:
    """Crea el motor de base de datos.

    En SQLite crea la carpeta del archivo si no existe y activa ``foreign_keys`` y el
    modo WAL en cada conexión.

    Args:
        database_url: URL de SQLAlchemy (por ejemplo ``sqlite:///./data/portal.db``).

    Returns:
        El motor listo para usarse.
    """
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return create_engine(url)
    if url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def is_database_reachable(engine: Engine) -> bool:
    """Indica si la base de datos responde a una consulta simple.

    Args:
        engine: motor a comprobar.

    Returns:
        ``True`` si ``SELECT 1`` se ejecutó; ``False`` si la base no está disponible
        (el motivo queda en el log).
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("La base de datos no responde")
        return False
    return True


def _configure_sqlite_connection(dbapi_connection: Any, _connection_record: Any) -> None:
    """Activa las restricciones de llaves foráneas y el modo WAL en una conexión SQLite."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
    finally:
        cursor.close()
