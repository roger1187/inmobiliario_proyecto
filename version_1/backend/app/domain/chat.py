"""Entidades del chat del asistente: pedidos del agente y las imágenes que generan."""

from dataclasses import dataclass

from app.domain.enums import ChatRole, RenderStatus
from app.domain.scenes import RoomBrief


@dataclass(frozen=True, slots=True)
class ChatRender:
    """Imagen generada por un pedido del chat.

    Attributes:
        id: identificador del render.
        name: nombre de la opción (lo propone el asistente).
        status: ``PENDING`` mientras se genera, ``READY`` si hay imagen, ``FAILED`` si falló.
        image_path: ruta pública de la imagen; ``None`` hasta que esté lista.
        error: motivo del fallo, en español; ``None`` si no falló.
        added: ``True`` si ya se agregó como alternativa del ambiente.
    """

    id: int
    name: str
    status: RenderStatus
    image_path: str | None
    error: str | None
    added: bool


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Mensaje del chat de un ambiente; el del asistente puede traer una imagen."""

    id: int
    role: ChatRole
    text: str
    render: ChatRender | None


@dataclass(frozen=True, slots=True)
class RoomContext:
    """Lo que se sabe de un ambiente para pedirle una imagen a Gemini.

    Attributes:
        room_id: identificador del ambiente en la base de datos.
        typology_code: código de la tipología.
        typology_name: nombre de la tipología.
        room_code: código del ambiente.
        room_name: nombre del ambiente.
        width: ancho aproximado, en metros.
        length: largo aproximado, en metros.
        area: área aproximada, en metros cuadrados.
        base_image_path: imagen referencial del ambiente (su primera opción), si está lista;
            ``None`` si todavía no la hay o se está regenerando.
        brief: ficha validada del ambiente; ``None`` si no tiene.
    """

    room_id: int
    typology_code: str
    typology_name: str
    room_code: str
    room_name: str
    width: float
    length: float
    area: float
    base_image_path: str | None
    brief: RoomBrief | None = None


@dataclass(frozen=True, slots=True)
class DraftJob:
    """Un pedido del chat pendiente de generar.

    Attributes:
        render_id: identificador del render borrador que se completa.
        request: lo que escribió el agente.
        context: datos del ambiente.
        status: estado actual del render.
    """

    render_id: int
    request: str
    context: RoomContext
    status: RenderStatus


@dataclass(frozen=True, slots=True)
class Interpretation:
    """El pedido del agente, ya convertido en instrucciones para el generador de imágenes.

    Attributes:
        title: nombre corto de la opción.
        instructions: cambios visuales concretos que debe aplicar el generador.
        reply: respuesta breve para el agente.
    """

    title: str
    instructions: str
    reply: str
