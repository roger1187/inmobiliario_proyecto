"""Ruta de salud: indica si el servidor y la base de datos responden."""

from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.engine import Engine

from app import __version__
from app.config import AppEnv, Settings
from app.core.dependencies import get_app_settings, get_engine
from app.infrastructure.db.engine import is_database_reachable

router = APIRouter(tags=["salud"])


class HealthStatus(StrEnum):
    """Estado general del servicio."""

    OK = "ok"
    DEGRADED = "degraded"


class HealthResponse(BaseModel):
    """Respuesta de ``GET /api/v1/health``.

    Attributes:
        status: ``ok`` si todo responde; ``degraded`` si la base de datos falla.
        version: versión del backend.
        environment: entorno de ejecución.
        database: si la base de datos respondió.
    """

    status: HealthStatus
    version: str
    environment: AppEnv
    database: bool


@router.get("/health", response_model=HealthResponse)
def get_health(
    settings: Annotated[Settings, Depends(get_app_settings)],
    engine: Annotated[Engine, Depends(get_engine)],
) -> HealthResponse:
    """Informa la salud del servicio.

    Args:
        settings: ajustes de la aplicación.
        engine: motor de base de datos.

    Returns:
        Versión, entorno y si la base de datos está accesible.
    """
    database_ok = is_database_reachable(engine)
    return HealthResponse(
        status=HealthStatus.OK if database_ok else HealthStatus.DEGRADED,
        version=__version__,
        environment=settings.app_env,
        database=database_ok,
    )
