"""chat_del_asistente

Agrega el chat del asistente de cada ambiente: la tabla ``room_chat_messages``, la columna
``room_renders.in_options`` (las imágenes del chat son borradores hasta que se agregan como
alternativa) y las acciones ``render_requested`` y ``render_added`` de la bitácora. SQLite no
modifica una restricción CHECK en el lugar: ``audit_log`` se reconstruye y se vuelven a crear
sus triggers de solo inserción.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-25 09:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = "'login', 'logout', 'login_failed', 'typology_created'"
NEW_ACTIONS = f"{OLD_ACTIONS}, 'render_requested', 'render_added'"
NEW_ACTION_NAMES = "'render_requested', 'render_added'"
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
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("in_options", sa.Boolean(), server_default=sa.true(), nullable=False)
        )
    op.create_table(
        "room_chat_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("render_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('agent', 'assistant')", name=op.f("ck_room_chat_messages_role")
        ),
        sa.ForeignKeyConstraint(
            ["render_id"],
            ["room_renders.id"],
            name=op.f("fk_room_chat_messages_render_id_room_renders"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_room_chat_messages_room_id_rooms"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_room_chat_messages_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_chat_messages")),
    )
    with op.batch_alter_table("room_chat_messages", schema=None) as batch_op:
        batch_op.create_index("ix_room_chat_messages_room_id", ["room_id"], unique=False)
    _drop_triggers()
    _replace_check(NEW_ACTIONS)
    _create_triggers()


def downgrade() -> None:
    # Se pierden las acciones nuevas de la bitácora, el chat y las imágenes que aún eran
    # borradores (los triggers están quitados mientras tanto). Solo se usa en desarrollo.
    _drop_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    _create_triggers()
    with op.batch_alter_table("room_chat_messages", schema=None) as batch_op:
        batch_op.drop_index("ix_room_chat_messages_room_id")
    op.drop_table("room_chat_messages")
    op.execute("DELETE FROM room_renders WHERE in_options = 0")
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.drop_column("in_options")
