import io

import pypdfium2 as pdfium
import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import VERSION_DIR, Settings
from app.infrastructure.db.models import AuditLogModel, TypologyModel

URL = "/api/v1/typologies"
TITLE = "Flat 1 dormitorio tipo B"
CODE = "flat-1-dormitorio-tipo-b"
SAMPLES = VERSION_DIR / "frontend" / "assets" / "muestras"
DEMO_PDF = SAMPLES / "flat-1d-tipo-b.pdf"
DEMO_CSV = SAMPLES / "flat-1d-tipo-b-ambientes.csv"
TWO_LEVEL_CSV = (
    "codigo,nombre,nivel,ancho_m,largo_m,tipo\n"
    "sala,Sala,1,3,4,social\n"
    "dorm1,Dormitorio principal,2,3,3,principal\n"
    "dorm2,Dormitorio 2,2,3,3,secundario\n"
    "bano1,Baño,1,2,2,bano\n"
    "bano2,Baño 2,2,2,2,bano\n"
)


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


def post_typology(
    client: TestClient,
    *,
    title: str = TITLE,
    pdf: bytes | None = None,
    csv_bytes: bytes | None = None,
) -> Response:
    return client.post(
        URL,
        data={"title": title},
        files={
            "plan_pdf": (
                "plano.pdf",
                DEMO_PDF.read_bytes() if pdf is None else pdf,
                "application/pdf",
            ),
            "rooms_csv": (
                "ambientes.csv",
                DEMO_CSV.read_bytes() if csv_bytes is None else csv_bytes,
                "text/csv",
            ),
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
    assert (body["area"], body["bedrooms"], body["bathrooms"]) == (36.0, 1, 1)
    assert [r["id"] for r in body["rooms"]] == ["cocina", "social", "dorm1", "closet", "bano1"]
    assert all("level" not in room for room in body["rooms"])  # un solo piso: sin nivel
    (plan,) = body["plans"]
    assert plan["label"] == "Planta única"
    assert plan["img"] == f"media/planos/{CODE}-n1.png"
    x, y, w, h = plan["crop"]
    assert x >= 0 and y >= 0 and w > 0 and h > 0


def test_the_new_typology_shows_up_in_the_catalog_and_its_plan_image_is_served(
    agent_client: TestClient,
) -> None:
    created = post_typology(agent_client).json()

    catalog = agent_client.get("/api/v1/catalog").json()
    plan_image = agent_client.get("/" + created["plans"][0]["img"])

    assert [t["id"] for t in catalog["typologies"]][-1] == CODE
    assert len(catalog["typologies"]) == 4
    assert catalog["typologies"][-1] == {**created, "rooms": catalog["typologies"][-1]["rooms"]}
    assert plan_image.status_code == 200
    assert plan_image.headers["content-type"] == "image/png"


def test_creating_a_typology_is_recorded_in_the_audit_log(
    agent_client: TestClient, db_session: Session
) -> None:
    post_typology(agent_client)

    entry = db_session.scalars(
        select(AuditLogModel).where(AuditLogModel.action == "typology_created")
    ).one()
    assert (entry.entity, entry.entity_id) == ("typology", CODE)
    assert entry.detail_json == {"rooms": 5, "levels": 1}
    assert entry.user_id is not None and entry.session_id is not None


def test_a_two_page_pdf_makes_a_two_level_typology(agent_client: TestClient) -> None:
    response = post_typology(
        agent_client,
        title="Dúplex demo",
        pdf=pdf_with_pages(2),
        csv_bytes=TWO_LEVEL_CSV.encode(),
    )

    assert response.status_code == 201
    body = response.json()
    assert [p["label"] for p in body["plans"]] == ["Nivel 1", "Nivel 2"]
    assert {r["id"]: r["level"] for r in body["rooms"]} == {
        "sala": 1,
        "dorm1": 2,
        "dorm2": 2,
        "bano1": 1,
        "bano2": 2,
    }
    assert (body["bedrooms"], body["bathrooms"]) == (2, 2)


def test_a_repeated_title_is_rejected_without_a_second_row(
    agent_client: TestClient, db_session: Session, migrated_settings: Settings
) -> None:
    post_typology(agent_client)

    response = post_typology(agent_client, title=TITLE.upper())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "typology_already_exists"
    assert db_session.scalars(select(TypologyModel).where(TypologyModel.code == CODE)).one()
    assert stored_plans(migrated_settings) == [f"{CODE}-n1.png"]


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"title": "  "}, "título"),
        ({"title": "ab"}, "título"),
        ({"title": "¡¡¡"}, "título"),
        ({"pdf": b"%no es un pdf"}, "no es un PDF"),
        ({"pdf": b"%PDF-1.4 roto"}, "PDF"),
        ({"pdf": pdf_with_pages(1, blank=True)}, "en blanco"),
        ({"csv_bytes": b"codigo,nombre\nx,Y"}, "ancho_m"),
        ({"csv_bytes": b""}, "CSV"),
        ({"pdf": pdf_with_pages(2)}, "no coinciden"),
        ({"csv_bytes": TWO_LEVEL_CSV.encode()}, "no coinciden"),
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


def test_files_over_the_size_limit_are_rejected(agent_client: TestClient) -> None:
    response = post_typology(agent_client, csv_bytes=b"x" * (256 * 1024 + 1))

    assert response.status_code == 422
    assert "CSV" in response.json()["error"]["message"]
