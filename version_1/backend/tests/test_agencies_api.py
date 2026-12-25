from fastapi.testclient import TestClient

from tests.conftest import CREDENTIALS

PUBLIC_FIELDS = {
    "slug",
    "name",
    "brand_primary_color",
    "brand_secondary_color",
    "brand_accent_color",
    "brand_font",
    "logo_path",
}


def test_an_agency_is_public_and_only_shows_its_name_and_brand(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/v1/agencies/dkasa")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == PUBLIC_FIELDS
    assert (body["slug"], body["name"]) == ("dkasa", "Dkasa")
    assert body["brand_primary_color"] == "#C10230"


def test_an_unknown_agency_is_a_404(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/v1/agencies/otra")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "agency_not_found"


def test_login_through_the_link_of_the_users_agency_works(auth_client: TestClient) -> None:
    response = auth_client.post("/api/v1/auth/login", json={**CREDENTIALS, "agency": "dkasa"})

    assert response.status_code == 200


def test_login_through_the_link_of_another_agency_is_the_same_generic_401(
    auth_client: TestClient,
) -> None:
    wrong_agency = auth_client.post("/api/v1/auth/login", json={**CREDENTIALS, "agency": "otra"})
    wrong_password = auth_client.post(
        "/api/v1/auth/login", json={**CREDENTIALS, "password": "mala", "agency": "dkasa"}
    )

    assert wrong_agency.status_code == 401
    assert wrong_agency.json() == wrong_password.json()
    assert "set-cookie" not in wrong_agency.headers
