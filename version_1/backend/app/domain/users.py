"""Entidades de usuarios y de la bitácora de cambios."""

from dataclasses import dataclass
from typing import Any

from app.domain.enums import AuditAction, RoleCode


@dataclass(frozen=True, slots=True)
class NewUser:
    """Datos para crear un usuario; la clave ya viene con hash."""

    username: str
    password_hash: str
    display_name: str
    email: str | None
    role: RoleCode
    agency_slug: str


@dataclass(frozen=True, slots=True)
class User:
    """Usuario del sistema (hoy, un agente inmobiliario de una inmobiliaria)."""

    id: int
    username: str
    display_name: str
    email: str | None
    role: RoleCode
    agency_slug: str
    is_active: bool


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
