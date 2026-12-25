"""Preparación automática de las escenas: Claude ubica los ambientes y propone cada ficha."""

import io
from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any, cast

import anthropic
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.application.audit_log_service import AuditLogService
from app.application.scene_autoprep import SceneAutoPreparer
from app.config import FRONTEND_DIR, Settings
from app.core import render_jobs
from app.core.render_jobs import prepare_typology_scenes
from app.domain.enums import RenderStatus, SceneStatus
from app.domain.errors import InvalidSceneInput, LayoutProposalFailed
from app.domain.scenes import Camera, Point, RoomBrief, RoomLayout, RoomScene
from app.infrastructure.ai.claude_layout_proposer import (
    ClaudeLayoutProposer,
    LayoutOutput,
    PointOutput,
    RoomLayoutOutput,
)
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.render_repository import SqlRenderRepository
from app.infrastructure.db.room_scene_repository import SqlRoomSceneRepository
from app.infrastructure.images.plan_annotator import grid_plan
from app.infrastructure.images.render_files import FileRenderFiles
from tests.scenes import BRIEF
from tests.test_renders import make_service

SQUARE = (Point(0.1, 0.1), Point(0.9, 0.1), Point(0.9, 0.9), Point(0.1, 0.9))
LAYOUT = RoomLayout(SQUARE, Camera(Point(0.5, 0.8), 0.0))
PNG_MAGIC = b"\x89PNG"
VISUAL_ROOMS = ["cocina", "social", "dorm1", "bano1"]  # el closet no tiene tipo


class StubLayouts:
    def __init__(self, layouts: dict[str, RoomLayout] | None = None, *, fail: bool = False) -> None:
        self.layouts = layouts if layouts is not None else {r: LAYOUT for r in VISUAL_ROOMS}
        self.fail = fail
        self.prompts: list[str] = []
        self.images: list[Sequence[bytes]] = []

    def propose(self, prompt: str, images: Sequence[bytes]) -> dict[str, RoomLayout]:
        self.prompts.append(prompt)
        self.images.append(images)
        if self.fail:
            raise LayoutProposalFailed
        return self.layouts


class StubBriefs:
    def __init__(self) -> None:
        self.calls = 0

    def propose(self, prompt: str, images: Sequence[bytes]) -> RoomBrief:
        self.calls += 1
        return RoomBrief(**BRIEF)


def make_preparer(
    session: Session, settings: Settings, layouts: StubLayouts, briefs: StubBriefs
) -> SceneAutoPreparer:
    return SceneAutoPreparer(
        scenes=SqlRoomSceneRepository(session),
        renders=make_service(session, settings),
        audit=AuditLogService(SqlAuditLogRepository(session)),
        plans=FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        layouts=layouts,
        briefs=briefs,
    )


def test_the_layout_request_names_every_visible_room_and_sends_the_gridded_plan(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    layouts = StubLayouts()
    with seeded_db.begin():
        found = make_preparer(seeded_db, seeded_settings, layouts, StubBriefs()).propose_layouts(
            "flat-1d", {}
        )

    assert set(found) == set(VISUAL_ROOMS)
    (prompt,) = layouts.prompts
    assert "Flat 1 dormitorio" in prompt and "cocina:" in prompt and "closet" not in prompt
    ((image,),) = layouts.images
    assert image.startswith(PNG_MAGIC)


def test_rooms_with_a_layout_in_the_csv_are_not_asked_to_claude(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    layouts = StubLayouts()
    known = {"cocina": LAYOUT, "social": LAYOUT, "dorm1": LAYOUT, "otro": LAYOUT}
    with seeded_db.begin():
        found = make_preparer(seeded_db, seeded_settings, layouts, StubBriefs()).propose_layouts(
            "flat-1d", known
        )

    assert set(found) == {"cocina", "social", "dorm1", "bano1"}  # «otro» no existe
    (prompt,) = layouts.prompts
    assert "bano1:" in prompt and "cocina:" not in prompt and "dorm1:" not in prompt


def test_nothing_is_asked_to_claude_when_the_csv_locates_every_room(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    layouts = StubLayouts()
    known = {room: LAYOUT for room in VISUAL_ROOMS}
    with seeded_db.begin():
        found = make_preparer(seeded_db, seeded_settings, layouts, StubBriefs()).propose_layouts(
            "flat-1d", known
        )

    assert set(found) == set(VISUAL_ROOMS) and layouts.prompts == []


def test_a_failed_layout_request_leaves_the_rooms_without_a_scene(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    with seeded_db.begin():
        found = make_preparer(
            seeded_db, seeded_settings, StubLayouts(fail=True), StubBriefs()
        ).propose_layouts("flat-1d", {})

    assert found == {}


def test_preparing_a_room_validates_its_scene_and_queues_its_image(
    seeded_db: Session, seeded_settings: Settings, agent_client: TestClient
) -> None:
    briefs = StubBriefs()
    preparer = make_preparer(seeded_db, seeded_settings, StubLayouts(), briefs)
    with seeded_db.begin():
        render_id = preparer.prepare_room(("flat-1d", "cocina"), LAYOUT, user_id=1, session_id=1)
        scene = SqlRoomSceneRepository(seeded_db).list_for_typology("flat-1d")["cocina"]
        job = SqlRenderRepository(seeded_db).get_job(render_id)

    assert scene.is_validated and scene.brief == RoomBrief(**BRIEF)
    assert job is not None and job.status is RenderStatus.PENDING
    assert briefs.calls == 1


def test_a_camera_outside_the_outline_is_pulled_inside(
    seeded_db: Session, seeded_settings: Settings, agent_client: TestClient
) -> None:
    outside = RoomLayout(SQUARE, Camera(Point(0.95, 0.95), 45.0))
    preparer = make_preparer(seeded_db, seeded_settings, StubLayouts(), StubBriefs())
    with seeded_db.begin():
        preparer.prepare_room(("flat-1d", "cocina"), outside, user_id=1, session_id=1)
        scene = SqlRoomSceneRepository(seeded_db).list_for_typology("flat-1d")["cocina"]

    assert 0.1 < scene.camera.position.x < 0.9 and scene.camera.angle == 45.0


def test_an_unusable_outline_is_rejected_and_nothing_is_saved(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    tiny = RoomLayout((Point(0.1, 0.1), Point(0.1001, 0.1), Point(0.1, 0.1001)), LAYOUT.camera)
    briefs = StubBriefs()
    preparer = make_preparer(seeded_db, seeded_settings, StubLayouts(), briefs)

    with pytest.raises(InvalidSceneInput), seeded_db.begin():
        preparer.prepare_room(("flat-1d", "cocina"), tiny, user_id=1, session_id=1)

    assert SqlRoomSceneRepository(seeded_db).list_for_typology("flat-1d") == {}


def test_the_job_does_nothing_without_an_anthropic_key(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    prepare_typology_scenes(cast(Any, None), seeded_settings, "flat-1d", {}, 1, 1)

    assert SqlRoomSceneRepository(seeded_db).list_for_typology("flat-1d") == {}


def test_a_second_job_for_the_same_typology_does_not_start_while_one_is_running(
    seeded_settings: Settings,
) -> None:
    settings = seeded_settings.model_copy(update={"anthropic_api_key": SecretStr("clave")})
    render_jobs._preparing.add("flat-1d")
    try:
        # Si arrancara, usaría la fábrica de sesiones (aquí inexistente) y fallaría.
        prepare_typology_scenes(cast(Any, None), settings, "flat-1d", {}, 1, 1)
    finally:
        render_jobs._preparing.discard("flat-1d")


def test_the_typology_is_free_again_when_the_job_ends(seeded_settings: Settings) -> None:
    settings = seeded_settings.model_copy(update={"anthropic_api_key": SecretStr("clave")})

    prepare_typology_scenes(cast(Any, None), settings, "flat-1d", {}, 1, 1)  # falla y termina

    assert "flat-1d" not in render_jobs._preparing


def test_rooms_that_already_have_a_scene_are_not_prepared_again(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    repository = SqlRoomSceneRepository(seeded_db)
    with seeded_db.begin():
        room = repository.list_rooms("flat-1d")["cocina"]
        repository.save(
            room.room_id,
            RoomScene(LAYOUT.outline, LAYOUT.camera, RoomBrief(**BRIEF), SceneStatus.VALIDATED),
            None,
        )

    with seeded_db.begin():
        preparer = make_preparer(seeded_db, seeded_settings, StubLayouts({}), StubBriefs())
        assert "cocina" not in preparer.room_codes("flat-1d")


def test_the_job_prepares_every_room_and_generates_its_image(
    seeded_db: Session,
    seeded_settings: Settings,
    agent_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Una sala sin ubicación queda sin escena; las demás quedan con escena e imagen."""
    layouts = StubLayouts({r: LAYOUT for r in VISUAL_ROOMS if r != "bano1"})
    monkeypatch.setattr(
        "app.core.render_jobs.build_scene_autopreparer",
        lambda session, settings: make_preparer(session, settings, layouts, StubBriefs()),
    )
    settings = seeded_settings.model_copy(update={"anthropic_api_key": SecretStr("clave")})
    factory = sessionmaker(seeded_db.get_bind())

    prepare_typology_scenes(factory, settings, "flat-1d", {}, 1, 1)

    with seeded_db.begin():
        scenes = SqlRoomSceneRepository(seeded_db).list_for_typology("flat-1d")
    assert set(scenes) == {"cocina", "social", "dorm1"}
    rooms = {
        r["id"]: r for r in agent_client.get("/api/v1/catalog").json()["typologies"][0]["rooms"]
    }
    assert all(rooms[code]["renders"][0]["status"] == "ready" for code in scenes)


# --- Adaptador de Claude y cuadrícula -----------------------------------------------------


def claude_layout(response: Any = None, error: Exception | None = None) -> ClaudeLayoutProposer:
    def parse(**kwargs: Any) -> Any:
        if error:
            raise error
        return response

    proposer = ClaudeLayoutProposer("clave", "modelo")
    proposer._vision._client = SimpleNamespace(  # type: ignore[assignment]
        beta=SimpleNamespace(messages=SimpleNamespace(parse=parse))
    )
    return proposer


def test_claude_answers_become_layouts_by_room_code() -> None:
    output = LayoutOutput(
        rooms=[
            RoomLayoutOutput(
                code="cocina",
                outline=[
                    PointOutput(x=0.1, y=0.1),
                    PointOutput(x=0.5, y=0.1),
                    PointOutput(x=0.5, y=0.4),
                ],
                camera_x=0.2,
                camera_y=0.2,
                camera_angle=450.0,
            )
        ]
    )
    answer = SimpleNamespace(stop_reason="end_turn", parsed_output=output)

    layouts = claude_layout(answer).propose("instrucciones", [PNG_MAGIC])

    assert layouts["cocina"].camera == Camera(Point(0.2, 0.2), 90.0)
    assert layouts["cocina"].outline[1] == Point(0.5, 0.1)


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (None, anthropic.AnthropicError("sin saldo")),
        (SimpleNamespace(stop_reason="refusal", parsed_output=None), None),
        (SimpleNamespace(stop_reason="end_turn", parsed_output=LayoutOutput(rooms=[])), None),
    ],
)
def test_if_claude_fails_or_returns_nothing_no_layout_is_invented(
    answer: Any, error: Exception | None
) -> None:
    with pytest.raises(LayoutProposalFailed):
        claude_layout(answer, error).propose("instrucciones", [PNG_MAGIC])


def test_the_grid_is_drawn_over_the_plan_without_changing_its_proportions() -> None:
    plan = Image.new("RGB", (300, 400), "white")

    gridded = Image.open(io.BytesIO(grid_plan(plan)))

    assert gridded.width / gridded.height == pytest.approx(0.75, abs=0.01)
    assert gridded.getpixel((0, 5)) != (255, 255, 255)  # línea de la cuadrícula en x = 0
