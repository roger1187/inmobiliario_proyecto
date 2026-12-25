"""Ruta para crear una tipología (solo agentes con sesión)."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.schemas.catalog import TypologySchema
from app.application.typology_service import MAX_DXF_BYTES, MAX_PLAN_BYTES, TypologyService
from app.config import Settings
from app.core.dependencies import (
    get_app_settings,
    get_current_session,
    get_session,
    get_typology_service,
)
from app.core.render_jobs import prepare_typology_scenes
from app.domain.users import ActiveSession

router = APIRouter(tags=["tipologías"])


@router.post(
    "/typologies",
    response_model=TypologySchema,
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def create_typology(
    title: Annotated[str, Form()],
    plan_file: Annotated[UploadFile, File()],
    plan_dxf: Annotated[UploadFile, File()],
    request: Request,
    background: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_app_settings)],
    db: Annotated[Session, Depends(get_session)],
    service: Annotated[TypologyService, Depends(get_typology_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> TypologySchema:
    """Crea una tipología a partir de un título, el plano (PDF o imagen) y el DXF.

    Args:
        title: nombre de la tipología.
        plan_file: plano en PDF de una página o en imagen JPG o PNG.
        plan_dxf: DXF con los ambientes rotulados (nombre, medidas y área).
        request: petición en curso (de ella sale la fábrica de sesiones).
        background: tareas que se ejecutan después de responder.
        settings: ajustes de la aplicación.
        db: sesión de base de datos de la petición (se confirma antes de preparar las escenas).
        service: servicio de tipologías.
        session: sesión vigente del agente.

    Returns:
        La tipología creada, con la forma de ``TYPOLOGIES`` del catálogo. Después de responder,
        Claude ubica cada ambiente en el plano, prepara su escena y se generan sus imágenes
        referenciales con Gemini (solo con ``ANTHROPIC_API_KEY``; sin ella, las escenas se
        preparan a mano en Visualizar).
    """
    typology = service.create(
        title,
        _read_limited(plan_file, MAX_PLAN_BYTES),
        _read_limited(plan_dxf, MAX_DXF_BYTES),
        user_id=session.user.id,
        session_id=session.id,
    )
    db.commit()  # las escenas se preparan en otras sesiones: la tipología debe estar guardada
    background.add_task(
        prepare_typology_scenes,
        request.app.state.session_factory,
        settings,
        typology.code,
        {},  # el DXF no trae la ubicación de los ambientes: la propone Claude
        session.user.id,
        session.id,
    )
    return TypologySchema.from_domain(typology)


def _read_limited(upload: UploadFile, limit: int) -> bytes:
    """Lee un archivo subido sin pasar de ``limit`` bytes (el servicio rechaza el exceso)."""
    return upload.file.read(limit + 1)
