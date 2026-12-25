"""Repositorio SQL de escritura de tipologías."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.catalog import Typology
from app.domain.errors import CatalogNotSeeded, TypologyAlreadyExists
from app.infrastructure.db.models import (
    ProjectModel,
    RoomModel,
    TypologyModel,
    TypologyPlanModel,
)

FIRST_LEVEL = 1


class SqlTypologyRepository:
    """Agrega tipologías al primer proyecto de la base de datos."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def add(self, typology: Typology) -> None:
        """Agrega una tipología, con sus plantas y ambientes, al final del proyecto.

        Si ya existe una con el mismo código pero sin plano (la creó la carga de departamentos),
        la completa con el plano y los ambientes en lugar de crear otra.

        Args:
            typology: tipología nueva.

        Raises:
            CatalogNotSeeded: si todavía no hay un proyecto cargado.
            TypologyAlreadyExists: si ya existe una con el mismo código.
        """
        project = self._session.scalars(select(ProjectModel).order_by(ProjectModel.id)).first()
        if project is None:
            raise CatalogNotSeeded
        pending = self._session.scalar(
            select(TypologyModel).where(
                TypologyModel.project_id == project.id, TypologyModel.code == typology.code
            )
        )
        if pending is not None:
            self._complete(pending, typology)
            return
        last_order = self._session.scalar(
            select(func.max(TypologyModel.sort_order)).where(TypologyModel.project_id == project.id)
        )
        model = _to_model(typology, 0 if last_order is None else last_order + 1)
        model.project_id = project.id
        try:
            with self._session.begin_nested():
                self._session.add(model)
        except IntegrityError:
            raise TypologyAlreadyExists from None

    def _complete(self, pending: TypologyModel, typology: Typology) -> None:
        """Completa una tipología sin plano; si ya lo tiene, es un duplicado."""
        if pending.plans:
            raise TypologyAlreadyExists
        pending.area = typology.area
        pending.bedrooms = typology.bedrooms
        pending.bathrooms = typology.bathrooms
        pending.area_note = typology.area_note
        pending.levels = max(len(typology.plans), 1)
        pending.plans = _plan_models(typology)
        pending.rooms = _room_models(typology)
        self._session.flush()


def _to_model(typology: Typology, order: int) -> TypologyModel:
    return TypologyModel(
        code=typology.code,
        name=typology.name,
        area=typology.area,
        bedrooms=typology.bedrooms,
        bathrooms=typology.bathrooms,
        area_note=typology.area_note,
        sort_order=order,
        levels=max(len(typology.plans), 1),
        plans=_plan_models(typology),
        rooms=_room_models(typology),
    )


def _plan_models(typology: Typology) -> list[TypologyPlanModel]:
    return [
        TypologyPlanModel(
            level=level,
            label=plan.label,
            image_path=plan.image_path,
            crop_x=plan.crop[0],
            crop_y=plan.crop[1],
            crop_w=plan.crop[2],
            crop_h=plan.crop[3],
        )
        for level, plan in enumerate(typology.plans, start=FIRST_LEVEL)
    ]


def _room_models(typology: Typology) -> list[RoomModel]:
    return [
        RoomModel(
            code=room.code,
            name=room.name,
            kind=room.kind.value if room.kind else None,
            level=room.level,
            default_use=room.default_use,
            width=room.width,
            length=room.length,
            area=room.area,
            sort_order=position,
        )
        for position, room in enumerate(typology.rooms)
    ]
