"""Entidades de la generación de imágenes realistas."""

from dataclasses import dataclass

from app.domain.catalog import Plan
from app.domain.enums import RenderStatus
from app.domain.scenes import RoomScene


@dataclass(frozen=True, slots=True)
class RenderJob:
    """Todo lo necesario para generar la imagen realista de un ambiente.

    Attributes:
        render_id: identificador del render que se completa.
        typology_code: código de la tipología.
        typology_name: nombre de la tipología.
        room_code: código del ambiente.
        room_name: nombre del ambiente.
        width: ancho aproximado, en metros.
        length: largo aproximado, en metros.
        area: área aproximada, en metros cuadrados.
        plan: planta de la tipología que se envía como referencia.
        scene: escena del ambiente; ``None`` si todavía no se preparó.
        status: estado actual del render.
    """

    render_id: int
    typology_code: str
    typology_name: str
    room_code: str
    room_name: str
    width: float
    length: float
    area: float
    plan: Plan
    scene: RoomScene | None
    status: RenderStatus


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    """Imagen devuelta por el generador.

    Attributes:
        data: contenido de la imagen.
        mime_type: tipo de la imagen (por ejemplo, ``image/png``).
    """

    data: bytes
    mime_type: str


@dataclass(frozen=True, slots=True)
class PlanReferences:
    """Imágenes del plano que acompañan al prompt para ubicar el ambiente.

    Attributes:
        marked_plan: planta completa, en PNG, con el contorno del ambiente marcado.
        camera_view: ampliación del ambiente, en PNG, con la cámara y su cono de visión.
    """

    marked_plan: bytes
    camera_view: bytes
