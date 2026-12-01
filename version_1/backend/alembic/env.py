from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from app.config import get_settings
from app.infrastructure.db import models  # noqa: F401  (registra las tablas en Base.metadata)
from app.infrastructure.db.base import Base
from app.infrastructure.db.engine import create_db_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata
# Las pruebas fijan sqlalchemy.url; en uso normal la URL sale de la configuración (.env).
database_url = config.get_main_option("sqlalchemy.url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _set_sqlite_foreign_keys(connection: Connection, enabled: bool) -> None:
    """Enciende o apaga las llaves foráneas de SQLite (solo funciona fuera de una transacción)."""
    connection.exec_driver_sql(f"PRAGMA foreign_keys={'ON' if enabled else 'OFF'}")
    connection.commit()


def _check_sqlite_foreign_keys(connection: Connection) -> None:
    """Falla si, tras migrar, alguna fila apunta a una fila que ya no existe."""
    violations = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise RuntimeError(f"La migración dejó filas con llaves foráneas rotas: {violations}")


def run_migrations_online() -> None:
    engine = create_db_engine(database_url)
    with engine.connect() as connection:
        # SQLite reconstruye una tabla para cambiarla (create, copy, drop, rename). Con las
        # llaves foráneas activas, borrar la tabla vieja borraría en cascada a sus hijas o
        # fallaría. Es el procedimiento oficial de SQLite: apagarlas mientras se migra y
        # verificar la integridad al final.
        is_sqlite = connection.dialect.name == "sqlite"
        if is_sqlite:
            _set_sqlite_foreign_keys(connection, enabled=False)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        if is_sqlite:
            _check_sqlite_foreign_keys(connection)
            _set_sqlite_foreign_keys(connection, enabled=True)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
