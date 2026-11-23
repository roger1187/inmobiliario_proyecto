"""Interfaces de los repositorios que necesitan los servicios."""

from datetime import datetime
from typing import Protocol

from app.domain.catalog import Catalog
from app.domain.users import ActiveSession, AuditEntry, Credentials, NewUser, User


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

    def get_credentials(self, username: str) -> Credentials | None:
        """Busca un usuario activo por su nombre, con el hash de su clave.

        Args:
            username: nombre de usuario ya normalizado.

        Returns:
            El usuario y su hash, o ``None`` si no existe o está desactivado.
        """
        ...

    def mark_login(self, user_id: int, at: datetime) -> None:
        """Guarda la fecha del último inicio de sesión.

        Args:
            user_id: usuario que inició sesión.
            at: momento del inicio de sesión (UTC).
        """
        ...


class SessionRepository(Protocol):
    """Almacenamiento de sesiones de usuario (solo se guarda el hash del token)."""

    def add(
        self,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
        ip_masked: str | None,
        user_agent: str | None,
    ) -> int:
        """Crea una sesión.

        Args:
            user_id: dueño de la sesión.
            token_hash: hash del token de la cookie.
            expires_at: vencimiento (UTC).
            ip_masked: IP con el último tramo oculto.
            user_agent: navegador, recortado.

        Returns:
            El identificador de la sesión.
        """
        ...

    def get_active(self, token_hash: str, now: datetime) -> ActiveSession | None:
        """Busca una sesión vigente y marca su última actividad.

        Args:
            token_hash: hash del token de la cookie.
            now: momento actual (UTC).

        Returns:
            La sesión si existe, no venció, no fue revocada y su usuario sigue activo.
        """
        ...

    def revoke(self, session_id: int, at: datetime) -> None:
        """Revoca una sesión.

        Args:
            session_id: sesión a revocar.
            at: momento de la revocación (UTC).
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
