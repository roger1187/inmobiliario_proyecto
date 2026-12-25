from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.infrastructure.db.models import ClientFavoriteModel, ClientVisitModel
from app.main import create_app

CLIENTS = "/api/v1/projects/magna/clients"
PORTAL = "/api/v1/portal/magna/clients"
TYPOLOGY = "flat-1d"
ROOM = "social"
BODY = {
    "dni": "70000001",
    "nombre": "Ana",
    "apellido": "Prueba",
    "email": "Ana@Prueba.test",
    "celular": "999 999 999",
    "consentimiento": True,
    "distrito": "San Miguel",
    "edad": "25-34",
    "genero": "F",
    "familia": "si",
    "medio": "referido",
}


@pytest.fixture
def public_client(seeded_settings: Settings) -> Iterator[TestClient]:
    """Cliente HTTP sin sesión (un cliente del portal) sobre la misma base que el asesor."""
    with TestClient(create_app(seeded_settings)) as client:
        yield client


def register(public_client: TestClient, **changes: object) -> dict[str, object]:
    response = public_client.post(f"{CLIENTS}/register", json={**BODY, **changes})
    assert response.status_code == 201, response.text
    body: dict[str, object] = response.json()
    return body


def events(record: dict[str, object]) -> list[str]:
    activity = record["actividad"]
    assert isinstance(activity, list)
    return [event["tipo"] for event in activity]


def test_a_client_registers_and_gets_a_unique_link_code(public_client: TestClient) -> None:
    record = register(public_client)

    assert record["nombre"] == "Ana"
    assert record["email"] == "ana@prueba.test"  # se normaliza
    assert record["celular"] == "999999999"
    assert record["origen"] == "web"
    assert record["etapa"] == "nuevo"
    assert record["familia"] == "si"
    assert isinstance(record["token"], str) and len(record["token"]) >= 20
    assert events(record) == ["registro"]
    other = register(public_client, dni="70000002")
    assert other["token"] != record["token"]


def test_a_repeated_dni_gives_no_access_and_shows_no_data(public_client: TestClient) -> None:
    register(public_client)

    again = public_client.post(f"{CLIENTS}/register", json={**BODY, "nombre": "Intruso"})

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "client_already_registered"
    assert "token" not in again.text and "Ana" not in again.text


@pytest.mark.parametrize(
    "changes",
    [
        {"dni": "123"},
        {"nombre": " "},
        {"email": "no-es-correo"},
        {"celular": "12345"},
        {"consentimiento": False},
        {"edad": "viejo"},
    ],
)
def test_invalid_data_is_rejected(public_client: TestClient, changes: dict[str, object]) -> None:
    response = public_client.post(f"{CLIENTS}/register", json={**BODY, **changes})

    assert response.status_code == 422


def test_the_link_code_opens_only_its_own_client(public_client: TestClient) -> None:
    token = str(register(public_client)["token"])

    assert public_client.get(f"{PORTAL}/{token}").json()["dni"] == "70000001"
    assert public_client.get(f"{PORTAL}/{'x' * 24}").status_code == 404
    assert public_client.get(f"{PORTAL}/{token}x").status_code == 404


def test_what_the_client_does_is_saved(public_client: TestClient) -> None:
    token = str(register(public_client)["token"])
    link = f"{PORTAL}/{token}"

    visit = public_client.post(f"{link}/visits", json={"device": "mobile"})
    assert visit.status_code == 200
    assert (
        public_client.post(f"{link}/typology-views", json={"typology": TYPOLOGY}).status_code == 204
    )
    assert public_client.put(f"{link}/interests/{TYPOLOGY}").status_code == 204
    favorite = {"typology": TYPOLOGY, "room": ROOM, "option": "p:calida"}
    assert public_client.put(f"{link}/favorites", json=favorite).status_code == 204

    record = public_client.get(link).json()
    assert record["tipologias"] == {TYPOLOGY: True}
    assert record["favoritas"] == {TYPOLOGY: {ROOM: "p:calida"}}
    assert events(record) == [
        "registro",
        "visita",
        "tipologia-vista",
        "tipologia-interes",
        "favorita",
    ]

    assert public_client.delete(f"{link}/interests/{TYPOLOGY}").status_code == 204
    assert public_client.delete(f"{link}/favorites/{TYPOLOGY}/{ROOM}").status_code == 204
    cleared = public_client.get(link).json()
    assert cleared["tipologias"] == {} and cleared["favoritas"] == {}


def test_a_favorite_replaces_the_previous_one_of_that_room(public_client: TestClient) -> None:
    token = str(register(public_client)["token"])
    link = f"{PORTAL}/{token}/favorites"

    public_client.put(link, json={"typology": TYPOLOGY, "room": ROOM, "option": "p:calida"})
    public_client.put(link, json={"typology": TYPOLOGY, "room": ROOM, "option": "p:suave"})

    assert public_client.get(f"{PORTAL}/{token}").json()["favoritas"] == {
        TYPOLOGY: {ROOM: "p:suave"}
    }


@pytest.mark.parametrize(
    "favorite",
    [
        {"typology": "no-existe", "room": ROOM, "option": "p:calida"},
        {"typology": TYPOLOGY, "room": "no-existe", "option": "p:calida"},
        {"typology": TYPOLOGY, "room": ROOM, "option": "p:no-existe"},
        {"typology": TYPOLOGY, "room": ROOM, "option": "r:999999"},
        {"typology": TYPOLOGY, "room": ROOM, "option": "cualquier cosa"},
    ],
)
def test_a_favorite_must_point_to_something_that_exists(
    public_client: TestClient, favorite: dict[str, str]
) -> None:
    token = str(register(public_client)["token"])

    response = public_client.put(f"{PORTAL}/{token}/favorites", json=favorite)

    assert response.status_code == 422


def test_the_agent_panel_needs_a_session(public_client: TestClient) -> None:
    assert public_client.get(CLIENTS).status_code == 401
    assert public_client.get(f"{CLIENTS}/by-dni/70000001").status_code == 401
    assert public_client.post(CLIENTS, json=BODY).status_code == 401


def test_the_agent_registers_finds_by_dni_and_corrects(
    agent_client: TestClient,
) -> None:
    assert agent_client.get(f"{CLIENTS}/by-dni/70000001").status_code == 404

    created = agent_client.post(CLIENTS, json=BODY)
    assert created.status_code == 201
    assert created.json()["origen"] == "agente"
    assert agent_client.get(f"{CLIENTS}/by-dni/70000001").json()["nombre"] == "Ana"

    corrected = agent_client.post(CLIENTS, json={**BODY, "nombre": "Ana María"})
    assert corrected.status_code == 200
    assert corrected.json()["token"] == created.json()["token"]
    assert corrected.json()["nombre"] == "Ana María"
    assert [c["dni"] for c in agent_client.get(CLIENTS).json()] == ["70000001"]


def test_what_an_agent_does_as_the_client_does_not_count(
    agent_client: TestClient, db_session: Session
) -> None:
    token = agent_client.post(CLIENTS, json=BODY).json()["token"]
    link = f"{PORTAL}/{token}"

    agent_client.post(f"{link}/visits", json={})
    agent_client.post(f"{link}/typology-views", json={"typology": TYPOLOGY})
    agent_client.put(f"{link}/interests/{TYPOLOGY}")
    agent_client.put(
        f"{link}/favorites", json={"typology": TYPOLOGY, "room": ROOM, "option": "p:calida"}
    )

    record = agent_client.get(link).json()
    assert record["favoritas"] == {TYPOLOGY: {ROOM: "p:calida"}}  # se le muestra al cliente
    assert record["tipologias"] == {TYPOLOGY: True}
    assert events(record) == ["registro"]  # pero no cuenta como actividad suya
    with db_session.begin():
        visits = db_session.scalars(select(ClientVisitModel)).all()
        assert [v.agent_user_id is not None for v in visits] == [True]
        favorites = db_session.scalars(select(ClientFavoriteModel)).all()
        assert [f.agent_user_id is not None for f in favorites] == [True]
        assert db_session.scalar(select(func.count()).select_from(ClientVisitModel)) == 1


def test_an_unknown_project_is_not_found(public_client: TestClient) -> None:
    response = public_client.post("/api/v1/projects/otro/clients/register", json=BODY)

    assert response.status_code == 404
