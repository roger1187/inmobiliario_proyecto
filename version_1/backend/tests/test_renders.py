import io
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from PIL import Image
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.image_budget import BUDGET_MESSAGE, ImageBudget
from app.application.render_service import SCENE_MISSING_MESSAGE, RenderService
from app.config import FRONTEND_DIR, ImageProvider, Settings
from app.core.render_jobs import build_image_generator
from app.domain.catalog import Plan
from app.domain.enums import RenderStatus
from app.domain.errors import ImageGenerationError
from app.domain.renders import GeneratedImage
from app.infrastructure.db.models import RenderModel
from app.infrastructure.db.render_repository import SqlRenderRepository
from app.infrastructure.db.room_scene_repository import SqlRoomSceneRepository
from app.infrastructure.images.fake_image_generator import FakeImageGenerator
from app.infrastructure.images.gemini_image_generator import GeminiImageGenerator
from app.infrastructure.images.render_files import FileRenderFiles
from app.infrastructure.images.unconfigured_image_generator import MISSING_KEY_MESSAGE
from app.main import create_app
from tests.conftest import CREDENTIALS
from tests.scenes import VALID_SCENE, prepare_rooms
from tests.test_typologies_api import CODE, post_typology

PNG_MAGIC = b"\x89PNG"
VISUAL_ROOMS = ["cocina", "social", "dorm1", "bano1"]  # el closet no tiene tipo
CREATED_VISUAL_ROOMS = ["cocina", "sala-comedor", "dormitorio-principal", "bano"]  # del DXF
LEGACY_PLAN = Plan("Planta única", "assets/planos/flat-1d.jpg", (280, 318, 207, 287))


def rooms_of(client: TestClient, code: str = CODE) -> dict[str, dict[str, Any]]:
    typologies = client.get("/api/v1/catalog").json()["typologies"]
    typology = next(t for t in typologies if t["id"] == code)
    return {room["id"]: room for room in typology["rooms"]}


@contextmanager
def client_with(settings: Settings, **changes: Any) -> Iterator[TestClient]:
    """Cliente con la sesión del agente iniciada y ajustes cambiados."""
    with TestClient(create_app(settings.model_copy(update=changes))) as client:
        assert client.post("/api/v1/auth/login", json=CREDENTIALS).status_code == 200
        yield client


def test_saving_a_typology_generates_no_image_until_its_rooms_are_prepared(
    agent_client: TestClient,
) -> None:
    post_typology(agent_client)

    assert all("renders" not in room for room in rooms_of(agent_client).values())


def test_validating_each_scene_generates_one_referencial_image_per_visual_room(
    prepared_client: TestClient,
) -> None:
    rooms = rooms_of(prepared_client)

    assert "renders" not in rooms["closet"]  # sin tipo: no se visualiza
    for code in CREATED_VISUAL_ROOMS:
        (render,) = rooms[code]["renders"]
        assert render["name"] == "Referencial"
        assert render["status"] == "ready"
        assert render["img"].startswith("media/renders/") and render["img"].endswith(".png")
        assert "error" not in render


def test_the_generated_image_is_stored_and_served(prepared_client: TestClient) -> None:
    image_path = rooms_of(prepared_client)["dormitorio-principal"]["renders"][0]["img"]

    response = prepared_client.get("/" + image_path)

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(PNG_MAGIC)


def test_the_prompt_used_is_saved_with_the_room_measures_and_its_brief(
    prepared_client: TestClient, db_session: Session
) -> None:
    renders = db_session.scalars(select(RenderModel)).all()
    dorm = next(r for r in renders if r.prompt and "«Dormitorio principal»" in r.prompt)
    prompt = dorm.prompt or ""
    assert "«Flat 1 dormitorio tipo B»" in prompt
    assert "3,39 m × " in prompt
    assert "- Pared derecha: Sofá gris contra la pared." in prompt
    assert "- No hay balcón." in prompt
    assert "{" not in prompt  # no quedó ningún marcador sin reemplazar
    assert dorm.model == "fake"


def test_the_existing_typologies_have_no_renders_and_do_not_break(
    seeded_client: TestClient,
) -> None:
    typologies = seeded_client.get("/api/v1/catalog").json()["typologies"]

    assert all("renders" not in room for t in typologies for room in t["rooms"])


def test_without_an_api_key_the_renders_fail_with_a_clear_message(
    admin_client: TestClient, seeded_settings: Settings
) -> None:
    with client_with(seeded_settings, image_provider=ImageProvider.GEMINI) as client:
        assert post_typology(client).status_code == 201
        prepare_rooms(client, CODE)

        (render,) = rooms_of(client)["dormitorio-principal"]["renders"]

    assert render["status"] == "failed"
    assert render["error"] == MISSING_KEY_MESSAGE
    assert "img" not in render


def test_the_daily_budget_stops_the_generation(
    admin_client: TestClient, seeded_settings: Settings
) -> None:
    with client_with(seeded_settings, image_daily_budget_usd=0.0) as client:
        post_typology(client)
        prepare_rooms(client, CODE)

        (render,) = rooms_of(client)["dormitorio-principal"]["renders"]

    assert render["status"] == "failed"
    assert render["error"] == BUDGET_MESSAGE


def make_service(session: Session, settings: Settings, generator: Any = None) -> RenderService:
    renders = SqlRenderRepository(session)
    return RenderService(
        renders,
        generator or FakeImageGenerator(),
        FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        ImageBudget(renders, cost_per_image_usd=0.05, daily_budget_usd=5.0),
    )


def validate_scenes(session: Session, typology: str, rooms: Sequence[str] = VISUAL_ROOMS) -> None:
    """Guarda una escena validada en cada ambiente indicado de la tipología."""
    scenes = SqlRoomSceneRepository(session)
    with session.begin():
        for room in rooms:
            found = scenes.find_room(typology, room)
            assert found is not None
            scenes.save(found.room_id, VALID_SCENE, None)


def test_only_rooms_with_a_validated_scene_are_queued(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    validate_scenes(seeded_db, "flat-1d", ["social"])
    service = make_service(seeded_db, seeded_settings)
    with seeded_db.begin():
        queued = service.queue_missing("flat-1d")

    assert len(queued) == 1


def test_a_render_without_a_validated_scene_fails_with_a_clear_message(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    service = make_service(seeded_db, seeded_settings)
    scenes = SqlRoomSceneRepository(seeded_db)
    with seeded_db.begin():
        found = scenes.find_room("flat-1d", "social")
        assert found is not None
        render_id = service.queue_base(found.room_id)
        service.generate(render_id)
        job = SqlRenderRepository(seeded_db).get_job(render_id)

    assert job is not None and job.status is RenderStatus.FAILED
    assert seeded_db.get_one(RenderModel, render_id).error == SCENE_MISSING_MESSAGE


def test_queueing_is_idempotent_and_requeues_failed_renders(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    validate_scenes(seeded_db, "flat-1d")
    service = make_service(seeded_db, seeded_settings)
    with seeded_db.begin():
        first = service.queue_missing("flat-1d")
        again = service.queue_missing("flat-1d")
    assert len(first) == 4 and again == []  # cocina, social, dorm1, bano1 (el closet no)

    with seeded_db.begin():
        SqlRenderRepository(seeded_db).mark_failed(first[0], "falló")
        requeued = service.queue_missing("flat-1d")
    assert requeued == [first[0]]


def test_generating_a_render_marks_it_ready_and_a_second_call_does_nothing(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    validate_scenes(seeded_db, "flat-1d")
    service = make_service(seeded_db, seeded_settings)
    with seeded_db.begin():
        (first, *_rest) = service.queue_missing("flat-1d")
        service.generate(first)
    repository = SqlRenderRepository(seeded_db)
    with seeded_db.begin():
        job = repository.get_job(first)
        assert job is not None and job.status is RenderStatus.READY
        stored = sorted(seeded_settings.renders_dir.glob("*"))
        service.generate(first)
        assert sorted(seeded_settings.renders_dir.glob("*")) == stored


def test_a_failing_generator_marks_the_render_as_failed(
    seeded_db: Session, seeded_settings: Settings
) -> None:
    class Failing:
        model_name = "x"

        def generate(self, prompt: str, references: Sequence[bytes]) -> GeneratedImage:
            raise ImageGenerationError("Gemini respondió con error 429: cuota")

    validate_scenes(seeded_db, "flat-1d")
    service = make_service(seeded_db, seeded_settings, Failing())
    with seeded_db.begin():
        (first, *_rest) = service.queue_missing("flat-1d")
        service.generate(first)
        job = SqlRenderRepository(seeded_db).get_job(first)

    assert job is not None and job.status is RenderStatus.FAILED


def test_the_plan_references_are_the_enlarged_marked_plan_and_a_zoom_with_the_camera(
    seeded_settings: Settings,
) -> None:
    files = FileRenderFiles(seeded_settings.plans_dir, seeded_settings.renders_dir, FRONTEND_DIR)

    references = files.plan_references(LEGACY_PLAN, VALID_SCENE)

    marked = Image.open(io.BytesIO(references.marked_plan))
    zoom = Image.open(io.BytesIO(references.camera_view))
    assert references.marked_plan.startswith(PNG_MAGIC)
    assert references.camera_view.startswith(PNG_MAGIC)
    assert max(marked.size) >= 1200  # la planta de 207 x 287 px se amplía
    assert marked.size[0] / marked.size[1] == pytest.approx(207 / 287, rel=0.01)
    assert zoom.size[0] <= marked.size[0] and zoom.size[1] <= marked.size[1]
    assert (220, 0, 40) in {color for _count, color in marked.getcolors(1 << 24) or []}


def test_a_plan_outside_the_frontend_folder_is_not_read(seeded_settings: Settings) -> None:
    files = FileRenderFiles(seeded_settings.plans_dir, seeded_settings.renders_dir, FRONTEND_DIR)

    with pytest.raises(OSError, match="fuera del frontend"):
        files.plan_references(Plan("x", "../backend/pyproject.toml", (0, 0, 1, 1)), VALID_SCENE)


def test_an_unsupported_image_type_is_rejected(seeded_settings: Settings) -> None:
    files = FileRenderFiles(seeded_settings.plans_dir, seeded_settings.renders_dir, FRONTEND_DIR)

    with pytest.raises(ImageGenerationError, match="no es compatible"):
        files.save_render("x", GeneratedImage(b"", "image/gif"))


def test_the_provider_is_chosen_from_the_settings(settings: Settings) -> None:
    assert isinstance(build_image_generator(settings), FakeImageGenerator)
    no_key = settings.model_copy(update={"image_provider": ImageProvider.GEMINI})
    with_key = no_key.model_copy(update={"gemini_api_key": SecretStr("clave")})
    assert build_image_generator(no_key).model_name == "sin-configurar"
    assert isinstance(build_image_generator(with_key), GeminiImageGenerator)


def gemini_with(response: Any = None, error: Exception | None = None) -> GeminiImageGenerator:
    """Generador de Gemini cuyo cliente es un doble de prueba (no usa la red)."""

    def generate_content(**_kwargs: Any) -> Any:
        if error:
            raise error
        return response

    generator = GeminiImageGenerator("clave-de-prueba", "modelo-de-prueba")
    generator._client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))  # type: ignore[assignment]
    return generator


def test_gemini_returns_the_first_inline_image() -> None:
    blob = SimpleNamespace(data=b"IMG", mime_type="image/jpeg")
    response = SimpleNamespace(
        parts=[SimpleNamespace(inline_data=None), SimpleNamespace(inline_data=blob)]
    )

    image = gemini_with(response).generate("prompt", [b"png"])

    assert image == GeneratedImage(b"IMG", "image/jpeg")


def test_gemini_without_an_image_in_the_answer_is_an_error() -> None:
    response = SimpleNamespace(parts=[SimpleNamespace(inline_data=None)])

    with pytest.raises(ImageGenerationError, match="no devolvió ninguna imagen"):
        gemini_with(response).generate("prompt", [b"png"])


def test_gemini_api_errors_become_a_clear_message_without_leaking_details() -> None:
    api_error = genai_errors.APIError(429, {"error": {"message": "cuota agotada"}})

    with pytest.raises(ImageGenerationError, match="429"):
        gemini_with(error=api_error).generate("prompt", [b"png"])


def test_gemini_receives_every_reference_after_the_prompt() -> None:
    sent: dict[str, Any] = {}
    blob = SimpleNamespace(data=b"IMG", mime_type="image/png")

    def generate_content(**kwargs: Any) -> Any:
        sent.update(kwargs)
        return SimpleNamespace(parts=[SimpleNamespace(inline_data=blob)])

    generator = GeminiImageGenerator("clave-de-prueba", "modelo-de-prueba")
    generator._client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))  # type: ignore[assignment]

    generator.generate("prompt", [b"uno", b"dos"])

    prompt, *parts = sent["contents"]
    assert prompt == "prompt"
    assert [part.inline_data.data for part in parts] == [b"uno", b"dos"]
