"""Rutas de departamentos: ver es para toda la inmobiliaria; cargar, solo del administrador."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.v1.schemas.units import UnitsOverviewSchema
from app.application.unit_csv import MAX_FILE_BYTES
from app.application.unit_service import UnitService
from app.core.dependencies import get_current_session, get_unit_service
from app.domain.users import ActiveSession

router = APIRouter(prefix="/projects/{slug}/units", tags=["departamentos"])

Service = Annotated[UnitService, Depends(get_unit_service)]
CurrentSession = Annotated[ActiveSession, Depends(get_current_session)]
CsvFile = Annotated[UploadFile, File()]


@router.get("", response_model=UnitsOverviewSchema)
def get_units(slug: str, service: Service, session: CurrentSession) -> UnitsOverviewSchema:
    """Devuelve los departamentos y las tipologías guardados de un proyecto.

    Args:
        slug: identificador del proyecto.
        service: servicio de departamentos.
        session: sesión vigente de cualquier usuario de la inmobiliaria (es solo lectura).

    Returns:
        Los departamentos (por piso y código) y todas las tipologías del proyecto.
    """
    return UnitsOverviewSchema.from_domain(service.overview(session.user, slug))


@router.post("/preview", response_model=UnitsOverviewSchema)
def preview_units(
    slug: str, file: CsvFile, service: Service, session: CurrentSession
) -> UnitsOverviewSchema:
    """Valida el CSV y muestra cómo quedaría, sin guardar nada.

    Args:
        slug: identificador del proyecto.
        file: CSV de departamentos.
        service: servicio de departamentos.
        session: sesión vigente; debe ser de un administrador.

    Returns:
        Los departamentos y tipologías tal como quedarían; ``422`` con la lista completa de
        problemas si el archivo no es válido.
    """
    content = file.file.read(MAX_FILE_BYTES + 1)
    return UnitsOverviewSchema.from_domain(service.preview(session.user, slug, content))


@router.put("", response_model=UnitsOverviewSchema)
def import_units(
    slug: str, file: CsvFile, service: Service, session: CurrentSession
) -> UnitsOverviewSchema:
    """Reemplaza los departamentos del proyecto por los del CSV.

    Args:
        slug: identificador del proyecto.
        file: CSV de departamentos.
        service: servicio de departamentos.
        session: sesión vigente; debe ser de un administrador.

    Returns:
        Los departamentos y tipologías guardados; ``422`` con la lista completa de problemas si
        el archivo no es válido (en ese caso no se guarda nada).
    """
    content = file.file.read(MAX_FILE_BYTES + 1)
    saved = service.import_units(session.user, session.id, slug, content)
    return UnitsOverviewSchema.from_domain(saved)
