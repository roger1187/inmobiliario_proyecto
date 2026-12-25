"""gestion_de_usuarios

Agrega a ``users`` el DNI (único) y el proyecto al que está asociado el trabajador, y las
acciones ``user_created`` y ``user_updated`` de la bitácora. Como en la 0009 y la 0010,
``audit_log`` se reconstruye para cambiar su restricción CHECK y se vuelven a crear sus
triggers de solo inserción.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-17 10:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = (
    "'login', 'logout', 'login_failed', 'typology_created', 'render_requested', "
    "'render_added', 'project_updated', 'agency_updated', 'logo_changed', "
    "'render_visibility_changed', 'room_scene_saved'"
)
NEW_ACTION_NAMES = "'user_created', 'user_updated'"
NEW_ACTIONS = f"{OLD_ACTIONS}, {NEW_ACTION_NAMES}"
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
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("dni", sa.String(length=8), nullable=True))
        batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
        batch_op.create_unique_constraint(op.f("uq_users_dni"), ["dni"])
        batch_op.create_foreign_key(
            op.f("fk_users_project_id_projects"),
            "projects",
            ["project_id"],
            ["id"],
            ondelete="SET NULL",
        )
    _drop_triggers()
    _replace_check(NEW_ACTIONS)
    _create_triggers()


def downgrade() -> None:
    # Se pierden el DNI, el proyecto asociado y las entradas nuevas de la bitácora (los
    # triggers están quitados mientras tanto). Solo se usa en desarrollo.
    _drop_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    _create_triggers()
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("fk_users_project_id_projects"), type_="foreignkey")
        batch_op.drop_constraint(op.f("uq_users_dni"), type_="unique")
        batch_op.drop_column("project_id")
        batch_op.drop_column("dni")
