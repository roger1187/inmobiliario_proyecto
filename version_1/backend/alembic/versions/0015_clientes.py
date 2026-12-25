"""clientes

Crea las tablas de clientes (``clients``, ``client_visits``, ``client_typology_views``,
``client_typology_interests`` y ``client_favorites``) y agrega a ``units`` la situación comercial
(``status``, ``status_changed_at``). Es la primera fase de ``docs/MODELO_DATOS_CLIENTES.md``.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-23 12:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

UNIT_STATUS_CHECK = "status IN ('disponible', 'reservado', 'vendido')"
CLIENT_CHECKS = {
    "stage": "stage IN ('nuevo', 'contactado', 'interesado', 'visita_agendada', 'negociacion',"
    " 'ganado', 'perdido')",
    "lost_reason": "lost_reason IS NULL OR lost_reason IN ('precio', 'ubicacion', 'tiempo', 'otro')",
    "registration_channel": "registration_channel IN ('web', 'agent')",
    "acquisition_medium": "acquisition_medium IS NULL OR acquisition_medium IN ('redes', 'web',"
    " 'referido', 'visita', 'otro')",
    "age_range": "age_range IS NULL OR age_range IN ('18-24', '25-34', '35-44', '45-54', '55+')",
    "gender": "gender IS NULL OR gender IN ('F', 'M', 'O', 'N')",
}
NOW = sa.text("(CURRENT_TIMESTAMP)")


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
    ]


def _fk(column: str, target: str, table: str, ondelete: str) -> sa.ForeignKeyConstraint:
    ref_table = target.split(".")[0]
    return sa.ForeignKeyConstraint(
        [column],
        [target],
        name=op.f(f"fk_{table}_{column}_{ref_table}"),
        ondelete=ondelete,
    )


def _create_clients() -> None:
    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("assigned_user_id", sa.Integer(), nullable=True),
        sa.Column("dni", sa.String(length=8), nullable=False),
        sa.Column("first_name", sa.String(length=80), nullable=False),
        sa.Column("last_name", sa.String(length=80), nullable=True),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("phone", sa.String(length=15), nullable=False),
        sa.Column("access_token", sa.String(length=32), nullable=False),
        sa.Column("consent_accepted", sa.Boolean(), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_text_version", sa.String(length=20), nullable=True),
        sa.Column("registration_channel", sa.String(length=10), nullable=False),
        sa.Column("acquisition_medium", sa.String(length=10), nullable=True),
        sa.Column("district", sa.String(length=60), nullable=True),
        sa.Column("age_range", sa.String(length=5), nullable=True),
        sa.Column("gender", sa.String(length=1), nullable=True),
        sa.Column("has_family", sa.Boolean(), nullable=True),
        sa.Column("stage", sa.String(length=20), server_default="nuevo", nullable=False),
        sa.Column("lost_reason", sa.String(length=20), nullable=True),
        sa.Column("first_visit_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_activity_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False
        ),
        sa.Column("last_contacted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anonymized_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        _fk("project_id", "projects.id", "clients", "RESTRICT"),
        _fk("assigned_user_id", "users.id", "clients", "SET NULL"),
        *(
            sa.CheckConstraint(sql, name=op.f(f"ck_clients_{name}"))
            for name, sql in CLIENT_CHECKS.items()
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clients")),
        sa.UniqueConstraint("access_token", name=op.f("uq_clients_access_token")),
        sa.UniqueConstraint("project_id", "dni", name=op.f("uq_clients_project_id_dni")),
    )
    op.create_index("ix_clients_project_id_stage", "clients", ["project_id", "stage"])
    op.create_index("ix_clients_assigned_user_id_stage", "clients", ["assigned_user_id", "stage"])
    op.create_index("ix_clients_project_id_created_at", "clients", ["project_id", "created_at"])


def _create_activity_tables() -> None:
    op.create_table(
        "client_visits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("device_type", sa.String(length=10), nullable=True),
        sa.Column("is_first", sa.Boolean(), nullable=False),
        sa.Column("agent_user_id", sa.Integer(), nullable=True),
        _fk("client_id", "clients.id", "client_visits", "CASCADE"),
        _fk("agent_user_id", "users.id", "client_visits", "SET NULL"),
        sa.CheckConstraint(
            "device_type IS NULL OR device_type IN ('mobile', 'desktop', 'tablet')",
            name=op.f("ck_client_visits_device_type"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_visits")),
    )
    op.create_index(
        "ix_client_visits_client_id_started_at", "client_visits", ["client_id", "started_at"]
    )
    op.create_table(
        "client_typology_views",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("visit_id", sa.Integer(), nullable=True),
        sa.Column("typology_id", sa.Integer(), nullable=False),
        sa.Column("viewed_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("seconds_spent", sa.Integer(), nullable=True),
        _fk("client_id", "clients.id", "client_typology_views", "CASCADE"),
        _fk("visit_id", "client_visits.id", "client_typology_views", "SET NULL"),
        _fk("typology_id", "typologies.id", "client_typology_views", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_typology_views")),
    )
    op.create_index(
        "ix_client_typology_views_client_id_typology_id",
        "client_typology_views",
        ["client_id", "typology_id"],
    )
    op.create_table(
        "client_typology_interests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("typology_id", sa.Integer(), nullable=False),
        sa.Column("marked_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("agent_user_id", sa.Integer(), nullable=True),
        _fk("client_id", "clients.id", "client_typology_interests", "CASCADE"),
        _fk("agent_user_id", "users.id", "client_typology_interests", "SET NULL"),
        _fk("typology_id", "typologies.id", "client_typology_interests", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_typology_interests")),
        sa.UniqueConstraint(
            "client_id",
            "typology_id",
            name=op.f("uq_client_typology_interests_client_id_typology_id"),
        ),
    )
    op.create_table(
        "client_favorites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("typology_id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("render_id", sa.Integer(), nullable=True),
        sa.Column("palette_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("agent_user_id", sa.Integer(), nullable=True),
        _fk("client_id", "clients.id", "client_favorites", "CASCADE"),
        _fk("agent_user_id", "users.id", "client_favorites", "SET NULL"),
        _fk("typology_id", "typologies.id", "client_favorites", "CASCADE"),
        _fk("room_id", "rooms.id", "client_favorites", "CASCADE"),
        _fk("render_id", "room_renders.id", "client_favorites", "CASCADE"),
        _fk("palette_id", "palettes.id", "client_favorites", "CASCADE"),
        sa.CheckConstraint(
            "render_id IS NOT NULL OR palette_id IS NOT NULL",
            name=op.f("ck_client_favorites_option"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_favorites")),
        sa.UniqueConstraint(
            "client_id", "room_id", name=op.f("uq_client_favorites_client_id_room_id")
        ),
    )


def upgrade() -> None:
    with op.batch_alter_table("units", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("status", sa.String(length=20), server_default="disponible", nullable=False)
        )
        batch_op.add_column(
            sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.create_check_constraint("status", UNIT_STATUS_CHECK)
    _create_clients()
    _create_activity_tables()


def downgrade() -> None:
    # Se pierden los clientes y su actividad, y la situación comercial de los departamentos.
    # Solo se usa en desarrollo.
    op.drop_table("client_favorites")
    op.drop_table("client_typology_interests")
    op.drop_index(
        "ix_client_typology_views_client_id_typology_id", table_name="client_typology_views"
    )
    op.drop_table("client_typology_views")
    op.drop_index("ix_client_visits_client_id_started_at", table_name="client_visits")
    op.drop_table("client_visits")
    op.drop_table("clients")
    with op.batch_alter_table("units", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_units_status"), type_="check")
        batch_op.drop_column("status_changed_at")
        batch_op.drop_column("status")
