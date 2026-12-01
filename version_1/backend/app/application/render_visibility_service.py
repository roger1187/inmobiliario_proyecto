"""Servicio con el que el agente elige qué opciones de diseño puede ver el cliente."""

from collections.abc import Mapping

from app.application.audit_log_service import AuditLogService
from app.domain.enums import AuditAction
from app.domain.errors import InvalidTypologyInput
from app.domain.repositories import RenderVisibilityRepository
from app.domain.users import User

MAX_CHANGES = 500
AUDIT_ENTITY = "typology"


class RenderVisibilityService:
    """Guarda la elección de opciones visibles y la anota en la bitácora."""

    def __init__(self, visibility: RenderVisibilityRepository, audit: AuditLogService) -> None:
        """Crea el servicio.

        Args:
            visibility: repositorio donde se guarda la elección.
            audit: bitácora de cambios.
        """
        self._visibility = visibility
        self._audit = audit

    def set_visibility(
        self,
        user: User,
        session_id: int,
        typology_code: str,
        changes: Mapping[int, bool],
    ) -> tuple[list[int], list[int]]:
        """Marca qué opciones de una tipología puede ver el cliente.

        Args:
            user: agente con sesión.
            session_id: sesión del agente, para la bitácora.
            typology_code: tipología a la que pertenecen las opciones.
            changes: nueva visibilidad por identificador de imagen.

        Returns:
            Los identificadores que pasaron a visibles y los que pasaron a ocultos.

        Raises:
            InvalidTypologyInput: si no se pide ningún cambio o se piden demasiados.
            RenderNotFound: si alguna imagen no es una opción lista de esa tipología.
        """
        if not changes or len(changes) > MAX_CHANGES:
            raise InvalidTypologyInput(f"Indica entre 1 y {MAX_CHANGES} opciones.")
        shown, hidden = self._visibility.set_visible(typology_code, changes)
        if shown or hidden:
            self._audit.record(
                AuditAction.RENDER_VISIBILITY_CHANGED,
                user_id=user.id,
                session_id=session_id,
                entity=AUDIT_ENTITY,
                entity_id=typology_code,
                detail={"shown": shown, "hidden": hidden},
            )
        return shown, hidden
