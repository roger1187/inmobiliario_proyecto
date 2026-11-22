"""Repositorio SQL de usuarios."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import RoleCode
from app.domain.errors import AgencyNotFound, RoleNotFound, UsernameAlreadyTaken
from app.domain.users import NewUser, User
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
        role = self._session.scalar(select(RoleModel).where(RoleModel.code == new_user.role.value))
        if role is None:
            raise RoleNotFound(f"El rol «{new_user.role.value}» no existe.")
        agency = self._session.scalar(
            select(RealEstateAgencyModel).where(RealEstateAgencyModel.slug == new_user.agency_slug)
        )
        if agency is None:
            raise AgencyNotFound(f"La inmobiliaria «{new_user.agency_slug}» no existe.")
        model = UserModel(
            role=role,
            agency=agency,
            username=new_user.username,
            password_hash=new_user.password_hash,
            display_name=new_user.display_name,
            email=new_user.email,
        )
        try:
            with self._session.begin_nested():
                self._session.add(model)
        except IntegrityError as error:
            raise UsernameAlreadyTaken from error
        return User(
            id=model.id,
            username=model.username,
            display_name=model.display_name,
            email=model.email,
            role=RoleCode(role.code),
            agency_slug=agency.slug,
            is_active=model.is_active,
        )
