"""Entrada y salida de las rutas de autenticación."""

from pydantic import BaseModel

from app.domain.enums import RoleCode
from app.domain.users import User


class LoginRequest(BaseModel):
    """Credenciales de un agente."""

    username: str
    password: str


class UserSchema(BaseModel):
    """Datos del usuario autenticado (nunca incluye la clave ni su hash)."""

    id: int
    username: str
    display_name: str
    roles: list[RoleCode]
    is_admin: bool
    agency: str

    @classmethod
    def from_domain(cls, user: User) -> "UserSchema":
        """Convierte el usuario del dominio a su forma pública.

        Args:
            user: usuario del dominio.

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
        )
