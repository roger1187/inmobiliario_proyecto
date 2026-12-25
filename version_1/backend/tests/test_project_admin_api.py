from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.domain.enums import AuditAction
from app.infrastructure.db.models import AuditLogModel

PROJECTS = "/api/v1/projects"
AGENCY = "/api/v1/agency"
LOGO = f"{AGENCY}/logo"
MAGNA = f"{PROJECTS}/magna"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 64
MAX_LOGO = 1024 * 1024

PROJECT_BODY: dict[str, Any] = {
    "name": "Magna Plus",
    "address": "Av. Tacna 650, San Miguel",
    "status": "En construcción",
    "floors": 20,
    "bedrooms_label": "1 a 3",
    "from_area": 45.5,
    "from_price_pen": 300000,
    "sales_hours": "Lunes a sábado, de 10 a. m. a 6 p. m.",
    "financing": "BCP",
    "amenities": ["Gimnasio", "Piscina", "Gimnasio"],
    "public_url": "https://www.dkasa.com.pe/magna",
    "registration_required": True,
    "sales_phone": "(01) 555-1234",
    "sales_whatsapp": "+51 941 380 199",
}
AGENCY_BODY: dict[str, Any] = {
    "name": "Dkasa",
    "legal_name": "Dkasa S.A.C.",
    "tax_id": "20123456789",
    "website_url": "https://www.dkasa.com.pe",
    "contact_email": "contacto@example.com",
    "contact_phone": "999888777",
    "address": "Lima",
    "brand_primary_color": "#1a5fb4",
    "brand_secondary_color": "#303030",
    "brand_accent_color": None,
    "brand_font": "Poppins",
}


def test_the_endpoints_need_a_session(auth_client: TestClient) -> None:
    assert auth_client.get(PROJECTS).status_code == 401
    assert auth_client.put(MAGNA, json=PROJECT_BODY).status_code == 401
    assert auth_client.get(AGENCY).status_code == 401


def test_an_agent_can_read_projects_but_not_the_company_data_nor_edit(
    agent_client: TestClient,
) -> None:
    listed = agent_client.get(PROJECTS)
    assert listed.status_code == 200
    assert [p["slug"] for p in listed.json()] == ["magna"]
    assert agent_client.get(AGENCY).status_code == 403  # RUC y contacto: solo del administrador

    for response in (
        agent_client.put(MAGNA, json=PROJECT_BODY),
        agent_client.put(AGENCY, json=AGENCY_BODY),
        agent_client.put(LOGO, files={"logo": ("l.png", PNG, "image/png")}),
        agent_client.delete(LOGO),
    ):
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "not_authorized"


def test_the_login_says_whether_the_user_is_an_admin(admin_client: TestClient) -> None:
    body = admin_client.get("/api/v1/auth/me").json()

    assert body["is_admin"] is True
    assert body["roles"] == ["admin", "real_estate_agent"]


def test_an_admin_edits_the_project_and_the_catalog_shows_it(admin_client: TestClient) -> None:
    response = admin_client.put(MAGNA, json=PROJECT_BODY)

    assert response.status_code == 200
    saved = response.json()
    assert saved["name"] == "Magna Plus"
    assert saved["amenities"] == ["Piscina", "Gimnasio"]  # en el orden de la lista
    assert saved["sales_phone"] == "015551234"
    assert saved["sales_whatsapp"] == "51941380199"
    project = admin_client.get("/api/v1/catalog").json()["project"]
    assert project["name"] == "Magna Plus"
    assert project["info"]["floors"] == 20
    assert project["info"]["amenities"] == ["Piscina", "Gimnasio"]
    assert project["salesWhatsapp"] == "51941380199"


def test_editing_the_project_is_recorded_with_the_changed_fields_only(
    admin_client: TestClient, db_session: Session
) -> None:
    admin_client.put(MAGNA, json=PROJECT_BODY)

    entry = db_session.scalars(
        select(AuditLogModel).where(AuditLogModel.action == AuditAction.PROJECT_UPDATED.value)
    ).one()
    assert entry.entity_id == "magna"
    assert entry.detail_json is not None
    assert "name" in entry.detail_json["fields"]
    assert "address" not in entry.detail_json["fields"]
    assert "Magna Plus" not in str(entry.detail_json)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", "   "),
        ("floors", 0),
        ("floors", 500),
        ("from_area", 0),
        ("from_price_pen", -1),
        ("public_url", "javascript:alert(1)"),
        ("public_url", "dkasa.com.pe"),
        ("sales_phone", "123"),
        ("sales_whatsapp", "abc"),
        ("amenities", ["Helipuerto"]),
        ("status", "Inventado"),
        ("bedrooms_label", "9"),
        ("sales_hours", "Cuando quiera"),
        ("financing", "Mi primo"),
    ],
)
def test_invalid_project_data_is_rejected(
    admin_client: TestClient, field: str, value: object
) -> None:
    response = admin_client.put(MAGNA, json={**PROJECT_BODY, field: value})

    assert response.status_code == 422
    assert admin_client.get("/api/v1/catalog").json()["project"]["name"] == "Magna"


def test_the_form_options_are_served_to_any_agent(agent_client: TestClient) -> None:
    body = agent_client.get(f"{PROJECTS}/options").json()

    assert "En construcción" in body["statuses"]
    assert "1 a 3" in body["bedrooms"]
    assert "Interbank" in body["financing"]
    assert {"Lobby", "Piscina"} <= set(body["amenities"])


def test_the_seeded_project_values_are_all_valid_options(agent_client: TestClient) -> None:
    options = agent_client.get(f"{PROJECTS}/options").json()
    project = agent_client.get(PROJECTS).json()[0]

    assert project["status"] in options["statuses"]
    assert project["bedrooms_label"] in options["bedrooms"]
    assert project["sales_hours"] in options["sales_hours"]
    assert project["financing"] in options["financing"]
    assert set(project["amenities"]) <= set(options["amenities"])


def test_an_unknown_project_is_not_found(admin_client: TestClient) -> None:
    response = admin_client.put(f"{PROJECTS}/no-existe", json=PROJECT_BODY)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "project_not_found"


def test_an_admin_edits_the_brand_and_the_catalog_carries_the_colors(
    admin_client: TestClient,
) -> None:
    response = admin_client.put(AGENCY, json=AGENCY_BODY)

    assert response.status_code == 200
    assert response.json()["brand_primary_color"] == "#1A5FB4"
    assert "Poppins" in response.json()["available_fonts"]
    brand = admin_client.get("/api/v1/catalog").json()["project"]["brand"]
    assert brand == {"primary": "#1A5FB4", "secondary": "#303030", "font": "Poppins"}
    assert admin_client.get(PROJECTS).json()[0]["name"] == "Magna"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("brand_primary_color", "rojo"),
        ("brand_primary_color", None),
        ("brand_secondary_color", "#12345"),
        ("brand_accent_color", "#GGGGGG"),
        ("brand_font", "Comic Sans"),
        ("tax_id", "123"),
        ("contact_email", "sin-arroba"),
        ("website_url", "ftp://x.com"),
    ],
)
def test_invalid_brand_or_agency_data_is_rejected(
    admin_client: TestClient, field: str, value: object
) -> None:
    response = admin_client.put(AGENCY, json={**AGENCY_BODY, field: value})

    assert response.status_code == 422
    assert admin_client.get(AGENCY).json()["brand_primary_color"] == "#C10230"


@pytest.mark.parametrize(("content", "extension"), [(PNG, "png"), (JPG, "jpg"), (WEBP, "webp")])
def test_an_admin_uploads_a_logo_and_it_is_served(
    admin_client: TestClient, content: bytes, extension: str
) -> None:
    response = admin_client.put(LOGO, files={"logo": ("logo", content, "application/octet-stream")})

    assert response.status_code == 200
    path = response.json()["logo_path"]
    assert path.startswith("media/marca/dkasa-logo-") and path.endswith(f".{extension}")
    assert admin_client.get(f"/{path}").content == content
    assert admin_client.get("/api/v1/catalog").json()["project"]["brand"]["logo"] == path


def test_replacing_the_logo_deletes_the_previous_file(
    admin_client: TestClient, seeded_settings: Settings
) -> None:
    first = admin_client.put(LOGO, files={"logo": ("a", PNG, "image/png")}).json()["logo_path"]
    second = admin_client.put(LOGO, files={"logo": ("b", JPG, "image/jpeg")}).json()["logo_path"]

    files = {f.name for f in Path(seeded_settings.brand_dir).iterdir()}
    assert files == {Path(second).name}
    assert Path(first).name not in files


def test_removing_the_logo_deletes_the_file(
    admin_client: TestClient, seeded_settings: Settings
) -> None:
    admin_client.put(LOGO, files={"logo": ("a", PNG, "image/png")})

    response = admin_client.delete(LOGO)

    assert response.status_code == 200
    assert response.json().get("logo_path") is None
    assert list(Path(seeded_settings.brand_dir).iterdir()) == []


@pytest.mark.parametrize(
    "content",
    [b"", b"GIF89a" + b"\x00" * 16, b"<svg onload='x'></svg>", PNG + b"\x00" * MAX_LOGO],
)
def test_a_logo_that_is_not_a_small_png_jpg_or_webp_is_rejected(
    admin_client: TestClient, seeded_settings: Settings, content: bytes
) -> None:
    response = admin_client.put(LOGO, files={"logo": ("x", content, "image/png")})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_project_input"
    assert not Path(seeded_settings.brand_dir).exists() or not list(
        Path(seeded_settings.brand_dir).iterdir()
    )
