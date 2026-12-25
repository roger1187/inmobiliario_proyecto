import io
import re

import pypdfium2 as pdfium
import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import VERSION_DIR, Settings
from app.infrastructure.db.models import AuditLogModel, TypologyModel

URL = "/api/v1/typologies"
TITLE = "Flat 1 dormitorio tipo B"
CODE = "flat-1-dormitorio-tipo-b"
SAMPLES = VERSION_DIR / "frontend" / "assets" / "muestras"
DEMO_PDF = SAMPLES / "flat-1d-tipo-b.pdf"
DEMO_DXF = SAMPLES / "flat-1d-tipo-b-ambientes.dxf"
PLAN_PATH_PATTERN = rf"media/planos/{CODE}-n1-[0-9a-f]{{8}}\.png"
ROOM_CODES = ["sala-comedor", "cocina", "lavanderia", "dormitorio-principal", "closet", "bano"]


def pdf_with_pages(count: int, *, blank: bool = False) -> bytes:
    """PDF de ``count`` páginas hecho con el plano demo (o con páginas en blanco)."""
    document = pdfium.PdfDocument.new()
    if blank:
        for _ in range(count):
            document.new_page(200, 200)
    else:
        for _ in range(count):
            document.import_pages(pdfium.PdfDocument(DEMO_PDF.read_bytes()))
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def plan_image(image_format: str, *, blank: bool = False) -> bytes:
    """Imagen de plano (``JPEG``, ``PNG``, ``GIF``…) de 300 x 200 con un rectángulo oscuro."""
    image = Image.new("RGB", (300, 200), "white")
    if not blank:
        ImageDraw.Draw(image).rectangle((40, 30, 260, 170), outline="black", width=6)
    buffer = io.BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


DXF_SAMPLE = DEMO_DXF.read_bytes()


def post_typology(
    client: TestClient,
    *,
    title: str = TITLE,
    plan: bytes | None = None,
    dxf: bytes | None = None,
) -> Response:
    return client.post(
        URL,
        data={"title": title},
        files={
            "plan_file": ("plano", DEMO_PDF.read_bytes() if plan is None else plan),
            "plan_dxf": ("plano.dxf", DXF_SAMPLE if dxf is None else dxf, "application/dxf"),
        },
    )


def stored_plans(settings: Settings) -> list[str]:
    return sorted(path.name for path in settings.plans_dir.glob("*"))


def test_creating_a_typology_requires_a_session(auth_client: TestClient) -> None:
    response = post_typology(auth_client)

    assert response.status_code == 401


def test_the_demo_files_create_a_one_level_typology(agent_client: TestClient) -> None:
    response = post_typology(agent_client)

    assert response.status_code == 201
    body = response.json()
    assert (body["id"], body["name"]) == (CODE, TITLE)
    assert (body["area"], body["bedrooms"], body["bathrooms"]) == (31.8, 1, 1)
    assert [r["id"] for r in body["rooms"]] == ROOM_CODES
    assert all("level" not in room for room in body["rooms"])  # un solo piso: sin nivel
    (plan,) = body["plans"]
    assert plan["label"] == "Planta única"
    assert re.fullmatch(PLAN_PATH_PATTERN, plan["img"])
    x, y, w, h = plan["crop"]
    assert x >= 0 and y >= 0 and w > 0 and h > 0


@pytest.mark.parametrize("image_format", ["JPEG", "PNG"])
def test_the_plan_can_be_a_jpg_or_png_image(agent_client: TestClient, image_format: str) -> None:
    response = post_typology(agent_client, plan=plan_image(image_format))

    assert response.status_code == 201
    (plan,) = response.json()["plans"]
    assert re.fullmatch(PLAN_PATH_PATTERN, plan["img"])
    assert agent_client.get("/" + plan["img"]).headers["content-type"] == "image/png"


def test_creating_a_typology_starts_the_automatic_scene_preparation(
    agent_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        "app.api.v1.typologies.prepare_typology_scenes", lambda *args: calls.append(args)
    )

    created = post_typology(agent_client).json()

    ((_factory, _settings, code, known_layouts, user_id, _session_id),) = calls
    assert (code, known_layouts) == (created["id"], {})
    assert isinstance(user_id, int) and user_id > 0


def test_without_the_claude_key_the_rooms_wait_for_their_scene(
    agent_client: TestClient, migrated_settings: Settings
) -> None:
    created = post_typology(agent_client).json()

    catalog = agent_client.get("/api/v1/catalog").json()
    new = next(t for t in catalog["typologies"] if t["id"] == created["id"])
    assert all(not room.get("renders") for room in new["rooms"])
    assert not list(migrated_settings.renders_dir.glob("*"))


def test_the_new_typology_shows_up_in_the_catalog_and_its_plan_image_is_served(
    agent_client: TestClient,
) -> None:
    created = post_typology(agent_client).json()

    catalog = agent_client.get("/api/v1/catalog").json()
    plan_image_response = agent_client.get("/" + created["plans"][0]["img"])

    assert [t["id"] for t in catalog["typologies"]][-1] == CODE
    assert len(catalog["typologies"]) == 4
    assert catalog["typologies"][-1] == {**created, "rooms": catalog["typologies"][-1]["rooms"]}
    assert plan_image_response.status_code == 200
    assert plan_image_response.headers["content-type"] == "image/png"


def test_creating_a_typology_is_recorded_in_the_audit_log(
    agent_client: TestClient, db_session: Session
) -> None:
    post_typology(agent_client)

    entry = db_session.scalars(
        select(AuditLogModel).where(AuditLogModel.action == "typology_created")
    ).one()
    assert (entry.entity, entry.entity_id) == ("typology", CODE)
    assert entry.detail_json == {"rooms": 6, "levels": 1}
    assert entry.user_id is not None and entry.session_id is not None


def test_a_repeated_title_is_rejected_without_a_second_row(
    agent_client: TestClient, db_session: Session, migrated_settings: Settings
) -> None:
    post_typology(agent_client)

    response = post_typology(agent_client, title=TITLE.upper())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "typology_already_exists"
    assert db_session.scalars(select(TypologyModel).where(TypologyModel.code == CODE)).one()
    (stored,) = stored_plans(migrated_settings)
    assert stored.startswith(f"{CODE}-n1-")


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"title": "  "}, "título"),
        ({"title": "ab"}, "título"),
        ({"title": "¡¡¡"}, "título"),
        ({"plan": b"%no es un pdf"}, "PDF, una imagen JPG"),
        ({"plan": b"%PDF-1.4 roto"}, "PDF"),
        ({"plan": plan_image("GIF")}, "PDF, una imagen JPG"),
        ({"plan": pdf_with_pages(1, blank=True)}, "en blanco"),
        ({"plan": plan_image("PNG", blank=True)}, "en blanco"),
        ({"plan": pdf_with_pages(2)}, "una sola planta"),
        ({"plan": b""}, "plano"),
        ({"dxf": b"esto no es un dxf"}, "No se pudo leer el DXF"),
        ({"dxf": b""}, "DXF"),
    ],
)
def test_invalid_input_is_rejected_and_nothing_is_saved(
    agent_client: TestClient,
    db_session: Session,
    migrated_settings: Settings,
    kwargs: dict[str, object],
    expected: str,
) -> None:
    response = post_typology(agent_client, **kwargs)  # type: ignore[arg-type]

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "invalid_typology_input"
    assert expected in body["message"]
    assert len(db_session.scalars(select(TypologyModel)).all()) == 3
    assert stored_plans(migrated_settings) == []


def test_a_missing_file_is_rejected(agent_client: TestClient) -> None:
    response = agent_client.post(URL, data={"title": TITLE})

    assert response.status_code == 422


@pytest.mark.parametrize(("field", "expected"), [("plan", "plano"), ("dxf", "DXF")])
def test_files_over_the_size_limit_are_rejected(
    agent_client: TestClient, field: str, expected: str
) -> None:
    oversized = b"x" * (10 * 1024 * 1024 + 1)

    response = post_typology(agent_client, **{field: oversized})  # type: ignore[arg-type]

    assert response.status_code == 422
    assert expected in response.json()["error"]["message"]
