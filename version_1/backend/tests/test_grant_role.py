import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.infrastructure.db.models import UserModel
from scripts.grant_role import main


def test_grant_role_adds_admin_and_keeps_the_agent_role(
    auth_client: object, seeded_settings: Settings, db_session: Session
) -> None:
    assert main(["rcaceres", "admin"], seeded_settings) == 0

    user = db_session.scalars(select(UserModel)).one()
    assert sorted(role.code for role in user.roles) == ["admin", "real_estate_agent"]


def test_grant_role_twice_changes_nothing(
    auth_client: object, seeded_settings: Settings, db_session: Session
) -> None:
    assert main(["rcaceres", "admin"], seeded_settings) == 0
    assert main(["rcaceres", "admin"], seeded_settings) == 0

    user = db_session.scalars(select(UserModel)).one()
    assert len(user.roles) == 2


def test_grant_role_reports_an_unknown_user(
    seeded_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["nadie", "admin"], seeded_settings) == 1

    assert "no existe" in capsys.readouterr().err
