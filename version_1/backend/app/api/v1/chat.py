"""Rutas del chat del asistente de cada ambiente (solo agentes con sesión)."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.v1.schemas.chat import ChatRenderSchema, ChatRequestSchema, ChatSchema
from app.application.room_chat_service import RoomChatService
from app.config import Settings
from app.core.dependencies import (
    get_app_settings,
    get_chat_service,
    get_current_session,
    get_session,
)
from app.core.render_jobs import generate_chat_reply
from app.domain.users import ActiveSession

router = APIRouter(tags=["chat del asistente"])

CHAT_PATH = "/typologies/{typology_code}/rooms/{room_code}/chat"


@router.get(CHAT_PATH, response_model=ChatSchema, response_model_exclude_none=True)
def get_chat(
    typology_code: str,
    room_code: str,
    service: Annotated[RoomChatService, Depends(get_chat_service)],
    _session: Annotated[ActiveSession, Depends(get_current_session)],
) -> ChatSchema:
    """Devuelve el chat de un ambiente.

    Args:
        typology_code: código de la tipología.
        room_code: código del ambiente.
        service: servicio del chat.
        _session: sesión vigente del agente (exige haber iniciado sesión).

    Returns:
        Los últimos mensajes, con el estado de las imágenes.
    """
    return ChatSchema.from_domain(service.history(typology_code, room_code))


@router.post(
    CHAT_PATH,
    response_model=ChatSchema,
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    typology_code: str,
    room_code: str,
    body: ChatRequestSchema,
    request: Request,
    background: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_app_settings)],
    db: Annotated[Session, Depends(get_session)],
    service: Annotated[RoomChatService, Depends(get_chat_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> ChatSchema:
    """Registra un pedido del agente; la imagen se genera después de responder.

    Args:
        typology_code: código de la tipología.
        room_code: código del ambiente.
        body: el pedido.
        request: petición en curso (de ella sale la fábrica de sesiones).
        background: tareas que se ejecutan después de responder.
        settings: ajustes de la aplicación.
        db: sesión de base de datos de la petición (se confirma antes de lanzar la imagen).
        service: servicio del chat.
        session: sesión vigente del agente.

    Returns:
        El chat con el pedido y la respuesta del asistente pendiente de generar.
    """
    render_id = service.send(
        typology_code, room_code, body.message, user_id=session.user.id, session_id=session.id
    )
    db.commit()  # la imagen se genera en otra sesión: el pedido debe estar guardado
    background.add_task(generate_chat_reply, request.app.state.session_factory, settings, render_id)
    return ChatSchema.from_domain(service.history(typology_code, room_code))


@router.post(
    "/renders/{render_id}/alternative",
    response_model=ChatRenderSchema,
    response_model_exclude_none=True,
)
def add_alternative(
    render_id: int,
    service: Annotated[RoomChatService, Depends(get_chat_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> ChatRenderSchema:
    """Agrega una imagen del chat como alternativa (opción de diseño) del ambiente.

    Args:
        render_id: identificador de la imagen.
        service: servicio del chat.
        session: sesión vigente del agente.

    Returns:
        La imagen, ya agregada.
    """
    render = service.add_alternative(render_id, user_id=session.user.id, session_id=session.id)
    return ChatRenderSchema.from_domain(render)
