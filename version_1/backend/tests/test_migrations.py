import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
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
INSERT_AGENCY = "INSERT INTO real_estate_agencies (slug, name) VALUES ('a', 'A')"
INSERT_PROJECT = (
    "INSERT INTO projects (slug, name, address, agency_id, status, floors, bedrooms_label,"
    " from_area, from_price_pen, sales_hours, financing, amenities_json, public_url,"
    " registration_required) VALUES ('p', 'P', 'a', 1, 's', 1, '1', 1, 1, 'h', 'f',"
    " '[]', 'u', 1)"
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
                " 'a', 'Dkasa', 's', 1, '1', 1, 1, 'h', 'f', '[]', 'u', 1)"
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
                " is_active) VALUES (1, 1, 'rcaceres', 'x', 'R', 1)"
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
