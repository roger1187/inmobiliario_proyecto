"""Apoyo para las migraciones de Alembic que funcionan igual en SQLite y en PostgreSQL.

La bitácora ``audit_log`` es de solo inserción: la propia base rechaza modificar o borrar sus
filas. SQLite lo hace con triggers de una línea; PostgreSQL, con una función de trigger.
"""

from typing import Literal

from alembic import op

SQLITE = "sqlite"
AUDIT_LOG_TABLE = "audit_log"
AUDIT_LOG_REJECT_MESSAGE = "audit_log es de solo inserción"
AUDIT_LOG_REJECT_FUNCTION = "audit_log_reject_change"
AUDIT_LOG_TRIGGERS = {
    "audit_log_no_update": "UPDATE",
    "audit_log_no_delete": "DELETE",
}

_CREATE_REJECT_FUNCTION = f"""
CREATE OR REPLACE FUNCTION {AUDIT_LOG_REJECT_FUNCTION}() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION '{AUDIT_LOG_REJECT_MESSAGE}';
END;
$$ LANGUAGE plpgsql
"""


def batch_recreate_mode() -> Literal["always", "auto"]:
    """Indica cómo cambiar una tabla con ``batch_alter_table``.

    SQLite no modifica una restricción en el lugar: reconstruye la tabla (``"always"``).
    PostgreSQL sí puede, y reconstruirla chocaría con los nombres de sus restricciones
    (``"auto"`` ejecuta ``ALTER TABLE``).

    Returns:
        ``"always"`` en SQLite y ``"auto"`` en cualquier otro motor.
    """
    return "always" if op.get_bind().dialect.name == SQLITE else "auto"


def create_audit_log_triggers() -> None:
    """Crea los triggers que impiden modificar o borrar filas de ``audit_log``."""
    if op.get_bind().dialect.name == SQLITE:
        for name, operation in AUDIT_LOG_TRIGGERS.items():
            op.execute(
                f"CREATE TRIGGER {name} BEFORE {operation} ON {AUDIT_LOG_TABLE} "
                f"BEGIN SELECT RAISE(ABORT, '{AUDIT_LOG_REJECT_MESSAGE}'); END"
            )
        return
    op.execute(_CREATE_REJECT_FUNCTION)
    for name, operation in AUDIT_LOG_TRIGGERS.items():
        op.execute(
            f"CREATE TRIGGER {name} BEFORE {operation} ON {AUDIT_LOG_TABLE} "
            f"FOR EACH ROW EXECUTE FUNCTION {AUDIT_LOG_REJECT_FUNCTION}()"
        )


def drop_audit_log_triggers() -> None:
    """Quita los triggers de solo inserción de ``audit_log`` (no falla si no existen)."""
    postgres = op.get_bind().dialect.name != SQLITE
    for name in AUDIT_LOG_TRIGGERS:
        suffix = f" ON {AUDIT_LOG_TABLE}" if postgres else ""
        op.execute(f"DROP TRIGGER IF EXISTS {name}{suffix}")
