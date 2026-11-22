"""Interfaces de los repositorios que necesitan los servicios."""

from typing import Protocol

from app.domain.catalog import Catalog
from app.domain.users import AuditEntry, NewUser, User


class CatalogRepository(Protocol):
    """Lectura del catálogo almacenado."""

    def get_catalog(self) -> Catalog | None:
        """Devuelve el catálogo del proyecto.

        Returns:
            El catálogo, o ``None`` si aún no se ha cargado.
        """
        ...


class UserRepository(Protocol):
    """Almacenamiento de usuarios."""

    def add(self, new_user: NewUser) -> User:
        """Guarda un usuario nuevo.

        Args:
            new_user: datos del usuario, con la clave ya en hash.

        Returns:
            El usuario guardado, con su identificador.

        Raises:
            RoleNotFound: si el rol no existe.
            AgencyNotFound: si la inmobiliaria no existe.
            UsernameAlreadyTaken: si el nombre de usuario ya existe.
        """
        ...


class AuditLogRepository(Protocol):
    """Almacenamiento de la bitácora (solo se agregan entradas)."""

    def add(self, entry: AuditEntry) -> None:
        """Agrega una entrada a la bitácora.

        Args:
            entry: la entrada a guardar.
        """
        ...
