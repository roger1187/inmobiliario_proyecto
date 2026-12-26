from typing import Any

from fastapi.testclient import TestClient

USERS = "/api/v1/users"
PASSWORD = "una-clave-larga-123"
NEW_USER: dict[str, Any] = {
    "username": "ana.perez",
    "first_name": "Ana",
    "last_name": "Pérez",
    "dni": "45678912",
    "email": "ana@example.com",
    "phone": "987654321",
    "profile": "agent",
    "project_slug": "magna",
    "password": PASSWORD,
}


def test_only_an_admin_can_use_the_user_management_routes(
    agent_client: TestClient, auth_client: TestClient
) -> None:
    assert agent_client.get(USERS).status_code == 403
    assert agent_client.post(USERS, json=NEW_USER).status_code == 403
    assert agent_client.put(f"{USERS}/1", json=NEW_USER).status_code == 403
    auth_client.post("/api/v1/auth/logout")
    assert auth_client.get(USERS).status_code == 401


def test_the_admin_registers_lists_and_edits_a_worker(admin_client: TestClient) -> None:
    created = admin_client.post(USERS, json=NEW_USER)

    assert created.status_code == 201
    body = created.json()
    assert body["notification"] == "not_configured"  # sin SMTP no se dice que se envió
    worker = body["user"]
    assert (worker["username"], worker["dni"], worker["profile"], worker["project_slug"]) == (
        "ana.perez",
        "45678912",
        "agent",
        "magna",
    )
    assert PASSWORD not in created.text
    assert "password" not in worker

    listed = admin_client.get(USERS).json()
    assert {u["username"] for u in listed} == {"rcaceres", "ana.perez"}

    edit = {**NEW_USER, "first_name": "Ana María", "password": None}
    edit.pop("username")
    updated = admin_client.put(f"{USERS}/{worker['id']}", json=edit)
    assert updated.status_code == 200
    assert updated.json()["user"]["display_name"] == "Ana María Pérez"
    assert updated.json()["user"]["username"] == "ana.perez"  # el usuario no cambia


def test_the_new_worker_can_log_in_and_is_not_an_admin(
    admin_client: TestClient, auth_client: TestClient
) -> None:
    admin_client.post(USERS, json=NEW_USER)
    admin_client.post("/api/v1/auth/logout")

    login = admin_client.post(
        "/api/v1/auth/login", json={"username": "ana.perez", "password": PASSWORD}
    )

    assert login.status_code == 200
    assert login.json()["is_admin"] is False
    assert admin_client.get(USERS).status_code == 403


def test_errors_are_clear_and_use_the_right_status(admin_client: TestClient) -> None:
    assert admin_client.post(USERS, json=NEW_USER).status_code == 201

    repeated_dni = admin_client.post(USERS, json={**NEW_USER, "username": "otra.ana"})
    assert (repeated_dni.status_code, repeated_dni.json()["error"]["code"]) == (
        409,
        "dni_already_registered",
    )
    repeated_user = admin_client.post(USERS, json={**NEW_USER, "dni": "11111111"})
    assert repeated_user.status_code == 409
    second_admin = admin_client.post(
        USERS,
        json={**NEW_USER, "username": "otro.jefe", "dni": "22222222", "profile": "admin"},
    )
    assert (second_admin.status_code, second_admin.json()["error"]["code"]) == (
        409,
        "admin_already_exists",
    )
    bad_dni = admin_client.post(USERS, json={**NEW_USER, "username": "x.yz", "dni": "12"})
    assert (bad_dni.status_code, bad_dni.json()["error"]["code"]) == (422, "invalid_user_input")
    weak = admin_client.post(
        USERS, json={**NEW_USER, "username": "x.yz", "dni": "33333333", "password": "corta"}
    )
    assert (weak.status_code, weak.json()["error"]["code"]) == (422, "weak_password")
    bad_profile = admin_client.post(USERS, json={**NEW_USER, "profile": "dios"})
    assert bad_profile.status_code == 422
    assert admin_client.put(f"{USERS}/9999", json={**NEW_USER}).status_code == 404


def test_the_only_admin_cannot_be_demoted_or_deactivated(admin_client: TestClient) -> None:
    me = admin_client.get("/api/v1/auth/me").json()["id"]
    body = {
        "first_name": "Roger",
        "last_name": "Cáceres",
        "dni": "12345678",
        "email": "roger@example.com",
        "phone": "987654321",
        "profile": "agent",
        "project_slug": "magna",
    }

    demoted = admin_client.put(f"{USERS}/{me}", json=body)

    assert (demoted.status_code, demoted.json()["error"]["code"]) == (409, "last_admin_protected")


def test_the_admin_deactivates_a_worker_and_the_list_shows_the_date(
    admin_client: TestClient,
) -> None:
    created = admin_client.post(USERS, json=NEW_USER).json()["user"]

    gone = admin_client.delete(f"{USERS}/{created['id']}")

    assert gone.status_code == 200
    assert (gone.json()["is_active"], gone.json()["deactivated_at"] is not None) == (False, True)
    listed = {u["username"]: u for u in admin_client.get(USERS).json()}
    assert listed["ana.perez"]["deactivated_at"] is not None
    me = admin_client.get("/api/v1/auth/me").json()["id"]
    assert admin_client.delete(f"{USERS}/{me}").status_code == 409
    assert admin_client.delete(f"{USERS}/9999").status_code == 404


def test_the_list_shows_last_login_and_last_activity(admin_client: TestClient) -> None:
    admin_client.get("/api/v1/auth/me")  # actividad en el portal
    created = admin_client.post(USERS, json=NEW_USER).json()["user"]

    listed = {u["username"]: u for u in admin_client.get(USERS).json()}

    assert created["last_login_at"] is None  # nunca ha ingresado
    assert listed["ana.perez"]["last_activity_at"] is None
    admin = next(u for u in listed.values() if u["profile"] == "admin")
    assert admin["last_login_at"] is not None
    assert admin["last_activity_at"] is not None


def test_a_worker_needs_a_phone_and_separate_names(admin_client: TestClient) -> None:
    for missing in ("phone", "first_name", "last_name"):
        body = {k: v for k, v in NEW_USER.items() if k != missing}
        assert admin_client.post(USERS, json=body).status_code == 422
