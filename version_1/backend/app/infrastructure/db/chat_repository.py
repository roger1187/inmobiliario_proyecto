"""Repositorio SQL del chat del asistente de cada ambiente."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.chat import ChatMessage, ChatRender, DraftJob, RoomContext
from app.domain.enums import ChatRole, RenderStatus
from app.domain.errors import RenderNotAddable, RenderNotFound
from app.infrastructure.db.models import (
    RENDER_ERROR_LENGTH,
    ChatMessageModel,
    RenderModel,
    RoomModel,
    TypologyModel,
)
from app.infrastructure.db.room_scene_repository import to_room_scene

DRAFT_NAME = "Borrador"
MAX_NAME_LENGTH = 80


class SqlChatRepository:
    """Guarda los mensajes del chat y las imágenes que se generan a partir de ellos."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def get_room_context(self, typology_code: str, room_code: str) -> RoomContext | None:
        """Reúne los datos de un ambiente visualizable.

        Args:
            typology_code: código de la tipología.
            room_code: código del ambiente.

        Returns:
            El contexto, o ``None`` si el ambiente no existe o no tiene tipo.
        """
        room = self._session.scalars(
            select(RoomModel)
            .join(TypologyModel)
            .where(TypologyModel.code == typology_code)
            .where(RoomModel.code == room_code)
            .where(RoomModel.kind.is_not(None))
        ).first()
        return None if room is None else _context(room)

    def history(self, room_id: int, limit: int) -> list[ChatMessage]:
        """Devuelve los últimos mensajes del chat de un ambiente, del más antiguo al más nuevo.

        Args:
            room_id: ambiente.
            limit: cuántos mensajes como máximo.

        Returns:
            Los mensajes, con su imagen si la tienen.
        """
        models = self._session.scalars(
            select(ChatMessageModel)
            .where(ChatMessageModel.room_id == room_id)
            .order_by(ChatMessageModel.id.desc())
            .limit(limit)
        )
        return [_to_message(model) for model in reversed(list(models))]

    def has_pending(self, room_id: int) -> bool:
        """Indica si hay una imagen del chat generándose en el ambiente.

        Args:
            room_id: ambiente.

        Returns:
            ``True`` si hay un borrador pendiente.
        """
        return (
            self._session.scalars(
                select(RenderModel.id)
                .where(RenderModel.room_id == room_id)
                .where(RenderModel.in_options.is_(False))
                .where(RenderModel.status == RenderStatus.PENDING.value)
            ).first()
            is not None
        )

    def add_request(self, room_id: int, user_id: int, text: str) -> int:
        """Guarda el pedido del agente y deja pendiente la respuesta del asistente.

        Args:
            room_id: ambiente.
            user_id: agente que escribe.
            text: lo que pidió.

        Returns:
            El identificador del render borrador que se debe generar.
        """
        render = RenderModel(
            room_id=room_id, name=DRAFT_NAME, status=RenderStatus.PENDING.value, in_options=False
        )
        self._session.add(render)
        self._session.flush()
        self._session.add(
            ChatMessageModel(room_id=room_id, user_id=user_id, role=ChatRole.AGENT.value, text=text)
        )
        self._session.add(
            ChatMessageModel(
                room_id=room_id, role=ChatRole.ASSISTANT.value, text="", render_id=render.id
            )
        )
        self._session.flush()
        return render.id

    def get_draft_job(self, render_id: int) -> DraftJob | None:
        """Reúne lo necesario para generar un borrador del chat.

        Args:
            render_id: identificador del render borrador.

        Returns:
            El trabajo, o ``None`` si no existe o no es un borrador.
        """
        render = self._session.get(RenderModel, render_id)
        if render is None or render.in_options:
            return None
        reply = self._reply_of(render_id)
        request = self._session.scalars(
            select(ChatMessageModel)
            .where(ChatMessageModel.room_id == render.room_id)
            .where(ChatMessageModel.role == ChatRole.AGENT.value)
            .where(ChatMessageModel.id < reply.id)
            .order_by(ChatMessageModel.id.desc())
        ).first()
        if request is None:
            return None
        return DraftJob(
            render_id=render.id,
            request=request.text,
            context=_context(render.room),
            status=RenderStatus(render.status),
        )

    def other_names(self, room_id: int, render_id: int) -> list[str]:
        """Devuelve los nombres de las demás imágenes listas de un ambiente.

        Args:
            room_id: ambiente.
            render_id: imagen que se excluye (la que se está nombrando).

        Returns:
            Los nombres de las otras imágenes listas.
        """
        return list(
            self._session.scalars(
                select(RenderModel.name)
                .where(RenderModel.room_id == room_id)
                .where(RenderModel.id != render_id)
                .where(RenderModel.status == RenderStatus.READY.value)
            )
        )

    def complete(
        self, render_id: int, title: str, reply: str, image_path: str, prompt: str, model: str
    ) -> None:
        """Deja listo un borrador y completa la respuesta del asistente.

        Args:
            render_id: identificador del render borrador.
            title: nombre de la opción.
            reply: respuesta del asistente al agente.
            image_path: ruta pública de la imagen guardada.
            prompt: texto enviado al generador.
            model: modelo que generó la imagen.
        """
        render = self._session.get_one(RenderModel, render_id)
        render.status = RenderStatus.READY.value
        render.name = title[:MAX_NAME_LENGTH]
        render.image_path = image_path
        render.prompt = prompt
        render.model = model
        render.error = None
        self._reply_of(render_id).text = reply

    def fail(self, render_id: int, reply: str, error: str) -> None:
        """Marca un borrador como fallido y completa la respuesta del asistente.

        Args:
            render_id: identificador del render borrador.
            reply: respuesta del asistente al agente.
            error: motivo, en español.
        """
        render = self._session.get_one(RenderModel, render_id)
        render.status = RenderStatus.FAILED.value
        render.error = error[:RENDER_ERROR_LENGTH]
        self._reply_of(render_id).text = reply

    def add_alternative(self, render_id: int) -> ChatRender:
        """Agrega un borrador listo como alternativa (opción de diseño) del ambiente.

        Args:
            render_id: identificador del render borrador.

        Returns:
            La imagen ya agregada.

        Raises:
            RenderNotFound: si la imagen no existe.
            RenderNotAddable: si ya estaba agregada o no está lista.
        """
        render = self._session.get(RenderModel, render_id)
        if render is None:
            raise RenderNotFound
        if render.in_options or render.status != RenderStatus.READY.value:
            raise RenderNotAddable
        render.in_options = True
        return _to_chat_render(render)

    def _reply_of(self, render_id: int) -> ChatMessageModel:
        """Mensaje del asistente que lleva la imagen de un render."""
        return self._session.scalars(
            select(ChatMessageModel)
            .where(ChatMessageModel.render_id == render_id)
            .where(ChatMessageModel.role == ChatRole.ASSISTANT.value)
        ).one()


def _context(room: RoomModel) -> RoomContext:
    base = next((r for r in room.renders if r.in_options), None)
    ready = base is not None and base.status == RenderStatus.READY.value and base.image_path
    scene = to_room_scene(room.scene) if room.scene else None
    typology = room.typology
    return RoomContext(
        room_id=room.id,
        typology_code=typology.code,
        typology_name=typology.name,
        room_code=room.code,
        room_name=room.name,
        width=room.width,
        length=room.length,
        area=room.area,
        base_image_path=base.image_path if base and ready else None,
        brief=scene.brief if scene and scene.is_validated else None,
    )


def _to_chat_render(model: RenderModel) -> ChatRender:
    return ChatRender(
        id=model.id,
        name=model.name,
        status=RenderStatus(model.status),
        image_path=model.image_path,
        error=model.error,
        added=model.in_options,
    )


def _to_message(model: ChatMessageModel) -> ChatMessage:
    return ChatMessage(
        id=model.id,
        role=ChatRole(model.role),
        text=model.text,
        render=_to_chat_render(model.render) if model.render else None,
    )
