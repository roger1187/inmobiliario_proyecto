"""Repositorio SQL de las imágenes realistas de los ambientes."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.catalog import Plan
from app.domain.enums import RenderStatus
from app.domain.renders import RenderJob
from app.infrastructure.db.models import (
    RENDER_ERROR_LENGTH,
    RenderModel,
    RoomModel,
    TypologyModel,
)

FIRST_LEVEL = 1


def _options_of(room: RoomModel) -> list[RenderModel]:
    """Imágenes del ambiente que ya son opciones de diseño (sin los borradores del chat)."""
    return [render for render in room.renders if render.in_options]


class SqlRenderRepository:
    """Crea, completa y consulta los renders (``room_renders``)."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def queue_missing(self, typology_code: str | None, name: str) -> list[int]:
        """Deja pendiente el render de cada ambiente visualizable que aún no tiene uno listo.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.
            name: nombre de la opción que se crea.

        Returns:
            Los identificadores de los renders que quedaron pendientes por esta llamada.
        """
        queued: list[int] = []
        for room in self._rooms_to_render(typology_code):
            options = _options_of(room)
            failed = [r for r in options if r.status == RenderStatus.FAILED]
            if not options:
                render = RenderModel(room=room, name=name, status=RenderStatus.PENDING.value)
                self._session.add(render)
                self._session.flush()
                queued.append(render.id)
            for render in failed:
                render.status = RenderStatus.PENDING.value
                render.error = None
                queued.append(render.id)
        return queued

    def pending_ids(self, typology_code: str | None) -> list[int]:
        """Devuelve los renders pendientes, en el orden de los ambientes.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders pendientes.
        """
        return [
            render.id
            for room in self._rooms_to_render(typology_code)
            for render in _options_of(room)
            if render.status == RenderStatus.PENDING
        ]

    def get_job(self, render_id: int) -> RenderJob | None:
        """Reúne lo necesario para generar un render.

        Args:
            render_id: identificador del render.

        Returns:
            El trabajo, o ``None`` si el render no existe.
        """
        render = self._session.get(RenderModel, render_id)
        if render is None:
            return None
        room = render.room
        typology = room.typology
        plan = next(
            (p for p in typology.plans if p.level == (room.level or FIRST_LEVEL)),
            typology.plans[0],
        )
        return RenderJob(
            render_id=render.id,
            typology_code=typology.code,
            typology_name=typology.name,
            room_code=room.code,
            room_name=room.name,
            width=room.width,
            length=room.length,
            area=room.area,
            plan=Plan(
                plan.label, plan.image_path, (plan.crop_x, plan.crop_y, plan.crop_w, plan.crop_h)
            ),
            status=RenderStatus(render.status),
        )

    def mark_ready(self, render_id: int, image_path: str, prompt: str, model: str) -> None:
        """Marca un render como listo y guarda con qué prompt y modelo se generó.

        Args:
            render_id: identificador del render.
            image_path: ruta pública de la imagen guardada.
            prompt: texto enviado al generador.
            model: nombre del modelo que generó la imagen.
        """
        render = self._session.get_one(RenderModel, render_id)
        render.status = RenderStatus.READY.value
        render.image_path = image_path
        render.prompt = prompt
        render.model = model
        render.error = None

    def mark_failed(self, render_id: int, error: str) -> None:
        """Marca un render como fallido.

        Args:
            render_id: identificador del render.
            error: motivo, en español.
        """
        render = self._session.get_one(RenderModel, render_id)
        render.status = RenderStatus.FAILED.value
        render.error = error[:RENDER_ERROR_LENGTH]

    def count_ready_since(self, since: datetime) -> int:
        """Cuenta los renders que quedaron listos desde un momento (para el tope diario).

        Args:
            since: inicio del período (UTC).

        Returns:
            Cuántas imágenes se generaron en ese período.
        """
        return (
            self._session.scalar(
                select(func.count())
                .select_from(RenderModel)
                .where(RenderModel.status == RenderStatus.READY.value)
                .where(RenderModel.updated_at >= since)
            )
            or 0
        )

    def _rooms_to_render(self, typology_code: str | None) -> list[RoomModel]:
        """Ambientes visualizables (con tipo) de una tipología, o de todas, en orden."""
        query = (
            select(RoomModel)
            .join(TypologyModel)
            .where(RoomModel.kind.is_not(None))
            .order_by(TypologyModel.sort_order, RoomModel.sort_order)
        )
        if typology_code is not None:
            query = query.where(TypologyModel.code == typology_code)
        return list(self._session.scalars(query))
