"""Logging estructurado con un identificador por petición."""

import logging
import uuid
from collections.abc import Awaitable, Callable
from contextvars import ContextVar

from fastapi import Request, Response

REQUEST_ID_HEADER = "X-Request-ID"
NO_REQUEST_ID = "-"
LOG_FORMAT = "%(asctime)s level=%(levelname)s request_id=%(request_id)s logger=%(name)s %(message)s"

_request_id: ContextVar[str] = ContextVar("request_id", default=NO_REQUEST_ID)


class RequestIdFilter(logging.Filter):
    """Agrega a cada registro el identificador de la petición en curso."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Anota el identificador en el registro.

        Args:
            record: registro de log que se está emitiendo.

        Returns:
            Siempre ``True``: el registro nunca se descarta.
        """
        record.request_id = _request_id.get()
        return True


def configure_logging(level: str) -> None:
    """Configura el logging de toda la aplicación.

    Args:
        level: nombre del nivel (``"INFO"``, ``"DEBUG"``…).

    Raises:
        ValueError: si el nivel no existe.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    handler.addFilter(RequestIdFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())


async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Asigna un identificador a la petición y lo devuelve en la cabecera de respuesta.

    Args:
        request: petición entrante.
        call_next: siguiente paso de la cadena de middleware.

    Returns:
        La respuesta, con la cabecera ``X-Request-ID``.
    """
    token = _request_id.set(uuid.uuid4().hex[:12])
    try:
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = _request_id.get()
        return response
    finally:
        _request_id.reset(token)
