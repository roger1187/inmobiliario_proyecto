"""Servicio con el que el administrador registra y edita a los trabajadores de su inmobiliaria."""

import logging
import re
from dataclasses import dataclass

from app.application.audit_log_service import AuditLogService
from app.application.email_templates import render_worker_notice
from app.application.user_service import (
    EMAIL_PATTERN,
    MIN_PASSWORD_LENGTH,
    PHONE_PATTERN,
    USERNAME_PATTERN,
)
from app.domain.enums import AuditAction, RoleCode
from app.domain.errors import (
    AdminAlreadyExists,
    EmailDeliveryFailed,
    EmailNotConfigured,
    InvalidUserInput,
    LastAdminProtected,
    NotAuthorized,
    UserNotFound,
    WeakPassword,
)
from app.domain.notifications import EmailMessage, EmailSender, NotificationStatus
from app.domain.repositories import AgencyRepository, ProjectRepository, UserRepository
from app.domain.security import PasswordHasher
from app.domain.users import NewUser, User, UserChanges

DNI_PATTERN = re.compile(r"^[0-9]{8}$")
MAX_NAME_LENGTH = 80
USER_ENTITY = "user"
logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class UserData:
    """Lo que el administrador escribe en el formulario de un trabajador.

    Attributes:
        username: usuario para ingresar (solo al crear; al editar no cambia).
        first_name: nombres.
        last_name: apellidos.
        dni: documento de identidad, 8 dígitos.
        email: correo del trabajador, al que se envía el aviso.
        phone: celular, de 9 a 15 dígitos.
        is_admin: si el perfil es administrador (si no, asesor).
        project_slug: proyecto al que está asociado un asesor; ``None`` para el administrador.
        password: clave en texto plano; obligatoria al crear y opcional al editar.
        is_active: si puede ingresar.
    """

    username: str
    first_name: str
    last_name: str
    dni: str
    email: str
    phone: str
    is_admin: bool
    project_slug: str | None
    password: str | None
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class UserSaveResult:
    """Un trabajador guardado y qué pasó con el correo que se le envió."""

    user: User
    notification: NotificationStatus


class UserAdminService:
    """Lista, registra y edita trabajadores; solo lo puede hacer el administrador."""

    def __init__(
        self,
        users: UserRepository,
        projects: ProjectRepository,
        agencies: AgencyRepository,
        hasher: PasswordHasher,
        mailer: EmailSender,
        audit: AuditLogService,
        portal_base_url: str,
    ) -> None:
        """Crea el servicio.

        Args:
            users: repositorio de usuarios.
            projects: repositorio de proyectos (para validar el proyecto asociado).
            agencies: repositorio de inmobiliarias (su nombre va en el correo).
            hasher: calcula el hash de las claves.
            mailer: envía el correo al trabajador.
            audit: bitácora de cambios.
            portal_base_url: dirección base del portal, para el enlace del correo.
        """
        self._users = users
        self._projects = projects
        self._agencies = agencies
        self._hasher = hasher
        self._mailer = mailer
        self._audit = audit
        self._portal_base_url = portal_base_url.rstrip("/")

    def list_users(self, actor: User) -> list[User]:
        """Lista los trabajadores de la inmobiliaria del administrador.

        Args:
            actor: usuario con sesión; debe ser administrador.

        Returns:
            Los usuarios de su inmobiliaria.

        Raises:
            NotAuthorized: si no es administrador.
        """
        _require_admin(actor)
        return self._users.list_for_agency(actor.agency_slug)

    def create_user(self, actor: User, session_id: int, data: UserData) -> UserSaveResult:
        """Registra a un trabajador y le envía un correo.

        Args:
            actor: usuario con sesión; debe ser administrador.
            session_id: sesión del administrador, para la bitácora.
            data: datos del formulario.

        Returns:
            El trabajador creado y el estado del correo (el usuario queda guardado aunque el
            correo no salga).

        Raises:
            NotAuthorized: si no es administrador.
            InvalidUserInput: si algún dato no es válido.
            WeakPassword: si la clave es demasiado corta.
            AdminAlreadyExists: si se pide el perfil de administrador y ya hay uno.
            UsernameAlreadyTaken: si el usuario ya existe.
            DniAlreadyRegistered: si el DNI ya está registrado.
        """
        _require_admin(actor)
        username = data.username.strip().lower()
        if not USERNAME_PATTERN.fullmatch(username):
            raise InvalidUserInput(
                "El usuario debe tener de 3 a 40 caracteres: minúsculas, dígitos, punto, guion "
                "o guion bajo."
            )
        clean = self._validated(actor, data)
        if not data.password:
            raise InvalidUserInput("Escribe una contraseña para el trabajador.")
        _require_strong(data.password)
        self._ensure_single_admin(actor, clean.is_admin, user_id=None)
        user = self._users.add(
            NewUser(
                username=username,
                password_hash=self._hasher.hash(data.password),
                display_name=_full_name(clean),
                email=clean.email,
                phone=clean.phone,
                role=RoleCode.REAL_ESTATE_AGENT,
                agency_slug=actor.agency_slug,
                dni=clean.dni,
                project_slug=clean.project_slug,
                is_admin=clean.is_admin,
                first_name=clean.first_name,
                last_name=clean.last_name,
            )
        )
        self._record(AuditAction.USER_CREATED, actor, session_id, user, fields=[])
        return UserSaveResult(user, self._notify(actor, user, created=True, password_changed=False))

    def update_user(
        self, actor: User, session_id: int, user_id: int, data: UserData
    ) -> UserSaveResult:
        """Edita a un trabajador y le envía un correo.

        Args:
            actor: usuario con sesión; debe ser administrador.
            session_id: sesión del administrador, para la bitácora.
            user_id: trabajador a editar.
            data: datos del formulario; el usuario no cambia y una clave vacía la deja igual.

        Returns:
            El trabajador actualizado y el estado del correo.

        Raises:
            NotAuthorized: si no es administrador.
            UserNotFound: si el trabajador no existe en su inmobiliaria.
            InvalidUserInput: si algún dato no es válido.
            WeakPassword: si la clave nueva es demasiado corta.
            AdminAlreadyExists: si se pide el perfil de administrador y ya hay otro.
            LastAdminProtected: si se quita el perfil o se desactiva al único administrador.
            DniAlreadyRegistered: si el DNI lo tiene otro trabajador.
        """
        _require_admin(actor)
        current = self._users.get(user_id)
        if current is None or current.agency_slug != actor.agency_slug:
            raise UserNotFound(f"El usuario {user_id} no existe.")
        clean = self._validated(actor, data)
        if data.password:
            _require_strong(data.password)
        if current.is_admin and not (clean.is_admin and data.is_active):
            raise LastAdminProtected
        self._ensure_single_admin(actor, clean.is_admin, user_id=user_id)
        saved = self._users.update(
            user_id,
            UserChanges(
                display_name=_full_name(clean),
                first_name=clean.first_name,
                last_name=clean.last_name,
                dni=clean.dni,
                email=clean.email,
                phone=clean.phone,
                is_admin=clean.is_admin,
                project_slug=clean.project_slug,
                is_active=data.is_active,
                password_hash=self._hasher.hash(data.password) if data.password else None,
            ),
        )
        self._record(
            AuditAction.USER_UPDATED,
            actor,
            session_id,
            saved,
            fields=_changed_fields(current, saved) + (["password"] if data.password else []),
        )
        return UserSaveResult(
            saved,
            self._notify(actor, saved, created=False, password_changed=bool(data.password)),
        )

    def deactivate_user(self, actor: User, session_id: int, user_id: int) -> User:
        """Da de baja a un trabajador: queda inactivo, con la fecha de la baja, y no se borra.

        Args:
            actor: usuario con sesión; debe ser administrador.
            session_id: sesión del administrador, para la bitácora.
            user_id: trabajador a dar de baja.

        Returns:
            El trabajador ya inactivo (si ya lo estaba, no cambia).

        Raises:
            NotAuthorized: si no es administrador.
            UserNotFound: si el trabajador no existe en su inmobiliaria.
            LastAdminProtected: si es el administrador de la inmobiliaria.
        """
        _require_admin(actor)
        current = self._users.get(user_id)
        if current is None or current.agency_slug != actor.agency_slug:
            raise UserNotFound(f"El usuario {user_id} no existe.")
        if current.is_admin:
            raise LastAdminProtected
        if not current.is_active:
            return current
        saved = self._users.update(
            user_id,
            UserChanges(
                display_name=current.display_name,
                first_name=current.first_name,
                last_name=current.last_name,
                dni=current.dni,
                email=current.email,
                phone=current.phone,
                is_admin=False,
                project_slug=current.project_slug,
                is_active=False,
            ),
        )
        self._record(AuditAction.USER_UPDATED, actor, session_id, saved, fields=["is_active"])
        return saved

    def _validated(self, actor: User, data: UserData) -> UserData:
        """Limpia y valida los datos comunes de crear y editar."""
        first_name = data.first_name.strip()
        if not first_name or len(first_name) > MAX_NAME_LENGTH:
            raise InvalidUserInput("Escribe los nombres del trabajador (hasta 80 caracteres).")
        last_name = data.last_name.strip()
        if not last_name or len(last_name) > MAX_NAME_LENGTH:
            raise InvalidUserInput("Escribe los apellidos del trabajador (hasta 80 caracteres).")
        dni = data.dni.strip()
        if not DNI_PATTERN.fullmatch(dni):
            raise InvalidUserInput("El DNI debe tener 8 dígitos.")
        email = data.email.strip()
        if not EMAIL_PATTERN.fullmatch(email):
            raise InvalidUserInput("Escribe un correo válido: ahí se le avisará al trabajador.")
        phone = data.phone.strip()
        if not PHONE_PATTERN.fullmatch(phone):
            raise InvalidUserInput("El celular debe tener de 9 a 15 dígitos, sin espacios.")
        project_slug = None if data.is_admin else data.project_slug
        if not data.is_admin:
            if not project_slug:
                raise InvalidUserInput("Elige el proyecto al que está asociado el asesor.")
            if self._projects.get(actor.agency_slug, project_slug) is None:
                raise InvalidUserInput("Ese proyecto no existe en tu inmobiliaria.")
        return UserData(
            username=data.username,
            first_name=first_name,
            last_name=last_name,
            dni=dni,
            email=email,
            phone=phone,
            is_admin=data.is_admin,
            project_slug=project_slug,
            password=data.password,
            is_active=data.is_active,
        )

    def _ensure_single_admin(self, actor: User, wants_admin: bool, user_id: int | None) -> None:
        """Falla si se pide el perfil de administrador y otra persona ya lo tiene."""
        if not wants_admin:
            return
        admin = self._users.find_admin(actor.agency_slug)
        if admin is not None and admin.id != user_id:
            raise AdminAlreadyExists

    def _record(
        self, action: AuditAction, actor: User, session_id: int, user: User, fields: list[str]
    ) -> None:
        """Anota el cambio en la bitácora, sin datos personales ni claves."""
        self._audit.record(
            action,
            user_id=actor.id,
            session_id=session_id,
            entity=USER_ENTITY,
            entity_id=str(user.id),
            detail={"fields": fields} if fields else None,
        )

    def _notify(
        self, actor: User, user: User, created: bool, password_changed: bool
    ) -> NotificationStatus:
        """Envía el aviso al correo del trabajador, con copia al administrador; sin su clave."""
        agency = self._agencies.get(user.agency_slug)
        agency_name = agency.name if agency else user.agency_slug
        link = f"{self._portal_base_url}/{user.agency_slug}"
        if created:
            subject = f"Te registraron en Planova · {agency_name}"
            intro = f"{agency_name} te registró en Planova."
        else:
            subject = f"Se actualizaron tus datos en Planova · {agency_name}"
            intro = f"{agency_name} actualizó tus datos en Planova."
        paragraphs = [f"Hola {user.display_name},", intro, f"Tu usuario: {user.username}"]
        if created or password_changed:
            paragraphs.append(
                "Tu administrador te entregará tu contraseña por separado: por seguridad, no "
                "se envía por correo."
            )
        paragraphs.append("Si no esperabas este mensaje, avisa a tu administrador.")
        text = "\n\n".join([*paragraphs[:-1], f"Ingresa aquí: {link}", paragraphs[-1]])
        html = render_worker_notice(
            agency, agency_name, subject, paragraphs, "Ingresar al portal", link
        )
        try:
            self._mailer.send(
                EmailMessage(user.email or "", subject, text, cc=_copy_to(actor, user), html=html)
            )
        except EmailNotConfigured:
            return NotificationStatus.NOT_CONFIGURED
        except EmailDeliveryFailed:
            return NotificationStatus.FAILED
        return NotificationStatus.SENT


def _copy_to(actor: User, user: User) -> tuple[str, ...]:
    """El administrador recibe copia del aviso, salvo que no tenga correo o sea el mismo."""
    if not actor.email or actor.email.lower() == (user.email or "").lower():
        return ()
    return (actor.email,)


def _full_name(data: UserData) -> str:
    """Nombre completo que se muestra en pantalla: nombres y apellidos."""
    return f"{data.first_name} {data.last_name}"


def _require_admin(user: User) -> None:
    """Falla si el usuario no es administrador."""
    if not user.is_admin:
        raise NotAuthorized


def _require_strong(password: str) -> None:
    """Falla si la clave es demasiado corta."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPassword(f"La clave debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.")


def _changed_fields(before: User, after: User) -> list[str]:
    """Nombres de los datos del trabajador que cambiaron (sin sus valores)."""
    names = ("first_name", "last_name", "dni", "email", "phone", "project_slug", "is_active")
    changed = [name for name in names if getattr(before, name) != getattr(after, name)]
    if before.is_admin != after.is_admin:
        changed.append("profile")
    return changed
