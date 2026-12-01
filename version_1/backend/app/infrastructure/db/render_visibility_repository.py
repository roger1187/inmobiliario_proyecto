"""Repositorio SQL de qué opciones de diseño puede ver el cliente."""

from collections.abc import Mapping

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import RenderStatus
from app.domain.errors import RenderNotFound
from app.infrastructure.db.models import RenderModel, RoomModel, TypologyModel


class SqlRenderVisibilityRepository:
    """Guarda la elección de opciones visibles para el cliente (``client_visible``)."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def set_visible(
        self, typology_code: str, changes: Mapping[int, bool]
    ) -> tuple[list[int], list[int]]:
        """Cambia la visibilidad de varias opciones de una tipología.

        Args:
            typology_code: tipología a la que pertenecen las opciones.
            changes: nueva visibilidad por identificador de imagen.

        Returns:
            Los identificadores que pasaron a visibles y los que pasaron a ocultos; no incluye
            las opciones que ya estaban como se pidió.

        Raises:
            RenderNotFound: si alguna imagen no es una opción lista de esa tipología.
        """
        models = self._session.scalars(
            select(RenderModel)
            .join(RoomModel)
            .join(TypologyModel)
            .where(
                TypologyModel.code == typology_code,
                RenderModel.id.in_(changes),
                RenderModel.in_options.is_(True),
                RenderModel.status == RenderStatus.READY.value,
            )
        ).all()
        if len(models) != len(changes):
            raise RenderNotFound
        shown: list[int] = []
        hidden: list[int] = []
        for model in models:
            visible = changes[model.id]
            if model.client_visible == visible:
                continue
            model.client_visible = visible
            (shown if visible else hidden).append(model.id)
        self._session.flush()
        return sorted(shown), sorted(hidden)
