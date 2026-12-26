"""Entrada y salida de las rutas de autenticación."""

from pydantic import BaseModel

from app.domain.enums import RoleCode
from app.domain.users import User


class ChangePasswordRequest(BaseModel):
    """Datos para que un usuario cambie su propia contraseña."""

    current_password: str
    new_password: str


class LoginRequest(BaseModel):
    """Credenciales de un agente y, opcionalmente, la inmobiliaria del enlace por el que entra."""

    username: str
    password: str
    agency: str | None = None


class UserSchema(BaseModel):
    """Datos del usuario autenticado (nunca incluye la clave ni su hash)."""

    id: int
    username: str
    display_name: str
    roles: list[RoleCode]
    is_admin: bool
    agency: str
    idle_timeout_minutes: int

    @classmethod
    def from_domain(cls, user: User, idle_timeout_minutes: int) -> "UserSchema":
        """Convierte el usuario del dominio a su forma pública.

        Args:
            user: usuario del dominio.
            idle_timeout_minutes: minutos sin actividad tras los cuales se cierra la sesión.

        Returns:
            El usuario listo para serializarse.
        """
        return cls(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            roles=sorted(user.roles),
            is_admin=user.is_admin,
            agency=user.agency_slug,
            idle_timeout_minutes=idle_timeout_minutes,
        )
