from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.db.catalog_seeder import CatalogSeeder
from app.infrastructure.db.models import (
    ProjectModel,
    RealEstateAgencyModel,
    RoomModel,
    RoomUseModel,
)
from scripts.js_catalog import load_js_catalog
from scripts.seed import load_seed_document
from tests.conftest import MOCKUP_DATA_JS

# El asesor del mockup es un texto de relleno: en el producto sale del agente con sesión (H2).
PLACEHOLDER_ONLY_IN_MOCKUP = "agent"


def _mockup_catalog() -> dict[str, Any]:
    return load_js_catalog(MOCKUP_DATA_JS)


def test_catalog_api_equals_the_mockup_data_js(seeded_client: TestClient) -> None:
    mockup = _mockup_catalog()
    expected_project = {
        key: value for key, value in mockup["PROJECT"].items() if key != PLACEHOLDER_ONLY_IN_MOCKUP
    }

    response = seeded_client.get("/api/v1/catalog")

    assert response.status_code == 200
    body = response.json()
    brand = {
        "primary": "#C10230",
        "secondary": "#424041",
        "accent": "#9B0505",
        "font": "Kumbh Sans",
    }
    assert body["project"] == {**expected_project, "brand": brand}
    assert body["typologies"] == mockup["TYPOLOGIES"]
    assert body["uses"] == mockup["USES"]
    assert body["palettes"] == mockup["PALETTES"]


def test_catalog_keeps_the_order_of_typologies_rooms_uses_and_palettes(
    seeded_client: TestClient,
) -> None:
    mockup = _mockup_catalog()
    body = seeded_client.get("/api/v1/catalog").json()

    assert [t["id"] for t in body["typologies"]] == [t["id"] for t in mockup["TYPOLOGIES"]]
    assert [r["id"] for r in body["typologies"][2]["rooms"]] == [
        r["id"] for r in mockup["TYPOLOGIES"][2]["rooms"]
    ]
    assert list(body["uses"]) == list(mockup["USES"])
    assert [p["id"] for p in body["palettes"]] == [p["id"] for p in mockup["PALETTES"]]


def test_catalog_without_seed_answers_503_with_the_standard_error(
    empty_catalog_client: TestClient,
) -> None:
    response = empty_catalog_client.get("/api/v1/catalog")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "catalog_not_seeded"


def test_seeding_twice_replaces_the_catalog_without_duplicates(db_session: Session) -> None:
    document = load_seed_document(MOCKUP_DATA_JS)
    with db_session.begin():
        first = CatalogSeeder(db_session).seed(document)
    with db_session.begin():
        second = CatalogSeeder(db_session).seed(document)

    assert first == second
    assert (first.typologies, first.palettes) == (3, 7)
    assert db_session.scalar(select(func.count()).select_from(RoomModel)) == first.rooms
    assert db_session.scalar(select(func.count()).select_from(RoomUseModel)) == first.room_uses


def test_seed_stores_dkasa_and_links_it_to_the_project(db_session: Session) -> None:
    with db_session.begin():
        CatalogSeeder(db_session).seed(load_seed_document(MOCKUP_DATA_JS))

    agency = db_session.scalars(select(RealEstateAgencyModel)).one()
    project = db_session.scalars(select(ProjectModel)).one()

    assert (agency.slug, agency.name) == ("dkasa", "Dkasa")
    assert agency.website_url == "https://www.dkasa.com.pe"
    assert agency.brand_primary_color == "#C10230"
    assert agency.tax_id is None  # pendiente de validar con Dkasa: no se inventa
    assert project.agency_id == agency.id
    assert agency.projects == [project]


def test_seeding_again_updates_the_same_agency_instead_of_duplicating_it(
    db_session: Session,
) -> None:
    document = load_seed_document(MOCKUP_DATA_JS)
    with db_session.begin():
        CatalogSeeder(db_session).seed(document)
    with db_session.begin():
        CatalogSeeder(db_session).seed(document)

    assert db_session.scalar(select(func.count()).select_from(RealEstateAgencyModel)) == 1
