"""Dependencias compartidas de FastAPI (aquí se arma cada servicio con sus repositorios)."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.audit_log_service import AuditLogService
from app.application.auth_service import AuthService
from app.application.catalog_service import CatalogService
from app.config import Settings
from app.domain.users import ActiveSession
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.catalog_repository import SqlCatalogRepository
from app.infrastructure.db.session_repository import SqlSessionRepository
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher

SESSION_COOKIE = "portal_session"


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
    """Abre una sesión de base de datos con una transacción por petición.

    Confirma los cambios si la petición termina bien y los deshace si falla.

    Args:
        request: petición en curso.

    Yields:
        La sesión de SQLAlchemy.
    """
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session, session.begin():
        yield session


def get_catalog_service(session: Annotated[Session, Depends(get_session)]) -> CatalogService:
    """Arma el servicio del catálogo con su repositorio SQL.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio del catálogo.
    """
    return CatalogService(SqlCatalogRepository(session))


def get_auth_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthService:
    """Arma el servicio de autenticación con sus repositorios.

    Args:
        session: sesión de la petición.
        settings: ajustes de la aplicación.

    Returns:
        El servicio de autenticación.
    """
    return AuthService(
        users=SqlUserRepository(session),
        sessions=SqlSessionRepository(session),
        audit=AuditLogService(SqlAuditLogRepository(session)),
        hasher=Argon2PasswordHasher(),
        session_ttl=timedelta(hours=settings.session_ttl_hours),
    )


def get_current_session(
    request: Request, auth: Annotated[AuthService, Depends(get_auth_service)]
) -> ActiveSession:
    """Exige una sesión de agente vigente (cookie ``portal_session``).

    Args:
        request: petición en curso.
        auth: servicio de autenticación.

    Returns:
        La sesión vigente con su usuario.

    Raises:
        NotAuthenticated: si no hay sesión vigente.
    """
    return auth.authenticate(request.cookies.get(SESSION_COOKIE))
