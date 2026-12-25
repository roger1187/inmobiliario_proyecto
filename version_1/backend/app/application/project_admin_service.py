"""Servicio con el que un administrador edita el proyecto, la inmobiliaria y su marca."""

from dataclasses import fields
from typing import Any

from app.application.audit_log_service import AuditLogService
from app.application.project_validation import (
    detect_logo_extension,
    validate_agency,
    validate_project,
)
from app.domain.administration import AgencyUpdate, ProjectUpdate
from app.domain.catalog import Agency, Project
from app.domain.enums import AuditAction
from app.domain.errors import AgencyNotFound, NotAuthorized, ProjectNotFound
from app.domain.repositories import AgencyRepository, LogoStore, ProjectRepository
from app.domain.users import User

PROJECT_ENTITY = "project"
AGENCY_ENTITY = "agency"


class ProjectAdminService:
    """Lee los datos del proyecto y de la marca, y solo deja editarlos a un administrador."""

    def __init__(
        self,
        projects: ProjectRepository,
        agencies: AgencyRepository,
        logos: LogoStore,
        audit: AuditLogService,
    ) -> None:
        """Crea el servicio.

        Args:
            projects: lectura y edición de proyectos.
            agencies: lectura y edición de la inmobiliaria.
            logos: almacén de los archivos de logo.
            audit: bitácora de cambios.
        """
        self._projects = projects
        self._agencies = agencies
        self._logos = logos
        self._audit = audit

    def list_projects(self, user: User) -> list[Project]:
        """Lista los proyectos de la inmobiliaria del usuario.

        Args:
            user: usuario con sesión.

        Returns:
            Los proyectos de su inmobiliaria.
        """
        return self._projects.list_for_agency(user.agency_slug)

    def get_agency(self, user: User) -> Agency:
        """Devuelve la inmobiliaria del usuario con sus datos de empresa y de marca.

        Args:
            user: usuario con sesión; debe ser administrador (los datos de la empresa, como
                el RUC y el contacto, son solo suyos).

        Returns:
            La inmobiliaria con sus datos de contacto y de marca.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            AgencyNotFound: si la inmobiliaria del usuario ya no existe.
        """
        _require_admin(user)
        agency = self._agencies.get(user.agency_slug)
        if agency is None:
            raise AgencyNotFound(f"La inmobiliaria «{user.agency_slug}» no existe.")
        return agency

    def update_project(
        self, user: User, session_id: int, slug: str, update: ProjectUpdate
    ) -> Project:
        """Guarda los datos nuevos de un proyecto.

        Args:
            user: usuario con sesión; debe ser administrador.
            session_id: sesión del usuario, para la bitácora.
            slug: identificador del proyecto.
            update: datos recibidos del formulario.

        Returns:
            El proyecto actualizado.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            ProjectNotFound: si el proyecto no existe en su inmobiliaria.
            InvalidProjectInput: si algún dato no es válido.
        """
        _require_admin(user)
        clean = validate_project(update)
        current = self._projects.get(user.agency_slug, slug)
        if current is None:
            raise ProjectNotFound
        saved = self._projects.update(user.agency_slug, slug, clean)
        self._audit.record(
            AuditAction.PROJECT_UPDATED,
            user_id=user.id,
            session_id=session_id,
            entity=PROJECT_ENTITY,
            entity_id=slug,
            detail={"fields": _changed_fields(current, clean)},
        )
        return saved

    def update_agency(self, user: User, session_id: int, update: AgencyUpdate) -> Agency:
        """Guarda los datos nuevos de la inmobiliaria y de su marca.

        Args:
            user: usuario con sesión; debe ser administrador.
            session_id: sesión del usuario, para la bitácora.
            update: datos recibidos del formulario.

        Returns:
            La inmobiliaria actualizada.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            AgencyNotFound: si la inmobiliaria no existe.
            InvalidProjectInput: si algún dato no es válido.
        """
        _require_admin(user)
        clean = validate_agency(update)
        current = self.get_agency(user)
        saved = self._agencies.update(user.agency_slug, clean)
        self._audit.record(
            AuditAction.AGENCY_UPDATED,
            user_id=user.id,
            session_id=session_id,
            entity=AGENCY_ENTITY,
            entity_id=user.agency_slug,
            detail={"fields": _changed_fields(current, clean)},
        )
        return saved

    def replace_logo(self, user: User, session_id: int, content: bytes) -> Agency:
        """Guarda un logo nuevo y borra el anterior.

        Args:
            user: usuario con sesión; debe ser administrador.
            session_id: sesión del usuario, para la bitácora.
            content: bytes de la imagen subida.

        Returns:
            La inmobiliaria con su logo nuevo.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            InvalidProjectInput: si el archivo no es un PNG, JPG o WebP de hasta 1 MB.
            AgencyNotFound: si la inmobiliaria no existe.
        """
        _require_admin(user)
        extension = detect_logo_extension(content)
        previous = self.get_agency(user).logo_path
        new_path = self._logos.save(user.agency_slug, content, extension)
        try:
            saved = self._agencies.set_logo(user.agency_slug, new_path)
            self._record_logo_change(user, session_id, removed=False)
        except Exception:
            self._logos.discard(new_path)
            raise
        if previous:
            self._logos.discard(previous)
        return saved

    def remove_logo(self, user: User, session_id: int) -> Agency:
        """Quita el logo de la inmobiliaria.

        Args:
            user: usuario con sesión; debe ser administrador.
            session_id: sesión del usuario, para la bitácora.

        Returns:
            La inmobiliaria sin logo.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            AgencyNotFound: si la inmobiliaria no existe.
        """
        _require_admin(user)
        previous = self.get_agency(user).logo_path
        saved = self._agencies.set_logo(user.agency_slug, None)
        self._record_logo_change(user, session_id, removed=True)
        if previous:
            self._logos.discard(previous)
        return saved

    def _record_logo_change(self, user: User, session_id: int, *, removed: bool) -> None:
        """Anota en la bitácora que el logo se cambió o se quitó."""
        self._audit.record(
            AuditAction.LOGO_CHANGED,
            user_id=user.id,
            session_id=session_id,
            entity=AGENCY_ENTITY,
            entity_id=user.agency_slug,
            detail={"removed": removed},
        )


def _require_admin(user: User) -> None:
    """Falla si el usuario no es administrador."""
    if not user.is_admin:
        raise NotAuthorized


def _changed_fields(current: Any, update: Any) -> list[str]:
    """Nombres de los campos de ``update`` cuyo valor difiere del que tiene ``current``."""
    return [
        field.name
        for field in fields(update)
        if _comparable(getattr(current, field.name)) != _comparable(getattr(update, field.name))
    ]


def _comparable(value: Any) -> Any:
    """Normaliza listas y tuplas para poder compararlas."""
    return list(value) if isinstance(value, list | tuple) else value
