"""Servicio de autenticación de agentes: inicio y cierre de sesión."""

import hashlib
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.application.audit_log_service import AuditLogService
from app.application.user_service import MIN_PASSWORD_LENGTH
from app.domain.enums import AuditAction
from app.domain.errors import NotAuthenticated, WeakPassword, WrongCurrentPassword
from app.domain.repositories import SessionRepository, UserRepository
from app.domain.security import PasswordHasher
from app.domain.users import ActiveSession, LoginResult, User

TOKEN_BYTES = 32
USER_AGENT_MAX_LENGTH = 300
SESSION_ENTITY = "session"
INVALID_CREDENTIALS_REASON = "invalid_credentials"
# Se verifica contra este hash cuando el usuario no existe, para que responder
# "usuario inexistente" no sea más rápido que responder "clave incorrecta".
DUMMY_PASSWORD = "contraseña-que-nadie-usa"


def _utc_now() -> datetime:
    return datetime.now(UTC)


class AuthService:
    """Autentica agentes y administra sus sesiones, dejando cada suceso en la bitácora."""

    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        audit: AuditLogService,
        hasher: PasswordHasher,
        session_idle: timedelta,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Crea el servicio.

        Args:
            users: repositorio de usuarios.
            sessions: repositorio de sesiones.
            audit: bitácora de cambios.
            hasher: verifica las claves.
            session_idle: cuánto puede pasar una sesión sin actividad antes de vencer.
            clock: devuelve la hora actual en UTC (se inyecta en las pruebas).
        """
        self._users = users
        self._sessions = sessions
        self._audit = audit
        self._hasher = hasher
        self._session_idle = session_idle
        self._clock = clock
        self._dummy_hash = hasher.hash(DUMMY_PASSWORD)

    def login(
        self,
        username: str,
        password: str,
        ip_masked: str | None = None,
        user_agent: str | None = None,
        agency_slug: str | None = None,
    ) -> LoginResult | None:
        """Inicia sesión.

        Un intento fallido se registra en la bitácora **sin** el usuario ni la clave escritos.

        Args:
            username: nombre de usuario (se normaliza a minúsculas).
            password: clave en texto plano.
            ip_masked: IP del cliente con el último tramo oculto.
            user_agent: navegador del cliente.
            agency_slug: inmobiliaria del enlace por el que se ingresa; si se indica, solo
                pueden entrar los usuarios de esa inmobiliaria. ``None`` no restringe.

        Returns:
            El resultado con el token de la sesión, o ``None`` si las credenciales no son
            válidas (usuario inexistente, desactivado, clave incorrecta o de otra
            inmobiliaria: el mismo resultado en todos los casos, para no revelar cuál fue).
        """
        credentials = self._users.get_credentials(username.strip().lower())
        stored_hash = credentials.password_hash if credentials else self._dummy_hash
        valid = self._hasher.verify(stored_hash, password)
        wrong_agency = (
            credentials is not None
            and agency_slug is not None
            and credentials.user.agency_slug != agency_slug
        )
        if credentials is None or not valid or wrong_agency:
            self._audit.record(
                AuditAction.LOGIN_FAILED, detail={"reason": INVALID_CREDENTIALS_REASON}
            )
            return None

        now = self._clock()
        token = secrets.token_urlsafe(TOKEN_BYTES)
        expires_at = now + self._session_idle
        session_id = self._sessions.add(
            user_id=credentials.user.id,
            token_hash=_hash_token(token),
            expires_at=expires_at,
            ip_masked=ip_masked,
            user_agent=user_agent[:USER_AGENT_MAX_LENGTH] if user_agent else None,
        )
        self._users.mark_login(credentials.user.id, now)
        self._audit.record(
            AuditAction.LOGIN,
            user_id=credentials.user.id,
            session_id=session_id,
            entity=SESSION_ENTITY,
            entity_id=str(session_id),
        )
        return LoginResult(credentials.user, session_id, token, expires_at)

    def authenticate(self, token: str | None) -> ActiveSession:
        """Devuelve la sesión vigente que corresponde a un token.

        Args:
            token: token de la cookie; puede ser ``None`` si no vino.

        Returns:
            La sesión vigente, con su usuario.

        Raises:
            NotAuthenticated: si no hay token o la sesión no existe, pasó mucho tiempo sin
                actividad o fue revocada.
        """
        if not token:
            raise NotAuthenticated
        session = self._sessions.get_active(_hash_token(token), self._clock(), self._session_idle)
        if session is None:
            raise NotAuthenticated
        return session

    def change_password(
        self, user: User, session_id: int, current_password: str, new_password: str
    ) -> None:
        """Cambia la clave del propio usuario, que debe escribir la actual.

        Args:
            user: usuario con sesión.
            session_id: sesión en curso, para la bitácora.
            current_password: clave actual en texto plano.
            new_password: clave nueva en texto plano.

        Raises:
            WrongCurrentPassword: si la clave actual no es correcta.
            WeakPassword: si la clave nueva es demasiado corta o igual a la actual.
        """
        credentials = self._users.get_credentials(user.username)
        if credentials is None or not self._hasher.verify(
            credentials.password_hash, current_password
        ):
            raise WrongCurrentPassword
        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise WeakPassword(f"La clave debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.")
        if new_password == current_password:
            raise WeakPassword("La clave nueva debe ser distinta de la actual.")
        self._users.set_password(user.id, self._hasher.hash(new_password))
        self._audit.record(
            AuditAction.USER_UPDATED,
            user_id=user.id,
            session_id=session_id,
            entity="user",
            entity_id=str(user.id),
            detail={"fields": ["password"]},
        )

    def logout(self, token: str | None) -> None:
        """Cierra la sesión de un token; si ya no es válida, no hace nada.

        Args:
            token: token de la cookie; puede ser ``None``.
        """
        if not token:
            return
        session = self._sessions.get_active(_hash_token(token), self._clock(), self._session_idle)
        if session is None:
            return
        self._sessions.revoke(session.id, self._clock())
        self._audit.record(
            AuditAction.LOGOUT,
            user_id=session.user.id,
            session_id=session.id,
            entity=SESSION_ENTITY,
            entity_id=str(session.id),
        )


def _hash_token(token: str) -> str:
    """Calcula el hash SHA-256 (64 caracteres) con el que se guarda el token."""
    return hashlib.sha256(token.encode()).hexdigest()
