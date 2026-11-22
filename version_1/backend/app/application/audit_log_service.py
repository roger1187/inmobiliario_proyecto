"""Servicio de la bitácora de cambios."""

from typing import Any

from app.domain.enums import AuditAction
from app.domain.errors import SensitiveAuditDetail
from app.domain.repositories import AuditLogRepository
from app.domain.users import AuditEntry

SENSITIVE_KEYS = frozenset(
    {
        "dni",
        "email",
        "phone",
        "celular",
        "first_name",
        "last_name",
        "username",
        "password",
        "token",
    }
)


class AuditLogService:
    """Registra quién hizo qué y en qué sesión, sin guardar datos personales."""

    def __init__(self, audit_log: AuditLogRepository) -> None:
        """Crea el servicio.

        Args:
            audit_log: repositorio donde se guardan las entradas.
        """
        self._audit_log = audit_log

    def record(
        self,
        action: AuditAction,
        *,
        user_id: int | None = None,
        session_id: int | None = None,
        entity: str | None = None,
        entity_id: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> None:
        """Guarda una entrada en la bitácora.

        Debe llamarse dentro de la misma transacción que el cambio que describe.

        Args:
            action: qué ocurrió.
            user_id: quién lo hizo; ``None`` si no hay usuario (por ejemplo, login fallido).
            session_id: sesión del usuario en la que ocurrió.
            entity: tipo de dato afectado.
            entity_id: identificador del dato afectado.
            detail: qué cambió (antes y después), sin datos personales.

        Raises:
            SensitiveAuditDetail: si ``detail`` contiene claves de datos personales o secretos.
        """
        if detail is not None:
            _reject_sensitive_keys(detail)
        self._audit_log.add(AuditEntry(action, user_id, session_id, entity, entity_id, detail))


def _reject_sensitive_keys(value: Any) -> None:
    """Recorre el detalle y falla si alguna clave es sensible."""
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in SENSITIVE_KEYS:
                raise SensitiveAuditDetail(f"La clave «{key}» no puede guardarse en la bitácora.")
            _reject_sensitive_keys(item)
    elif isinstance(value, list | tuple):
        for item in value:
            _reject_sensitive_keys(item)
