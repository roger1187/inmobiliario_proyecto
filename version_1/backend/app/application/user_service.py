"""Servicio de usuarios (agentes inmobiliarios)."""

import re

from app.domain.enums import RoleCode
from app.domain.errors import InvalidContact, InvalidDisplayName, InvalidUsername, WeakPassword
from app.domain.repositories import UserRepository
from app.domain.security import PasswordHasher
from app.domain.users import NewUser, User

USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9]{9,15}$")
MIN_PASSWORD_LENGTH = 12


class UserService:
    """Crea usuarios aplicando las reglas de nombre y clave."""

    def __init__(self, users: UserRepository, hasher: PasswordHasher) -> None:
        """Crea el servicio.

        Args:
            users: repositorio de usuarios.
            hasher: calcula el hash de las claves.
        """
        self._users = users
        self._hasher = hasher

    def create_agent(
        self,
        username: str,
        password: str,
        display_name: str,
        agency_slug: str,
        email: str | None = None,
        phone: str | None = None,
        enforce_password_policy: bool = True,
    ) -> User:
        """Crea un agente inmobiliario de una inmobiliaria.

        Args:
            username: nombre de usuario (3 a 40 caracteres: minúsculas, dígitos, ``.``, ``_`` o
                ``-``).
            password: clave en texto plano (mínimo 12 caracteres); se guarda solo con hash.
            display_name: nombre que se muestra en pantalla.
            agency_slug: inmobiliaria a la que pertenece (por ejemplo, ``"dkasa"``).
            email: correo opcional.
            phone: celular opcional (9 a 15 dígitos).
            enforce_password_policy: si es ``False`` no se exige el largo mínimo de la clave.
                Es solo para claves provisionales de prueba, que luego deben cambiarse.

        Returns:
            El usuario creado.

        Raises:
            InvalidUsername: si el nombre de usuario no cumple el formato.
            InvalidDisplayName: si el nombre para mostrar está vacío.
            InvalidContact: si el correo o el celular no tienen un formato válido.
            WeakPassword: si la clave es demasiado corta.
            AgencyNotFound: si la inmobiliaria no existe.
            RoleNotFound: si el rol de agente no existe.
            UsernameAlreadyTaken: si el nombre de usuario ya existe.
        """
        normalized = username.strip().lower()
        if not USERNAME_PATTERN.fullmatch(normalized):
            raise InvalidUsername(
                "El usuario debe tener de 3 a 40 caracteres: minúsculas, dígitos, punto, guion "
                "o guion bajo."
            )
        if not display_name.strip():
            raise InvalidDisplayName("El nombre para mostrar no puede estar vacío.")
        email = email.strip() if email else None
        phone = phone.strip() if phone else None
        if (email and not EMAIL_PATTERN.fullmatch(email)) or (
            phone and not PHONE_PATTERN.fullmatch(phone)
        ):
            raise InvalidContact("El correo o el celular no tienen un formato válido.")
        if enforce_password_policy and len(password) < MIN_PASSWORD_LENGTH:
            raise WeakPassword(f"La clave debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.")
        return self._users.add(
            NewUser(
                username=normalized,
                password_hash=self._hasher.hash(password),
                display_name=display_name.strip(),
                email=email or None,
                phone=phone or None,
                role=RoleCode.REAL_ESTATE_AGENT,
                agency_slug=agency_slug,
            )
        )

    def grant_role(self, username: str, role: RoleCode) -> User:
        """Agrega un rol a un usuario existente (por ejemplo, el de administrador).

        Args:
            username: nombre de usuario (se normaliza a minúsculas).
            role: rol que se agrega; si el usuario ya lo tiene, no cambia nada.

        Returns:
            El usuario con sus roles actualizados.

        Raises:
            UserNotFound: si el usuario no existe.
            RoleNotFound: si el rol no existe.
        """
        return self._users.grant_role(username.strip().lower(), role)
