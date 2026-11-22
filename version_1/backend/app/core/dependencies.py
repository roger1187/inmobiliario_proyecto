"""Dependencias compartidas de FastAPI."""

from fastapi import Request
from sqlalchemy.engine import Engine

from app.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Devuelve los ajustes con los que se creó la aplicación.

    Args:
        request: petición en curso.

    Returns:
        Los ajustes de la aplicación.
    """
    settings: Settings = request.app.state.settings
    return settings


def get_engine(request: Request) -> Engine:
    """Devuelve el motor de base de datos de la aplicación.

    Args:
        request: petición en curso.

    Returns:
        El motor de SQLAlchemy creado al arrancar.
    """
    engine: Engine = request.app.state.engine
    return engine
