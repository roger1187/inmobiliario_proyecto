"""inmobiliaria

Crea ``real_estate_agencies`` y reemplaza el texto ``projects.agency`` por la llave
foránea ``projects.agency_id``, conservando la inmobiliaria de los proyectos ya cargados.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-22 15:53:47.971697
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

FK_NAME = "fk_projects_agency_id_real_estate_agencies"


def upgrade() -> None:
    op.create_table(
        "real_estate_agencies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=True),
        sa.Column("tax_id", sa.String(length=20), nullable=True),
        sa.Column("website_url", sa.String(length=300), nullable=True),
        sa.Column("contact_email", sa.String(length=200), nullable=True),
        sa.Column("contact_phone", sa.String(length=30), nullable=True),
        sa.Column("address", sa.String(length=200), nullable=True),
        sa.Column("brand_primary_color", sa.String(length=7), nullable=True),
        sa.Column("brand_secondary_color", sa.String(length=7), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_real_estate_agencies")),
        sa.UniqueConstraint("slug", name=op.f("uq_real_estate_agencies_slug")),
    )
    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(sa.Column("agency_id", sa.Integer(), nullable=True))

    # Cada nombre de inmobiliaria que ya estaba escrito en projects pasa a ser una fila.
    op.execute(
        "INSERT INTO real_estate_agencies (slug, name) "
        "SELECT DISTINCT lower(replace(agency, ' ', '-')), agency FROM projects"
    )
    op.execute(
        "UPDATE projects SET agency_id = "
        "(SELECT a.id FROM real_estate_agencies a WHERE a.name = projects.agency)"
    )

    with op.batch_alter_table("projects") as batch_op:
        batch_op.alter_column("agency_id", existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(
            batch_op.f(FK_NAME), "real_estate_agencies", ["agency_id"], ["id"], ondelete="RESTRICT"
        )
        batch_op.drop_column("agency")


def downgrade() -> None:
    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(sa.Column("agency", sa.String(length=120), nullable=True))

    op.execute(
        "UPDATE projects SET agency = "
        "(SELECT a.name FROM real_estate_agencies a WHERE a.id = projects.agency_id)"
    )

    with op.batch_alter_table("projects") as batch_op:
        batch_op.alter_column("agency", existing_type=sa.String(length=120), nullable=False)
        batch_op.drop_constraint(batch_op.f(FK_NAME), type_="foreignkey")
        batch_op.drop_column("agency_id")

    op.drop_table("real_estate_agencies")
