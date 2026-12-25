"""departamentos

Crea la tabla ``units`` (un departamento por fila: código, piso, tipología, precio referencial
y área), agrega los niveles a ``typologies`` y la acción ``units_imported`` de la bitácora.
Como en la 0009, 0010 y 0012, ``audit_log`` se reconstruye para cambiar su restricción CHECK y
se vuelven a crear sus triggers de solo inserción.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-18 09:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = (
    "'login', 'logout', 'login_failed', 'typology_created', 'render_requested', "
    "'render_added', 'project_updated', 'agency_updated', 'logo_changed', "
    "'render_visibility_changed', 'room_scene_saved', 'user_created', 'user_updated'"
)
NEW_ACTION_NAMES = "'units_imported'"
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
    with op.batch_alter_table("typologies", schema=None) as batch_op:
        batch_op.add_column(sa.Column("levels", sa.Integer(), server_default="1", nullable=False))
    op.create_table(
        "units",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("typology_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("floor", sa.Integer(), nullable=False),
        sa.Column("price_pen", sa.Integer(), nullable=True),
        sa.Column("area_m2", sa.Double(), nullable=False),
        sa.Column("data_status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_units_project_id_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["typology_id"],
            ["typologies.id"],
            name=op.f("fk_units_typology_id_typologies"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_units")),
        sa.UniqueConstraint("project_id", "code", name=op.f("uq_units_project_id_code")),
    )
    op.create_index("ix_units_project_id_floor", "units", ["project_id", "floor"])
    _drop_triggers()
    _replace_check(NEW_ACTIONS)
    _create_triggers()


def downgrade() -> None:
    # Se pierden los departamentos, los niveles y las entradas nuevas de la bitácora (los
    # triggers están quitados mientras tanto). Solo se usa en desarrollo.
    _drop_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    _create_triggers()
    op.drop_index("ix_units_project_id_floor", table_name="units")
    op.drop_table("units")
    with op.batch_alter_table("typologies", schema=None) as batch_op:
        batch_op.drop_column("levels")
