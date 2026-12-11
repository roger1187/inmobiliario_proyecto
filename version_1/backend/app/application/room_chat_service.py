"""Servicio del chat del asistente: pedidos del agente que generan nuevas imágenes de un ambiente.

El agente escribe qué quiere ver. El pedido se interpreta (Claude lo enriquece) y se le pide a
Gemini una nueva imagen partiendo de la imagen original del ambiente. La imagen queda como
borrador del chat hasta que el agente la agrega como alternativa (opción de diseño).

El prompt vive en ``prompts/room_variation.txt`` y se relee en cada generación. Marcadores:
``{typology_name}``, ``{room_name}``, ``{width}``, ``{length}``, ``{area}``, ``{instructions}``,
``{brief}`` (la ficha validada del ambiente) y ``{forbidden}`` (lo que el ambiente no tiene).
"""

import logging
from pathlib import Path

from app.application.audit_log_service import AuditLogService
from app.application.image_budget import BUDGET_MESSAGE, ImageBudget
from app.application.render_naming import unique_name
from app.application.room_brief import brief_text, forbidden_text
from app.domain.chat import ChatMessage, ChatRender, DraftJob, Interpretation
from app.domain.enums import AuditAction, RenderStatus
from app.domain.errors import (
    BaseRenderMissing,
    DomainError,
    InvalidChatMessage,
    RenderRequestInProgress,
    RoomNotFound,
)
from app.domain.repositories import (
    ChatRepository,
    ImageGenerator,
    RenderFiles,
    RequestInterpreter,
)

PROMPT_FILE = Path(__file__).parent / "prompts" / "room_variation.txt"
MIN_MESSAGE_LENGTH = 3
MAX_MESSAGE_LENGTH = 600
HISTORY_LIMIT = 50
FAILED_REPLY = "No pude generar la imagen. Revisa el motivo e inténtalo de nuevo."
FILE_ERROR_MESSAGE = (
    "No se pudo leer la imagen original o guardar la nueva. Revisa los logs del servidor."
)
UNEXPECTED_ERROR_MESSAGE = "Error inesperado al generar la imagen. Revisa los logs del servidor."

logger = logging.getLogger(__name__)


class RoomChatService:
    """Recibe los pedidos del agente, genera las imágenes y las agrega como alternativas."""

    def __init__(
        self,
        chat: ChatRepository,
        generator: ImageGenerator,
        files: RenderFiles,
        interpreter: RequestInterpreter,
        budget: ImageBudget,
        audit: AuditLogService,
    ) -> None:
        """Crea el servicio.

        Args:
            chat: almacenamiento del chat y de los borradores.
            generator: quien genera las imágenes (Gemini o el de relleno).
            files: lectura de la imagen original y escritura de la nueva.
            interpreter: convierte el pedido en instrucciones visuales.
            budget: tope diario de gasto en imágenes.
            audit: bitácora de cambios.
        """
        self._chat = chat
        self._generator = generator
        self._files = files
        self._interpreter = interpreter
        self._budget = budget
        self._audit = audit

    def history(self, typology_code: str, room_code: str) -> list[ChatMessage]:
        """Devuelve el chat de un ambiente.

        Args:
            typology_code: código de la tipología.
            room_code: código del ambiente.

        Returns:
            Los últimos mensajes, del más antiguo al más nuevo.

        Raises:
            RoomNotFound: si el ambiente no existe o no se visualiza.
        """
        context = self._chat.get_room_context(typology_code, room_code)
        if context is None:
            raise RoomNotFound
        return self._chat.history(context.room_id, HISTORY_LIMIT)

    def send(
        self,
        typology_code: str,
        room_code: str,
        text: str,
        *,
        user_id: int,
        session_id: int,
    ) -> int:
        """Guarda el pedido del agente y deja pendiente la imagen que se generará.

        Args:
            typology_code: código de la tipología.
            room_code: código del ambiente.
            text: lo que pidió el agente.
            user_id: agente que escribe.
            session_id: sesión del agente.

        Returns:
            El identificador del render borrador; se genera con :meth:`generate_reply`.

        Raises:
            RoomNotFound: si el ambiente no existe o no se visualiza.
            InvalidChatMessage: si el pedido es muy corto o muy largo.
            BaseRenderMissing: si el ambiente aún no tiene su imagen original lista.
            RenderRequestInProgress: si ya hay una imagen generándose en el ambiente.
        """
        request = text.strip()
        if not MIN_MESSAGE_LENGTH <= len(request) <= MAX_MESSAGE_LENGTH:
            raise InvalidChatMessage(
                f"El pedido debe tener entre {MIN_MESSAGE_LENGTH} y "
                f"{MAX_MESSAGE_LENGTH} caracteres."
            )
        context = self._chat.get_room_context(typology_code, room_code)
        if context is None:
            raise RoomNotFound
        if context.base_image_path is None:
            raise BaseRenderMissing
        if self._chat.has_pending(context.room_id):
            raise RenderRequestInProgress
        render_id = self._chat.add_request(context.room_id, user_id, request)
        self._audit.record(
            AuditAction.RENDER_REQUESTED,
            user_id=user_id,
            session_id=session_id,
            entity="room",
            entity_id=f"{typology_code}/{room_code}",
            detail={"render_id": render_id, "characters": len(request)},
        )
        return render_id

    def generate_reply(self, render_id: int) -> None:
        """Genera la imagen de un pedido pendiente; si falla, lo deja como fallido.

        Args:
            render_id: identificador del render borrador. Si no existe o no está pendiente, no
                hace nada.
        """
        job = self._chat.get_draft_job(render_id)
        if job is None or job.status is not RenderStatus.PENDING:
            return
        if self._budget.reached():
            self._chat.fail(render_id, FAILED_REPLY, BUDGET_MESSAGE)
            return
        interpretation = self._interpreter.interpret(job.request, job.context)
        try:
            prompt = _build_prompt(job, interpretation)
            reference = self._files.read_render(_base_path(job))
            image = self._generator.generate(prompt, [reference])
            stem = f"{job.context.typology_code}-{job.context.room_code}-{render_id}"
            path = self._files.save_render(stem, image)
        except DomainError as error:
            self._chat.fail(render_id, FAILED_REPLY, error.message)
        except OSError:
            logger.exception("No se pudo leer o guardar la imagen del pedido %s", render_id)
            self._chat.fail(render_id, FAILED_REPLY, FILE_ERROR_MESSAGE)
        else:
            name = unique_name(
                interpretation.title, self._chat.other_names(job.context.room_id, render_id)
            )
            self._chat.complete(
                render_id,
                name,
                interpretation.reply,
                path,
                prompt,
                self._generator.model_name,
            )

    def fail_unexpected(self, render_id: int) -> None:
        """Marca un pedido como fallido por un error que no se esperaba.

        Args:
            render_id: identificador del render borrador.
        """
        self._chat.fail(render_id, FAILED_REPLY, UNEXPECTED_ERROR_MESSAGE)

    def add_alternative(self, render_id: int, *, user_id: int, session_id: int) -> ChatRender:
        """Agrega una imagen del chat como alternativa (opción de diseño) del ambiente.

        Args:
            render_id: identificador del render borrador.
            user_id: agente que la agrega.
            session_id: sesión del agente.

        Returns:
            La imagen ya agregada.

        Raises:
            RenderNotFound: si la imagen no existe.
            RenderNotAddable: si ya estaba agregada o aún no está lista.
        """
        render = self._chat.add_alternative(render_id)
        self._audit.record(
            AuditAction.RENDER_ADDED,
            user_id=user_id,
            session_id=session_id,
            entity="render",
            entity_id=str(render_id),
        )
        return render


def _base_path(job: DraftJob) -> str:
    """Imagen original del ambiente, de la que parte la nueva."""
    if job.context.base_image_path is None:
        raise BaseRenderMissing
    return job.context.base_image_path


def _build_prompt(job: DraftJob, interpretation: Interpretation) -> str:
    context = job.context
    return PROMPT_FILE.read_text(encoding="utf-8").format(
        typology_name=context.typology_name,
        room_name=context.room_name,
        width=_meters(context.width),
        length=_meters(context.length),
        area=_meters(context.area),
        instructions=interpretation.instructions,
        brief=brief_text(context.brief),
        forbidden=forbidden_text(context.brief),
    )


def _meters(value: float) -> str:
    """Formatea una medida con coma decimal (``3.4`` → ``3,4``)."""
    return f"{value:g}".replace(".", ",")
