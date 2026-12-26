"""Esquemas de la gestión de trabajadores (solo el administrador los usa)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.application.user_admin_service import UserData, UserSaveResult
from app.domain.notifications import NotificationStatus
from app.domain.users import User


class UserFields(BaseModel):
    """Datos que el administrador escribe de un trabajador."""

    first_name: str
    last_name: str
    dni: str
    email: str
    phone: str
    profile: str = Field(pattern="^(admin|agent)$")
    project_slug: str | None = None
    password: str | None = None
    is_active: bool = True

    def to_data(self, username: str = "") -> UserData:
        """Convierte el cuerpo recibido en los datos del servicio.

        Args:
            username: usuario para ingresar; al editar no se usa (el usuario no cambia).

        Returns:
            Los datos del formulario listos para el servicio.
        """
        return UserData(
            username=username,
            first_name=self.first_name,
            last_name=self.last_name,
            dni=self.dni,
            email=self.email,
            phone=self.phone,
            is_admin=self.profile == "admin",
            project_slug=self.project_slug,
            password=self.password,
            is_active=self.is_active,
        )


class CreateUserRequest(UserFields):
    """Datos para registrar a un trabajador: además lleva el usuario con el que ingresa."""

    username: str


class UserSchema(BaseModel):
    """Un trabajador tal como lo ve el administrador (nunca incluye su clave)."""

    id: int
    username: str
    display_name: str
    first_name: str
    last_name: str
    dni: str | None
    email: str | None
    phone: str | None
    profile: str
    project_slug: str | None
    is_active: bool
    deactivated_at: datetime | None
    last_login_at: datetime | None
    last_activity_at: datetime | None

    @classmethod
    def from_domain(cls, user: User) -> "UserSchema":
        """Convierte un usuario del dominio a su forma de respuesta.

        Args:
            user: usuario del dominio.

        Returns:
            El trabajador listo para serializarse.
        """
        return cls(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            first_name=user.first_name or user.display_name,
            last_name=user.last_name or "",
            dni=user.dni,
            email=user.email,
            phone=user.phone,
            profile="admin" if user.is_admin else "agent",
            project_slug=user.project_slug,
            is_active=user.is_active,
            deactivated_at=user.deactivated_at,
            last_login_at=user.last_login_at,
            last_activity_at=user.last_activity_at,
        )


class UserSavedSchema(BaseModel):
    """El trabajador guardado y qué pasó con el correo que se le envió."""

    user: UserSchema
    notification: NotificationStatus

    @classmethod
    def from_result(cls, result: UserSaveResult) -> "UserSavedSchema":
        """Convierte el resultado del servicio a su forma de respuesta.

        Args:
            result: trabajador guardado y estado del correo.

        Returns:
            La respuesta lista para serializarse.
        """
        return cls(user=UserSchema.from_domain(result.user), notification=result.notification)
