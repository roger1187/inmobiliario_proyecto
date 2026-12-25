"""Repositorio SQL de los departamentos de un proyecto."""

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.domain.enums import UnitDataStatus
from app.domain.errors import ProjectNotFound
from app.domain.slug import slugify
from app.domain.units import TypologyInfo, Unit, UnitRow, UnitsOverview
from app.infrastructure.db.models import ProjectModel, TypologyModel, UnitModel

DEFAULT_LEVELS = 1


class SqlUnitRepository:
    """Lee y reemplaza los departamentos de un proyecto, creando las tipologías que falten."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def overview(self, project_slug: str) -> UnitsOverview:
        """Devuelve los departamentos y las tipologías de un proyecto.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Sus departamentos (por piso y código) y todas sus tipologías.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        units = self._session.scalars(
            select(UnitModel)
            .where(UnitModel.project_id == project.id)
            .options(selectinload(UnitModel.typology))
            .order_by(UnitModel.floor, UnitModel.code)
        )
        return UnitsOverview(
            units=tuple(_to_unit(model) for model in units),
            typologies=tuple(self.typologies(project_slug)),
        )

    def typologies(self, project_slug: str) -> list[TypologyInfo]:
        """Lista las tipologías de un proyecto, con o sin departamentos y con o sin plano.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Sus tipologías, en el orden en que se muestran.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        models = self._session.scalars(
            select(TypologyModel)
            .where(TypologyModel.project_id == project.id)
            .options(selectinload(TypologyModel.plans))
            .order_by(TypologyModel.sort_order, TypologyModel.id)
        )
        return [_to_info(model) for model in models]

    def replace(self, project_slug: str, rows: Sequence[UnitRow]) -> UnitsOverview:
        """Reemplaza todos los departamentos del proyecto por los de ``rows``.

        Args:
            project_slug: identificador del proyecto.
            rows: filas ya validadas.

        Returns:
            Los departamentos y tipologías resultantes.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        self._session.execute(delete(UnitModel).where(UnitModel.project_id == project.id))
        typologies = self._ensure_typologies(project, rows)
        self._session.add_all(
            UnitModel(
                project_id=project.id,
                typology=typologies[row.typology_name.casefold()],
                code=row.code,
                floor=row.floor,
                price_pen=row.price_pen,
                area_m2=row.area_m2,
                data_status=row.data_status.value,
            )
            for row in rows
        )
        self._session.flush()
        return self.overview(project_slug)

    def _project(self, slug: str) -> ProjectModel:
        project = self._session.scalar(select(ProjectModel).where(ProjectModel.slug == slug))
        if project is None:
            raise ProjectNotFound
        return project

    def _ensure_typologies(
        self, project: ProjectModel, rows: Sequence[UnitRow]
    ) -> dict[str, TypologyModel]:
        """Busca cada tipología del archivo por nombre o código; crea las que faltan."""
        existing = list(
            self._session.scalars(
                select(TypologyModel)
                .where(TypologyModel.project_id == project.id)
                .options(selectinload(TypologyModel.plans))
            )
        )
        next_order = 1 + (
            self._session.scalar(
                select(func.max(TypologyModel.sort_order)).where(
                    TypologyModel.project_id == project.id
                )
            )
            or 0
        )
        found: dict[str, TypologyModel] = {}
        for row in rows:
            key = row.typology_name.casefold()
            if key in found:
                continue
            model = _match(existing, row.typology_name)
            if model is None:
                model = TypologyModel(
                    project_id=project.id,
                    code=slugify(row.typology_name),
                    name=row.typology_name,
                    area=min(r.area_m2 for r in rows if r.typology_name.casefold() == key),
                    bedrooms=0,
                    bathrooms=0,
                    sort_order=next_order,
                    levels=row.levels or DEFAULT_LEVELS,
                )
                next_order += 1
                self._session.add(model)
                existing.append(model)
            elif not model.plans and row.levels:
                model.levels = row.levels  # sin plano, el archivo dice cuántos niveles tiene
            found[key] = model
        self._session.flush()
        return found


def _match(existing: list[TypologyModel], name: str) -> TypologyModel | None:
    code = slugify(name)
    return next(
        (m for m in existing if m.name.casefold() == name.casefold() or m.code == code), None
    )


def _to_unit(model: UnitModel) -> Unit:
    return Unit(
        code=model.code,
        typology_code=model.typology.code,
        typology_name=model.typology.name,
        floor=model.floor,
        price_pen=model.price_pen,
        area_m2=model.area_m2,
        data_status=UnitDataStatus(model.data_status),
    )


def _to_info(model: TypologyModel) -> TypologyInfo:
    levels = len(model.plans) if model.plans else model.levels
    return TypologyInfo(model.code, model.name, levels, has_plan=bool(model.plans))
