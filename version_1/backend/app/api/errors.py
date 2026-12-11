"""Traducción de los errores del dominio a respuestas HTTP (único lugar donde se hace)."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.domain.errors import (
    BaseRenderMissing,
    BriefProposalFailed,
    BriefProposalUnavailable,
    CatalogNotSeeded,
    DomainError,
    InvalidChatMessage,
    InvalidProjectInput,
    InvalidSceneInput,
    InvalidTypologyInput,
    NotAuthenticated,
    NotAuthorized,
    ProjectNotFound,
    RenderNotAddable,
    RenderNotFound,
    RenderRequestInProgress,
    RoomNotFound,
    TypologyAlreadyExists,
)

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    CatalogNotSeeded: status.HTTP_503_SERVICE_UNAVAILABLE,
    NotAuthenticated: status.HTTP_401_UNAUTHORIZED,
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
}


def register_error_handlers(app: FastAPI) -> None:
    """Registra el manejador de errores del dominio.

    Args:
        app: aplicación en la que se registra.
    """
    app.add_exception_handler(DomainError, _handle_domain_error)  # type: ignore[arg-type]


def error_response(http_status: int, code: str, message: str) -> JSONResponse:
    """Arma la respuesta de error con el formato único ``{"error": {"code", "message"}}``."""
    return JSONResponse(
        status_code=http_status, content={"error": {"code": code, "message": message}}
    )


async def _handle_domain_error(_request: Request, error: DomainError) -> JSONResponse:
    """Traduce un error del dominio a su respuesta HTTP."""
    http_status = STATUS_BY_ERROR.get(type(error), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return error_response(http_status, error.code, error.message)
