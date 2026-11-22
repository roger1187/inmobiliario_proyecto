import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.infrastructure.db.models import UserModel
from scripts.create_agent import main

PASSWORD = "una-clave-larga-123"


def _with_agent_env(settings: Settings, username: str, password: str) -> Settings:
    return settings.model_copy(
        update={"initial_agent_username": username, "initial_agent_password": SecretStr(password)}
    )


def test_create_agent_uses_the_env_values_and_stores_only_the_hash(
    seeded_settings: Settings, db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = _with_agent_env(seeded_settings, "rcaceres", PASSWORD)

    assert main(["--display-name", "Roger"], settings) == 0

    user = db_session.scalars(select(UserModel)).one()
    assert (user.username, user.display_name, user.agency.slug) == ("rcaceres", "Roger", "dkasa")
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in capsys.readouterr().out


def test_create_agent_reports_a_weak_password_without_creating_anything(
    seeded_settings: Settings, db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = _with_agent_env(seeded_settings, "rcaceres", "corta")

    assert main([], settings) == 1

    assert "al menos" in capsys.readouterr().err
    assert db_session.scalars(select(UserModel)).all() == []


def test_create_agent_asks_on_the_console_when_the_env_is_empty(
    seeded_settings: Settings,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("builtins.input", lambda _prompt: "arubio")
    monkeypatch.setattr("getpass.getpass", lambda _prompt: PASSWORD)

    assert main([], seeded_settings) == 0

    assert db_session.scalars(select(UserModel)).one().username == "arubio"
