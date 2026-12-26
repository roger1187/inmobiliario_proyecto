import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.infrastructure.db.base import Base
from app.infrastructure.db.engine import create_db_engine
from tests.conftest import alembic_config

TABLES = {
    "real_estate_agencies",
    "projects",
    "typologies",
    "typology_plans",
    "room_renders",
    "room_scenes",
    "room_chat_messages",
    "rooms",
    "palettes",
    "room_uses",
    "roles",
    "user_roles",
    "users",
    "user_sessions",
    "audit_log",
}
_AUDIT_TRIGGERS_QUERY = {
    "sqlite": "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'audit_log'",
    "postgresql": (
        "SELECT tgname FROM pg_trigger WHERE tgrelid = 'audit_log'::regclass AND NOT tgisinternal"
    ),
}
INSERT_AGENCY = "INSERT INTO real_estate_agencies (slug, name) VALUES ('a', 'A')"
INSERT_PROJECT = (
    "INSERT INTO projects (slug, name, address, agency_id, status, floors, bedrooms_label,"
    " from_area, from_price_pen, sales_hours, financing, amenities_json, public_url,"
    " registration_required) VALUES ('p', 'P', 'a', 1, 's', 1, '1', 1, 1, 'h', 'f',"
    " '[]', 'u', TRUE)"
)


def test_upgrade_creates_the_catalog_tables_and_downgrade_removes_them(settings: Settings) -> None:
    config = alembic_config(settings.database_url)
    engine = create_db_engine(settings.database_url)

    command.upgrade(config, "head")
    assert set(inspect(engine).get_table_names()) >= TABLES

    command.downgrade(config, "base")
    assert not TABLES & set(inspect(engine).get_table_names())
    engine.dispose()


def test_agency_migration_keeps_the_agency_of_existing_projects(settings: Settings) -> None:
    config = alembic_config(settings.database_url)
    engine = create_db_engine(settings.database_url)
    command.upgrade(config, "0001")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects (slug, name, address, agency, status, floors,"
                " bedrooms_label, from_area, from_price_pen, sales_hours, financing,"
                " amenities_json, public_url, registration_required) VALUES ('magna', 'Magna',"
                " 'a', 'Dkasa', 's', 1, '1', 1, 1, 'h', 'f', '[]', 'u', TRUE)"
            )
        )

    command.upgrade(config, "head")
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT a.slug, a.name FROM projects p"
                " JOIN real_estate_agencies a ON a.id = p.agency_id"
            )
        ).one()
    assert tuple(row) == ("dkasa", "Dkasa")

    command.downgrade(config, "0001")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT agency FROM projects")).scalar() == "Dkasa"
    engine.dispose()


def test_a_room_with_an_unknown_kind_is_rejected(db_session: Session) -> None:
    db_session.execute(text(INSERT_AGENCY))
    db_session.execute(text(INSERT_PROJECT))
    db_session.execute(
        text(
            "INSERT INTO typologies (project_id, code, name, area, bedrooms, bathrooms, sort_order)"
            " VALUES (1, 't', 'T', 1, 1, 1, 0)"
        )
    )
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO rooms (typology_id, code, name, kind, width, length, area, sort_order)"
                " VALUES (1, 'r', 'R', 'inexistente', 1, 1, 1, 0)"
            )
        )


def test_foreign_keys_are_enforced(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO typologies (project_id, code, name, area, bedrooms, bathrooms,"
                " sort_order) VALUES (999, 't', 'T', 1, 1, 1, 0)"
            )
        )


def test_a_project_needs_an_existing_agency(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(text(INSERT_PROJECT))


def test_an_agency_with_projects_cannot_be_deleted(db_session: Session) -> None:
    db_session.execute(text(INSERT_AGENCY))
    db_session.execute(text(INSERT_PROJECT))
    with pytest.raises(IntegrityError):
        db_session.execute(text("DELETE FROM real_estate_agencies"))


def test_agency_slug_is_unique(db_session: Session) -> None:
    db_session.execute(text(INSERT_AGENCY))
    with pytest.raises(IntegrityError):
        db_session.execute(text(INSERT_AGENCY))


def test_roles_migration_keeps_each_users_role_and_downgrade_restores_it(
    settings: Settings,
) -> None:
    config = alembic_config(settings.database_url)
    engine = create_db_engine(settings.database_url)
    command.upgrade(config, "0007")
    with engine.begin() as connection:
        connection.execute(text(INSERT_AGENCY))
        connection.execute(
            text(
                "INSERT INTO users (role_id, agency_id, username, password_hash, display_name,"
                " is_active) VALUES (1, 1, 'rcaceres', 'x', 'R', TRUE)"
            )
        )

    command.upgrade(config, "head")
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT u.username, r.code FROM user_roles ur"
                " JOIN users u ON u.id = ur.user_id JOIN roles r ON r.id = ur.role_id"
            )
        ).all()
        assert [tuple(row) for row in rows] == [("rcaceres", "real_estate_agent")]
        codes = connection.execute(text("SELECT code FROM roles ORDER BY id")).scalars().all()
        assert codes == ["real_estate_agent", "admin"]

    command.downgrade(config, "0007")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT role_id FROM users")).scalar() == 1
        assert connection.execute(text("SELECT count(*) FROM roles")).scalar() == 1
    engine.dispose()


CLIENT_TABLES = {
    "clients",
    "client_visits",
    "client_typology_views",
    "client_typology_interests",
    "client_favorites",
    "client_contacts",
    "client_notes",
    "client_stage_changes",
    "sales_room_visits",
    "client_tasks",
    "client_room_views",
    "client_score_snapshots",
    "insight_runs",
    "insights",
    "insight_feedback",
}
INSERT_CLIENT = (
    "INSERT INTO clients (project_id, dni, first_name, email, phone, access_token,"
    " consent_accepted, registration_channel) VALUES (1, :dni, 'Ana', 'a@x.pe', '999999999',"
    " :token, TRUE, 'web')"
)


def _migrated_with_project(settings: Settings) -> tuple[Engine, Config]:
    config = alembic_config(settings.database_url)
    engine = create_db_engine(settings.database_url)
    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text(INSERT_AGENCY))
        connection.execute(text(INSERT_PROJECT))
    return engine, config


def test_clients_migration_matches_the_models(settings: Settings) -> None:
    config = alembic_config(settings.database_url)
    engine = create_db_engine(settings.database_url)
    command.upgrade(config, "head")
    with engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={
                "compare_type": True,
                "include_object": lambda obj, name, type_, reflected, compare_to: (
                    type_ != "table" or name in CLIENT_TABLES
                ),
            },
        )
        differences = compare_metadata(context, Base.metadata)
    engine.dispose()
    assert differences == []


def test_client_is_unique_by_project_and_dni_and_starts_as_new(settings: Settings) -> None:
    engine, _ = _migrated_with_project(settings)
    with engine.begin() as connection:
        connection.execute(text(INSERT_CLIENT), {"dni": "70000001", "token": "t1"})
        stage = connection.execute(text("SELECT stage FROM clients")).scalar_one()
    assert stage == "nuevo"
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text(INSERT_CLIENT), {"dni": "70000001", "token": "t2"})
    engine.dispose()


def test_client_rejects_an_unknown_stage(settings: Settings) -> None:
    engine, _ = _migrated_with_project(settings)
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text(INSERT_CLIENT), {"dni": "70000001", "token": "t1"})
        connection.execute(text("UPDATE clients SET stage = 'inventada'"))
    engine.dispose()


def test_units_start_as_available(settings: Settings) -> None:
    engine, _ = _migrated_with_project(settings)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO typologies (project_id, code, name, area, bedrooms, bathrooms,"
                " sort_order) VALUES (1, 't', 'T', 1, 1, 1, 1)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO units (project_id, typology_id, code, floor, area_m2, data_status)"
                " VALUES (1, 1, 'u1', 1, 1, 'provisional')"
            )
        )
        status = connection.execute(text("SELECT status FROM units")).scalar_one()
    assert status == "disponible"
    engine.dispose()


def test_clients_migration_downgrades_cleanly(settings: Settings) -> None:
    engine, config = _migrated_with_project(settings)
    command.downgrade(config, "0014")
    tables = set(inspect(engine).get_table_names())
    assert "clients" not in tables
    assert "status" not in {column["name"] for column in inspect(engine).get_columns("units")}
    engine.dispose()


def test_visit_made_by_an_agent_is_kept_but_marked(settings: Settings) -> None:
    engine, _ = _migrated_with_project(settings)
    with engine.begin() as connection:
        connection.execute(text(INSERT_CLIENT), {"dni": "70000001", "token": "t1"})
        connection.execute(text("INSERT INTO client_visits (client_id, is_first) VALUES (1, TRUE)"))
        own = connection.execute(
            text("SELECT count(*) FROM client_visits WHERE agent_user_id IS NULL")
        ).scalar_one()
    assert own == 1
    engine.dispose()


def test_follow_up_migration_downgrades_and_keeps_the_audit_triggers(settings: Settings) -> None:
    engine, config = _migrated_with_project(settings)
    command.downgrade(config, "0015")
    names = set(inspect(engine).get_table_names())
    assert {"clients", "audit_log"} <= names
    assert not names & {"client_contacts", "insights", "insight_runs", "client_tasks"}
    with engine.connect() as connection:
        triggers = connection.execute(text(_AUDIT_TRIGGERS_QUERY[engine.dialect.name])).scalars()
        assert set(triggers) == {"audit_log_no_update", "audit_log_no_delete"}
    engine.dispose()


def test_a_score_must_be_between_0_and_100(settings: Settings) -> None:
    engine, _ = _migrated_with_project(settings)
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text(INSERT_CLIENT), {"dni": "70000001", "token": "t1"})
        connection.execute(
            text(
                "INSERT INTO client_score_snapshots (client_id, score_date, score, band,"
                " factors_json, rules_version)"
                " VALUES (1, '2026-12-23', 101, 'caliente', '{}', 'v1')"
            )
        )
    engine.dispose()
