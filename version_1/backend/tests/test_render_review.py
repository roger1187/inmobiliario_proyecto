"""Revisión de las imágenes referenciales por Claude, con reintento si contradicen el plano."""

from collections.abc import Sequence
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import anthropic
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.application.image_budget import ImageBudget
from app.application.render_review import NOTHING_FORBIDDEN_TEXT, corrected_prompt, review_prompt
from app.application.render_service import RenderService
from app.config import FRONTEND_DIR, Settings
from app.core import render_jobs
from app.core.render_jobs import build_render_reviewer
from app.domain.catalog import Plan
from app.domain.enums import RenderStatus
from app.domain.errors import ImageGenerationError, RenderReviewFailed
from app.domain.renders import GeneratedImage, PlanReferences, RenderJob, RenderReview
from app.domain.scenes import RoomBrief
from app.infrastructure.ai.claude_render_reviewer import ClaudeRenderReviewer, ReviewOutput
from app.infrastructure.ai.claude_vision import ClaudeVision
from app.infrastructure.db.models import RenderModel
from app.infrastructure.db.render_repository import SqlRenderRepository
from app.infrastructure.images.fake_image_generator import FakeImageGenerator
from app.infrastructure.images.render_files import FileRenderFiles
from tests.scenes import VALID_SCENE, save_scene
from tests.test_renders import client_with, validate_scenes
from tests.test_typologies_api import CODE, post_typology

APPROVED = RenderReview(score=95, issues=(), correction="")
WINDOW_ISSUE = "Pared derecha: hay una ventana detrás del sofá; en el plano ese muro es ciego."
REJECTED = RenderReview(score=55, issues=(WINDOW_ISSUE,), correction="Muro ciego tras el sofá.")
WORSE = RenderReview(score=30, issues=(WINDOW_ISSUE, "Fondo: falta la ventana."), correction="x")
CORRECTION_MARK = "CORRECCIÓN OBLIGATORIA"
JOB = RenderJob(
    render_id=1,
    typology_code="flat-1d",
    typology_name="Flat 1 dormitorio",
    room_code="social",
    room_name="Sala-comedor",
    width=3.4,
    length=5.0,
    area=17.0,
    plan=Plan("Planta", "assets/planos/flat-1d.jpg", (0, 0, 10, 10)),
    scene=VALID_SCENE,
    status=RenderStatus.PENDING,
)
PNG = b"\x89PNG"
SINCE_EVER = datetime(2000, 1, 1, tzinfo=UTC)


class ScriptedReviewer:
    """Revisor de prueba: devuelve las revisiones indicadas, en orden, y guarda lo que recibe."""

    def __init__(self, *answers: RenderReview | Exception) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def review(
        self, prompt: str, references: PlanReferences, image: GeneratedImage
    ) -> RenderReview:
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class RecordingGenerator(FakeImageGenerator):
    """Generador de relleno que guarda los prompts y puede fallar desde un intento."""

    def __init__(self, fail_from: int | None = None) -> None:
        self.prompts: list[str] = []
        self._fail_from = fail_from

    def generate(self, prompt: str, references: Sequence[bytes]) -> GeneratedImage:
        self.prompts.append(prompt)
        if self._fail_from is not None and len(self.prompts) >= self._fail_from:
            raise ImageGenerationError("Gemini respondió con error 429: cuota")
        return super().generate(prompt, references)


def reviewed_service(
    session: Session,
    settings: Settings,
    reviewer: ScriptedReviewer,
    generator: RecordingGenerator,
    *,
    max_attempts: int = 2,
    daily_budget_usd: float = 5.0,
) -> RenderService:
    renders = SqlRenderRepository(session)
    return RenderService(
        renders,
        generator,
        FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        ImageBudget(renders, cost_per_image_usd=0.05, daily_budget_usd=daily_budget_usd),
        reviewer,
        max_attempts,
    )


def generate_social(session: Session, service: RenderService) -> RenderModel:
    """Genera la referencial de la sala de flat-1d y devuelve la fila guardada."""
    validate_scenes(session, "flat-1d", ["social"])
    with session.begin():
        (render_id,) = service.queue_missing("flat-1d")
        service.generate(render_id)
    return session.get_one(RenderModel, render_id)


# --- Servicio: revisión y reintento ---------------------------------------------------------


def test_an_approved_image_is_saved_with_its_review_and_without_retrying(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    generator, reviewer = RecordingGenerator(), ScriptedReviewer(APPROVED)

    render = generate_social(
        seeded_db, reviewed_service(seeded_db, seeded_settings, reviewer, generator)
    )

    assert render.status == RenderStatus.READY.value
    assert (render.review_score, render.review_issues, render.image_attempts) == (95, [], 1)
    assert len(generator.prompts) == 1 and CORRECTION_MARK not in (render.prompt or "")


def test_a_contradiction_regenerates_the_image_with_the_correction(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    generator, reviewer = RecordingGenerator(), ScriptedReviewer(REJECTED, APPROVED)

    render = generate_social(
        seeded_db, reviewed_service(seeded_db, seeded_settings, reviewer, generator)
    )

    first, second = generator.prompts
    assert CORRECTION_MARK not in first
    assert CORRECTION_MARK in second and WINDOW_ISSUE in second and REJECTED.correction in second
    assert (render.review_score, render.review_issues, render.image_attempts) == (95, [], 2)
    assert render.prompt == second


def test_when_every_attempt_has_contradictions_the_best_one_is_kept(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    generator, reviewer = RecordingGenerator(), ScriptedReviewer(REJECTED, WORSE)

    render = generate_social(
        seeded_db, reviewed_service(seeded_db, seeded_settings, reviewer, generator)
    )

    assert render.review_issues == [WINDOW_ISSUE] and render.review_score == 55
    assert render.prompt == generator.prompts[0] and render.image_attempts == 2


def test_a_failed_review_keeps_the_image_without_a_review(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    generator, reviewer = RecordingGenerator(), ScriptedReviewer(RenderReviewFailed())

    render = generate_social(
        seeded_db, reviewed_service(seeded_db, seeded_settings, reviewer, generator)
    )

    assert render.status == RenderStatus.READY.value
    assert render.review_score is None and render.review_issues is None
    assert len(generator.prompts) == 1


def test_if_the_retry_cannot_be_generated_the_first_image_is_kept(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    generator, reviewer = RecordingGenerator(fail_from=2), ScriptedReviewer(REJECTED)

    render = generate_social(
        seeded_db, reviewed_service(seeded_db, seeded_settings, reviewer, generator)
    )

    assert render.status == RenderStatus.READY.value
    assert render.review_issues == [WINDOW_ISSUE] and render.image_attempts == 1


@pytest.mark.parametrize(("max_attempts", "daily_budget_usd"), [(1, 5.0), (2, 0.05)])
def test_one_attempt_only_reviews_and_the_daily_budget_stops_retries(
    seeded_db: Session, seeded_settings: Settings, max_attempts: int, daily_budget_usd: float
) -> None:
    generator = RecordingGenerator()
    service = reviewed_service(
        seeded_db,
        seeded_settings,
        ScriptedReviewer(REJECTED),
        generator,
        max_attempts=max_attempts,
        daily_budget_usd=daily_budget_usd,  # 0,05: alcanza para una sola imagen de 0,05
    )

    render = generate_social(seeded_db, service)

    assert len(generator.prompts) == 1 and render.image_attempts == 1
    assert render.review_issues == [WINDOW_ISSUE]


def test_the_daily_budget_counts_the_discarded_attempts(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    service = reviewed_service(
        seeded_db, seeded_settings, ScriptedReviewer(REJECTED, APPROVED), RecordingGenerator()
    )
    generate_social(seeded_db, service)

    counted = SqlRenderRepository(seeded_db).count_images_since(SINCE_EVER)

    assert counted == 2


# --- Prompts --------------------------------------------------------------------------------


def test_the_review_prompt_has_the_brief_the_measures_and_the_orientation() -> None:
    prompt = review_prompt(JOB, VALID_SCENE)

    assert "«Sala-comedor»" in prompt and "3,4 m × 5 m, 17 m²" in prompt
    assert "- Pared derecha: Sofá gris contra la pared." in prompt
    assert "- No hay balcón." in prompt
    assert "La cámara mira hacia arriba del plano." in prompt
    assert "lo que está hacia la izquierda del plano" in prompt


def test_without_forbidden_items_the_review_prompt_says_so() -> None:
    scene = VALID_SCENE.__class__(
        VALID_SCENE.outline,
        VALID_SCENE.camera,
        RoomBrief("cámara", "", "izquierda", "derecha", "fondo", ""),
        VALID_SCENE.status,
    )

    assert NOTHING_FORBIDDEN_TEXT in review_prompt(JOB, scene)


def test_the_corrected_prompt_keeps_the_original_and_adds_the_issues() -> None:
    prompt = corrected_prompt("Foto del ambiente.\n", REJECTED)

    assert prompt.startswith("Foto del ambiente.\n\nCORRECCIÓN OBLIGATORIA")
    assert f"- {WINDOW_ISSUE}" in prompt and prompt.rstrip().endswith(REJECTED.correction)


# --- Adaptador de Claude --------------------------------------------------------------------


def with_fake_client(
    vision: ClaudeVision, response: Any = None, error: Exception | None = None
) -> list[dict[str, Any]]:
    requests: list[dict[str, Any]] = []

    def parse(**kwargs: Any) -> Any:
        requests.append(kwargs)
        if error:
            raise error
        return response

    vision._client = SimpleNamespace(  # type: ignore[assignment]
        beta=SimpleNamespace(messages=SimpleNamespace(parse=parse))
    )
    return requests


REFERENCES = PlanReferences(marked_plan=PNG, camera_view=PNG)


def test_claude_reviews_the_plan_the_zoom_and_the_render_in_that_order() -> None:
    reviewer = ClaudeRenderReviewer("clave", "modelo")
    output = ReviewOutput(score=140, issues=[" Ventana inventada. ", " "], correction=" Quítala. ")
    requests = with_fake_client(
        reviewer._vision, SimpleNamespace(stop_reason="end_turn", parsed_output=output)
    )

    review = reviewer.review("instrucciones", REFERENCES, GeneratedImage(b"jpg", "image/jpeg"))

    assert review == RenderReview(score=100, issues=("Ventana inventada.",), correction="Quítala.")
    ((request,),) = [requests]
    content = request["messages"][0]["content"]
    assert [block["type"] for block in content] == ["image", "image", "image", "text"]
    assert [b["source"]["media_type"] for b in content[:3]] == [
        "image/png",
        "image/png",
        "image/jpeg",
    ]
    assert request["output_format"] is ReviewOutput and request["model"] == "modelo"


def test_an_approved_review_has_no_correction() -> None:
    reviewer = ClaudeRenderReviewer("clave", "modelo")
    output = ReviewOutput(score=92, issues=[], correction="Nada que corregir.")
    with_fake_client(
        reviewer._vision, SimpleNamespace(stop_reason="end_turn", parsed_output=output)
    )

    review = reviewer.review("instrucciones", REFERENCES, GeneratedImage(PNG, "image/png"))

    assert review.approved and review.correction == ""


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (None, anthropic.AnthropicError("sin saldo")),
        (SimpleNamespace(stop_reason="refusal", parsed_output=None), None),
    ],
)
def test_if_claude_cannot_review_the_reviewer_says_so(answer: Any, error: Exception | None) -> None:
    reviewer = ClaudeRenderReviewer("clave", "modelo")
    with_fake_client(reviewer._vision, answer, error)

    with pytest.raises(RenderReviewFailed):
        reviewer.review("instrucciones", REFERENCES, GeneratedImage(PNG, "image/png"))


def test_an_image_type_claude_does_not_accept_is_not_sent() -> None:
    vision = ClaudeVision("clave", "modelo")
    requests = with_fake_client(vision)

    assert vision.ask("instrucciones", [(b"x", "image/bmp")], ReviewOutput) is None
    assert requests == []


def test_the_reviewer_is_used_only_when_enabled_and_there_is_a_key(settings: Settings) -> None:
    key = {"anthropic_api_key": SecretStr("clave")}
    enabled = {"claude_review_enabled": True}

    assert build_render_reviewer(settings) is None
    assert build_render_reviewer(settings.model_copy(update=key)) is None
    assert build_render_reviewer(settings.model_copy(update=enabled)) is None
    both = settings.model_copy(update=key | enabled)
    assert isinstance(build_render_reviewer(both), ClaudeRenderReviewer)


# --- API ------------------------------------------------------------------------------------


def test_the_scene_shows_the_review_of_its_reference_image(
    admin_client: TestClient, seeded_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    reviewer = ScriptedReviewer(REJECTED, REJECTED)
    monkeypatch.setattr(render_jobs, "ClaudeRenderReviewer", lambda key, model: reviewer)
    review_on = {"claude_review_enabled": True, "anthropic_api_key": SecretStr("clave")}
    with client_with(seeded_settings, **review_on) as client:
        post_typology(client)
        assert save_scene(client, CODE, "dormitorio-principal").status_code == 200

        scenes = client.get(f"/api/v1/typologies/{CODE}/scenes").json()["scenes"]
        catalog = client.get("/api/v1/catalog").text

    assert scenes["dormitorio-principal"]["review"] == {
        "score": 55,
        "issues": [WINDOW_ISSUE],
        "attempts": 2,
    }
    assert WINDOW_ISSUE not in catalog  # el catálogo es público: la revisión no va ahí
