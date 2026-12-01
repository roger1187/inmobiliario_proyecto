"""administracion_proyecto_marca

Permite que un administrador edite el proyecto y la marca de la inmobiliaria:

* ``user_roles``: un usuario puede tener varios roles (reemplaza ``users.role_id``); se agrega
  el rol ``admin``.
* ``real_estate_agencies``: color de acento, tipografía y logo de la marca.
* ``projects``: teléfono y WhatsApp de la sala de ventas (quedan vacíos hasta que se ingresen).
* ``audit_log``: acciones ``project_updated``, ``agency_updated`` y ``logo_changed``. SQLite no
  modifica una restricción CHECK en el lugar: la tabla se reconstruye y se vuelven a crear los
  triggers de solo inserción.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01 09:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = (
    "'login', 'logout', 'login_failed', 'typology_created', 'render_requested', 'render_added'"
)
NEW_ACTION_NAMES = "'project_updated', 'agency_updated', 'logo_changed'"
NEW_ACTIONS = f"{OLD_ACTIONS}, {NEW_ACTION_NAMES}"
AGENT_ROLE = "real_estate_agent"
ADMIN_ROLE_INSERT = (
    "INSERT INTO roles (code, name, description) VALUES "
    "('admin', 'Administrador', "
    "'Edita los datos del proyecto, de la inmobiliaria y de su marca.')"
)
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
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_user_roles_role_id_roles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_roles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "role_id", name=op.f("pk_user_roles")),
    )
    op.execute("INSERT INTO user_roles (user_id, role_id) SELECT id, role_id FROM users")
    with op.batch_alter_table("users", schema=None, recreate="always") as batch_op:
        batch_op.drop_constraint(op.f("fk_users_role_id_roles"), type_="foreignkey")
        batch_op.drop_column("role_id")
    op.execute(ADMIN_ROLE_INSERT)

    with op.batch_alter_table("real_estate_agencies", schema=None) as batch_op:
        batch_op.add_column(sa.Column("brand_accent_color", sa.String(length=7), nullable=True))
        batch_op.add_column(sa.Column("brand_font", sa.String(length=60), nullable=True))
        batch_op.add_column(sa.Column("logo_path", sa.String(length=200), nullable=True))
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.add_column(sa.Column("sales_phone", sa.String(length=15), nullable=True))
        batch_op.add_column(sa.Column("sales_whatsapp", sa.String(length=15), nullable=True))

    _drop_triggers()
    _replace_check(NEW_ACTIONS)
    _create_triggers()


def downgrade() -> None:
    # Se pierden el rol de administrador, la marca extra, los teléfonos de la sala de ventas y
    # las acciones nuevas de la bitácora (los triggers están quitados mientras tanto). Cada
    # usuario conserva el rol de agente. Solo se usa en desarrollo.
    _drop_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    _create_triggers()

    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_column("sales_whatsapp")
        batch_op.drop_column("sales_phone")
    with op.batch_alter_table("real_estate_agencies", schema=None) as batch_op:
        batch_op.drop_column("logo_path")
        batch_op.drop_column("brand_font")
        batch_op.drop_column("brand_accent_color")

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("role_id", sa.Integer(), nullable=True))
    op.execute(f"UPDATE users SET role_id = (SELECT id FROM roles WHERE code = '{AGENT_ROLE}')")
    with op.batch_alter_table("users", schema=None, recreate="always") as batch_op:
        batch_op.alter_column("role_id", existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(
            batch_op.f("fk_users_role_id_roles"), "roles", ["role_id"], ["id"], ondelete="RESTRICT"
        )
    op.drop_table("user_roles")
    op.execute("DELETE FROM roles WHERE code = 'admin'")
