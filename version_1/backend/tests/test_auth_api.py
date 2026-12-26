from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.db.models import AuditLogModel, UserModel, UserSessionModel
from tests.conftest import CREDENTIALS

COOKIE = "portal_session"


def test_login_returns_the_user_and_sets_an_httponly_cookie(auth_client: TestClient) -> None:
    response = auth_client.post("/api/v1/auth/login", json=CREDENTIALS)

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "id": body["id"],
        "username": "rcaceres",
        "display_name": "Roger Caceres",
        "roles": ["real_estate_agent"],
        "is_admin": False,
        "agency": "dkasa",
        "idle_timeout_minutes": 30,
    }
    cookie = response.headers["set-cookie"].lower()
    assert f"{COOKIE}=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age" not in cookie  # no hay tope: la vence el servidor por inactividad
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
    details = db_session.scalars(select(AuditLogModel.detail_json))
    stored = " ".join(str(detail) for detail in details)
    assert "rcaceres" not in str(stored)
    assert "mala" not in str(stored)


def test_a_deactivated_user_cannot_log_in(auth_client: TestClient, db_session: Session) -> None:
    with db_session.begin():
        db_session.scalars(select(UserModel)).one().is_active = False

    assert auth_client.post("/api/v1/auth/login", json=CREDENTIALS).status_code == 401


def test_an_idle_session_is_rejected_and_activity_renews_it(
    auth_client: TestClient, db_session: Session
) -> None:
    auth_client.post("/api/v1/auth/login", json=CREDENTIALS)
    with db_session.begin():
        row = db_session.scalars(select(UserSessionModel)).one()
        row.expires_at = datetime.now(UTC) + timedelta(minutes=1)

    assert auth_client.get("/api/v1/auth/me").status_code == 200  # la actividad la renueva

    with db_session.begin():
        row = db_session.scalars(select(UserSessionModel)).one()
        assert row.expires_at.replace(tzinfo=UTC) > datetime.now(UTC) + timedelta(minutes=20)
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)  # pasó el tiempo sin actividad

    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_a_user_changes_their_own_password(agent_client: TestClient) -> None:
    path = "/api/v1/auth/password"
    fresh = "otra-clave-larga-456"
    wrong = agent_client.post(path, json={"current_password": "mala", "new_password": fresh})
    assert (wrong.status_code, wrong.json()["error"]["code"]) == (422, "wrong_current_password")
    weak = agent_client.post(path, json={"current_password": "123456", "new_password": "corta"})
    assert (weak.status_code, weak.json()["error"]["code"]) == (422, "weak_password")

    done = agent_client.post(path, json={"current_password": "123456", "new_password": fresh})

    assert done.status_code == 204
    agent_client.post("/api/v1/auth/logout")
    old = agent_client.post("/api/v1/auth/login", json=CREDENTIALS)
    new = agent_client.post("/api/v1/auth/login", json={"username": "rcaceres", "password": fresh})
    assert (old.status_code, new.status_code) == (401, 200)


def test_changing_the_password_requires_a_session(client: TestClient) -> None:
    body = {"current_password": "x", "new_password": "otra-clave-larga-456"}
    assert client.post("/api/v1/auth/password", json=body).status_code == 401
