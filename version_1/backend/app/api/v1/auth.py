"""Rutas de autenticación de agentes (sesión por cookie ``HttpOnly``)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse

from app.api.errors import error_response
from app.api.v1.schemas.auth import ChangePasswordRequest, LoginRequest, UserSchema
from app.application.auth_service import AuthService
from app.config import AppEnv, Settings
from app.core.dependencies import (
    SESSION_COOKIE,
    get_app_settings,
    get_auth_service,
    get_current_session,
)
from app.core.privacy import mask_ip
from app.domain.users import ActiveSession

router = APIRouter(prefix="/auth", tags=["autenticación"])

INVALID_CREDENTIALS_CODE = "invalid_credentials"
INVALID_CREDENTIALS_MESSAGE = "Usuario o clave incorrectos."


@router.post("/login", response_model=UserSchema)
def login(
    body: LoginRequest,
    request: Request,
    auth: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> Response:
    """Inicia sesión y entrega la cookie de sesión.

    Args:
        body: usuario y clave.
        request: petición en curso (de ella salen la IP y el navegador).
        auth: servicio de autenticación.
        settings: ajustes de la aplicación.

    Returns:
        Los datos del usuario, con la cookie ``portal_session`` (dura hasta cerrar el navegador;
        el servidor la vence por inactividad); o un ``401`` genérico
        (el mismo mensaje para usuario inexistente y clave incorrecta).
    """
    client_ip = request.client.host if request.client else None
    result = auth.login(
        body.username,
        body.password,
        ip_masked=mask_ip(client_ip),
        user_agent=request.headers.get("user-agent"),
        agency_slug=body.agency,
    )
    if result is None:
        return error_response(
            status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS_CODE, INVALID_CREDENTIALS_MESSAGE
        )
    response = JSONResponse(
        UserSchema.from_domain(result.user, settings.session_idle_minutes).model_dump(mode="json")
    )
    response.set_cookie(
        SESSION_COOKIE,
        result.token,
        httponly=True,
        samesite="lax",
        secure=settings.app_env is AppEnv.PRODUCTION,
    )
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, auth: Annotated[AuthService, Depends(get_auth_service)]) -> Response:
    """Cierra la sesión y borra la cookie (no falla si la sesión ya no era válida).

    Args:
        request: petición en curso.
        auth: servicio de autenticación.

    Returns:
        Una respuesta vacía que borra la cookie.
    """
    auth.logout(request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE)
    return response


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
    session: Annotated[ActiveSession, Depends(get_current_session)],
) -> Response:
    """Cambia la contraseña del usuario con sesión; debe escribir la actual.

    Args:
        body: contraseña actual y contraseña nueva.
        auth: servicio de autenticación.
        session: sesión vigente.

    Returns:
        Una respuesta vacía si se cambió; ``422`` si la actual no es correcta o la nueva es débil.
    """
    auth.change_password(session.user, session.id, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserSchema)
def me(
    session: Annotated[ActiveSession, Depends(get_current_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> UserSchema:
    """Devuelve el usuario de la sesión vigente.

    Args:
        session: sesión vigente (consultar esta ruta cuenta como actividad).
        settings: ajustes de la aplicación.

    Returns:
        Los datos del usuario y los minutos de inactividad que tolera la sesión.
    """
    return UserSchema.from_domain(session.user, settings.session_idle_minutes)
