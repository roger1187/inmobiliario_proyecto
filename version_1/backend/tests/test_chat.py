from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any

import anthropic
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.audit_log_service import AuditLogService
from app.application.image_budget import BUDGET_MESSAGE, ImageBudget
from app.application.room_chat_service import FAILED_REPLY, RoomChatService
from app.config import FRONTEND_DIR, Settings
from app.core.render_jobs import build_request_interpreter
from app.domain.chat import Interpretation, RoomContext
from app.domain.enums import RenderStatus
from app.domain.errors import ImageGenerationError
from app.domain.renders import GeneratedImage
from app.infrastructure.ai.claude_request_interpreter import ClaudeRequestInterpreter, _parse
from app.infrastructure.ai.plain_request_interpreter import PlainRequestInterpreter
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.chat_repository import SqlChatRepository
from app.infrastructure.db.models import AuditLogModel, RenderModel
from app.infrastructure.db.render_repository import SqlRenderRepository
from app.infrastructure.images.fake_image_generator import FakeImageGenerator
from app.infrastructure.images.render_files import FileRenderFiles
from tests.scenes import prepare_rooms
from tests.test_renders import client_with, rooms_of
from tests.test_typologies_api import CODE, post_typology

REQUEST = "Una opción para una familia con un bebé"
PNG_MAGIC = b"\x89PNG"


def chat_url(room: str = "dormitorio-principal", typology: str = CODE) -> str:
    return f"/api/v1/typologies/{typology}/rooms/{room}/chat"


@pytest.fixture
def typology_client(prepared_client: TestClient) -> TestClient:
    """Cliente con la tipología demo ya creada y sus imágenes originales listas."""
    return prepared_client


def ask(client: TestClient, text: str = REQUEST, room: str = "dormitorio-principal") -> Any:
    return client.post(chat_url(room), json={"message": text})


def test_the_chat_requires_a_session(auth_client: TestClient) -> None:
    assert auth_client.get(chat_url()).status_code == 401
    assert auth_client.post(chat_url(), json={"message": REQUEST}).status_code == 401
    assert auth_client.post("/api/v1/renders/1/alternative").status_code == 401


def test_a_new_room_chat_is_empty(typology_client: TestClient) -> None:
    assert typology_client.get(chat_url()).json() == {"messages": []}


def test_a_request_answers_with_a_pending_image_that_is_ready_afterwards(
    typology_client: TestClient,
) -> None:
    response = ask(typology_client)

    assert response.status_code == 201
    first = response.json()["messages"]
    assert [m["role"] for m in first] == ["agent", "assistant"]
    assert first[0]["text"] == REQUEST
    assert first[1]["render"]["status"] == "pending"  # al responder, la imagen aún se genera

    (agent, assistant) = typology_client.get(chat_url()).json()["messages"]
    render = assistant["render"]
    assert render["status"] == "ready" and render["added"] is False
    # el título del respaldo son las primeras cinco palabras del pedido
    assert render["name"] == "Una opción para una familia"
    assert REQUEST in assistant["text"]
    image = typology_client.get("/" + render["img"])
    assert image.status_code == 200 and image.content.startswith(PNG_MAGIC)


def test_a_draft_is_not_an_option_until_it_is_added(typology_client: TestClient) -> None:
    ask(typology_client)
    render = typology_client.get(chat_url()).json()["messages"][1]["render"]
    assert len(rooms_of(typology_client)["dormitorio-principal"]["renders"]) == 1

    added = typology_client.post(f"/api/v1/renders/{render['id']}/alternative")

    assert added.status_code == 200 and added.json()["added"] is True
    options = rooms_of(typology_client)["dormitorio-principal"]["renders"]
    assert [o["name"] for o in options] == ["Referencial", render["name"]]
    assert options[1]["status"] == "ready" and options[1]["img"] == render["img"]
    history = typology_client.get(chat_url()).json()["messages"]
    assert history[1]["render"]["added"] is True


def test_an_image_can_only_be_added_once_and_unknown_ones_are_not_found(
    typology_client: TestClient,
) -> None:
    ask(typology_client)
    render_id = typology_client.get(chat_url()).json()["messages"][1]["render"]["id"]
    typology_client.post(f"/api/v1/renders/{render_id}/alternative")

    again = typology_client.post(f"/api/v1/renders/{render_id}/alternative")
    unknown = typology_client.post("/api/v1/renders/99999/alternative")

    assert again.status_code == 409 and again.json()["error"]["code"] == "render_not_addable"
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "render_not_found"


def test_the_original_image_cannot_be_added_again(typology_client: TestClient) -> None:
    base_id = rooms_of(typology_client)["dormitorio-principal"]["renders"][0]["id"]

    response = typology_client.post(f"/api/v1/renders/{base_id}/alternative")

    assert response.status_code == 409


def test_a_second_request_while_one_is_pending_is_rejected(
    typology_client: TestClient, db_session: Session
) -> None:
    repository = SqlChatRepository(db_session)
    with db_session.begin():
        context = repository.get_room_context(CODE, "dormitorio-principal")
        assert context is not None
        repository.add_request(context.room_id, 1, "pendiente")

    response = ask(typology_client)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "render_request_in_progress"


@pytest.mark.parametrize(
    ("text", "status", "code"),
    [
        ("ab", 422, "invalid_chat_message"),
        ("x" * 601, 422, "invalid_chat_message"),
        ("   ", 422, "invalid_chat_message"),
    ],
)
def test_invalid_requests_are_rejected(
    typology_client: TestClient, text: str, status: int, code: str
) -> None:
    response = ask(typology_client, text)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_unknown_rooms_and_rooms_without_a_type_are_not_found(typology_client: TestClient) -> None:
    assert ask(typology_client, room="no-existe").status_code == 404
    assert ask(typology_client, room="closet").status_code == 404  # el closet no tiene tipo
    assert typology_client.get(chat_url("no-existe")).status_code == 404


def test_a_room_without_an_original_image_cannot_be_used(agent_client: TestClient) -> None:
    response = agent_client.post(chat_url("dorm1", "flat-1d"), json={"message": REQUEST})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "base_render_missing"


def test_requests_and_additions_are_recorded_in_the_audit_log(
    typology_client: TestClient, db_session: Session
) -> None:
    ask(typology_client)
    render_id = typology_client.get(chat_url()).json()["messages"][1]["render"]["id"]
    typology_client.post(f"/api/v1/renders/{render_id}/alternative")

    entries = db_session.scalars(
        select(AuditLogModel).where(AuditLogModel.action.in_(["render_requested", "render_added"]))
    ).all()

    assert sorted(e.action for e in entries) == ["render_added", "render_requested"]
    assert all(e.user_id is not None and e.session_id is not None for e in entries)
    requested = next(e for e in entries if e.action == "render_requested")
    assert requested.detail_json == {"render_id": render_id, "characters": len(REQUEST)}


def test_the_daily_budget_stops_the_chat_images(
    admin_client: TestClient, seeded_settings: Settings
) -> None:
    with client_with(seeded_settings) as client:
        post_typology(client)
        prepare_rooms(client, CODE)
    with client_with(seeded_settings, image_daily_budget_usd=0.0) as client:
        ask(client)

        assistant = client.get(chat_url()).json()["messages"][1]

    assert assistant["render"]["status"] == "failed"
    assert assistant["render"]["error"] == BUDGET_MESSAGE
    assert assistant["text"] == FAILED_REPLY


class Recorder:
    """Generador que anota lo que recibe (o falla si se le pide)."""

    model_name = "recorder"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.prompt = ""
        self.reference = b""

    def generate(self, prompt: str, references: Sequence[bytes]) -> GeneratedImage:
        self.prompt, (self.reference,) = prompt, references
        if self.fail:
            raise ImageGenerationError("Gemini respondió con error 429: cuota")
        return FakeImageGenerator().generate(prompt, references)


class FixedInterpreter:
    def interpret(self, request: str, context: RoomContext) -> Interpretation:
        return Interpretation("Con bebé", "Agrega una cuna blanca junto a la cama.", "Listo.")


def make_chat_service(
    session: Session, settings: Settings, generator: Recorder, interpreter: Any = None
) -> RoomChatService:
    renders = SqlRenderRepository(session)
    return RoomChatService(
        SqlChatRepository(session),
        generator,
        FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        interpreter or FixedInterpreter(),
        ImageBudget(renders, cost_per_image_usd=0.05, daily_budget_usd=5.0),
        AuditLogService(SqlAuditLogRepository(session)),
    )


def test_the_new_image_starts_from_the_original_one_and_uses_the_enriched_prompt(
    typology_client: TestClient, db_session: Session, migrated_settings: Settings
) -> None:
    recorder = Recorder()
    service = make_chat_service(db_session, migrated_settings, recorder)
    with db_session.begin():
        render_id = service.send(CODE, "dormitorio-principal", REQUEST, user_id=1, session_id=1)
        service.generate_reply(render_id)

    assert recorder.reference.startswith(PNG_MAGIC)
    assert "Agrega una cuna blanca junto a la cama." in recorder.prompt
    assert (
        "«Dormitorio principal»" in recorder.prompt
        and "«Flat 1 dormitorio tipo B»" in recorder.prompt
    )
    assert REQUEST not in recorder.prompt  # el pedido llega ya interpretado
    saved = db_session.get_one(RenderModel, render_id)
    assert (saved.name, saved.status, saved.model) == ("Con bebé", "ready", "recorder")
    assert saved.prompt == recorder.prompt and saved.in_options is False


def test_a_repeated_name_in_the_same_room_becomes_option_1_then_option_2(
    typology_client: TestClient, db_session: Session, migrated_settings: Settings
) -> None:
    service = make_chat_service(db_session, migrated_settings, Recorder())
    names = []
    with db_session.begin():
        for _ in range(3):
            render_id = service.send(CODE, "dormitorio-principal", REQUEST, user_id=1, session_id=1)
            service.generate_reply(render_id)
            names.append(db_session.get_one(RenderModel, render_id).name)

    assert names == ["Con bebé", "Opción 1", "Opción 2"]


def test_a_failing_generator_leaves_the_request_as_failed_with_the_reason(
    typology_client: TestClient, db_session: Session, migrated_settings: Settings
) -> None:
    service = make_chat_service(db_session, migrated_settings, Recorder(fail=True))
    with db_session.begin():
        render_id = service.send(CODE, "dormitorio-principal", REQUEST, user_id=1, session_id=1)
        service.generate_reply(render_id)
        history = service.history(CODE, "dormitorio-principal")

    render = history[1].render
    assert render is not None and render.status is RenderStatus.FAILED
    assert render.error == "Gemini respondió con error 429: cuota"
    assert history[1].text == FAILED_REPLY


def test_generating_twice_does_nothing_the_second_time(
    typology_client: TestClient, db_session: Session, migrated_settings: Settings
) -> None:
    recorder = Recorder()
    service = make_chat_service(db_session, migrated_settings, recorder)
    with db_session.begin():
        render_id = service.send(CODE, "dormitorio-principal", REQUEST, user_id=1, session_id=1)
        service.generate_reply(render_id)
        recorder.prompt = ""
        service.generate_reply(render_id)

    assert recorder.prompt == ""


# --- intérpretes --------------------------------------------------------------------------

CONTEXT = RoomContext(
    1, "t", "Flat B", "dorm1", "Dormitorio", 3.0, 3.5, 10.5, "media/renders/x.jpg"
)


def test_the_plain_interpreter_uses_the_text_as_it_is() -> None:
    result = PlainRequestInterpreter().interpret(
        "home office con escritorio grande y buena luz natural", CONTEXT
    )

    assert result.instructions == "home office con escritorio grande y buena luz natural"
    assert result.title.startswith("Home office") and len(result.title) <= 40
    assert "«home office" in result.reply


def test_claude_json_is_parsed_even_with_text_around_it() -> None:
    answer = (
        'Claro:\n{"title": "Familia con bebé", "instructions": "Cuna blanca.", "reply": "Listo."}'
    )

    assert _parse(answer) == Interpretation("Familia con bebé", "Cuna blanca.", "Listo.")


@pytest.mark.parametrize(
    "answer",
    ["sin json", "[1, 2]", '{"title": "x"}', '{"title": "", "instructions": "a", "reply": "b"}'],
)
def test_an_invalid_claude_answer_is_rejected(answer: str) -> None:
    with pytest.raises(ValueError, match=r"JSON|faltan"):
        _parse(answer)


def claude_with(answer: Any = None, error: Exception | None = None) -> ClaudeRequestInterpreter:
    def create(**_kwargs: Any) -> Any:
        if error:
            raise error
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=answer)])

    interpreter = ClaudeRequestInterpreter("clave", "modelo", 100, PlainRequestInterpreter())
    interpreter._client = SimpleNamespace(messages=SimpleNamespace(create=create))  # type: ignore[assignment]
    return interpreter


def test_claude_enriches_the_request() -> None:
    answer = '{"title": "Con bebé", "instructions": "Cuna blanca.", "reply": "Agregué una cuna."}'

    result = claude_with(answer).interpret(REQUEST, CONTEXT)

    assert result == Interpretation("Con bebé", "Cuna blanca.", "Agregué una cuna.")


def test_if_claude_fails_the_text_is_used_as_it_is() -> None:
    failing = claude_with(error=anthropic.AnthropicError("sin saldo"))
    garbage = claude_with("esto no es json")

    assert failing.interpret(REQUEST, CONTEXT).instructions == REQUEST
    assert garbage.interpret(REQUEST, CONTEXT).instructions == REQUEST


def test_claude_is_used_only_when_there_is_an_api_key(settings: Settings) -> None:
    assert isinstance(build_request_interpreter(settings), PlainRequestInterpreter)
    with_key = settings.model_copy(update={"anthropic_api_key": SecretStr("clave")})
    assert isinstance(build_request_interpreter(with_key), ClaudeRequestInterpreter)
