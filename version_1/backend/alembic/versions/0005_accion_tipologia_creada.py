"""accion_tipologia_creada

Permite registrar en la bitácora la acción ``typology_created``. SQLite no modifica una
restricción CHECK en el lugar: la tabla se reconstruye y se vuelven a crear los triggers de
solo inserción (se borran junto con la tabla vieja).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-24 10:00:00.000000
"""

from alembic import op

from app.infrastructure.db.migration_support import (
    batch_recreate_mode,
    create_audit_log_triggers,
    drop_audit_log_triggers,
)

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = "'login', 'logout', 'login_failed'"
NEW_ACTIONS = "'login', 'logout', 'login_failed', 'typology_created'"


def _replace_check(actions: str) -> None:
    with op.batch_alter_table("audit_log", schema=None, recreate=batch_recreate_mode()) as batch_op:
        batch_op.drop_constraint(op.f(CHECK_NAME), type_="check")
        batch_op.create_check_constraint("action", f"action IN ({actions})")


def upgrade() -> None:
    drop_audit_log_triggers()
    _replace_check(NEW_ACTIONS)
    create_audit_log_triggers()


def downgrade() -> None:
    # Las entradas de la acción nueva no caben en la restricción anterior: se borran
    # (los triggers están quitados mientras tanto). Solo se usa en desarrollo.
    drop_audit_log_triggers()
    op.execute("DELETE FROM audit_log WHERE action = 'typology_created'")
    _replace_check(OLD_ACTIONS)
    create_audit_log_triggers()
