"""Entidades de usuarios y de la bitácora de cambios."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.domain.enums import AuditAction, RoleCode


@dataclass(frozen=True, slots=True)
class NewUser:
    """Datos para crear un usuario; la clave ya viene con hash."""

    username: str
    password_hash: str
    display_name: str
    email: str | None
    phone: str | None
    role: RoleCode
    agency_slug: str
    dni: str | None = None
    project_slug: str | None = None
    is_admin: bool = False
    first_name: str | None = None
    last_name: str | None = None


@dataclass(frozen=True, slots=True)
class UserChanges:
    """Datos nuevos de un trabajador al editarlo; ``password_hash`` ``None`` deja la clave igual."""

    display_name: str
    dni: str | None
    email: str | None
    phone: str | None
    is_admin: bool
    project_slug: str | None
    is_active: bool
    password_hash: str | None = None
    first_name: str | None = None
    last_name: str | None = None


@dataclass(frozen=True, slots=True)
class User:
    """Usuario del sistema (agente inmobiliario y, si corresponde, administrador)."""

    id: int
    username: str
    display_name: str
    email: str | None
    phone: str | None
    roles: frozenset[RoleCode]
    agency_slug: str
    is_active: bool
    dni: str | None = None
    project_slug: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    deactivated_at: datetime | None = None
    last_login_at: datetime | None = None
    last_activity_at: datetime | None = None

    @property
    def is_admin(self) -> bool:
        """Indica si el usuario tiene el rol de administrador."""
        return RoleCode.ADMIN in self.roles


@dataclass(frozen=True, slots=True)
class Credentials:
    """Usuario junto con el hash de su clave, para verificar un inicio de sesión."""

    user: User
    password_hash: str


@dataclass(frozen=True, slots=True)
class ActiveSession:
    """Sesión vigente de un usuario."""

    id: int
    user: User


@dataclass(frozen=True, slots=True)
class LoginResult:
    """Resultado de un inicio de sesión correcto.

    Attributes:
        user: el usuario autenticado.
        session_id: identificador de la sesión creada.
        token: token en texto plano que viaja en la cookie (solo se guarda su hash).
        expires_at: cuándo vence la sesión si no hay actividad.
    """

    user: User
    session_id: int
    token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class AuditEntry:
    """Un cambio o suceso que se guarda en la bitácora.

    Attributes:
        action: qué ocurrió.
        user_id: quién lo hizo; ``None`` si no hay usuario (por ejemplo, un login fallido).
        session_id: en qué sesión del usuario ocurrió.
        entity: tipo de dato afectado (por ejemplo, ``"publication"``).
        entity_id: identificador del dato afectado.
        detail: qué cambió; nunca datos personales ni secretos.
    """

    action: AuditAction
    user_id: int | None = None
    session_id: int | None = None
    entity: str | None = None
    entity_id: str | None = None
    detail: dict[str, Any] | None = None
