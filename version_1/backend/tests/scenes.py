"""Ayudas de prueba: cuerpos de escena válidos y preparación de los ambientes por la API."""

from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response

from app.domain.enums import SceneStatus
from app.domain.scenes import Camera, Point, RoomBrief, RoomScene

SQUARE = [{"x": 0.1, "y": 0.1}, {"x": 0.9, "y": 0.1}, {"x": 0.9, "y": 0.9}, {"x": 0.1, "y": 0.9}]
CAMERA = {"x": 0.5, "y": 0.8, "angle": 0.0}
BRIEF = {
    "camera": "En la entrada, mirando hacia la ventana.",
    "foreground": "Alfombra clara.",
    "left_wall": "Muro liso con un mueble de TV.",
    "right_wall": "Sofá gris contra la pared.",
    "background": "Una ventana de 1,5 m.",
    "forbidden": "No hay balcón.",
}
VALID_SCENE = RoomScene(
    outline=tuple(Point(p["x"], p["y"]) for p in SQUARE),
    camera=Camera(Point(CAMERA["x"], CAMERA["y"]), CAMERA["angle"]),
    brief=RoomBrief(**BRIEF),
    status=SceneStatus.VALIDATED,
)


def scene_url(typology: str, room: str) -> str:
    return f"/api/v1/typologies/{typology}/rooms/{room}/scene"


def scene_body(*, generate: bool = True, **changes: Any) -> dict[str, Any]:
    """Cuerpo válido de ``PUT .../scene``; ``changes`` reemplaza partes."""
    return {"outline": SQUARE, "camera": CAMERA, "brief": BRIEF, "generate": generate} | changes


def save_scene(client: TestClient, typology: str, room: str, **changes: Any) -> Response:
    return client.put(scene_url(typology, room), json=scene_body(**changes))


def prepare_rooms(client: TestClient, typology: str) -> None:
    """Valida la escena de cada ambiente visualizable (se generan sus referenciales)."""
    catalog = client.get("/api/v1/catalog").json()
    rooms = next(t for t in catalog["typologies"] if t["id"] == typology)["rooms"]
    for room in rooms:
        if room.get("kind"):
            assert save_scene(client, typology, room["id"]).status_code == 200
