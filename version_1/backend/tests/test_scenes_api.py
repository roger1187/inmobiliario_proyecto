from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import RenderStatus
from app.infrastructure.db.models import AuditLogModel, RenderModel
from tests.scenes import BRIEF, SQUARE, save_scene, scene_body, scene_url
from tests.test_renders import rooms_of
from tests.test_typologies_api import CODE, post_typology

SCENES_URL = f"/api/v1/typologies/{CODE}/scenes"
# Contorno en L: la esquina superior derecha (x > 0.5, y < 0.5) queda fuera.
L_SHAPE = [
    {"x": 0.1, "y": 0.1},
    {"x": 0.5, "y": 0.1},
    {"x": 0.5, "y": 0.5},
    {"x": 0.9, "y": 0.5},
    {"x": 0.9, "y": 0.9},
    {"x": 0.1, "y": 0.9},
]


@pytest.fixture
def typology_admin(admin_client: TestClient) -> TestClient:
    """Administrador con la tipología demo creada (sin ambientes preparados)."""
    assert post_typology(admin_client).status_code == 201
    return admin_client


def error_code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def test_the_scenes_need_a_session(auth_client: TestClient) -> None:
    assert auth_client.get(SCENES_URL).status_code == 401
    assert (
        auth_client.put(scene_url(CODE, "dormitorio-principal"), json=scene_body()).status_code
        == 401
    )


def test_only_an_admin_can_save_a_scene(agent_client: TestClient) -> None:
    post_typology(agent_client)

    response = save_scene(agent_client, CODE, "dormitorio-principal")

    assert response.status_code == 403
    assert error_code(response) == "not_authorized"


def test_a_draft_is_saved_without_generating_an_image(typology_admin: TestClient) -> None:
    response = save_scene(typology_admin, CODE, "dormitorio-principal", generate=False)

    assert response.status_code == 200
    assert response.json()["render_id"] is None
    assert response.json()["scene"]["status"] == "draft"
    assert "renders" not in rooms_of(typology_admin)["dormitorio-principal"]
    scenes = typology_admin.get(SCENES_URL).json()["scenes"]
    assert list(scenes) == ["dormitorio-principal"]
    assert scenes["dormitorio-principal"]["outline"] == SQUARE
    assert scenes["dormitorio-principal"]["brief"] == BRIEF
    assert scenes["dormitorio-principal"]["validated_at"] is None


def test_validating_a_scene_generates_the_referencial_image(typology_admin: TestClient) -> None:
    response = save_scene(typology_admin, CODE, "dormitorio-principal")

    body = response.json()
    assert response.status_code == 200
    assert body["scene"]["status"] == "validated"
    assert body["scene"]["validated_at"] is not None
    (render,) = rooms_of(typology_admin)["dormitorio-principal"]["renders"]
    assert render["id"] == body["render_id"]
    assert render["status"] == "ready"
    assert render["name"] == "Referencial"


def test_a_draft_may_leave_the_brief_empty_but_a_validation_may_not(
    typology_admin: TestClient,
) -> None:
    empty = dict.fromkeys(BRIEF, "")

    draft = save_scene(typology_admin, CODE, "dormitorio-principal", generate=False, brief=empty)
    validated = save_scene(typology_admin, CODE, "dormitorio-principal", brief=empty)

    assert draft.status_code == 200
    assert validated.status_code == 422
    assert "cámara, pared izquierda, pared derecha, fondo" in validated.json()["error"]["message"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"outline": SQUARE[:2]}, "entre 3 y 24 esquinas"),
        ({"outline": [*SQUARE[:3], {"x": 1.2, "y": 0.9}]}, "dentro del plano"),
        (
            {"outline": [{"x": 0.1, "y": 0.1}, {"x": 0.11, "y": 0.1}, {"x": 0.1, "y": 0.11}]},
            "demasiado pequeño",
        ),
        ({"camera": {"x": 0.5, "y": 0.8, "angle": 360}}, "entre 0 y 360"),
        ({"camera": {"x": 0.95, "y": 0.5, "angle": 0}}, "dentro del contorno"),
        (
            {"outline": L_SHAPE, "camera": {"x": 0.8, "y": 0.3, "angle": 0}},
            "dentro del contorno",
        ),
        ({"brief": BRIEF | {"camera": "x" * 601}}, "hasta 600 caracteres"),
    ],
)
def test_an_invalid_scene_is_rejected_with_a_clear_message(
    typology_admin: TestClient, changes: dict[str, Any], message: str
) -> None:
    response = save_scene(typology_admin, CODE, "dormitorio-principal", **changes)

    assert response.status_code == 422
    assert error_code(response) == "invalid_scene_input"
    assert message in response.json()["error"]["message"]
    assert typology_admin.get(SCENES_URL).json()["scenes"] == {}


def test_a_camera_inside_an_l_shaped_room_is_accepted(typology_admin: TestClient) -> None:
    response = save_scene(
        typology_admin,
        CODE,
        "dormitorio-principal",
        outline=L_SHAPE,
        camera={"x": 0.8, "y": 0.7, "angle": 315},
    )

    assert response.status_code == 200


@pytest.mark.parametrize("room", ["no-existe", "closet"])  # el closet no tiene tipo
def test_an_unknown_or_non_visual_room_is_not_found(typology_admin: TestClient, room: str) -> None:
    response = save_scene(typology_admin, CODE, room)

    assert response.status_code == 404


def test_regenerating_replaces_the_referencial_and_marks_the_other_options_as_outdated(
    prepared_client: TestClient,
) -> None:
    chat = f"/api/v1/typologies/{CODE}/rooms/dormitorio-principal/chat"
    reply = prepared_client.post(chat, json={"message": "Una opción con escritorio"}).json()
    option_id = reply["messages"][1]["render"]["id"]
    prepared_client.post(f"/api/v1/renders/{option_id}/alternative")
    before = rooms_of(prepared_client)["dormitorio-principal"]["renders"]

    response = save_scene(prepared_client, CODE, "dormitorio-principal")

    base, option = rooms_of(prepared_client)["dormitorio-principal"]["renders"]
    assert response.json()["render_id"] == base["id"] == before[0]["id"]
    assert base["status"] == "ready" and base["img"] != before[0]["img"]
    assert "outdated" not in base
    assert option["id"] == option_id and option["outdated"] is True


def test_the_referencial_cannot_be_regenerated_while_it_is_being_generated(
    prepared_client: TestClient, db_session: Session
) -> None:
    base_id = rooms_of(prepared_client)["dormitorio-principal"]["renders"][0]["id"]
    with db_session.begin():
        db_session.get_one(RenderModel, base_id).status = RenderStatus.PENDING.value

    response = save_scene(prepared_client, CODE, "dormitorio-principal")

    assert response.status_code == 409
    assert error_code(response) == "render_request_in_progress"


def test_the_chat_prompt_includes_the_validated_brief(
    prepared_client: TestClient, db_session: Session
) -> None:
    chat = f"/api/v1/typologies/{CODE}/rooms/dormitorio-principal/chat"
    reply = prepared_client.post(chat, json={"message": "Una opción con escritorio"}).json()

    prompt = db_session.get_one(RenderModel, reply["messages"][1]["render"]["id"]).prompt or ""

    assert "- Pared derecha: Sofá gris contra la pared." in prompt
    assert "- No hay balcón." in prompt


def test_saving_a_scene_is_recorded_in_the_audit_log(
    typology_admin: TestClient, db_session: Session
) -> None:
    save_scene(typology_admin, CODE, "dormitorio-principal", generate=False)
    render_id = save_scene(typology_admin, CODE, "dormitorio-principal").json()["render_id"]

    entries = db_session.scalars(
        select(AuditLogModel).where(AuditLogModel.action == "room_scene_saved")
    ).all()

    assert [e.entity_id for e in entries] == [f"{CODE}/dormitorio-principal"] * 2
    assert [e.detail_json for e in entries] == [
        {"validated": False, "render_id": None},
        {"validated": True, "render_id": render_id},
    ]
