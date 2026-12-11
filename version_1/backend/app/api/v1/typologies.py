"""Ruta para crear una tipología (solo agentes con sesión)."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.api.v1.schemas.catalog import TypologySchema
from app.application.typology_service import MAX_CSV_BYTES, MAX_PDF_BYTES, TypologyService
from app.core.dependencies import get_current_session, get_typology_service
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
    plan_pdf: Annotated[UploadFile, File()],
    rooms_csv: Annotated[UploadFile, File()],
    service: Annotated[TypologyService, Depends(get_typology_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> TypologySchema:
    """Crea una tipología a partir de un título, el PDF del plano y el CSV de ambientes.

    Args:
        title: nombre de la tipología.
        plan_pdf: PDF del plano; cada página es un nivel.
        rooms_csv: CSV con una fila por ambiente.
        service: servicio de tipologías.
        session: sesión vigente del agente.

    Returns:
        La tipología creada, con la forma de ``TYPOLOGIES`` del catálogo. Sus imágenes
        referenciales se generan después, al validar la escena de cada ambiente.
    """
    typology = service.create(
        title,
        _read_limited(plan_pdf, MAX_PDF_BYTES),
        _read_limited(rooms_csv, MAX_CSV_BYTES),
        user_id=session.user.id,
        session_id=session.id,
    )
    return TypologySchema.from_domain(typology)


def _read_limited(upload: UploadFile, limit: int) -> bytes:
    """Lee un archivo subido sin pasar de ``limit`` bytes (el servicio rechaza el exceso)."""
    return upload.file.read(limit + 1)
