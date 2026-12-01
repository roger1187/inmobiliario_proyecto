"""Ruta con la que el agente elige qué opciones de diseño puede ver el cliente."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.application.render_visibility_service import MAX_CHANGES, RenderVisibilityService
from app.core.dependencies import get_current_session, get_render_visibility_service
from app.domain.users import ActiveSession

router = APIRouter(tags=["visibilidad de opciones"])


class VisibilityChange(BaseModel):
    """Visibilidad nueva de una opción de diseño."""

    id: int
    visible: bool


class VisibilityRequest(BaseModel):
    """Opciones cuya visibilidad se cambia."""

    renders: list[VisibilityChange] = Field(max_length=MAX_CHANGES)


class VisibilityResult(BaseModel):
    """Opciones que cambiaron: las que pasaron a visibles y las que pasaron a ocultas."""

    shown: list[int]
    hidden: list[int]


@router.put("/typologies/{code}/visibility", response_model=VisibilityResult)
def set_visibility(
    code: str,
    body: VisibilityRequest,
    service: Annotated[RenderVisibilityService, Depends(get_render_visibility_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> VisibilityResult:
    """Elige qué opciones de una tipología puede ver el cliente cuando se publique.

    Args:
        code: código de la tipología.
        body: opciones y su nueva visibilidad.
        service: servicio de visibilidad.
        session: sesión vigente del agente.

    Returns:
        Los identificadores que pasaron a visibles y a ocultos.
    """
    changes = {change.id: change.visible for change in body.renders}
    shown, hidden = service.set_visibility(session.user, session.id, code, changes)
    return VisibilityResult(shown=shown, hidden=hidden)
