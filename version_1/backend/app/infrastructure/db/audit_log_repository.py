"""Repositorio SQL de la bitácora (solo agrega entradas)."""

from sqlalchemy.orm import Session

from app.domain.users import AuditEntry
from app.infrastructure.db.models import AuditLogModel


class SqlAuditLogRepository:
    """Agrega entradas a la tabla ``audit_log``; no ofrece modificar ni borrar."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def add(self, entry: AuditEntry) -> None:
        """Agrega una entrada a la bitácora.

        Args:
            entry: la entrada a guardar.
        """
        self._session.add(
            AuditLogModel(
                user_id=entry.user_id,
                session_id=entry.session_id,
                action=entry.action.value,
                entity=entry.entity,
                entity_id=entry.entity_id,
                detail_json=entry.detail,
            )
        )
