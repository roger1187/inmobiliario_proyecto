from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.application.audit_log_service import AuditLogService
from app.application.user_admin_service import UserAdminService, UserData
from app.application.user_service import UserService
from app.domain.enums import RoleCode
from app.domain.errors import (
    AdminAlreadyExists,
    DniAlreadyRegistered,
    EmailDeliveryFailed,
    EmailNotConfigured,
    InvalidUserInput,
    LastAdminProtected,
    NotAuthorized,
    UsernameAlreadyTaken,
    UserNotFound,
    WeakPassword,
)
from app.domain.notifications import NotificationStatus
from app.domain.users import User
from app.infrastructure.db.audit_log_repository import SqlAuditLogRepository
from app.infrastructure.db.project_repository import SqlAgencyRepository, SqlProjectRepository
from app.infrastructure.db.session_repository import SqlSessionRepository
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from tests.fakes import FakeMailer

PASSWORD = "una-clave-larga-123"


class World:
    """Un administrador, un asesor y el servicio sobre la base de pruebas."""

    def __init__(self, db: Session, mailer: FakeMailer | None = None) -> None:
        self.mailer = mailer or FakeMailer()
        self.users = SqlUserRepository(db)
        hasher = Argon2PasswordHasher()
        creator = UserService(self.users, hasher)
        creator.create_agent("jefa", PASSWORD, "Jefa Demo", "dkasa", enforce_password_policy=False)
        creator.grant_role("jefa", RoleCode.ADMIN)
        self.admin = self._get("jefa")
        self.session_id = SqlSessionRepository(db).add(
            user_id=self.admin.id,
            token_hash="0" * 64,
            expires_at=datetime(2030, 1, 1, tzinfo=UTC),
            ip_masked=None,
            user_agent=None,
        )
        self.service = UserAdminService(
            users=self.users,
            projects=SqlProjectRepository(db),
            agencies=SqlAgencyRepository(db),
            hasher=hasher,
            mailer=self.mailer,
            audit=AuditLogService(SqlAuditLogRepository(db)),
            portal_base_url="http://localhost:8000/",
        )

    def _get(self, username: str) -> User:
        found = self.users.get_credentials(username)
        assert found is not None
        return found.user

    def advisor(self, **changes: Any) -> UserData:
        base = UserData(
            username="ana.perez",
            first_name="Ana",
            last_name="Pérez",
            dni="45678912",
            email="ana@example.com",
            phone="987654321",
            is_admin=False,
            project_slug="magna",
            password=PASSWORD,
        )
        return replace(base, **changes) if changes else base


@pytest.fixture
def world(seeded_db: Session) -> World:
    return World(seeded_db)


def test_the_admin_registers_an_advisor_and_the_worker_is_notified(world: World) -> None:
    result = world.service.create_user(world.admin, world.session_id, world.advisor())

    assert result.user.username == "ana.perez"
    assert (result.user.dni, result.user.project_slug, result.user.is_admin) == (
        "45678912",
        "magna",
        False,
    )
    assert result.notification is NotificationStatus.SENT
    (mail,) = world.mailer.sent
    assert mail.to == "ana@example.com"
    assert "http://localhost:8000/dkasa" in mail.body  # sin barra doble
    assert "ana.perez" in mail.body
    assert PASSWORD not in mail.body  # la clave nunca viaja por correo


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (EmailNotConfigured(), NotificationStatus.NOT_CONFIGURED),
        (EmailDeliveryFailed(), NotificationStatus.FAILED),
    ],
)
def test_the_worker_is_saved_even_when_the_email_does_not_go_out(
    seeded_db: Session, error: Exception, status: NotificationStatus
) -> None:
    world = World(seeded_db, FakeMailer(error))

    result = world.service.create_user(world.admin, world.session_id, world.advisor())

    assert result.notification is status
    assert world.users.get(result.user.id) is not None


def test_only_an_admin_can_manage_workers(world: World) -> None:
    advisor = world.service.create_user(world.admin, world.session_id, world.advisor()).user

    with pytest.raises(NotAuthorized):
        world.service.list_users(advisor)
    with pytest.raises(NotAuthorized):
        world.service.create_user(advisor, world.session_id, world.advisor(username="otro.mas"))
    with pytest.raises(NotAuthorized):
        world.service.update_user(advisor, world.session_id, advisor.id, world.advisor())


@pytest.mark.parametrize(
    "changes",
    [
        {"dni": "1234"},
        {"dni": "1234567a"},
        {"email": "sin-arroba"},
        {"phone": "12"},
        {"first_name": "  "},
        {"last_name": ""},
        {"phone": ""},
        {"username": "Ñ"},
        {"project_slug": None},  # un asesor necesita proyecto
        {"project_slug": "no-existe"},
        {"password": None},
    ],
)
def test_invalid_worker_data_is_rejected(world: World, changes: dict[str, object]) -> None:
    with pytest.raises(InvalidUserInput):
        world.service.create_user(world.admin, world.session_id, world.advisor(**changes))


def test_a_short_password_is_rejected(world: World) -> None:
    with pytest.raises(WeakPassword):
        world.service.create_user(world.admin, world.session_id, world.advisor(password="corta"))


def test_a_dni_or_a_username_cannot_be_repeated(world: World) -> None:
    world.service.create_user(world.admin, world.session_id, world.advisor())

    with pytest.raises(DniAlreadyRegistered):
        world.service.create_user(world.admin, world.session_id, world.advisor(username="otra.ana"))
    with pytest.raises(UsernameAlreadyTaken):
        world.service.create_user(world.admin, world.session_id, world.advisor(dni="11111111"))


def test_an_agency_has_only_one_admin(world: World) -> None:
    second_admin = world.advisor(is_admin=True, project_slug=None)

    with pytest.raises(AdminAlreadyExists):
        world.service.create_user(world.admin, world.session_id, second_admin)

    advisor = world.service.create_user(world.admin, world.session_id, world.advisor()).user
    with pytest.raises(AdminAlreadyExists):
        world.service.update_user(world.admin, world.session_id, advisor.id, second_admin)


def test_the_only_admin_cannot_lose_the_profile_or_be_deactivated(world: World) -> None:
    keep = world.advisor(
        username="jefa",
        first_name="Jefa",
        last_name="Demo",
        is_admin=True,
        project_slug=None,
        password=None,
    )

    with pytest.raises(LastAdminProtected):
        world.service.update_user(
            world.admin,
            world.session_id,
            world.admin.id,
            replace(keep, is_admin=False, project_slug="magna"),
        )
    with pytest.raises(LastAdminProtected):
        world.service.update_user(
            world.admin,
            world.session_id,
            world.admin.id,
            replace(keep, is_active=False),
        )


def test_editing_keeps_the_password_when_none_is_given_and_changes_it_when_it_is(
    world: World,
) -> None:
    created = world.service.create_user(world.admin, world.session_id, world.advisor()).user
    before = world.users.get_credentials("ana.perez")
    assert before is not None

    world.service.update_user(
        world.admin,
        world.session_id,
        created.id,
        world.advisor(first_name="Ana P.", password=None),
    )
    same = world.users.get_credentials("ana.perez")
    assert same is not None
    assert (same.user.display_name, same.password_hash) == ("Ana P. Pérez", before.password_hash)

    world.service.update_user(
        world.admin, world.session_id, created.id, world.advisor(password="otra-clave-larga-9")
    )
    changed = world.users.get_credentials("ana.perez")
    assert changed is not None
    assert changed.password_hash != before.password_hash
    assert world.mailer.sent[-1].to == "ana@example.com"  # también se avisa al editar


def test_a_worker_of_another_agency_cannot_be_edited(world: World) -> None:
    with pytest.raises(UserNotFound):
        world.service.update_user(world.admin, world.session_id, 9999, world.advisor())


def test_deactivating_a_worker_keeps_the_user_and_records_the_date(world: World) -> None:
    created = world.service.create_user(world.admin, world.session_id, world.advisor()).user

    gone = world.service.deactivate_user(world.admin, world.session_id, created.id)

    assert (gone.is_active, gone.deactivated_at is not None) == (False, True)
    assert world.users.get_credentials("ana.perez") is None  # ya no puede ingresar
    again = world.service.deactivate_user(world.admin, world.session_id, created.id)
    assert again.deactivated_at == gone.deactivated_at


def test_reactivating_a_worker_clears_the_deactivation_date(world: World) -> None:
    created = world.service.create_user(world.admin, world.session_id, world.advisor()).user
    world.service.deactivate_user(world.admin, world.session_id, created.id)

    back = world.service.update_user(
        world.admin, world.session_id, created.id, world.advisor(password=None)
    ).user

    assert (back.is_active, back.deactivated_at) == (True, None)


def test_the_admin_cannot_be_deactivated_and_only_an_admin_can_deactivate(world: World) -> None:
    with pytest.raises(LastAdminProtected):
        world.service.deactivate_user(world.admin, world.session_id, world.admin.id)
    created = world.service.create_user(world.admin, world.session_id, world.advisor()).user
    with pytest.raises(NotAuthorized):
        world.service.deactivate_user(created, world.session_id, created.id)
    with pytest.raises(UserNotFound):
        world.service.deactivate_user(world.admin, world.session_id, 9999)


def test_the_admin_gets_a_copy_of_the_notice_when_it_has_an_email(world: World) -> None:
    actor = replace(world.admin, email="jefa@example.com")

    world.service.create_user(actor, world.session_id, world.advisor())

    (mail,) = world.mailer.sent
    assert (mail.to, mail.cc) == ("ana@example.com", ("jefa@example.com",))


def test_no_copy_is_sent_without_an_admin_email_or_to_the_same_address(world: World) -> None:
    world.service.create_user(world.admin, world.session_id, world.advisor())
    assert world.mailer.sent[-1].cc == ()  # la administradora de la prueba no tiene correo

    same = replace(world.admin, email="ANA@example.com")
    world.service.create_user(
        same, world.session_id, world.advisor(username="ana.otra", dni="45678913")
    )
    assert world.mailer.sent[-1].cc == ()  # no se le envía dos veces


def test_the_notice_has_an_html_version_with_the_agency_brand_and_no_password(
    world: World,
) -> None:
    world.service.create_user(world.admin, world.session_id, world.advisor())

    (mail,) = world.mailer.sent
    assert mail.html is not None
    assert "#C10230" in mail.html  # color principal de Dkasa
    assert "Kumbh Sans" in mail.html  # su tipografía
    assert "http://localhost:8000/dkasa" in mail.html
    assert "ana.perez" in mail.html
    assert PASSWORD not in mail.html


def test_the_html_notice_escapes_what_the_admin_typed(world: World) -> None:
    world.service.create_user(world.admin, world.session_id, world.advisor(first_name="<b>Ana</b>"))

    (mail,) = world.mailer.sent
    assert mail.html is not None
    assert "<b>Ana</b>" not in mail.html
    assert "&lt;b&gt;Ana&lt;/b&gt;" in mail.html
