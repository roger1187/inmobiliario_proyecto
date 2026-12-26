"""visibilidad_de_opciones

Agrega ``room_renders.client_visible``: el agente elige qué opciones de diseño puede ver el
cliente (por defecto, todas) y la bitácora admite la acción ``render_visibility_changed``.
SQLite no modifica una restricción CHECK en el lugar: ``audit_log`` se reconstruye y se
vuelven a crear sus triggers de solo inserción.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-02 09:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

from app.infrastructure.db.migration_support import (
    batch_recreate_mode,
    create_audit_log_triggers,
    drop_audit_log_triggers,
)

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = (
    "'login', 'logout', 'login_failed', 'typology_created', 'render_requested', "
    "'render_added', 'project_updated', 'agency_updated', 'logo_changed'"
)
NEW_ACTION_NAMES = "'render_visibility_changed'"
NEW_ACTIONS = f"{OLD_ACTIONS}, {NEW_ACTION_NAMES}"


def _replace_check(actions: str) -> None:
    with op.batch_alter_table("audit_log", schema=None, recreate=batch_recreate_mode()) as batch_op:
        batch_op.drop_constraint(op.f(CHECK_NAME), type_="check")
        batch_op.create_check_constraint("action", f"action IN ({actions})")


def upgrade() -> None:
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("client_visible", sa.Boolean(), server_default=sa.true(), nullable=False)
        )
    drop_audit_log_triggers()
    _replace_check(NEW_ACTIONS)
    create_audit_log_triggers()


def downgrade() -> None:
    # Se pierde la selección de opciones visibles y las entradas nuevas de la bitácora (los
    # triggers están quitados mientras tanto). Solo se usa en desarrollo.
    drop_audit_log_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    create_audit_log_triggers()
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.drop_column("client_visible")
