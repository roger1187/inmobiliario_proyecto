"""Arma el servicio de renders y ejecuta su generación fuera de la petición HTTP.

Es parte de la raíz de composición (como ``dependencies.py``): aquí se eligen las
implementaciones concretas del generador de imágenes y del almacén de archivos.
"""

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.application.audit_log_service import AuditLogService
from app.application.image_budget import ImageBudget
from app.application.render_service import RenderService
from app.application.room_chat_service import RoomChatService
from app.config import FRONTEND_DIR, ImageProvider, Settings
from app.domain.repositories import ImageGenerator, RenderReviewer, RequestInterpreter
from app.infrastructure.ai.claude_render_reviewer import ClaudeRenderReviewer
from app.infrastructure.ai.claude_request_interpreter import ClaudeRequestInterpreter
from app.infrastructure.ai.plain_request_interpreter import PlainRequestInterpreter
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.chat_repository import SqlChatRepository
from app.infrastructure.db.render_repository import SqlRenderRepository
from app.infrastructure.images.fake_image_generator import FakeImageGenerator
from app.infrastructure.images.gemini_image_generator import GeminiImageGenerator
from app.infrastructure.images.render_files import FileRenderFiles
from app.infrastructure.images.unconfigured_image_generator import UnconfiguredImageGenerator

logger = logging.getLogger(__name__)


def build_image_generator(settings: Settings) -> ImageGenerator:
    """Elige el generador de imágenes según ``IMAGE_PROVIDER``.

    Args:
        settings: ajustes de la aplicación.

    Returns:
        El generador de Gemini; si falta la clave, uno que falla explicando qué hacer; o el
        de relleno si ``IMAGE_PROVIDER=fake``.
    """
    if settings.image_provider is ImageProvider.FAKE:
        return FakeImageGenerator()
    api_key = settings.gemini_api_key.get_secret_value()
    if not api_key:
        return UnconfiguredImageGenerator()
    return GeminiImageGenerator(api_key, settings.gemini_image_model)


def build_render_reviewer(settings: Settings) -> RenderReviewer | None:
    """Elige quién revisa las imágenes referenciales.

    Args:
        settings: ajustes de la aplicación.

    Returns:
        Claude, si ``CLAUDE_REVIEW_ENABLED`` está activo y hay ``ANTHROPIC_API_KEY``; si no,
        ``None`` (las imágenes se guardan sin revisión).
    """
    api_key = settings.anthropic_api_key.get_secret_value()
    if not settings.claude_review_enabled or not api_key:
        return None
    return ClaudeRenderReviewer(api_key, settings.anthropic_review_model)


def build_render_service(session: Session, settings: Settings) -> RenderService:
    """Arma el servicio de renders con sus implementaciones concretas.

    Args:
        session: sesión de base de datos con la que trabaja el servicio.
        settings: ajustes de la aplicación.

    Returns:
        El servicio de renders.
    """
    renders = SqlRenderRepository(session)
    return RenderService(
        renders,
        build_image_generator(settings),
        FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        _budget(renders, settings),
        build_render_reviewer(settings),
        settings.claude_review_max_attempts,
    )


def build_request_interpreter(settings: Settings) -> RequestInterpreter:
    """Elige quién interpreta los pedidos del chat.

    Args:
        settings: ajustes de la aplicación.

    Returns:
        Claude, si hay ``ANTHROPIC_API_KEY`` (con el texto tal cual como respaldo); si no, el
        intérprete que usa el texto del agente sin enriquecerlo.
    """
    plain = PlainRequestInterpreter()
    api_key = settings.anthropic_api_key.get_secret_value()
    if not api_key:
        return plain
    return ClaudeRequestInterpreter(
        api_key, settings.anthropic_model, settings.anthropic_max_tokens, plain
    )


def build_chat_service(session: Session, settings: Settings) -> RoomChatService:
    """Arma el servicio del chat del asistente con sus implementaciones concretas.

    Args:
        session: sesión de base de datos con la que trabaja el servicio.
        settings: ajustes de la aplicación.

    Returns:
        El servicio del chat.
    """
    return RoomChatService(
        SqlChatRepository(session),
        build_image_generator(settings),
        FileRenderFiles(settings.plans_dir, settings.renders_dir, FRONTEND_DIR),
        build_request_interpreter(settings),
        _budget(SqlRenderRepository(session), settings),
        AuditLogService(SqlAuditLogRepository(session)),
    )


def _budget(renders: SqlRenderRepository, settings: Settings) -> ImageBudget:
    return ImageBudget(
        renders,
        cost_per_image_usd=settings.image_cost_per_image_usd,
        daily_budget_usd=settings.image_daily_budget_usd,
    )


def generate_pending_renders(
    session_factory: sessionmaker[Session], settings: Settings, typology_code: str | None
) -> None:
    """Genera, uno por uno, los renders pendientes de una tipología (o de todas).

    Cada render se confirma en su propia transacción para que el frontend vea el avance.
    Un fallo en un render no detiene a los demás.

    Args:
        session_factory: fábrica de sesiones de base de datos.
        settings: ajustes de la aplicación.
        typology_code: tipología a procesar; ``None`` procesa todas.
    """
    with session_factory() as session, session.begin():
        ids = build_render_service(session, settings).pending_ids(typology_code)
    for render_id in ids:
        generate_render(session_factory, settings, render_id)


def generate_render(
    session_factory: sessionmaker[Session], settings: Settings, render_id: int
) -> None:
    """Genera un render pendiente en su propia transacción.

    Si algo falla de forma inesperada, el render queda como fallido en lugar de pendiente.

    Args:
        session_factory: fábrica de sesiones de base de datos.
        settings: ajustes de la aplicación.
        render_id: identificador del render.
    """
    try:
        with session_factory() as session, session.begin():
            build_render_service(session, settings).generate(render_id)
    except Exception:
        logger.exception("Falló la generación del render %s", render_id)
        with session_factory() as session, session.begin():
            build_render_service(session, settings).fail_unexpected(render_id)


def generate_chat_reply(
    session_factory: sessionmaker[Session], settings: Settings, render_id: int
) -> None:
    """Genera la imagen de un pedido del chat fuera de la petición HTTP.

    Si algo falla de forma inesperada, el pedido queda como fallido en lugar de pendiente.

    Args:
        session_factory: fábrica de sesiones de base de datos.
        settings: ajustes de la aplicación.
        render_id: identificador del render borrador.
    """
    try:
        with session_factory() as session, session.begin():
            build_chat_service(session, settings).generate_reply(render_id)
    except Exception:
        logger.exception("Falló la generación del pedido %s", render_id)
        with session_factory() as session, session.begin():
            build_chat_service(session, settings).fail_unexpected(render_id)
