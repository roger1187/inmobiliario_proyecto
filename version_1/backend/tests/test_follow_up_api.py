import pytest
from fastapi.testclient import TestClient

CLIENTS = "/api/v1/projects/magna/clients"
BODY = {
    "dni": "70000001",
    "nombre": "Ana",
    "apellido": "Prueba",
    "email": "ana@prueba.test",
    "celular": "999999999",
    "consentimiento": True,
}


def new_client(agent_client: TestClient) -> str:
    record = agent_client.post(CLIENTS, json=BODY).json()
    return f"{CLIENTS}/{record['id']}"


def test_the_follow_up_needs_a_session(agent_client: TestClient) -> None:
    url = new_client(agent_client)
    agent_client.post("/api/v1/auth/logout")

    assert agent_client.get(f"{url}/follow-up").status_code == 401
    assert agent_client.post(f"{url}/notes", json={"texto": "x"}).status_code == 401


def test_a_new_client_has_no_follow_up(agent_client: TestClient) -> None:
    url = new_client(agent_client)

    assert agent_client.get(f"{url}/follow-up").json() == {
        "contactos": [],
        "notas": [],
        "etapas": [],
        "tareas": [],
        "visitas": [],
    }


def test_notes_are_saved_with_their_author_newest_first(agent_client: TestClient) -> None:
    url = new_client(agent_client)

    first = agent_client.post(f"{url}/notes", json={"texto": "  Prefiere piso alto  "})
    agent_client.post(f"{url}/notes", json={"texto": "Pide financiamiento"})

    assert first.status_code == 201
    assert first.json()["texto"] == "Prefiere piso alto"
    assert first.json()["autor"] == "Roger Caceres"
    notes = agent_client.get(f"{url}/follow-up").json()["notas"]
    assert [n["texto"] for n in notes] == ["Pide financiamiento", "Prefiere piso alto"]


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001])
def test_an_empty_or_huge_note_is_rejected(agent_client: TestClient, text: str) -> None:
    url = new_client(agent_client)

    assert agent_client.post(f"{url}/notes", json={"texto": text}).status_code == 422


def test_a_contact_is_saved(agent_client: TestClient) -> None:
    url = new_client(agent_client)

    response = agent_client.post(
        f"{url}/contacts",
        json={"canal": "whatsapp", "resultado": "respondio", "resumen": "Quiere visitar"},
    )

    assert response.status_code == 201
    assert response.json()["direccion"] == "saliente"
    saved = agent_client.get(f"{url}/follow-up").json()["contactos"]
    assert [(c["canal"], c["resultado"]) for c in saved] == [("whatsapp", "respondio")]


@pytest.mark.parametrize(
    "changes", [{"canal": "paloma"}, {"direccion": "x"}, {"resultado": "quizas"}]
)
def test_a_contact_with_unknown_values_is_rejected(
    agent_client: TestClient, changes: dict[str, str]
) -> None:
    url = new_client(agent_client)

    response = agent_client.post(f"{url}/contacts", json={"canal": "llamada", **changes})

    assert response.status_code == 422


def test_the_stage_changes_and_the_change_is_kept(agent_client: TestClient) -> None:
    url = new_client(agent_client)

    response = agent_client.put(f"{url}/stage", json={"etapa": "contactado", "motivo": "Llamada"})

    assert response.status_code == 200
    assert (response.json()["desde"], response.json()["hasta"]) == ("nuevo", "contactado")
    assert agent_client.get(CLIENTS).json()[0]["etapa"] == "contactado"
    assert len(agent_client.get(f"{url}/follow-up").json()["etapas"]) == 1


@pytest.mark.parametrize("stage", ["nuevo", "volando"])
def test_the_stage_must_exist_and_be_different(agent_client: TestClient, stage: str) -> None:
    url = new_client(agent_client)

    assert agent_client.put(f"{url}/stage", json={"etapa": stage}).status_code == 422


def test_an_unknown_client_is_not_found(agent_client: TestClient) -> None:
    assert agent_client.get(f"{CLIENTS}/9999/follow-up").status_code == 404
    assert agent_client.post(f"{CLIENTS}/9999/notes", json={"texto": "x"}).status_code == 404


def test_the_board_overview_counts_follow_up_per_client(agent_client: TestClient) -> None:
    url = new_client(agent_client)
    agent_client.post(f"{url}/contacts", json={"canal": "llamada"})
    agent_client.post(f"{url}/notes", json={"texto": "Nota"})

    overview = agent_client.get(f"{CLIENTS.removesuffix('/clients')}/follow-up").json()

    assert [(c["contactos"], c["notas"]) for c in overview["clientes"]] == [(1, 1)]
    assert overview["clientes"][0]["ultimoContacto"] is not None
    assert overview["tareas"] == [] and overview["visitas"] == []


def test_tasks_are_created_and_completed(agent_client: TestClient) -> None:
    url = new_client(agent_client)
    base = CLIENTS.removesuffix("/clients")

    task = agent_client.post(
        f"{url}/tasks", json={"titulo": "Llamar a Ana", "vence": "2030-01-01T15:00:00Z"}
    )

    assert task.status_code == 201
    pending = agent_client.get(f"{base}/follow-up").json()["tareas"]
    assert [t["titulo"] for t in pending] == ["Llamar a Ana"]
    done = agent_client.put(f"{base}/tasks/{task.json()['id']}/done")
    assert done.json()["hecha"] is not None
    assert agent_client.get(f"{base}/follow-up").json()["tareas"] == []
    assert agent_client.put(f"{base}/tasks/9999/done").status_code == 404
    assert (
        agent_client.post(f"{url}/tasks", json={"titulo": " ", "vence": "2030-01-01T15:00:00Z"})
    ).status_code == 422


def test_a_sales_room_visit_is_scheduled_and_updated(agent_client: TestClient) -> None:
    url = new_client(agent_client)
    base = CLIENTS.removesuffix("/clients")

    visit = agent_client.post(f"{url}/room-visits", json={"fecha": "2030-01-05T16:00:00Z"})

    assert visit.status_code == 201
    assert visit.json()["estado"] == "agendada"
    target = f"{base}/room-visits/{visit.json()['id']}"
    updated = agent_client.put(target, json={"estado": "asistio"})
    assert updated.json()["estado"] == "asistio"
    assert agent_client.get(f"{url}/follow-up").json()["visitas"][0]["estado"] == "asistio"
    bad = agent_client.put(target, json={"estado": "nunca"})
    assert bad.status_code == 422
