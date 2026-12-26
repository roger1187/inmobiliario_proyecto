from datetime import UTC, datetime, timedelta

import pytest

from app.application.audit_log_service import AuditLogService
from app.application.auth_service import AuthService
from app.application.user_service import UserService
from app.core.privacy import mask_ip
from app.domain.enums import AuditAction
from app.domain.errors import InvalidContact, NotAuthenticated, WeakPassword
from tests.fakes import FakeAuditLog, FakeHasher, FakeSessions, FakeUsers

START = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)
IDLE = timedelta(minutes=30)


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


class World:
    """Un servicio de autenticación con un agente ``rcaceres`` ya creado."""

    def __init__(self) -> None:
        self.users = FakeUsers()
        self.sessions = FakeSessions(self.users)
        self.audit = FakeAuditLog()
        self.hasher = FakeHasher()
        self.clock = Clock()
        UserService(self.users, self.hasher).create_agent(
            "rcaceres", "123456", "Roger Caceres", "dkasa", enforce_password_policy=False
        )
        self.auth = AuthService(
            self.users, self.sessions, AuditLogService(self.audit), self.hasher, IDLE, self.clock
        )


def test_login_with_valid_credentials_creates_a_session_and_logs_it() -> None:
    world = World()

    result = world.auth.login(" RCaceres ", "123456", ip_masked="10.0.0.x", user_agent="Edge")

    assert result is not None
    assert result.user.username == "rcaceres"
    assert result.expires_at == START + IDLE
    row = world.sessions.rows[result.session_id]
    assert row["token_hash"] != result.token  # solo se guarda el hash del token
    assert (row["ip_masked"], row["user_agent"]) == ("10.0.0.x", "Edge")
    assert world.users.logins == [(result.user.id, START)]
    entry = world.audit.entries[0]
    assert (entry.action, entry.user_id, entry.session_id) == (
        AuditAction.LOGIN,
        result.user.id,
        result.session_id,
    )


@pytest.mark.parametrize(("username", "password"), [("rcaceres", "otra"), ("nadie", "123456")])
def test_failed_login_returns_none_and_logs_without_the_typed_username(
    username: str, password: str
) -> None:
    world = World()

    assert world.auth.login(username, password) is None

    (entry,) = world.audit.entries
    assert entry.action is AuditAction.LOGIN_FAILED
    assert (entry.user_id, entry.session_id) == (None, None)
    assert entry.detail == {"reason": "invalid_credentials"}
    assert username not in str(entry)
    assert password not in str(entry)
    assert world.sessions.rows == {}


def test_login_only_works_through_the_link_of_the_users_agency() -> None:
    world = World()

    assert world.auth.login("rcaceres", "123456", agency_slug="otra") is None
    assert world.auth.login("rcaceres", "123456", agency_slug="dkasa") is not None
    assert world.auth.login("rcaceres", "123456") is not None


def test_an_unknown_user_still_costs_a_password_verification() -> None:
    world = World()
    before = world.hasher.verifications

    world.auth.login("nadie", "123456")

    assert world.hasher.verifications == before + 1


def test_authenticate_accepts_a_valid_token_and_rejects_the_rest() -> None:
    world = World()
    result = world.auth.login("rcaceres", "123456")
    assert result is not None

    assert world.auth.authenticate(result.token).user.username == "rcaceres"
    for token in (None, "", "token-falso"):
        with pytest.raises(NotAuthenticated):
            world.auth.authenticate(token)


def test_a_session_expires_after_the_idle_time_without_activity() -> None:
    world = World()
    result = world.auth.login("rcaceres", "123456")
    assert result is not None

    world.clock.now = START + IDLE + timedelta(seconds=1)

    with pytest.raises(NotAuthenticated):
        world.auth.authenticate(result.token)


def test_activity_renews_the_session_so_there_is_no_fixed_cap() -> None:
    world = World()
    result = world.auth.login("rcaceres", "123456")
    assert result is not None

    for _ in range(10):  # cinco horas de trabajo, con actividad cada 29 minutos
        world.clock.now += IDLE - timedelta(minutes=1)
        assert world.auth.authenticate(result.token).user.username == "rcaceres"

    world.clock.now += IDLE + timedelta(seconds=1)
    with pytest.raises(NotAuthenticated):
        world.auth.authenticate(result.token)


def test_logout_revokes_the_session_and_logs_it() -> None:
    world = World()
    result = world.auth.login("rcaceres", "123456")
    assert result is not None

    world.auth.logout(result.token)

    assert world.sessions.rows[result.session_id]["revoked_at"] == START
    assert world.audit.entries[-1].action is AuditAction.LOGOUT
    with pytest.raises(NotAuthenticated):
        world.auth.authenticate(result.token)


def test_logout_with_an_invalid_token_does_nothing() -> None:
    world = World()

    world.auth.logout("token-falso")
    world.auth.logout(None)

    assert world.audit.entries == []


# --- Reglas de UserService nuevas ------------------------------------------------------------


def test_weak_password_is_rejected_unless_the_policy_is_explicitly_disabled() -> None:
    service = UserService(FakeUsers(), FakeHasher())

    with pytest.raises(WeakPassword):
        service.create_agent("rcaceres", "123456", "Roger", "dkasa")

    user = service.create_agent(
        "rcaceres", "123456", "Roger", "dkasa", phone="941380199", enforce_password_policy=False
    )
    assert user.phone == "941380199"


@pytest.mark.parametrize(
    ("email", "phone"), [("sin-arroba", None), ("a@b", None), (None, "12345"), (None, "94138-0199")]
)
def test_invalid_email_or_phone_is_rejected(email: str | None, phone: str | None) -> None:
    with pytest.raises(InvalidContact):
        UserService(FakeUsers(), FakeHasher()).create_agent(
            "rcaceres", "una-clave-larga-123", "Roger", "dkasa", email=email, phone=phone
        )


# --- Privacidad ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("192.168.1.45", "192.168.1.x"),
        ("2001:db8:85a3::8a2e:370:7334", "2001:0db8:85a3:x"),
        ("no-es-una-ip", None),
        (None, None),
    ],
)
def test_mask_ip_hides_the_last_part(address: str | None, expected: str | None) -> None:
    assert mask_ip(address) == expected
