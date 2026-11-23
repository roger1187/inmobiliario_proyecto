from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.application.user_service import UserService
from app.config import Settings
from app.infrastructure.db.models import AuditLogModel, UserModel, UserSessionModel
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from app.main import create_app

COOKIE = "portal_session"
CREDENTIALS = {"username": "rcaceres", "password": "123456"}


@pytest.fixture
def auth_client(seeded_settings: Settings, db_session: Session) -> Iterator[TestClient]:
    """Cliente sobre una base con el catálogo y el agente ``rcaceres`` (clave provisional)."""
    with db_session.begin():
        UserService(SqlUserRepository(db_session), Argon2PasswordHasher()).create_agent(
            "rcaceres",
            "123456",
            "Roger Caceres",
            "dkasa",
            email="rogercaceres1119@gmail.com",
            phone="941380199",
            enforce_password_policy=False,
        )
    with TestClient(create_app(seeded_settings)) as client:
        yield client


def test_login_returns_the_user_and_sets_an_httponly_cookie(auth_client: TestClient) -> None:
    response = auth_client.post("/api/v1/auth/login", json=CREDENTIALS)

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "id": body["id"],
        "username": "rcaceres",
        "display_name": "Roger Caceres",
        "role": "real_estate_agent",
        "agency": "dkasa",
    }
    cookie = response.headers["set-cookie"].lower()
    assert f"{COOKIE}=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "password" not in response.text.lower()


def test_me_works_with_the_cookie_and_logout_ends_the_session(auth_client: TestClient) -> None:
    auth_client.post("/api/v1/auth/login", json=CREDENTIALS)

    assert auth_client.get("/api/v1/auth/me").json()["username"] == "rcaceres"

    assert auth_client.post("/api/v1/auth/logout").status_code == 204
    after = auth_client.get("/api/v1/auth/me")
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "not_authenticated"


def test_wrong_password_and_unknown_user_get_the_same_generic_401(auth_client: TestClient) -> None:
    wrong_password = auth_client.post(
        "/api/v1/auth/login", json={"username": "rcaceres", "password": "incorrecta"}
    )
    unknown_user = auth_client.post(
        "/api/v1/auth/login", json={"username": "nadie", "password": "123456"}
    )

    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()
    assert wrong_password.json()["error"]["code"] == "invalid_credentials"
    assert COOKIE not in wrong_password.headers.get("set-cookie", "")


def test_username_is_case_insensitive(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/api/v1/auth/login", json={"username": "  RCaceres ", "password": "123456"}
    )

    assert response.status_code == 200


def test_me_without_a_session_is_401(auth_client: TestClient) -> None:
    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_a_forged_cookie_is_rejected(auth_client: TestClient) -> None:
    auth_client.cookies.set(COOKIE, "token-inventado")

    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_the_database_keeps_the_session_and_the_audit_trail(
    auth_client: TestClient, db_session: Session
) -> None:
    auth_client.post("/api/v1/auth/login", json={"username": "rcaceres", "password": "mala"})
    login = auth_client.post("/api/v1/auth/login", json=CREDENTIALS)
    token = login.cookies[COOKIE]
    auth_client.post("/api/v1/auth/logout")

    session = db_session.scalars(select(UserSessionModel)).one()
    assert session.token_hash != token  # solo el hash del token
    assert len(session.token_hash) == 64
    assert session.revoked_at is not None
    user = db_session.scalars(select(UserModel)).one()
    assert user.last_login_at is not None
    assert user.password_hash.startswith("$argon2id$")
    assert (user.email, user.phone) == ("rogercaceres1119@gmail.com", "941380199")

    audit = db_session.scalars(select(AuditLogModel).order_by(AuditLogModel.id)).all()
    assert [(a.action, a.user_id, a.session_id) for a in audit] == [
        ("login_failed", None, None),
        ("login", user.id, session.id),
        ("logout", user.id, session.id),
    ]
    stored = db_session.execute(text("SELECT group_concat(detail_json) FROM audit_log")).scalar()
    assert "rcaceres" not in str(stored)
    assert "mala" not in str(stored)


def test_a_deactivated_user_cannot_log_in(auth_client: TestClient, db_session: Session) -> None:
    with db_session.begin():
        db_session.scalars(select(UserModel)).one().is_active = False

    assert auth_client.post("/api/v1/auth/login", json=CREDENTIALS).status_code == 401
