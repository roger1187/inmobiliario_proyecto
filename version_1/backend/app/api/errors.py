"""Traducción de los errores del dominio a respuestas HTTP (único lugar donde se hace)."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.domain.errors import CatalogNotSeeded, DomainError

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    CatalogNotSeeded: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def register_error_handlers(app: FastAPI) -> None:
    """Registra el manejador de errores del dominio.

    Args:
        app: aplicación en la que se registra.
    """
    app.add_exception_handler(DomainError, _handle_domain_error)  # type: ignore[arg-type]


async def _handle_domain_error(_request: Request, error: DomainError) -> JSONResponse:
    """Responde con el formato único ``{"error": {"code", "message"}}``."""
    http_status = STATUS_BY_ERROR.get(type(error), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return JSONResponse(
        status_code=http_status,
        content={"error": {"code": error.code, "message": error.message}},
    )
