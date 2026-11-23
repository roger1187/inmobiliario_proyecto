"""Crea un agente inmobiliario (usuario con rol ``real_estate_agent``).

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.create_agent

El usuario y la clave salen de ``INITIAL_AGENT_USERNAME`` e ``INITIAL_AGENT_PASSWORD`` del
``.env``; si faltan, se piden por consola (la clave no se muestra al escribirla). La clave se
guarda solo con hash. La base debe estar migrada y con el catálogo cargado
(``alembic upgrade head`` y ``python -m scripts.seed``).
"""

import argparse
import getpass
import sys

from sqlalchemy.orm import sessionmaker

from app.application.user_service import UserService
from app.config import Settings, get_settings
from app.domain.errors import DomainError
from app.infrastructure.db.engine import create_db_engine
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from scripts.seed import DKASA_AGENCY

DEFAULT_AGENCY_SLUG = str(DKASA_AGENCY["slug"])


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    """Crea el agente.

    Args:
        argv: argumentos de línea de comandos; por omisión, los del proceso.
        settings: ajustes a usar; por omisión, los del entorno y ``version_1/.env``.

    Returns:
        Código de salida: 0 si se creó el agente; 1 si algún dato no es válido o ya existe.
    """
    settings = settings or get_settings()
    parser = argparse.ArgumentParser(description="Crea un agente inmobiliario.")
    parser.add_argument("--display-name", help="nombre para mostrar (por omisión, el usuario)")
    parser.add_argument("--email", help="correo del agente (opcional)")
    parser.add_argument("--phone", help="celular del agente, 9 a 15 dígitos (opcional)")
    parser.add_argument(
        "--allow-weak-password",
        action="store_true",
        help="NO exige el largo mínimo de la clave; solo para claves provisionales de prueba",
    )
    parser.add_argument("--agency", default=DEFAULT_AGENCY_SLUG, help="slug de la inmobiliaria")
    args = parser.parse_args(argv)

    username = settings.initial_agent_username or input("Usuario: ")
    password = settings.initial_agent_password.get_secret_value() or getpass.getpass("Clave: ")

    engine = create_db_engine(settings.database_url)
    try:
        with sessionmaker(engine)() as session, session.begin():
            user = UserService(SqlUserRepository(session), Argon2PasswordHasher()).create_agent(
                username=username,
                password=password,
                display_name=args.display_name or username,
                agency_slug=args.agency,
                email=args.email,
                phone=args.phone,
                enforce_password_policy=not args.allow_weak_password,
            )
    except DomainError as error:
        print(f"No se creó el agente: {error.message}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print(f"Agente «{user.username}» creado en la inmobiliaria «{user.agency_slug}».")
    if args.allow_weak_password:
        print("AVISO: la clave no cumple la política; cámbiala antes de usar datos reales.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
