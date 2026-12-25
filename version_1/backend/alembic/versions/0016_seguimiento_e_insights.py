"""seguimiento e insights

Fases 2 a 4 de ``docs/MODELO_DATOS_CLIENTES.md``: contactos, notas, cambios de etapa, visitas a la
sala de ventas, tareas, ambientes vistos, puntaje por día y las tablas de insights del agente.
También agrega a la bitácora las acciones ``client_viewed``, ``client_stage_changed`` y
``client_contacted``. Como en la 0014, ``audit_log`` se reconstruye para cambiar su restricción
CHECK y se vuelven a crear sus triggers de solo inserción.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-23 14:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_audit_log_action"
OLD_ACTIONS = (
    "'login', 'logout', 'login_failed', 'typology_created', 'render_requested', "
    "'render_added', 'project_updated', 'agency_updated', 'logo_changed', "
    "'render_visibility_changed', 'room_scene_saved', 'user_created', 'user_updated', "
    "'units_imported'"
)
NEW_ACTION_NAMES = "'client_viewed', 'client_stage_changed', 'client_contacted'"
NEW_ACTIONS = f"{OLD_ACTIONS}, {NEW_ACTION_NAMES}"
AUDIT_LOG_TRIGGERS = {"audit_log_no_update": "UPDATE", "audit_log_no_delete": "DELETE"}
NOW = sa.text("(CURRENT_TIMESTAMP)")
STAGES = (
    "'nuevo', 'contactado', 'interesado', 'visita_agendada', 'negociacion', 'ganado', 'perdido'"
)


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


def _fk(column: str, target: str, table: str, ondelete: str) -> sa.ForeignKeyConstraint:
    ref_table = target.split(".")[0]
    return sa.ForeignKeyConstraint(
        [column], [target], name=op.f(f"fk_{table}_{column}_{ref_table}"), ondelete=ondelete
    )


def _check(table: str, name: str, sql: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(sql, name=op.f(f"ck_{table}_{name}"))


def _ts(name: str, nullable: bool = False, default: bool = False) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=NOW if default else None,
        nullable=nullable,
    )


def _create_follow_up_tables() -> None:
    op.create_table(
        "client_contacts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=12), nullable=False),
        sa.Column("direction", sa.String(length=10), nullable=False),
        sa.Column("outcome", sa.String(length=15), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        _ts("contacted_at", default=True),
        _fk("client_id", "clients.id", "client_contacts", "CASCADE"),
        _fk("user_id", "users.id", "client_contacts", "RESTRICT"),
        _check(
            "client_contacts",
            "channel",
            "channel IN ('whatsapp', 'llamada', 'correo', 'presencial')",
        ),
        _check("client_contacts", "direction", "direction IN ('saliente', 'entrante')"),
        _check(
            "client_contacts",
            "outcome",
            "outcome IS NULL OR outcome IN ('sin_respuesta', 'respondio', 'interesado',"
            " 'no_interesado', 'reprogramar')",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_contacts")),
    )
    op.create_index(
        "ix_client_contacts_client_id_contacted_at",
        "client_contacts",
        ["client_id", "contacted_at"],
    )
    op.create_table(
        "client_notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        _ts("created_at", default=True),
        _fk("client_id", "clients.id", "client_notes", "CASCADE"),
        _fk("user_id", "users.id", "client_notes", "RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_notes")),
    )
    op.create_table(
        "client_stage_changes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("from_stage", sa.String(length=20), nullable=True),
        sa.Column("to_stage", sa.String(length=20), nullable=False),
        sa.Column("suggested_by_system", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=300), nullable=True),
        _ts("changed_at", default=True),
        _fk("client_id", "clients.id", "client_stage_changes", "CASCADE"),
        _fk("user_id", "users.id", "client_stage_changes", "SET NULL"),
        _check(
            "client_stage_changes", "from_stage", f"from_stage IS NULL OR from_stage IN ({STAGES})"
        ),
        _check("client_stage_changes", "to_stage", f"to_stage IN ({STAGES})"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_stage_changes")),
    )
    op.create_index(
        "ix_client_stage_changes_client_id_changed_at",
        "client_stage_changes",
        ["client_id", "changed_at"],
    )
    op.create_table(
        "sales_room_visits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=True),
        _ts("scheduled_at"),
        sa.Column("status", sa.String(length=15), server_default="agendada", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        _ts("created_at", default=True),
        _ts("updated_at", default=True),
        _fk("client_id", "clients.id", "sales_room_visits", "CASCADE"),
        _fk("user_id", "users.id", "sales_room_visits", "RESTRICT"),
        _fk("unit_id", "units.id", "sales_room_visits", "SET NULL"),
        _check(
            "sales_room_visits",
            "status",
            "status IN ('agendada', 'asistio', 'no_asistio', 'cancelada', 'reprogramada')",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sales_room_visits")),
    )
    op.create_index(
        "ix_sales_room_visits_user_id_scheduled_at",
        "sales_room_visits",
        ["user_id", "scheduled_at"],
    )
    op.create_index("ix_sales_room_visits_client_id", "sales_room_visits", ["client_id"])
    op.create_table(
        "client_tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("assigned_user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        _ts("due_at"),
        _ts("done_at", nullable=True),
        sa.Column("origin", sa.String(length=10), server_default="manual", nullable=False),
        _ts("created_at", default=True),
        _fk("client_id", "clients.id", "client_tasks", "CASCADE"),
        _fk("assigned_user_id", "users.id", "client_tasks", "RESTRICT"),
        _check("client_tasks", "origin", "origin IN ('manual', 'sistema')"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_tasks")),
    )
    op.create_index(
        "ix_client_tasks_assigned_user_id_due_at", "client_tasks", ["assigned_user_id", "due_at"]
    )


def _create_detail_tables() -> None:
    op.create_table(
        "client_room_views",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("visit_id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("render_id", sa.Integer(), nullable=True),
        sa.Column("seconds_spent", sa.Integer(), nullable=True),
        _ts("viewed_at", default=True),
        _fk("visit_id", "client_visits.id", "client_room_views", "CASCADE"),
        _fk("client_id", "clients.id", "client_room_views", "CASCADE"),
        _fk("room_id", "rooms.id", "client_room_views", "CASCADE"),
        _fk("render_id", "room_renders.id", "client_room_views", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_room_views")),
    )
    op.create_index(
        "ix_client_room_views_client_id_room_id", "client_room_views", ["client_id", "room_id"]
    )
    op.create_table(
        "client_score_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("score_date", sa.Date(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("band", sa.String(length=10), nullable=False),
        sa.Column("factors_json", sa.JSON(), nullable=False),
        sa.Column("rules_version", sa.String(length=20), nullable=False),
        _fk("client_id", "clients.id", "client_score_snapshots", "CASCADE"),
        _check("client_score_snapshots", "score", "score BETWEEN 0 AND 100"),
        _check("client_score_snapshots", "band", "band IN ('caliente', 'tibio', 'frio')"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_client_score_snapshots")),
        sa.UniqueConstraint(
            "client_id", "score_date", name=op.f("uq_client_score_snapshots_client_id_score_date")
        ),
    )


def _create_insight_tables() -> None:
    op.create_table(
        "insight_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("triggered_by_user_id", sa.Integer(), nullable=True),
        sa.Column("trigger", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        _ts("started_at", default=True),
        _ts("finished_at", nullable=True),
        sa.Column("model", sa.String(length=60), nullable=True),
        sa.Column("input_summary_json", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.String(length=300), nullable=True),
        _fk("project_id", "projects.id", "insight_runs", "CASCADE"),
        _fk("triggered_by_user_id", "users.id", "insight_runs", "SET NULL"),
        _check("insight_runs", "trigger", "trigger IN ('manual', 'programada')"),
        _check("insight_runs", "status", "status IN ('en_curso', 'lista', 'fallida')"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insight_runs")),
    )
    op.create_index(
        "ix_insight_runs_project_id_started_at", "insight_runs", ["project_id", "started_at"]
    )
    op.create_table(
        "insights",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=15), nullable=False),
        sa.Column("severity", sa.String(length=12), nullable=False),
        sa.Column("confidence", sa.String(length=5), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("finding", sa.Text(), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("data_sources", sa.String(length=300), nullable=False),
        sa.Column("data_ready", sa.Boolean(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("is_new", sa.Boolean(), nullable=False),
        _ts("created_at", default=True),
        _fk("run_id", "insight_runs.id", "insights", "CASCADE"),
        _fk("project_id", "projects.id", "insights", "CASCADE"),
        _check(
            "insights",
            "category",
            "category IN ('demanda', 'canal', 'embudo', 'seguimiento', 'oportunidad', 'horario',"
            " 'calidad_datos')",
        ),
        _check("insights", "severity", "severity IN ('alta', 'media', 'oportunidad', 'info')"),
        _check("insights", "confidence", "confidence IN ('alta', 'media', 'baja')"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insights")),
    )
    op.create_index("ix_insights_project_id_created_at", "insights", ["project_id", "created_at"])
    op.create_table(
        "insight_feedback",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("insight_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("value", sa.String(length=10), nullable=False),
        _ts("created_at", default=True),
        _fk("insight_id", "insights.id", "insight_feedback", "CASCADE"),
        _fk("user_id", "users.id", "insight_feedback", "CASCADE"),
        _check("insight_feedback", "value", "value IN ('util', 'descartado')"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insight_feedback")),
        sa.UniqueConstraint(
            "insight_id", "user_id", name=op.f("uq_insight_feedback_insight_id_user_id")
        ),
    )


def upgrade() -> None:
    _create_follow_up_tables()
    _create_detail_tables()
    _create_insight_tables()
    _drop_triggers()
    _replace_check(NEW_ACTIONS)
    _create_triggers()


def downgrade() -> None:
    # Se pierden estas tablas y las entradas nuevas de la bitácora (los triggers están quitados
    # mientras tanto). Solo se usa en desarrollo.
    _drop_triggers()
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTION_NAMES})")
    _replace_check(OLD_ACTIONS)
    _create_triggers()
    for table in (
        "insight_feedback",
        "insights",
        "insight_runs",
        "client_score_snapshots",
        "client_room_views",
        "client_tasks",
        "sales_room_visits",
        "client_stage_changes",
        "client_notes",
        "client_contacts",
    ):
        op.drop_table(table)
