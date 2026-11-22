"""Interfaces de los repositorios que necesitan los servicios."""

from typing import Protocol

from app.domain.catalog import Catalog


class CatalogRepository(Protocol):
    """Lectura del catálogo almacenado."""

    def get_catalog(self) -> Catalog | None:
        """Devuelve el catálogo del proyecto.

        Returns:
            El catálogo, o ``None`` si aún no se ha cargado.
        """
        ...
