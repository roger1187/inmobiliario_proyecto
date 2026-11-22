"""Dependencias compartidas de FastAPI (aquí se arma cada servicio con sus repositorios)."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.catalog_service import CatalogService
from app.config import Settings
from app.infrastructure.db.catalog_repository import SqlCatalogRepository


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


def get_session(request: Request) -> Iterator[Session]:
    """Abre una sesión de base de datos para la petición y la cierra al terminar.

    Args:
        request: petición en curso.

    Yields:
        La sesión de SQLAlchemy.
    """
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


def get_catalog_service(session: Annotated[Session, Depends(get_session)]) -> CatalogService:
    """Arma el servicio del catálogo con su repositorio SQL.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio del catálogo.
    """
    return CatalogService(SqlCatalogRepository(session))
