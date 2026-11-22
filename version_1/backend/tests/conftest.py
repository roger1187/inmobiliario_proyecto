from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Ajustes de prueba con una base SQLite temporal y sin leer el .env real."""
    return Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'test.db'}")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """Cliente HTTP con la aplicación completa (lifespan incluido)."""
    with TestClient(create_app(settings)) as test_client:
        yield test_client
