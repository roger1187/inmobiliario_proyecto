"""Entidades de la generación de imágenes realistas."""

from dataclasses import dataclass

from app.domain.catalog import Plan
from app.domain.enums import RenderStatus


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
