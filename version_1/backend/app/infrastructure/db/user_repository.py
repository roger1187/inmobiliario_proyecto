"""Repositorio SQL de usuarios."""

from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import RoleCode
from app.domain.errors import (
    AgencyNotFound,
    DniAlreadyRegistered,
    ProjectNotFound,
    RoleNotFound,
    UsernameAlreadyTaken,
    UserNotFound,
)
from app.domain.users import Credentials, NewUser, User, UserChanges
from app.infrastructure.db.models import (
    ProjectModel,
    RealEstateAgencyModel,
    RoleModel,
    UserModel,
    UserSessionModel,
)


class SqlUserRepository:
    """Guarda usuarios en la base de datos."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def add(self, new_user: NewUser) -> User:
        """Guarda un usuario nuevo.

        Args:
            new_user: datos del usuario, con la clave ya en hash.

        Returns:
            El usuario guardado, con su identificador.

        Raises:
            RoleNotFound: si el rol no existe.
            AgencyNotFound: si la inmobiliaria no existe.
            ProjectNotFound: si el proyecto asociado no existe en esa inmobiliaria.
            UsernameAlreadyTaken: si el nombre de usuario ya existe.
            DniAlreadyRegistered: si el DNI ya está registrado.
        """
        roles = [self._get_role(new_user.role)]
        if new_user.is_admin:
            roles.append(self._get_role(RoleCode.ADMIN))
        agency = self._session.scalar(
            select(RealEstateAgencyModel).where(RealEstateAgencyModel.slug == new_user.agency_slug)
        )
        if agency is None:
            raise AgencyNotFound(f"La inmobiliaria «{new_user.agency_slug}» no existe.")
        self._ensure_dni_is_free(new_user.dni, exclude_user_id=None)
        model = UserModel(
            roles=roles,
            agency=agency,
            project=self._find_project(agency, new_user.project_slug),
            dni=new_user.dni,
            username=new_user.username,
            password_hash=new_user.password_hash,
            display_name=new_user.display_name,
            first_name=new_user.first_name,
            last_name=new_user.last_name,
            email=new_user.email,
            phone=new_user.phone,
        )
        try:
            with self._session.begin_nested():
                self._session.add(model)
        except IntegrityError as error:
            raise UsernameAlreadyTaken from error
        return to_user(model)

    def list_for_agency(self, agency_slug: str) -> list[User]:
        """Lista los usuarios de una inmobiliaria, ordenados por nombre.

        Args:
            agency_slug: identificador de la inmobiliaria.

        Returns:
            Sus usuarios, activos o no, con su última actividad en el portal.
        """
        models = self._session.scalars(
            select(UserModel)
            .join(RealEstateAgencyModel)
            .where(RealEstateAgencyModel.slug == agency_slug)
            .order_by(UserModel.display_name, UserModel.id)
        )
        activity = self._last_activity_by_user()
        return [
            replace(to_user(model), last_activity_at=activity.get(model.id)) for model in models
        ]

    def get(self, user_id: int) -> User | None:
        """Busca un usuario por su identificador.

        Args:
            user_id: identificador del usuario.

        Returns:
            El usuario, o ``None`` si no existe.
        """
        model = self._session.get(UserModel, user_id)
        return None if model is None else to_user(model)

    def find_admin(self, agency_slug: str) -> User | None:
        """Busca al administrador de una inmobiliaria (activo o no).

        Args:
            agency_slug: identificador de la inmobiliaria.

        Returns:
            El administrador, o ``None`` si todavía no tiene.
        """
        model = self._session.scalars(
            select(UserModel)
            .join(RealEstateAgencyModel)
            .join(UserModel.roles)
            .where(
                RealEstateAgencyModel.slug == agency_slug, RoleModel.code == RoleCode.ADMIN.value
            )
            .order_by(UserModel.id)
        ).first()
        return None if model is None else to_user(model)

    def update(self, user_id: int, changes: UserChanges) -> User:
        """Reemplaza los datos editables de un usuario.

        Args:
            user_id: usuario a editar.
            changes: datos nuevos, ya validados.

        Returns:
            El usuario actualizado.

        Raises:
            UserNotFound: si el usuario no existe.
            ProjectNotFound: si el proyecto asociado no existe en su inmobiliaria.
            RoleNotFound: si el rol de administrador no existe.
            DniAlreadyRegistered: si el DNI ya lo tiene otro usuario.
        """
        model = self._session.get(UserModel, user_id)
        if model is None:
            raise UserNotFound(f"El usuario {user_id} no existe.")
        self._ensure_dni_is_free(changes.dni, exclude_user_id=user_id)
        model.display_name = changes.display_name
        model.first_name = changes.first_name
        model.last_name = changes.last_name
        model.dni = changes.dni
        model.email = changes.email
        model.phone = changes.phone
        if changes.is_active != model.is_active:
            model.deactivated_at = None if changes.is_active else datetime.now(UTC)
        model.is_active = changes.is_active
        model.project = self._find_project(model.agency, changes.project_slug)
        if changes.password_hash is not None:
            model.password_hash = changes.password_hash
        self._set_admin_role(model, changes.is_admin)
        self._session.flush()
        return to_user(model)

    def grant_role(self, username: str, role: RoleCode) -> User:
        """Agrega un rol a un usuario (si ya lo tiene, no cambia nada).

        Args:
            username: nombre de usuario ya normalizado.
            role: rol que se agrega.

        Returns:
            El usuario con sus roles actualizados.

        Raises:
            UserNotFound: si el usuario no existe.
            RoleNotFound: si el rol no existe.
        """
        model = self._session.scalar(select(UserModel).where(UserModel.username == username))
        if model is None:
            raise UserNotFound(f"El usuario «{username}» no existe.")
        role_model = self._get_role(role)
        if role_model not in model.roles:
            model.roles.append(role_model)
            self._session.flush()
        return to_user(model)

    def get_credentials(self, username: str) -> Credentials | None:
        """Busca un usuario activo por su nombre, con el hash de su clave.

        Args:
            username: nombre de usuario ya normalizado.

        Returns:
            El usuario y su hash, o ``None`` si no existe o está desactivado.
        """
        model = self._session.scalar(
            select(UserModel).where(UserModel.username == username, UserModel.is_active.is_(True))
        )
        return None if model is None else Credentials(to_user(model), model.password_hash)

    def mark_login(self, user_id: int, at: datetime) -> None:
        """Guarda la fecha del último inicio de sesión.

        Args:
            user_id: usuario que inició sesión.
            at: momento del inicio de sesión (UTC).
        """
        model = self._session.get_one(UserModel, user_id)
        model.last_login_at = at

    def set_password(self, user_id: int, password_hash: str) -> None:
        """Reemplaza la clave de un usuario.

        Args:
            user_id: usuario al que se le cambia la clave.
            password_hash: hash de la clave nueva.
        """
        self._session.get_one(UserModel, user_id).password_hash = password_hash

    def _last_activity_by_user(self) -> dict[int, datetime | None]:
        """Última actividad (la más reciente de todas sus sesiones) de cada usuario."""
        rows = self._session.execute(
            select(UserSessionModel.user_id, func.max(UserSessionModel.last_seen_at)).group_by(
                UserSessionModel.user_id
            )
        )
        return {user_id: _as_utc(seen) for user_id, seen in rows}

    def _set_admin_role(self, model: UserModel, is_admin: bool) -> None:
        """Agrega o quita el rol de administrador, sin tocar el de agente."""
        admin = self._get_role(RoleCode.ADMIN)
        if is_admin and admin not in model.roles:
            model.roles.append(admin)
        elif not is_admin and admin in model.roles:
            model.roles.remove(admin)

    def _ensure_dni_is_free(self, dni: str | None, exclude_user_id: int | None) -> None:
        """Falla si otro usuario ya tiene ese DNI."""
        if dni is None:
            return
        query = select(UserModel.id).where(UserModel.dni == dni)
        if exclude_user_id is not None:
            query = query.where(UserModel.id != exclude_user_id)
        taken = self._session.scalar(query)
        if taken is not None:
            raise DniAlreadyRegistered

    def _find_project(
        self, agency: RealEstateAgencyModel, project_slug: str | None
    ) -> ProjectModel | None:
        """Busca el proyecto de la inmobiliaria o falla si no existe; ``None`` si no se pide."""
        if project_slug is None:
            return None
        project = self._session.scalar(
            select(ProjectModel).where(
                ProjectModel.slug == project_slug, ProjectModel.agency_id == agency.id
            )
        )
        if project is None:
            raise ProjectNotFound
        return project

    def _get_role(self, role: RoleCode) -> RoleModel:
        """Busca el rol en la base o falla si no existe."""
        model = self._session.scalar(select(RoleModel).where(RoleModel.code == role.value))
        if model is None:
            raise RoleNotFound(f"El rol «{role.value}» no existe.")
        return model


def _as_utc(moment: datetime | None) -> datetime | None:
    """SQLite devuelve las fechas sin zona; las guardamos en UTC, así que se la devolvemos."""
    if moment is None or moment.tzinfo is not None:
        return moment
    return moment.replace(tzinfo=UTC)


def _display_name(model: UserModel) -> str:
    """Nombre que se muestra: nombres y apellidos juntos (si faltan, el guardado antes)."""
    full = " ".join(part for part in (model.first_name, model.last_name) if part)
    return full or model.display_name


def to_user(model: UserModel) -> User:
    """Convierte un modelo ORM de usuario en la entidad de dominio."""
    return User(
        id=model.id,
        username=model.username,
        display_name=_display_name(model),
        email=model.email,
        phone=model.phone,
        roles=frozenset(RoleCode(role.code) for role in model.roles),
        agency_slug=model.agency.slug,
        is_active=model.is_active,
        dni=model.dni,
        project_slug=None if model.project is None else model.project.slug,
        first_name=model.first_name,
        last_name=model.last_name,
        deactivated_at=_as_utc(model.deactivated_at),
        last_login_at=_as_utc(model.last_login_at),
    )
