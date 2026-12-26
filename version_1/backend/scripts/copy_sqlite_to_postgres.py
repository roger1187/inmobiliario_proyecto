"""Copia todos los datos de una base SQLite del portal a la base PostgreSQL de ``DATABASE_URL``.

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.copy_sqlite_to_postgres --source ../data/portal.db
    python -m scripts.copy_sqlite_to_postgres --source ../data/portal.db --replace

``DATABASE_URL`` (del ``.env`` o del entorno) debe apuntar a PostgreSQL. El script aplica las
migraciones de Alembic en el destino, copia las tablas en orden de dependencias, ajusta las
secuencias de los identificadores y compara la cantidad de filas de cada tabla. Si el destino ya
tiene datos, se niega a copiar salvo que se pase ``--replace``, que los vacía antes. La fuente
solo se lee. No imprime datos de personas: únicamente nombres de tablas y cantidades.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, DateTime, Engine, Table, func, select, text

from app.config import VERSION_DIR, Settings, get_settings
from app.infrastructure.db import models  # noqa: F401  (registra las tablas en Base.metadata)
from app.infrastructure.db.base import Base
from app.infrastructure.db.engine import create_db_engine

BACKEND_DIR = VERSION_DIR / "backend"
ALEMBIC_VERSION_TABLE = "alembic_version"
POSTGRES_BACKEND = "postgresql"
BATCH_SIZE = 500
ID_COLUMN = "id"


class DataCopyError(RuntimeError):
    """La copia no puede hacerse o el resultado no coincide con la fuente."""


def main(argv: Sequence[str] | None = None, settings: Settings | None = None) -> int:
    """Copia los datos de la base SQLite indicada a PostgreSQL.

    Args:
        argv: argumentos de la línea de comandos; por omisión, ``sys.argv``.
        settings: ajustes a usar; por omisión, los del entorno y ``version_1/.env``.

    Returns:
        Código de salida: 0 si la copia quedó verificada; 1 si no pudo hacerse.
    """
    args = _parse_args(argv)
    settings = settings or get_settings()
    try:
        _copy(args.source, settings.database_url, replace=args.replace)
    except DataCopyError as error:
        print(f"No se copió: {error}")
        return 1
    return 0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Lee los argumentos de la línea de comandos."""
    parser = argparse.ArgumentParser(description="Copia una base SQLite del portal a PostgreSQL.")
    parser.add_argument("--source", type=Path, required=True, help="archivo SQLite de origen")
    parser.add_argument("--replace", action="store_true", help="vaciar el destino si tiene datos")
    return parser.parse_args(argv)


def _copy(source_file: Path, target_url: str, replace: bool) -> None:
    """Migra el esquema del destino, copia las tablas y verifica las cantidades."""
    if not source_file.is_file():
        raise DataCopyError(f"no existe el archivo de origen {source_file}.")
    source = create_db_engine(f"sqlite:///{source_file.resolve().as_posix()}")
    target = create_db_engine(target_url)
    try:
        if target.dialect.name != POSTGRES_BACKEND:
            raise DataCopyError("DATABASE_URL no apunta a PostgreSQL.")
        _upgrade_schema(target_url)
        _check_same_version(source, target)
        tables = list(Base.metadata.sorted_tables)
        with target.begin() as connection:
            _prepare_target(connection, tables, replace)
            with source.connect() as origin:
                for table in tables:
                    _copy_table(origin, connection, table)
            _reset_sequences(connection, tables)
        _verify_counts(source, target, tables)
    finally:
        source.dispose()
        target.dispose()
    print(f"Listo: {len(tables)} tablas copiadas y verificadas.")


def _upgrade_schema(database_url: str) -> None:
    """Aplica las migraciones de Alembic en el destino."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")


def _schema_version(engine: Engine) -> str | None:
    """Versión de migración que tiene una base, o ``None`` si no está migrada."""
    with engine.connect() as connection:
        return connection.execute(text(f"SELECT version_num FROM {ALEMBIC_VERSION_TABLE}")).scalar()


def _check_same_version(source: Engine, target: Engine) -> None:
    """Falla si la fuente no tiene la misma versión de esquema que el destino."""
    source_version, target_version = _schema_version(source), _schema_version(target)
    if source_version != target_version:
        raise DataCopyError(
            f"la fuente está en la migración {source_version} y el destino en {target_version}: "
            "migra la fuente (alembic upgrade head) antes de copiar."
        )


def _prepare_target(connection: Connection, tables: list[Table], replace: bool) -> None:
    """Deja el destino vacío: lo vacía con ``replace`` o se niega si ya tiene datos."""
    names = ", ".join(f'"{table.name}"' for table in tables)
    if replace:
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
        return
    occupied = [t.name for t in tables if _count(connection, t) and t.name != "roles"]
    if occupied:
        raise DataCopyError(
            f"el destino ya tiene datos en {', '.join(occupied)}; usa --replace para vaciarlo."
        )
    connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


def _copy_table(origin: Connection, target: Connection, table: Table) -> None:
    """Copia las filas de una tabla por lotes, dejando las fechas en UTC."""
    result = origin.execute(select(table))
    while batch := result.mappings().fetchmany(BATCH_SIZE):
        target.execute(table.insert(), [_as_utc(table, dict(row)) for row in batch])


def _as_utc(table: Table, row: dict[str, Any]) -> dict[str, Any]:
    """SQLite devuelve fechas sin zona horaria; se guardan siempre en UTC."""
    for column in table.columns:
        value = row[column.name]
        if isinstance(column.type, DateTime) and isinstance(value, datetime) and not value.tzinfo:
            row[column.name] = value.replace(tzinfo=UTC)
    return row


def _reset_sequences(connection: Connection, tables: list[Table]) -> None:
    """Hace que el próximo identificador de cada tabla siga al mayor ya copiado."""
    for table in tables:
        if ID_COLUMN not in table.columns or not table.columns[ID_COLUMN].primary_key:
            continue
        connection.execute(
            text(
                f"SELECT setval(pg_get_serial_sequence('\"{table.name}\"', '{ID_COLUMN}'), "
                f'COALESCE(MAX({ID_COLUMN}), 1), MAX({ID_COLUMN}) IS NOT NULL) FROM "{table.name}"'
            )
        )


def _count(connection: Connection, table: Table) -> int:
    """Cantidad de filas de una tabla."""
    return connection.execute(select(func.count()).select_from(table)).scalar_one()


def _verify_counts(source: Engine, target: Engine, tables: list[Table]) -> None:
    """Falla si alguna tabla quedó con distinta cantidad de filas que la fuente."""
    with source.connect() as origin, target.connect() as destination:
        different = [
            f"{table.name} ({_count(origin, table)} → {_count(destination, table)})"
            for table in tables
            if _count(origin, table) != _count(destination, table)
        ]
    if different:
        raise DataCopyError(f"no coinciden las filas de: {', '.join(different)}.")


if __name__ == "__main__":
    sys.exit(main())
