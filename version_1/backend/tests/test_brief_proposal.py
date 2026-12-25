"""Pruebas de la ficha que propone Claude a partir de la planta marcada."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import anthropic
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.application.brief_proposal import plan_direction, proposal_prompt
from app.application.room_scene_service import MAX_BRIEF_FIELD_LENGTH
from app.config import Settings
from app.core.dependencies import get_brief_proposer
from app.domain.catalog import Plan
from app.domain.errors import BriefProposalFailed
from app.domain.scenes import Camera, Point, RoomBrief, SceneRoom
from app.infrastructure.ai.claude_brief_proposer import BriefOutput, ClaudeBriefProposer
from app.infrastructure.ai.unconfigured_brief_proposer import UnconfiguredBriefProposer
from tests.scenes import BRIEF, CAMERA, SQUARE, scene_url
from tests.test_scenes_api import error_code
from tests.test_typologies_api import CODE, post_typology

PNG_MAGIC = b"\x89PNG"
ROOM = SceneRoom(
    1, "Flat 3 dormitorios", "Sala-comedor", 3.2, 6.5, 20.8, Plan("P", "x.png", (0, 0, 1, 1))
)


def proposal_url(room: str = "sala-comedor") -> str:
    return f"{scene_url(CODE, room)}/brief-proposal"


def geometry(**changes: Any) -> dict[str, Any]:
    return {"outline": SQUARE, "camera": CAMERA} | changes


@dataclass
class StubProposer:
    """Proponente de prueba: guarda lo que recibe y devuelve una ficha fija."""

    brief: RoomBrief = field(default_factory=lambda: RoomBrief(**BRIEF))
    error: Exception | None = None
    calls: list[tuple[str, list[bytes]]] = field(default_factory=list)

    def propose(self, prompt: str, images: Sequence[bytes]) -> RoomBrief:
        self.calls.append((prompt, list(images)))
        if self.error:
            raise self.error
        return self.brief


@pytest.fixture
def stub() -> StubProposer:
    return StubProposer()


@pytest.fixture
def proposer_admin(admin_client: TestClient, stub: StubProposer) -> Iterator[TestClient]:
    """Administrador con la tipología demo y un Claude de prueba."""
    assert post_typology(admin_client).status_code == 201
    admin_client.app.dependency_overrides[get_brief_proposer] = lambda: stub  # type: ignore[attr-defined]
    yield admin_client
    admin_client.app.dependency_overrides.clear()  # type: ignore[attr-defined]


# --- Orientación de la cámara ------------------------------------------------------------


@pytest.mark.parametrize(
    ("angle", "expected"),
    [
        (0, "hacia arriba del plano"),
        (90, "hacia la derecha del plano"),
        (180, "hacia abajo del plano"),
        (270, "hacia la izquierda del plano"),
        (-90, "hacia la izquierda del plano"),
        (359, "hacia arriba del plano"),
        (45, "hacia arriba a la derecha del plano"),
        (21, "hacia arriba del plano"),
    ],
)
def test_an_angle_is_named_by_its_closest_plan_direction(angle: float, expected: str) -> None:
    assert plan_direction(angle) == expected


def test_the_prompt_says_which_side_of_the_plan_each_side_of_the_photo_shows() -> None:
    looking_down = proposal_prompt(ROOM, Camera(Point(0.5, 0.5), 180), MAX_BRIEF_FIELD_LENGTH)

    assert "«Sala-comedor»" in looking_down
    assert "La cámara mira hacia abajo del plano." in looking_down
    assert "IZQUIERDO de la foto muestra lo que está hacia la derecha del plano" in looking_down
    assert "DERECHO de la foto muestra lo que está hacia la izquierda del plano" in looking_down
    assert f"hasta {MAX_BRIEF_FIELD_LENGTH} caracteres" in looking_down


# --- Ruta ---------------------------------------------------------------------------------


def test_proposing_a_brief_needs_a_session(auth_client: TestClient) -> None:
    assert auth_client.post(proposal_url(), json=geometry()).status_code == 401


def test_only_an_admin_can_ask_for_a_brief(agent_client: TestClient) -> None:
    post_typology(agent_client)

    response = agent_client.post(proposal_url(), json=geometry())

    assert response.status_code == 403


def test_without_an_anthropic_key_the_admin_is_told_to_write_it_by_hand(
    admin_client: TestClient,
) -> None:
    post_typology(admin_client)

    response = admin_client.post(proposal_url(), json=geometry())

    assert response.status_code == 503
    assert error_code(response) == "brief_proposal_unavailable"
    assert "ANTHROPIC_API_KEY" in response.json()["error"]["message"]


def test_claude_receives_the_marked_plan_and_its_brief_is_returned(
    proposer_admin: TestClient, stub: StubProposer
) -> None:
    response = proposer_admin.post(proposal_url(), json=geometry())

    assert response.status_code == 200
    assert response.json() == {"brief": BRIEF}
    ((prompt, images),) = stub.calls
    assert "«Sala-comedor»" in prompt
    assert len(images) == 2
    assert all(image.startswith(PNG_MAGIC) for image in images)


def test_the_proposal_is_not_saved(proposer_admin: TestClient) -> None:
    proposer_admin.post(proposal_url(), json=geometry())

    scenes = proposer_admin.get(f"/api/v1/typologies/{CODE}/scenes").json()["scenes"]
    assert scenes == {}


def test_each_part_of_the_proposal_is_trimmed(
    proposer_admin: TestClient, stub: StubProposer
) -> None:
    stub.brief = RoomBrief(**(BRIEF | {"background": "  " + "x" * 900}))

    background = proposer_admin.post(proposal_url(), json=geometry()).json()["brief"]["background"]

    assert background == "x" * MAX_BRIEF_FIELD_LENGTH


def test_an_invalid_camera_is_rejected_before_asking_claude(
    proposer_admin: TestClient, stub: StubProposer
) -> None:
    response = proposer_admin.post(
        proposal_url(), json=geometry(camera={"x": 0.95, "y": 0.95, "angle": 0})
    )

    assert response.status_code == 422
    assert error_code(response) == "invalid_scene_input"
    assert stub.calls == []


def test_an_unknown_room_is_not_found(proposer_admin: TestClient) -> None:
    assert proposer_admin.post(proposal_url("cochera"), json=geometry()).status_code == 404


def test_a_claude_failure_is_reported(proposer_admin: TestClient, stub: StubProposer) -> None:
    stub.error = BriefProposalFailed()

    response = proposer_admin.post(proposal_url(), json=geometry())

    assert response.status_code == 502
    assert error_code(response) == "brief_proposal_failed"


# --- Adaptador de Claude ------------------------------------------------------------------


def claude_with(
    response: Any = None, error: Exception | None = None
) -> tuple[ClaudeBriefProposer, list[dict[str, Any]]]:
    requests: list[dict[str, Any]] = []

    def parse(**kwargs: Any) -> Any:
        requests.append(kwargs)
        if error:
            raise error
        return response

    proposer = ClaudeBriefProposer("clave", "modelo")
    proposer._vision._client = SimpleNamespace(  # type: ignore[assignment]
        beta=SimpleNamespace(messages=SimpleNamespace(parse=parse))
    )
    return proposer, requests


def test_claude_gets_the_images_before_the_prompt_and_its_answer_becomes_the_brief() -> None:
    answer = SimpleNamespace(stop_reason="end_turn", parsed_output=BriefOutput(**BRIEF))
    proposer, requests = claude_with(answer)

    brief = proposer.propose("instrucciones", [PNG_MAGIC, PNG_MAGIC])

    assert brief == RoomBrief(**BRIEF)
    ((request,),) = [requests]
    content = request["messages"][0]["content"]
    assert [block["type"] for block in content] == ["image", "image", "text"]
    assert content[0]["source"]["media_type"] == "image/png"
    assert request["model"] == "modelo"
    assert request["output_format"] is BriefOutput
    assert request["fallbacks"] == "default"


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (None, anthropic.AnthropicError("sin saldo")),
        (SimpleNamespace(stop_reason="refusal", parsed_output=None), None),
        (SimpleNamespace(stop_reason="max_tokens", parsed_output=None), None),
    ],
)
def test_if_claude_fails_or_declines_no_brief_is_invented(
    answer: Any, error: Exception | None
) -> None:
    proposer, _ = claude_with(answer, error)

    with pytest.raises(BriefProposalFailed):
        proposer.propose("instrucciones", [PNG_MAGIC])


def test_claude_proposes_briefs_only_when_there_is_an_api_key(settings: Settings) -> None:
    assert isinstance(get_brief_proposer(settings), UnconfiguredBriefProposer)
    with_key = settings.model_copy(update={"anthropic_api_key": SecretStr("clave")})
    assert isinstance(get_brief_proposer(with_key), ClaudeBriefProposer)
