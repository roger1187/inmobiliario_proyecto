"""Servicio del catálogo del proyecto."""

from app.domain.catalog import Catalog
from app.domain.errors import CatalogNotSeeded
from app.domain.repositories import CatalogRepository


class CatalogService:
    """Entrega el catálogo (proyecto, tipologías, usos y paletas) que consume el frontend."""

    def __init__(self, catalog: CatalogRepository) -> None:
        """Crea el servicio.

        Args:
            catalog: repositorio desde el que se lee el catálogo.
        """
        self._catalog = catalog

    def get_catalog(self) -> Catalog:
        """Devuelve el catálogo del proyecto.

        Returns:
            El catálogo completo.

        Raises:
            CatalogNotSeeded: si la base de datos todavía no tiene el catálogo cargado.
        """
        catalog = self._catalog.get_catalog()
        if catalog is None:
            raise CatalogNotSeeded
        return catalog
