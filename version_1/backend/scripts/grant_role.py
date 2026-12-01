"""Agrega un rol a un usuario existente (por ejemplo, ``admin`` a un agente).

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.grant_role rcaceres admin

La base debe estar migrada (``alembic upgrade head``). El usuario conserva los roles que ya
tenía; si ya tiene el rol pedido, no cambia nada.
"""

import argparse
import sys

from sqlalchemy.orm import sessionmaker

from app.application.user_service import UserService
from app.config import Settings, get_settings
from app.domain.enums import RoleCode
from app.domain.errors import DomainError
from app.infrastructure.db.engine import create_db_engine
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    """Agrega el rol.

    Args:
        argv: argumentos de línea de comandos; por omisión, los del proceso.
        settings: ajustes a usar; por omisión, los del entorno y ``version_1/.env``.

    Returns:
        Código de salida: 0 si el usuario quedó con el rol; 1 si el usuario o el rol no existen.
    """
    settings = settings or get_settings()
    parser = argparse.ArgumentParser(description="Agrega un rol a un usuario existente.")
    parser.add_argument("username", help="nombre de usuario")
    parser.add_argument("role", choices=[role.value for role in RoleCode], help="rol a agregar")
    args = parser.parse_args(argv)

    engine = create_db_engine(settings.database_url)
    try:
        with sessionmaker(engine)() as session, session.begin():
            service = UserService(SqlUserRepository(session), Argon2PasswordHasher())
            user = service.grant_role(args.username, RoleCode(args.role))
    except DomainError as error:
        print(f"No se agregó el rol: {error.message}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    roles = ", ".join(sorted(role.value for role in user.roles))
    print(f"El usuario «{user.username}» ahora tiene los roles: {roles}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
