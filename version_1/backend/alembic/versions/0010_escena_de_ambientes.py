"""escena_de_ambientes

Crea ``room_scenes``: el contorno del ambiente y la cámara sobre su planta (normalizados entre
0 y 1) y la ficha que describe lo que se ve. Agrega ``room_renders.outdated`` para marcar las
opciones que salieron de una imagen referencial que ya se regeneró, y la acción
``room_scene_saved`` de la bitácora. Como en la 0009, ``audit_log`` se reconstruye para cambiar
su restricción CHECK y se vuelven a crear sus triggers de solo inserción.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-08 10:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

from app.infrastructure.db.migration_support import (
    batch_recreate_mode,
    create_audit_log_triggers,
    drop_audit_log_triggers,
)

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = (
    "'login', 'logout', 'login_failed', 'typology_created', 'render_requested', "
    "'render_added', 'project_updated', 'agency_updated', 'logo_changed', "
    "'render_visibility_changed'"
)
NEW_ACTION_NAMES = "'room_scene_saved'"
NEW_ACTIONS = f"{OLD_ACTIONS}, {NEW_ACTION_NAMES}"


def _replace_check(actions: str) -> None:
    with op.batch_alter_table("audit_log", schema=None, recreate=batch_recreate_mode()) as batch_op:
        batch_op.drop_constraint(op.f(CHECK_NAME), type_="check")
        batch_op.create_check_constraint("action", f"action IN ({actions})")


def upgrade() -> None:
    op.create_table(
        "room_scenes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("outline_json", sa.JSON(), nullable=False),
        sa.Column("camera_x", sa.Float(), nullable=False),
        sa.Column("camera_y", sa.Float(), nullable=False),
        sa.Column("camera_angle", sa.Float(), nullable=False),
        sa.Column("brief_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("validated_by", sa.Integer(), nullable=True),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("status IN ('draft', 'validated')", name=op.f("ck_room_scenes_status")),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_room_scenes_room_id_rooms"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["validated_by"],
            ["users.id"],
            name=op.f("fk_room_scenes_validated_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_scenes")),
        sa.UniqueConstraint("room_id", name=op.f("uq_room_scenes_room_id")),
    )
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("outdated", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
    drop_audit_log_triggers()
    _replace_check(NEW_ACTIONS)
    create_audit_log_triggers()


def downgrade() -> None:
    # Se pierden las escenas, la marca de opciones desactualizadas y las entradas nuevas de la
    # bitácora (los triggers están quitados mientras tanto). Solo se usa en desarrollo.
    drop_audit_log_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    create_audit_log_triggers()
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.drop_column("outdated")
    op.drop_table("room_scenes")
