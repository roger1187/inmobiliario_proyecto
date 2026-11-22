from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.infrastructure.db.engine import create_db_engine, is_database_reachable


def test_health_reports_ok_with_database(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["environment"] == "development"


def test_every_response_carries_a_request_id(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert len(response.headers["X-Request-ID"]) == 12


def test_unreachable_database_is_reported_as_false(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'missing' / 'x.db'}")
    assert is_database_reachable(engine) is False


def test_sqlite_connections_enable_foreign_keys_and_wal(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'data' / 'portal.db'}")
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
    engine.dispose()
