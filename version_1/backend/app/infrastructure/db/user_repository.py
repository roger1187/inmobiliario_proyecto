"""Repositorio SQL de usuarios."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import RoleCode
from app.domain.errors import AgencyNotFound, RoleNotFound, UsernameAlreadyTaken, UserNotFound
from app.domain.users import Credentials, NewUser, User
from app.infrastructure.db.models import RealEstateAgencyModel, RoleModel, UserModel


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
            UsernameAlreadyTaken: si el nombre de usuario ya existe.
        """
        role = self._get_role(new_user.role)
        agency = self._session.scalar(
            select(RealEstateAgencyModel).where(RealEstateAgencyModel.slug == new_user.agency_slug)
        )
        if agency is None:
            raise AgencyNotFound(f"La inmobiliaria «{new_user.agency_slug}» no existe.")
        model = UserModel(
            roles=[role],
            agency=agency,
            username=new_user.username,
            password_hash=new_user.password_hash,
            display_name=new_user.display_name,
            email=new_user.email,
            phone=new_user.phone,
        )
        try:
            with self._session.begin_nested():
                self._session.add(model)
        except IntegrityError as error:
            raise UsernameAlreadyTaken from error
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

    def _get_role(self, role: RoleCode) -> RoleModel:
        """Busca el rol en la base o falla si no existe."""
        model = self._session.scalar(select(RoleModel).where(RoleModel.code == role.value))
        if model is None:
            raise RoleNotFound(f"El rol «{role.value}» no existe.")
        return model


def to_user(model: UserModel) -> User:
    """Convierte un modelo ORM de usuario en la entidad de dominio."""
    return User(
        id=model.id,
        username=model.username,
        display_name=model.display_name,
        email=model.email,
        phone=model.phone,
        roles=frozenset(RoleCode(role.code) for role in model.roles),
        agency_slug=model.agency.slug,
        is_active=model.is_active,
    )
