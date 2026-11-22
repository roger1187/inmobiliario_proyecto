"""Errores propios del dominio.

Se traducen a respuestas HTTP en un único lugar (``app/api/errors.py``).
"""


class DomainError(Exception):
    """Base de los errores de negocio.

    Attributes:
        code: identificador estable del error, apto para que el frontend lo interprete.
        message: explicación en español para mostrar al usuario.
    """

    code = "domain_error"

    def __init__(self, message: str) -> None:
        """Crea el error.

        Args:
            message: explicación en español.
        """
        super().__init__(message)
        self.message = message


class CatalogNotSeeded(DomainError):
    """La base de datos no tiene el catálogo del proyecto cargado."""

    code = "catalog_not_seeded"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("El catálogo aún no está cargado. Ejecuta: python -m scripts.seed")
