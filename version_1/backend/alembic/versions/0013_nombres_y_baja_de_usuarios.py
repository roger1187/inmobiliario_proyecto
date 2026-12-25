"""nombres_y_baja_de_usuarios

Agrega a ``users`` los nombres y apellidos por separado (``display_name`` se mantiene como el
nombre completo que se muestra) y la fecha en que se dio de baja al trabajador.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-17 16:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("first_name", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("last_name", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("deactivated_at")
        batch_op.drop_column("last_name")
        batch_op.drop_column("first_name")
