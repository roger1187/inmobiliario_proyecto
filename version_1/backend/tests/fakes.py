"""Dobles en memoria de repositorios y del hasher, para probar los servicios sin base de datos."""

from dataclasses import replace
from datetime import datetime, timedelta

from app.domain.enums import RoleCode
from app.domain.errors import UserNotFound
from app.domain.notifications import EmailMessage
from app.domain.users import (
    ActiveSession,
    AuditEntry,
    Credentials,
    NewUser,
    User,
    UserChanges,
)


class FakeHasher:
    """Hash reversible, solo para pruebas; cuenta cuántas veces se verificó."""

    def __init__(self) -> None:
        self.verifications = 0

    def hash(self, password: str) -> str:
        return f"hash::{password[::-1]}"

    def verify(self, password_hash: str, password: str) -> bool:
        self.verifications += 1
        return password_hash == self.hash(password)


class FakeUsers:
    def __init__(self) -> None:
        self.saved: list[NewUser] = []
        self.credentials: dict[str, Credentials] = {}
        self.logins: list[tuple[int, datetime]] = []

    def add(self, new_user: NewUser) -> User:
        user = User(
            len(self.saved) + 1,
            new_user.username,
            new_user.display_name,
            new_user.email,
            new_user.phone,
            frozenset({new_user.role}),
            new_user.agency_slug,
            True,
        )
        self.saved.append(new_user)
        self.credentials[user.username] = Credentials(user, new_user.password_hash)
        return user

    def get_credentials(self, username: str) -> Credentials | None:
        return self.credentials.get(username)

    def mark_login(self, user_id: int, at: datetime) -> None:
        self.logins.append((user_id, at))

    def set_password(self, user_id: int, password_hash: str) -> None:
        for username, credentials in self.credentials.items():
            if credentials.user.id == user_id:
                self.credentials[username] = Credentials(credentials.user, password_hash)

    def list_for_agency(self, agency_slug: str) -> list[User]:
        return [c.user for c in self.credentials.values() if c.user.agency_slug == agency_slug]

    def get(self, user_id: int) -> User | None:
        return next((c.user for c in self.credentials.values() if c.user.id == user_id), None)

    def find_admin(self, agency_slug: str) -> User | None:
        return next((u for u in self.list_for_agency(agency_slug) if u.is_admin), None)

    def update(self, user_id: int, changes: UserChanges) -> User:
        raise NotImplementedError

    def grant_role(self, username: str, role: RoleCode) -> User:
        credentials = self.credentials.get(username)
        if credentials is None:
            raise UserNotFound(f"El usuario «{username}» no existe.")
        user = replace(credentials.user, roles=credentials.user.roles | {role})
        self.credentials[username] = Credentials(user, credentials.password_hash)
        return user


class FakeSessions:
    def __init__(self, users: FakeUsers) -> None:
        self._users = users
        self.rows: dict[int, dict[str, object]] = {}

    def add(
        self,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
        ip_masked: str | None,
        user_agent: str | None,
    ) -> int:
        session_id = len(self.rows) + 1
        self.rows[session_id] = {
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "ip_masked": ip_masked,
            "user_agent": user_agent,
            "revoked_at": None,
        }
        return session_id

    def get_active(self, token_hash: str, now: datetime, idle: timedelta) -> ActiveSession | None:
        for session_id, row in self.rows.items():
            expires_at = row["expires_at"]
            assert isinstance(expires_at, datetime)
            if row["token_hash"] == token_hash and row["revoked_at"] is None and expires_at > now:
                user = next(
                    c.user for c in self._users.credentials.values() if c.user.id == row["user_id"]
                )
                row["expires_at"] = now + idle
                return ActiveSession(session_id, user)
        return None

    def revoke(self, session_id: int, at: datetime) -> None:
        self.rows[session_id]["revoked_at"] = at


class FakeAuditLog:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def add(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class FakeMailer:
    """Guarda los correos en lugar de enviarlos; puede simular un fallo."""

    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[EmailMessage] = []
        self.error = error

    def send(self, message: EmailMessage) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append(message)
