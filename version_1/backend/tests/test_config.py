from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import SECRET_KEY_PLACEHOLDER, VERSION_DIR, AppEnv, Settings


def test_defaults_are_safe_for_development() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env is AppEnv.DEVELOPMENT
    assert settings.app_port == 8000


def test_cors_origins_are_split_by_comma(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")
    settings = Settings(_env_file=None)
    assert settings.cors_origins == ["http://a.test", "http://b.test"]


def test_relative_sqlite_path_is_resolved_against_version_dir() -> None:
    settings = Settings(_env_file=None, database_url="sqlite:///./data/portal.db")
    expected = (VERSION_DIR / "data" / "portal.db").resolve()
    assert Path(settings.database_url.removeprefix("sqlite:///")) == expected


def test_in_memory_sqlite_is_left_untouched() -> None:
    settings = Settings(_env_file=None, database_url="sqlite:///:memory:")
    assert settings.database_url == "sqlite:///:memory:"


def test_production_rejects_the_example_secret() -> None:
    with pytest.raises(ValidationError, match="APP_SECRET_KEY"):
        Settings(_env_file=None, app_env=AppEnv.PRODUCTION, app_secret_key=SECRET_KEY_PLACEHOLDER)


def test_production_accepts_a_long_secret() -> None:
    settings = Settings(_env_file=None, app_env=AppEnv.PRODUCTION, app_secret_key="x" * 40)
    assert settings.app_env is AppEnv.PRODUCTION
