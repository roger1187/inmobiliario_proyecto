"""Rutas de la escena de los ambientes: contorno, cámara y ficha sobre la planta."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from sqlalchemy.orm import Session

from app.api.v1.schemas.scenes import (
    BriefProposalSchema,
    SavedSceneSchema,
    SceneGeometrySchema,
    SceneInputSchema,
    SceneSchema,
    ScenesSchema,
)
from app.application.room_scene_service import RoomSceneService
from app.config import Settings
from app.core.dependencies import (
    get_app_settings,
    get_current_session,
    get_room_scene_service,
    get_session,
)
from app.core.render_jobs import generate_render
from app.domain.users import ActiveSession

router = APIRouter(tags=["escenas de ambientes"])


@router.get("/typologies/{typology_code}/scenes", response_model=ScenesSchema)
def list_scenes(
    typology_code: str,
    service: Annotated[RoomSceneService, Depends(get_room_scene_service)],
    _session: Annotated[ActiveSession, Depends(get_current_session)],
) -> ScenesSchema:
    """Devuelve las escenas de los ambientes de una tipología.

    Args:
        typology_code: código de la tipología.
        service: servicio de escenas.
        _session: sesión vigente del agente (solo se exige).

    Returns:
        La escena de cada ambiente que la tiene, por código de ambiente, con la revisión de
        Claude de su imagen referencial si la tiene.
    """
    scenes = service.list_for_typology(typology_code)
    reviews = service.reviews_for_typology(typology_code)
    return ScenesSchema(
        scenes={
            code: SceneSchema.from_domain(scene, reviews.get(code))
            for code, scene in scenes.items()
        }
    )


@router.put("/typologies/{typology_code}/rooms/{room_code}/scene", response_model=SavedSceneSchema)
def save_scene(
    typology_code: str,
    room_code: str,
    body: SceneInputSchema,
    request: Request,
    background: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_app_settings)],
    db: Annotated[Session, Depends(get_session)],
    service: Annotated[RoomSceneService, Depends(get_room_scene_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> SavedSceneSchema:
    """Guarda la escena de un ambiente (solo administradores).

    Si se valida, la imagen referencial se genera después de responder; el frontend consulta
    el avance en ``GET /catalog``.

    Args:
        typology_code: código de la tipología.
        room_code: código del ambiente.
        body: contorno, cámara, ficha y si se valida.
        request: petición en curso (de ella sale la fábrica de sesiones).
        background: tareas que se ejecutan después de responder.
        settings: ajustes de la aplicación.
        db: sesión de base de datos de la petición (se confirma antes de lanzar la imagen).
        service: servicio de escenas.
        session: sesión vigente del usuario.

    Returns:
        La escena guardada y, si se validó, el render pendiente.
    """
    render_id = service.save(
        session.user,
        session.id,
        (typology_code, room_code),
        body.to_domain(),
        validate=body.generate,
    )
    if render_id is not None:
        db.commit()  # la imagen se genera en otra sesión: la escena debe estar guardada
        background.add_task(generate_render, request.app.state.session_factory, settings, render_id)
    scene = service.list_for_typology(typology_code)[room_code]
    return SavedSceneSchema(scene=SceneSchema.from_domain(scene), render_id=render_id)


@router.post(
    "/typologies/{typology_code}/rooms/{room_code}/scene/brief-proposal",
    response_model=BriefProposalSchema,
)
def propose_brief(
    typology_code: str,
    room_code: str,
    body: SceneGeometrySchema,
    service: Annotated[RoomSceneService, Depends(get_room_scene_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> BriefProposalSchema:
    """Pide a Claude la ficha del ambiente según el contorno y la cámara marcados.

    Solo administradores. No guarda nada: la ficha vuelve al editor para revisarla.

    Args:
        typology_code: código de la tipología.
        room_code: código del ambiente.
        body: contorno y cámara marcados.
        service: servicio de escenas.
        session: sesión vigente del usuario.

    Returns:
        La ficha propuesta.
    """
    outline, camera = body.geometry()
    brief = service.propose_brief(session.user, (typology_code, room_code), outline, camera)
    return BriefProposalSchema.from_domain(brief)
