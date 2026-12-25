from fastapi.testclient import TestClient

from tests.test_typologies_api import post_typology

PROJECT = "/api/v1/projects/magna/units"
HEADER = "dpto,tipologia,piso,precio,area_m2,estado,niveles"
ROWS = [
    "101,Flat 1 dormitorio,1,250000,35.10,provisional,",
    "102,Flat 1 dormitorio,1,250000,35.10,,",
    "103,Flat 3 dormitorios,1,400000,67.47,oficial,",
    "1101,Penthouse,11,500000,129.28,provisional,2",
]


def csv_file(*rows: str, header: str = HEADER) -> dict[str, tuple[str, bytes, str]]:
    body = "\r\n".join([header, *rows]) + "\r\n"
    return {"file": ("departamentos.csv", body.encode("utf-8"), "text/csv")}


def test_an_agent_can_only_read_the_units(
    agent_client: TestClient, auth_client: TestClient
) -> None:
    assert agent_client.get(PROJECT).status_code == 200
    assert agent_client.post(f"{PROJECT}/preview", files=csv_file(*ROWS)).status_code == 403
    assert agent_client.put(PROJECT, files=csv_file(*ROWS)).status_code == 403
    auth_client.post("/api/v1/auth/logout")
    assert auth_client.get(PROJECT).status_code == 401


def test_the_admin_previews_and_then_saves_the_units(admin_client: TestClient) -> None:
    preview = admin_client.post(f"{PROJECT}/preview", files=csv_file(*ROWS))

    assert preview.status_code == 200
    assert len(preview.json()["units"]) == 4
    assert admin_client.get(PROJECT).json()["units"] == []  # la vista previa no guarda

    saved = admin_client.put(PROJECT, files=csv_file(*ROWS))

    assert saved.status_code == 200
    body = saved.json()
    assert [u["code"] for u in body["units"]] == ["101", "102", "103", "1101"]
    assert body["units"][1]["data_status"] == "provisional"  # vacío es provisional
    by_code = {t["code"]: t for t in body["typologies"]}
    assert by_code["flat-1d"]["has_plan"] is True  # se reutilizó la existente por nombre
    assert by_code["penthouse"] == {
        "code": "penthouse",
        "name": "Penthouse",
        "levels": 2,
        "has_plan": False,
    }
    assert admin_client.get(PROJECT).json() == body


def test_a_new_upload_replaces_the_previous_units(admin_client: TestClient) -> None:
    admin_client.put(PROJECT, files=csv_file(*ROWS))

    again = admin_client.put(PROJECT, files=csv_file("201,Flat 1 dormitorio,2,260000,35.10,,"))

    assert [u["code"] for u in again.json()["units"]] == ["201"]
    assert "penthouse" in {t["code"] for t in again.json()["typologies"]}  # no se borra


def test_every_problem_of_the_file_is_listed_and_nothing_is_saved(
    admin_client: TestClient,
) -> None:
    bad = csv_file(
        "101,Flat 1 dormitorio,1,250000,35.10,,",
        "101,Flat 1 dormitorio,1,250000,35.10,,",
        "102,,99,abc,0,raro,",
        ",Dúplex,2,,xx,,5",
    )

    response = admin_client.put(PROJECT, files=bad)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "invalid_units_file"
    assert len(error["details"]) == 3
    assert "repetido" in error["details"][0]
    assert "tipología" in error["details"][1] and "piso" in error["details"][1]
    assert admin_client.get(PROJECT).json()["units"] == []


def test_the_file_needs_its_required_columns(admin_client: TestClient) -> None:
    response = admin_client.put(PROJECT, files=csv_file("1,2", header="a,b"))

    assert response.status_code == 422
    assert "faltan las columnas" in response.json()["error"]["details"][0]


def test_semicolons_windows_encoding_and_decimal_commas_are_accepted(
    admin_client: TestClient,
) -> None:
    body = "dpto;tipologia;piso;area_m2\r\n101;Dúplex;3;129,28\r\n".encode("cp1252")

    response = admin_client.put(PROJECT, files={"file": ("d.csv", body, "text/csv")})

    assert response.status_code == 200
    unit = response.json()["units"][0]
    assert (unit["typology_name"], unit["area_m2"], unit["price_pen"]) == ("Dúplex", 129.28, None)


def test_an_unknown_project_is_not_found(admin_client: TestClient) -> None:
    response = admin_client.get("/api/v1/projects/otro/units")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "project_not_found")


def test_a_pending_typology_is_hidden_from_the_catalog_until_its_plan_is_loaded(
    admin_client: TestClient,
) -> None:
    admin_client.put(PROJECT, files=csv_file("301,Flat 1 dormitorio tipo B,3,,40.00,,"))
    codes = [t["id"] for t in admin_client.get("/api/v1/catalog").json()["typologies"]]
    assert "flat-1-dormitorio-tipo-b" not in codes

    created = post_typology(admin_client)  # el mismo título: completa la pendiente

    assert created.status_code == 201
    codes = [t["id"] for t in admin_client.get("/api/v1/catalog").json()["typologies"]]
    assert codes.count("flat-1-dormitorio-tipo-b") == 1
    info = {t["code"]: t for t in admin_client.get(PROJECT).json()["typologies"]}
    assert info["flat-1-dormitorio-tipo-b"]["has_plan"] is True
    assert post_typology(admin_client).status_code == 409  # ya con plano, es un duplicado
