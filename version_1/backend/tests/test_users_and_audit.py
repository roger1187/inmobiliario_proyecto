import pytest
from argon2 import PasswordHasher as Argon2
from sqlalchemy import func, select, text
from sqlalchemy.exc import DatabaseError, IntegrityError
from sqlalchemy.orm import Session

from app.application.audit_log_service import AuditLogService
from app.application.user_service import MIN_PASSWORD_LENGTH, UserService
from app.domain.enums import AuditAction, RoleCode
from app.domain.errors import (
    AgencyNotFound,
    InvalidDisplayName,
    InvalidUsername,
    SensitiveAuditDetail,
    UsernameAlreadyTaken,
    WeakPassword,
)
from app.domain.users import AuditEntry, NewUser, User
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.models import AuditLogModel, RoleModel, UserModel, UserSessionModel
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher

GOOD_PASSWORD = "una-clave-larga-123"


class FakeUsers:
    """Repositorio en memoria para probar el servicio sin base de datos."""

    def __init__(self) -> None:
        self.saved: list[NewUser] = []

    def add(self, new_user: NewUser) -> User:
        self.saved.append(new_user)
        return User(
            1,
            new_user.username,
            new_user.display_name,
            new_user.email,
            new_user.role,
            new_user.agency_slug,
            True,
        )


class FakeHasher:
    def hash(self, password: str) -> str:
        return f"hash::{password[::-1]}"


class FakeAuditLog:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def add(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


def _service() -> tuple[UserService, FakeUsers]:
    users = FakeUsers()
    return UserService(users, FakeHasher()), users


# --- UserService -----------------------------------------------------------------------------


def test_create_agent_normalizes_the_username_and_hashes_the_password() -> None:
    service, users = _service()

    user = service.create_agent("  RCaceres ", GOOD_PASSWORD, " Roger ", "dkasa", email=" ")

    saved = users.saved[0]
    assert user.username == "rcaceres"
    assert saved.display_name == "Roger"
    assert saved.email is None
    assert saved.role is RoleCode.REAL_ESTATE_AGENT
    assert saved.password_hash != GOOD_PASSWORD
    assert GOOD_PASSWORD not in saved.password_hash


@pytest.mark.parametrize("username", ["ab", "con espacio", "Ñandú", "-inicio", "x" * 41])
def test_create_agent_rejects_invalid_usernames(username: str) -> None:
    service, users = _service()
    with pytest.raises(InvalidUsername):
        service.create_agent(username, GOOD_PASSWORD, "Roger", "dkasa")
    assert users.saved == []


def test_create_agent_rejects_a_short_password() -> None:
    service, _ = _service()
    with pytest.raises(WeakPassword):
        service.create_agent("roger", "x" * (MIN_PASSWORD_LENGTH - 1), "Roger", "dkasa")


def test_create_agent_rejects_an_empty_display_name() -> None:
    service, _ = _service()
    with pytest.raises(InvalidDisplayName):
        service.create_agent("roger", GOOD_PASSWORD, "   ", "dkasa")


# --- AuditLogService -------------------------------------------------------------------------


def test_record_saves_the_entry_with_user_and_session() -> None:
    repository = FakeAuditLog()

    AuditLogService(repository).record(
        AuditAction.LOGIN,
        user_id=3,
        session_id=7,
        entity="session",
        entity_id="7",
        detail={"result": "ok"},
    )

    assert repository.entries == [
        AuditEntry(AuditAction.LOGIN, 3, 7, "session", "7", {"result": "ok"})
    ]


@pytest.mark.parametrize(
    "detail",
    [
        {"dni": "12345678"},
        {"cambio": {"antes": {"Email": "a@b.pe"}}},
        {"lista": [{"password": "x"}]},
        {"username": "intento"},
    ],
)
def test_record_rejects_personal_data_in_the_detail(detail: dict[str, object]) -> None:
    repository = FakeAuditLog()
    with pytest.raises(SensitiveAuditDetail):
        AuditLogService(repository).record(AuditAction.LOGIN_FAILED, detail=detail)
    assert repository.entries == []


def test_a_failed_login_is_recorded_without_user_nor_typed_username() -> None:
    repository = FakeAuditLog()

    AuditLogService(repository).record(AuditAction.LOGIN_FAILED, detail={"reason": "invalid"})

    entry = repository.entries[0]
    assert (entry.user_id, entry.session_id) == (None, None)
    assert entry.detail == {"reason": "invalid"}


# --- Base de datos ---------------------------------------------------------------------------


def _seeded_users(seeded_db: Session) -> SqlUserRepository:
    return SqlUserRepository(seeded_db)


def _new_user(username: str = "rcaceres", agency: str = "dkasa") -> NewUser:
    return NewUser(username, "$argon2id$hash", "Roger", None, RoleCode.REAL_ESTATE_AGENT, agency)


def test_migration_loads_the_real_estate_agent_role(db_session: Session) -> None:
    roles = db_session.scalars(select(RoleModel)).all()

    assert [(r.code, r.name) for r in roles] == [("real_estate_agent", "Agente inmobiliario")]


def test_a_user_is_saved_with_its_role_and_agency(seeded_db: Session) -> None:
    with seeded_db.begin():
        user = _seeded_users(seeded_db).add(_new_user())

    model = seeded_db.get(UserModel, user.id)
    assert model is not None
    assert (model.role.code, model.agency.slug) == ("real_estate_agent", "dkasa")
    assert model.is_active is True


def test_a_duplicate_username_is_rejected(seeded_db: Session) -> None:
    repository = _seeded_users(seeded_db)
    with seeded_db.begin():
        repository.add(_new_user())
    with pytest.raises(UsernameAlreadyTaken), seeded_db.begin():
        repository.add(_new_user())


def test_an_unknown_agency_is_rejected(seeded_db: Session) -> None:
    with pytest.raises(AgencyNotFound), seeded_db.begin():
        _seeded_users(seeded_db).add(_new_user(agency="no-existe"))


def test_the_stored_hash_verifies_and_is_not_the_password(seeded_db: Session) -> None:
    service = UserService(_seeded_users(seeded_db), Argon2PasswordHasher())
    with seeded_db.begin():
        user = service.create_agent("rcaceres", GOOD_PASSWORD, "Roger", "dkasa")

    stored = seeded_db.get(UserModel, user.id)
    assert stored is not None
    assert stored.password_hash.startswith("$argon2id$")
    assert Argon2().verify(stored.password_hash, GOOD_PASSWORD)


def _agent_with_session(db: Session) -> tuple[int, int]:
    repository = _seeded_users(db)
    with db.begin():
        user = repository.add(_new_user())
        session = UserSessionModel(
            user_id=user.id,
            token_hash="a" * 64,
            expires_at=func.now(),
        )
        db.add(session)
        db.flush()
        return user.id, session.id


def test_audit_log_keeps_user_and_session_of_each_change(seeded_db: Session) -> None:
    user_id, session_id = _agent_with_session(seeded_db)
    service = AuditLogService(SqlAuditLogRepository(seeded_db))

    with seeded_db.begin():
        service.record(AuditAction.LOGIN, user_id=user_id, session_id=session_id)
        service.record(AuditAction.LOGIN_FAILED, detail={"reason": "invalid_credentials"})

    rows = seeded_db.scalars(select(AuditLogModel).order_by(AuditLogModel.id)).all()
    assert [(r.action, r.user_id, r.session_id) for r in rows] == [
        ("login", user_id, session_id),
        ("login_failed", None, None),
    ]
    assert rows[1].detail_json == {"reason": "invalid_credentials"}


def test_audit_log_rejects_an_unknown_action(seeded_db: Session) -> None:
    with pytest.raises(IntegrityError), seeded_db.begin():
        seeded_db.execute(text("INSERT INTO audit_log (action) VALUES ('hackeo')"))


def test_audit_log_rows_cannot_be_updated_nor_deleted(seeded_db: Session) -> None:
    with seeded_db.begin():
        SqlAuditLogRepository(seeded_db).add(AuditEntry(AuditAction.LOGOUT))

    with pytest.raises(DatabaseError, match="solo inserción"), seeded_db.begin():
        seeded_db.execute(text("UPDATE audit_log SET action = 'login'"))
    with pytest.raises(DatabaseError, match="solo inserción"), seeded_db.begin():
        seeded_db.execute(text("DELETE FROM audit_log"))


def test_a_user_with_history_cannot_be_deleted(seeded_db: Session) -> None:
    user_id, _ = _agent_with_session(seeded_db)
    with pytest.raises(IntegrityError), seeded_db.begin():
        seeded_db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
