"""accion_tipologia_creada

Permite registrar en la bitácora la acción ``typology_created``. SQLite no modifica una
restricción CHECK en el lugar: la tabla se reconstruye y se vuelven a crear los triggers de
solo inserción (se borran junto con la tabla vieja).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-24 10:00:00.000000
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = "'login', 'logout', 'login_failed'"
NEW_ACTIONS = "'login', 'logout', 'login_failed', 'typology_created'"
AUDIT_LOG_TRIGGERS = {
    "audit_log_no_update": "UPDATE",
    "audit_log_no_delete": "DELETE",
}


def _drop_triggers() -> None:
    for name in AUDIT_LOG_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


def _create_triggers() -> None:
    for name, operation in AUDIT_LOG_TRIGGERS.items():
        op.execute(
            f"CREATE TRIGGER {name} BEFORE {operation} ON audit_log "
            "BEGIN SELECT RAISE(ABORT, 'audit_log es de solo inserción'); END"
        )


def _replace_check(actions: str) -> None:
    with op.batch_alter_table("audit_log", schema=None, recreate="always") as batch_op:
        batch_op.drop_constraint(op.f(CHECK_NAME), type_="check")
        batch_op.create_check_constraint("action", f"action IN ({actions})")


def upgrade() -> None:
    _drop_triggers()
    _replace_check(NEW_ACTIONS)
    _create_triggers()


def downgrade() -> None:
    # Las entradas de la acción nueva no caben en la restricción anterior: se borran
    # (los triggers están quitados mientras tanto). Solo se usa en desarrollo.
    _drop_triggers()
    op.execute("DELETE FROM audit_log WHERE action = 'typology_created'")
    _replace_check(OLD_ACTIONS)
    _create_triggers()
