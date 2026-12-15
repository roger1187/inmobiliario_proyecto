"""Repositorio SQL de las imágenes realistas de los ambientes."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import RenderStatus, SceneStatus
from app.domain.errors import RenderRequestInProgress
from app.domain.renders import RenderJob, RenderReview, ReviewSummary
from app.infrastructure.db.models import (
    RENDER_ERROR_LENGTH,
    RenderModel,
    RoomModel,
    RoomSceneModel,
    TypologyModel,
)
from app.infrastructure.db.room_scene_repository import plan_of, to_room_scene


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
        """Deja pendiente el render de cada ambiente preparado que aún no tiene uno listo.

        Solo considera los ambientes con la escena validada.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.
            name: nombre de la opción que se crea.

        Returns:
            Los identificadores de los renders que quedaron pendientes por esta llamada.
        """
        queued: list[int] = []
        for room in self._rooms_to_render(typology_code, prepared_only=True):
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

    def queue_base(self, room_id: int, name: str) -> int:
        """Deja pendiente la imagen referencial de un ambiente, la tenga o no.

        Si el ambiente no tiene opciones, crea la referencial. Si ya la tiene (su primera
        opción), la vuelve a poner como pendiente y marca las demás opciones como basadas en
        la versión anterior.

        Args:
            room_id: identificador del ambiente.
            name: nombre de la opción si hay que crearla.

        Returns:
            El identificador del render que quedó pendiente.

        Raises:
            RenderRequestInProgress: si la referencial ya se está generando.
        """
        room = self._session.get_one(RoomModel, room_id)
        options = _options_of(room)
        if not options:
            created = RenderModel(room=room, name=name, status=RenderStatus.PENDING.value)
            self._session.add(created)
            self._session.flush()
            return created.id
        base, *others = options
        if base.status == RenderStatus.PENDING:
            raise RenderRequestInProgress
        base.status = RenderStatus.PENDING.value
        base.error = None
        for option in others:
            option.outdated = True
        return base.id

    def pending_ids(self, typology_code: str | None) -> list[int]:
        """Devuelve los renders pendientes, en el orden de los ambientes.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders pendientes.
        """
        return [
            render.id
            for room in self._rooms_to_render(typology_code, prepared_only=False)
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
        return RenderJob(
            render_id=render.id,
            typology_code=typology.code,
            typology_name=typology.name,
            room_code=room.code,
            room_name=room.name,
            width=room.width,
            length=room.length,
            area=room.area,
            plan=plan_of(room),
            scene=to_room_scene(room.scene) if room.scene else None,
            status=RenderStatus(render.status),
        )

    def mark_ready(
        self,
        render_id: int,
        image_path: str,
        prompt: str,
        model: str,
        *,
        review: RenderReview | None = None,
        attempts: int = 1,
    ) -> None:
        """Marca un render como listo y guarda con qué prompt y modelo se generó.

        Args:
            render_id: identificador del render.
            image_path: ruta pública de la imagen guardada.
            prompt: texto enviado al generador.
            model: nombre del modelo que generó la imagen.
            review: revisión de la imagen guardada; ``None`` si no se revisó.
            attempts: cuántas imágenes se generaron para elegir la guardada.
        """
        render = self._session.get_one(RenderModel, render_id)
        render.status = RenderStatus.READY.value
        render.image_path = image_path
        render.prompt = prompt
        render.model = model
        render.error = None
        render.review_score = review.score if review else None
        render.review_issues = list(review.issues) if review else None
        render.image_attempts = attempts

    def base_reviews(self, typology_code: str) -> dict[str, ReviewSummary]:
        """Devuelve la revisión de la imagen referencial lista de cada ambiente.

        Args:
            typology_code: código de la tipología.

        Returns:
            La revisión por código de ambiente; los ambientes sin revisión no aparecen.
        """
        reviews: dict[str, ReviewSummary] = {}
        for room in self._rooms_to_render(typology_code, prepared_only=False):
            base = next(iter(_options_of(room)), None)
            if base is None or base.status != RenderStatus.READY or base.review_score is None:
                continue
            reviews[room.code] = ReviewSummary(
                score=base.review_score,
                issues=tuple(base.review_issues or ()),
                attempts=base.image_attempts,
            )
        return reviews

    def mark_failed(self, render_id: int, error: str) -> None:
        """Marca un render como fallido.

        Args:
            render_id: identificador del render.
            error: motivo, en español.
        """
        render = self._session.get_one(RenderModel, render_id)
        render.status = RenderStatus.FAILED.value
        render.error = error[:RENDER_ERROR_LENGTH]

    def count_images_since(self, since: datetime) -> int:
        """Cuenta las imágenes generadas desde un momento (para el tope diario).

        Incluye los intentos descartados por la revisión de los renders listos.

        Args:
            since: inicio del período (UTC).

        Returns:
            Cuántas imágenes se generaron en ese período.
        """
        return (
            self._session.scalar(
                select(func.sum(RenderModel.image_attempts))
                .select_from(RenderModel)
                .where(RenderModel.status == RenderStatus.READY.value)
                .where(RenderModel.updated_at >= since)
            )
            or 0
        )

    def _rooms_to_render(
        self, typology_code: str | None, *, prepared_only: bool
    ) -> list[RoomModel]:
        """Ambientes visualizables (con tipo) de una tipología, o de todas, en orden.

        Con ``prepared_only``, solo los que tienen la escena validada.
        """
        query = (
            select(RoomModel)
            .join(TypologyModel)
            .where(RoomModel.kind.is_not(None))
            .order_by(TypologyModel.sort_order, RoomModel.sort_order)
        )
        if prepared_only:
            query = query.join(RoomSceneModel).where(
                RoomSceneModel.status == SceneStatus.VALIDATED.value
            )
        if typology_code is not None:
            query = query.where(TypologyModel.code == typology_code)
        return list(self._session.scalars(query))
