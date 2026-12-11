import pytest
from fastapi.testclient import TestClient

FRONTEND_FILES = [
    "/css/styles.css",
    "/css/cliente.css",
    "/js/main.js",
    "/js/marca.js",
    "/js/proyectos.js",
    "/js/illustrations.js",
    "/js/asistente.js",
    "/js/escenas.js",
    "/js/publicacion.js",
    "/js/clientes.js",
    "/js/graficos.js",
    "/js/analitica.js",
    "/js/clientes-analitica.js",
    "/js/cliente.js",
    "/js/app.js",
    "/js/tipologias.js",
    "/js/visibilidad.js",
]


def test_root_serves_the_portal_page(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Portal inmobiliario" in response.text


@pytest.mark.parametrize("path", FRONTEND_FILES)
def test_static_files_are_served(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200


def test_api_routes_take_precedence_over_static_files(client: TestClient) -> None:
    assert client.get("/api/v1/health").headers["content-type"] == "application/json"


@pytest.mark.parametrize("path", ["/", "/js/app.js", "/js/asistente.js", "/css/styles.css"])
def test_the_frontend_files_are_revalidated_on_every_load(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["etag"]
    assert client.get(path, headers={"If-None-Match": response.headers["etag"]}).status_code == 304
