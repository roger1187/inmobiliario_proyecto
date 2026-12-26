"""Repositorio SQL de sesiones de usuario."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.users import ActiveSession
from app.infrastructure.db.models import UserModel, UserSessionModel
from app.infrastructure.db.user_repository import to_user


class SqlSessionRepository:
    """Guarda las sesiones de usuario; solo conoce el hash del token, nunca el token."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def add(
        self,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
        ip_masked: str | None,
        user_agent: str | None,
    ) -> int:
        """Crea una sesión.

        Args:
            user_id: dueño de la sesión.
            token_hash: hash del token de la cookie.
            expires_at: vencimiento por inactividad (UTC).
            ip_masked: IP con el último tramo oculto.
            user_agent: navegador, recortado.

        Returns:
            El identificador de la sesión.
        """
        model = UserSessionModel(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            ip_masked=ip_masked,
            user_agent=user_agent,
        )
        self._session.add(model)
        self._session.flush()
        return model.id

    def get_active(self, token_hash: str, now: datetime, idle: timedelta) -> ActiveSession | None:
        """Busca una sesión vigente, marca su última actividad y la renueva.

        Args:
            token_hash: hash del token de la cookie.
            now: momento actual (UTC).
            idle: tiempo sin actividad que tolera la sesión; el vencimiento pasa a ser
                ``now + idle``.

        Returns:
            La sesión si existe, no estuvo inactiva más de ``idle``, no fue revocada y su
            usuario sigue activo.
        """
        model = self._session.scalar(
            select(UserSessionModel).where(UserSessionModel.token_hash == token_hash)
        )
        if model is None or model.revoked_at is not None:
            return None
        if _as_utc(model.expires_at) <= now:
            return None
        user = self._session.get_one(UserModel, model.user_id)
        if not user.is_active:
            return None
        model.last_seen_at = now
        model.expires_at = now + idle
        return ActiveSession(id=model.id, user=to_user(user))

    def revoke(self, session_id: int, at: datetime) -> None:
        """Revoca una sesión.

        Args:
            session_id: sesión a revocar.
            at: momento de la revocación (UTC).
        """
        self._session.get_one(UserSessionModel, session_id).revoked_at = at


def _as_utc(value: datetime) -> datetime:
    """SQLite devuelve fechas sin zona horaria: se guardan siempre en UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)
