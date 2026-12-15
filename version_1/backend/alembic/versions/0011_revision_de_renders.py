"""revision_de_renders

Agrega a ``room_renders`` el resultado de la revisión de Claude (``review_score`` de 0 a 100 y
``review_issues``, las contradicciones con el plano que quedaron) y ``image_attempts``, cuántas
imágenes se generaron para elegir la guardada (cuenta para el tope diario de gasto).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-12 10:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.add_column(sa.Column("review_score", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("review_issues", sa.JSON(), nullable=True))
        batch_op.add_column(
            sa.Column("image_attempts", sa.Integer(), server_default="1", nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("room_renders", schema=None) as batch_op:
        batch_op.drop_column("image_attempts")
        batch_op.drop_column("review_issues")
        batch_op.drop_column("review_score")
