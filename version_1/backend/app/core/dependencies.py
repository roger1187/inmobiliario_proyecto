"""Dependencias compartidas de FastAPI (aquí se arma cada servicio con sus repositorios)."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.agency_directory_service import AgencyDirectoryService
from app.application.audit_log_service import AuditLogService
from app.application.auth_service import AuthService
from app.application.catalog_service import CatalogService
from app.application.client_service import ClientService
from app.application.follow_up_service import FollowUpService
from app.application.project_admin_service import ProjectAdminService
from app.application.render_visibility_service import RenderVisibilityService
from app.application.room_chat_service import RoomChatService
from app.application.room_scene_service import RoomSceneService
from app.application.typology_service import TypologyService
from app.application.unit_service import UnitService
from app.application.user_admin_service import UserAdminService
from app.config import FRONTEND_DIR, Settings
from app.core.render_jobs import build_chat_service, build_render_service
from app.domain.errors import NotAuthenticated
from app.domain.notifications import EmailSender
from app.domain.repositories import BriefProposer
from app.domain.users import ActiveSession, User
from app.infrastructure.ai.claude_brief_proposer import ClaudeBriefProposer
from app.infrastructure.ai.unconfigured_brief_proposer import UnconfiguredBriefProposer
from app.infrastructure.brand.file_logo_store import FileLogoStore
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.catalog_repository import SqlCatalogRepository
from app.infrastructure.db.client_repository import SqlClientRepository
from app.infrastructure.db.follow_up_repository import SqlFollowUpRepository
from app.infrastructure.db.project_repository import SqlAgencyRepository, SqlProjectRepository
from app.infrastructure.db.render_visibility_repository import SqlRenderVisibilityRepository
from app.infrastructure.db.room_scene_repository import SqlRoomSceneRepository
from app.infrastructure.db.session_repository import SqlSessionRepository
from app.infrastructure.db.typology_repository import SqlTypologyRepository
from app.infrastructure.db.unit_repository import SqlUnitRepository
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.email.smtp_sender import NotConfiguredEmailSender, SmtpEmailSender
from app.infrastructure.images.render_files import FileRenderFiles
from app.infrastructure.plans.plan_file_store import PlanFileStore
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

    Confirma los cambios si la petición termina bien y los deshace si falla. Una ruta que
    debe dejar los datos guardados antes de terminar (por ejemplo, para lanzar un trabajo en
    segundo plano que los lee) puede llamar a ``session.commit()``: el cierre posterior no
    repite nada.

    Args:
        request: petición en curso.

    Yields:
        La sesión de SQLAlchemy.
    """
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        session.commit()


def get_catalog_service(session: Annotated[Session, Depends(get_session)]) -> CatalogService:
    """Arma el servicio del catálogo con su repositorio SQL.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio del catálogo.
    """
    return CatalogService(SqlCatalogRepository(session))


def get_user_admin_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> UserAdminService:
    """Arma el servicio con el que un administrador registra y edita trabajadores.

    Args:
        session: sesión de la petición.
        settings: ajustes de la aplicación.

    Returns:
        El servicio de gestión de trabajadores.
    """
    mailer: EmailSender = (
        SmtpEmailSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            sender=settings.smtp_sender,
            username=settings.smtp_username,
            password=settings.smtp_password.get_secret_value(),
            starttls=settings.smtp_starttls,
        )
        if settings.smtp_host and settings.smtp_sender
        else NotConfiguredEmailSender()
    )
    return UserAdminService(
        users=SqlUserRepository(session),
        projects=SqlProjectRepository(session),
        agencies=SqlAgencyRepository(session),
        hasher=Argon2PasswordHasher(),
        mailer=mailer,
        audit=AuditLogService(SqlAuditLogRepository(session)),
        portal_base_url=settings.public_base_url,
    )


def get_agency_directory_service(
    session: Annotated[Session, Depends(get_session)],
) -> AgencyDirectoryService:
    """Arma el servicio que consulta los datos públicos de una inmobiliaria.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio de consulta de inmobiliarias.
    """
    return AgencyDirectoryService(SqlAgencyRepository(session))


def get_project_admin_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProjectAdminService:
    """Arma el servicio con el que un administrador edita proyecto y marca.

    Args:
        session: sesión de la petición.
        settings: ajustes de la aplicación.

    Returns:
        El servicio de administración.
    """
    return ProjectAdminService(
        projects=SqlProjectRepository(session),
        agencies=SqlAgencyRepository(session),
        logos=FileLogoStore(settings.brand_dir),
        audit=AuditLogService(SqlAuditLogRepository(session)),
    )


def get_unit_service(session: Annotated[Session, Depends(get_session)]) -> UnitService:
    """Arma el servicio con el que un administrador carga los departamentos de un proyecto.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio de departamentos.
    """
    return UnitService(
        projects=SqlProjectRepository(session),
        units=SqlUnitRepository(session),
        audit=AuditLogService(SqlAuditLogRepository(session)),
    )


def get_render_visibility_service(
    session: Annotated[Session, Depends(get_session)],
) -> RenderVisibilityService:
    """Arma el servicio con el que el agente elige qué opciones ve el cliente.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio de visibilidad de opciones.
    """
    return RenderVisibilityService(
        visibility=SqlRenderVisibilityRepository(session),
        audit=AuditLogService(SqlAuditLogRepository(session)),
    )


def get_typology_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TypologyService:
    """Arma el servicio de tipologías con sus repositorios y el almacén de planos.

    Args:
        session: sesión de la petición.
        settings: ajustes de la aplicación.

    Returns:
        El servicio de tipologías.
    """
    return TypologyService(
        catalog=SqlCatalogRepository(session),
        typologies=SqlTypologyRepository(session),
        plans=PlanFileStore(settings.plans_dir),
        audit=AuditLogService(SqlAuditLogRepository(session)),
    )


def get_brief_proposer(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> BriefProposer:
    """Elige quién propone la ficha de los ambientes.

    Args:
        settings: ajustes de la aplicación.

    Returns:
        Claude, si hay ``ANTHROPIC_API_KEY``; si no, uno que avisa que falta configurarlo.
    """
    api_key = settings.anthropic_api_key.get_secret_value()
    if not api_key:
        return UnconfiguredBriefProposer()
    return ClaudeBriefProposer(api_key, settings.anthropic_brief_model)


def get_room_scene_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    proposer: Annotated[BriefProposer, Depends(get_brief_proposer)],
) -> RoomSceneService:
    """Arma el servicio con el que un administrador prepara la escena de cada ambiente.

    Args:
        session: sesión de la petición.
        settings: ajustes de la aplicación.
        proposer: quién propone la ficha de los ambientes.

    Returns:
        El servicio de escenas.
    """
    return RoomSceneService(
        scenes=SqlRoomSceneRepository(session),
        renders=build_render_service(session, settings),
        audit=AuditLogService(SqlAuditLogRepository(session)),
        plans=FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        proposer=proposer,
    )


def get_chat_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> RoomChatService:
    """Arma el servicio del chat del asistente.

    Args:
        session: sesión de la petición.
        settings: ajustes de la aplicación.

    Returns:
        El servicio del chat.
    """
    return build_chat_service(session, settings)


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
        session_idle=timedelta(minutes=settings.session_idle_minutes),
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


def get_optional_agent(
    request: Request, auth: Annotated[AuthService, Depends(get_auth_service)]
) -> User | None:
    """Devuelve al asesor con sesión vigente, o ``None`` si quien llama es un cliente.

    Args:
        request: petición en curso.
        auth: servicio de autenticación.

    Returns:
        El usuario de la sesión vigente, o ``None`` si no hay sesión.
    """
    try:
        return auth.authenticate(request.cookies.get(SESSION_COOKIE)).user
    except NotAuthenticated:
        return None


def get_client_service(session: Annotated[Session, Depends(get_session)]) -> ClientService:
    """Arma el servicio de clientes con sus repositorios.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio de clientes.
    """
    return ClientService(
        projects=SqlProjectRepository(session), clients=SqlClientRepository(session)
    )


def get_follow_up_service(session: Annotated[Session, Depends(get_session)]) -> FollowUpService:
    """Arma el servicio de seguimiento de clientes con sus repositorios.

    Args:
        session: sesión de la petición.

    Returns:
        El servicio de seguimiento.
    """
    return FollowUpService(
        projects=SqlProjectRepository(session),
        clients=SqlClientRepository(session),
        follow_up=SqlFollowUpRepository(session),
    )
