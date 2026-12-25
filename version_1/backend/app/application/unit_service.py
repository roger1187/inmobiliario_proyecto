"""Servicio con el que el administrador carga y consulta los departamentos de un proyecto."""

from collections.abc import Sequence

from app.application.audit_log_service import AuditLogService
from app.application.unit_csv import parse_units_csv
from app.domain.catalog import Project
from app.domain.enums import AuditAction
from app.domain.errors import NotAuthorized, ProjectNotFound
from app.domain.repositories import ProjectRepository, UnitRepository
from app.domain.slug import slugify
from app.domain.units import TypologyInfo, Unit, UnitRow, UnitsOverview
from app.domain.users import User

PROJECT_ENTITY = "project"
DEFAULT_LEVELS = 1


class UnitService:
    """Lista los departamentos de un proyecto y los reemplaza con un archivo CSV."""

    def __init__(
        self, projects: ProjectRepository, units: UnitRepository, audit: AuditLogService
    ) -> None:
        """Crea el servicio.

        Args:
            projects: lectura de proyectos (valida que el proyecto sea de la inmobiliaria).
            units: lectura y reemplazo de departamentos.
            audit: bitácora de cambios.
        """
        self._projects = projects
        self._units = units
        self._audit = audit

    def overview(self, user: User, slug: str) -> UnitsOverview:
        """Devuelve los departamentos y tipologías guardados de un proyecto.

        Args:
            user: usuario con sesión de la inmobiliaria (cualquier perfil: es solo lectura).
            slug: identificador del proyecto.

        Returns:
            Los departamentos y las tipologías del proyecto.

        Raises:
            ProjectNotFound: si el proyecto no existe en su inmobiliaria.
        """
        self._project(user, slug)
        return self._units.overview(slug)

    def preview(self, user: User, slug: str, content: bytes) -> UnitsOverview:
        """Valida el archivo y muestra cómo quedaría, sin guardar nada.

        Args:
            user: usuario con sesión; debe ser administrador.
            slug: identificador del proyecto.
            content: bytes del CSV.

        Returns:
            Los departamentos y tipologías tal como quedarían al guardar.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            ProjectNotFound: si el proyecto no existe en su inmobiliaria.
            InvalidUnitsFile: con todos los problemas del archivo, si los tiene.
        """
        floors = self._check(user, slug)
        rows = parse_units_csv(content, floors)
        return _simulate(rows, self._units.typologies(slug))

    def import_units(self, user: User, session_id: int, slug: str, content: bytes) -> UnitsOverview:
        """Reemplaza los departamentos del proyecto por los del archivo.

        Args:
            user: usuario con sesión; debe ser administrador.
            session_id: sesión del administrador, para la bitácora.
            slug: identificador del proyecto.
            content: bytes del CSV.

        Returns:
            Los departamentos y tipologías guardados.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            ProjectNotFound: si el proyecto no existe en su inmobiliaria.
            InvalidUnitsFile: con todos los problemas del archivo, si los tiene.
        """
        floors = self._check(user, slug)
        rows = parse_units_csv(content, floors)
        saved = self._units.replace(slug, rows)
        self._audit.record(
            AuditAction.UNITS_IMPORTED,
            user_id=user.id,
            session_id=session_id,
            entity=PROJECT_ENTITY,
            entity_id=slug,
            detail={"units": len(saved.units), "typologies": len(saved.typologies)},
        )
        return saved

    def _check(self, user: User, slug: str) -> int:
        """Comprueba el rol y el proyecto; devuelve cuántos pisos tiene."""
        if not user.is_admin:
            raise NotAuthorized
        return self._project(user, slug).floors

    def _project(self, user: User, slug: str) -> Project:
        """Devuelve el proyecto de la inmobiliaria del usuario o falla si no existe."""
        project = self._projects.get(user.agency_slug, slug)
        if project is None:
            raise ProjectNotFound
        return project


def _simulate(rows: Sequence[UnitRow], saved: Sequence[TypologyInfo]) -> UnitsOverview:
    """Arma el resultado de una carga sin guardarla (para la vista previa)."""
    by_name = {t.name.casefold(): t for t in saved}
    by_code = {t.code: t for t in saved}
    infos: dict[str, TypologyInfo] = {t.code: t for t in saved}
    codes: dict[str, str] = {}
    for row in rows:
        key = row.typology_name.casefold()
        if key in codes:
            continue
        match = by_name.get(key) or by_code.get(slugify(row.typology_name))
        if match is None:
            code = slugify(row.typology_name)
            match = TypologyInfo(code, row.typology_name, row.levels or DEFAULT_LEVELS, False)
            infos[code] = match
        elif not match.has_plan and row.levels:
            match = TypologyInfo(match.code, match.name, row.levels, False)
            infos[match.code] = match
        codes[key] = match.code
    units = sorted(
        (
            Unit(
                row.code,
                codes[row.typology_name.casefold()],
                infos[codes[row.typology_name.casefold()]].name,
                row.floor,
                row.price_pen,
                row.area_m2,
                row.data_status,
            )
            for row in rows
        ),
        key=lambda unit: (unit.floor, unit.code),
    )
    return UnitsOverview(tuple(units), tuple(infos.values()))
