"""Rutas de gestión de trabajadores: solo las puede usar un administrador."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.v1.schemas.users import (
    CreateUserRequest,
    UserFields,
    UserSavedSchema,
    UserSchema,
)
from app.application.user_admin_service import UserAdminService
from app.core.dependencies import get_current_session, get_user_admin_service
from app.domain.users import ActiveSession

router = APIRouter(prefix="/users", tags=["gestión de usuarios"])

AdminService = Annotated[UserAdminService, Depends(get_user_admin_service)]
CurrentSession = Annotated[ActiveSession, Depends(get_current_session)]


@router.get("", response_model=list[UserSchema])
def list_users(service: AdminService, session: CurrentSession) -> list[UserSchema]:
    """Lista los trabajadores de la inmobiliaria del administrador.

    Args:
        service: servicio de gestión de trabajadores.
        session: sesión vigente; debe ser de un administrador.

    Returns:
        Los trabajadores de su inmobiliaria.
    """
    return [UserSchema.from_domain(user) for user in service.list_users(session.user)]


@router.post("", response_model=UserSavedSchema, status_code=status.HTTP_201_CREATED)
def create_user(
    body: CreateUserRequest, service: AdminService, session: CurrentSession
) -> UserSavedSchema:
    """Registra a un trabajador y le avisa por correo.

    Args:
        body: datos del trabajador y su clave inicial.
        service: servicio de gestión de trabajadores.
        session: sesión vigente; debe ser de un administrador.

    Returns:
        El trabajador creado y el estado del correo (``sent``, ``not_configured`` o ``failed``).
    """
    result = service.create_user(session.user, session.id, body.to_data(body.username))
    return UserSavedSchema.from_result(result)


@router.put("/{user_id}", response_model=UserSavedSchema)
def update_user(
    user_id: int, body: UserFields, service: AdminService, session: CurrentSession
) -> UserSavedSchema:
    """Edita a un trabajador y le avisa por correo.

    Args:
        user_id: trabajador a editar.
        body: datos nuevos; una clave vacía deja la actual.
        service: servicio de gestión de trabajadores.
        session: sesión vigente; debe ser de un administrador.

    Returns:
        El trabajador actualizado y el estado del correo.

    """
    result = service.update_user(session.user, session.id, user_id, body.to_data())
    return UserSavedSchema.from_result(result)


@router.delete("/{user_id}", response_model=UserSchema)
def deactivate_user(user_id: int, service: AdminService, session: CurrentSession) -> UserSchema:
    """Da de baja a un trabajador: queda inactivo con la fecha de la baja; no se borra.

    Args:
        user_id: trabajador a dar de baja.
        service: servicio de gestión de trabajadores.
        session: sesión vigente; debe ser de un administrador.

    Returns:
        El trabajador, ya inactivo.
    """
    return UserSchema.from_domain(service.deactivate_user(session.user, session.id, user_id))
