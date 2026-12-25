"""Ruta pública con el nombre y la marca de una inmobiliaria (para su pantalla de ingreso)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.v1.schemas.agencies import PublicAgencySchema
from app.application.agency_directory_service import AgencyDirectoryService
from app.core.dependencies import get_agency_directory_service

router = APIRouter(prefix="/agencies", tags=["inmobiliarias"])


@router.get("/{slug}", response_model=PublicAgencySchema)
def get_agency(
    slug: str,
    service: Annotated[AgencyDirectoryService, Depends(get_agency_directory_service)],
) -> PublicAgencySchema:
    """Devuelve el nombre y la marca de una inmobiliaria.

    No exige sesión y solo expone lo que se ve en una pantalla pública: nunca los datos de
    contacto, el RUC ni la razón social.

    Args:
        slug: identificador de la inmobiliaria (el primer tramo de su enlace).
        service: servicio de consulta de inmobiliarias.

    Returns:
        Nombre, colores, tipografía y logo de la inmobiliaria.

    Raises:
        AgencyNotFound: si no existe (se responde ``404``).
    """
    return PublicAgencySchema.from_domain(service.get_by_slug(slug))
