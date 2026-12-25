"""Traducción de los errores del dominio a respuestas HTTP (único lugar donde se hace)."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.domain.errors import (
    AdminAlreadyExists,
    AgencyNotFound,
    BaseRenderMissing,
    BriefProposalFailed,
    BriefProposalUnavailable,
    CatalogNotSeeded,
    ClientAlreadyRegistered,
    ClientNotFound,
    DniAlreadyRegistered,
    DomainError,
    InvalidChatMessage,
    InvalidClientInput,
    InvalidContact,
    InvalidDisplayName,
    InvalidProjectInput,
    InvalidSceneInput,
    InvalidTypologyInput,
    InvalidUnitsFile,
    InvalidUserInput,
    InvalidUsername,
    LastAdminProtected,
    NotAuthenticated,
    NotAuthorized,
    ProjectNotFound,
    RenderNotAddable,
    RenderNotFound,
    RenderRequestInProgress,
    RoomNotFound,
    TaskNotFound,
    TypologyAlreadyExists,
    UsernameAlreadyTaken,
    UserNotFound,
    WeakPassword,
    WrongCurrentPassword,
)

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    CatalogNotSeeded: status.HTTP_503_SERVICE_UNAVAILABLE,
    NotAuthenticated: status.HTTP_401_UNAUTHORIZED,
    ClientNotFound: status.HTTP_404_NOT_FOUND,
    TaskNotFound: status.HTTP_404_NOT_FOUND,
    ClientAlreadyRegistered: status.HTTP_409_CONFLICT,
    InvalidClientInput: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidTypologyInput: status.HTTP_422_UNPROCESSABLE_ENTITY,
    TypologyAlreadyExists: status.HTTP_409_CONFLICT,
    RoomNotFound: status.HTTP_404_NOT_FOUND,
    RenderNotFound: status.HTTP_404_NOT_FOUND,
    InvalidChatMessage: status.HTTP_422_UNPROCESSABLE_ENTITY,
    BaseRenderMissing: status.HTTP_409_CONFLICT,
    RenderRequestInProgress: status.HTTP_409_CONFLICT,
    RenderNotAddable: status.HTTP_409_CONFLICT,
    NotAuthorized: status.HTTP_403_FORBIDDEN,
    ProjectNotFound: status.HTTP_404_NOT_FOUND,
    InvalidProjectInput: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidSceneInput: status.HTTP_422_UNPROCESSABLE_ENTITY,
    BriefProposalUnavailable: status.HTTP_503_SERVICE_UNAVAILABLE,
    BriefProposalFailed: status.HTTP_502_BAD_GATEWAY,
    AgencyNotFound: status.HTTP_404_NOT_FOUND,
    InvalidUserInput: status.HTTP_422_UNPROCESSABLE_ENTITY,
    DniAlreadyRegistered: status.HTTP_409_CONFLICT,
    AdminAlreadyExists: status.HTTP_409_CONFLICT,
    LastAdminProtected: status.HTTP_409_CONFLICT,
    UsernameAlreadyTaken: status.HTTP_409_CONFLICT,
    InvalidUsername: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidDisplayName: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidContact: status.HTTP_422_UNPROCESSABLE_ENTITY,
    WeakPassword: status.HTTP_422_UNPROCESSABLE_ENTITY,
    WrongCurrentPassword: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidUnitsFile: status.HTTP_422_UNPROCESSABLE_ENTITY,
    UserNotFound: status.HTTP_404_NOT_FOUND,
}


def register_error_handlers(app: FastAPI) -> None:
    """Registra el manejador de errores del dominio.

    Args:
        app: aplicación en la que se registra.
    """
    app.add_exception_handler(DomainError, _handle_domain_error)  # type: ignore[arg-type]


def error_response(
    http_status: int, code: str, message: str, details: list[str] | None = None
) -> JSONResponse:
    """Arma la respuesta de error con el formato único ``{"error": {"code", "message"}}``.

    Args:
        http_status: código HTTP.
        code: identificador estable del error.
        message: explicación en español.
        details: lista de problemas, cuando el error tiene varios (por ejemplo, un archivo).
    """
    error: dict[str, object] = {"code": code, "message": message}
    if details:
        error["details"] = details
    return JSONResponse(status_code=http_status, content={"error": error})


async def _handle_domain_error(_request: Request, error: DomainError) -> JSONResponse:
    """Traduce un error del dominio a su respuesta HTTP."""
    http_status = STATUS_BY_ERROR.get(type(error), status.HTTP_500_INTERNAL_SERVER_ERROR)
    details = error.problems if isinstance(error, InvalidUnitsFile) else None
    return error_response(http_status, error.code, error.message, details)
