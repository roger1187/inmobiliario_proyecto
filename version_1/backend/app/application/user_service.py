"""Servicio de usuarios (agentes inmobiliarios)."""

import re

from app.domain.enums import RoleCode
from app.domain.errors import InvalidDisplayName, InvalidUsername, WeakPassword
from app.domain.repositories import UserRepository
from app.domain.security import PasswordHasher
from app.domain.users import NewUser, User

USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")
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
    ) -> User:
        """Crea un agente inmobiliario de una inmobiliaria.

        Args:
            username: nombre de usuario (3 a 40 caracteres: minúsculas, dígitos, ``.``, ``_`` o
                ``-``).
            password: clave en texto plano (mínimo 12 caracteres); se guarda solo con hash.
            display_name: nombre que se muestra en pantalla.
            agency_slug: inmobiliaria a la que pertenece (por ejemplo, ``"dkasa"``).
            email: correo opcional.

        Returns:
            El usuario creado.

        Raises:
            InvalidUsername: si el nombre de usuario no cumple el formato.
            InvalidDisplayName: si el nombre para mostrar está vacío.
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
        if len(password) < MIN_PASSWORD_LENGTH:
            raise WeakPassword(f"La clave debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.")
        return self._users.add(
            NewUser(
                username=normalized,
                password_hash=self._hasher.hash(password),
                display_name=display_name.strip(),
                email=email.strip() if email and email.strip() else None,
                role=RoleCode.REAL_ESTATE_AGENT,
                agency_slug=agency_slug,
            )
        )
