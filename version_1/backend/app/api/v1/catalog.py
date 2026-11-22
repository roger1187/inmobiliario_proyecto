"""Ruta pública del catálogo del proyecto."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.v1.schemas.catalog import CatalogSchema
from app.application.catalog_service import CatalogService
from app.core.dependencies import get_catalog_service

router = APIRouter(tags=["catálogo"])


@router.get("/catalog", response_model=CatalogSchema, response_model_exclude_none=True)
def get_catalog(
    service: Annotated[CatalogService, Depends(get_catalog_service)],
) -> CatalogSchema:
    """Devuelve el proyecto con sus tipologías, ambientes, usos y paletas.

    Args:
        service: servicio del catálogo.

    Returns:
        El catálogo, con la misma forma que ``PROJECT``, ``TYPOLOGIES``, ``USES`` y
        ``PALETTES`` del mockup.
    """
    return CatalogSchema.from_domain(service.get_catalog())
