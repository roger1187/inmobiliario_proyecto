"""renders_de_ambientes

Crea ``room_renders``: la imagen realista de cada ambiente (una opción de diseño). Un
ambiente puede tener varias.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-24 12:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "room_renders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("image_path", sa.String(length=300), nullable=True),
        sa.Column("model", sa.String(length=80), nullable=True),
        sa.Column("error", sa.String(length=300), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'failed')", name=op.f("ck_room_renders_status")
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_room_renders_room_id_rooms"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_renders")),
    )
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.create_index("ix_room_renders_room_id", ["room_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.drop_index("ix_room_renders_room_id")
    op.drop_table("room_renders")
