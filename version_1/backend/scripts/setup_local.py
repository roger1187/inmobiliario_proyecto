"""Deja el portal listo para correr en una computadora nueva, con un solo comando.

Uso (con el entorno virtual activo, desde ``version_1/backend``)::

    python -m scripts.setup_local

Es repetible: solo crea lo que falta y nunca pisa lo que ya existe.

1. Crea ``version_1/.env`` desde ``.env.example`` con una clave secreta propia y las imágenes
   de relleno (``IMAGE_PROVIDER=fake``): no necesita claves de Google ni de Anthropic.
2. Si no hay base de datos, restaura la demostración de ``version_1/demo/`` (catálogo de
   Magna, imágenes y opciones de diseño).
3. Aplica las migraciones pendientes.
4. Si no hay usuarios, crea ``rcaceres`` (administrador) y ``arubio`` con claves aleatorias que
   se guardan en ``data/credenciales-demo.txt`` (ignorado por git) y se muestran en pantalla.
"""

import re
import secrets
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.application.user_service import UserService
from app.config import VERSION_DIR, Settings, get_settings
from app.domain.enums import RoleCode
from app.infrastructure.db.engine import create_db_engine
from app.infrastructure.db.models import UserModel
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from scripts.seed import DKASA_AGENCY

BACKEND_DIR = VERSION_DIR / "backend"
ENV_FILE = VERSION_DIR / ".env"
ENV_EXAMPLE = VERSION_DIR / ".env.example"
DEMO_DIR = VERSION_DIR / "demo"
CREDENTIALS_FILE = VERSION_DIR / "data" / "credenciales-demo.txt"
SECRET_BYTES = 48
PASSWORD_BYTES = 12
ENV_OVERRIDES = {"IMAGE_PROVIDER": "fake"}


@dataclass(frozen=True, slots=True)
class DemoUser:
    """Usuario de demostración que se crea en una instalación nueva.

    Attributes:
        username: nombre de usuario.
        display_name: nombre para mostrar.
        is_admin: si además tiene el rol de administrador.
    """

    username: str
    display_name: str
    is_admin: bool


DEMO_USERS = (
    DemoUser("rcaceres", "Administrador demo", True),
    DemoUser("arubio", "Agente demo", False),
)


def render_env(example: str, overrides: dict[str, str]) -> str:
    """Arma el contenido del ``.env`` a partir del ejemplo.

    Args:
        example: texto de ``.env.example``.
        overrides: valores que reemplazan a los del ejemplo (por nombre de variable).

    Returns:
        El texto con esos valores cambiados; los comentarios y el resto no se tocan.
    """
    lines = []
    for line in example.splitlines():
        match = re.match(r"^([A-Z][A-Z0-9_]*)=", line)
        if match and match.group(1) in overrides:
            line = f"{match.group(1)}={overrides[match.group(1)]}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def main() -> int:
    """Prepara la instalación local.

    Returns:
        Código de salida: 0 si quedó lista.
    """
    created_env = _ensure_env()
    settings = get_settings()
    restored = _restore_demo(settings)
    _migrate()
    credentials = _create_demo_users(settings)
    print(".env: " + ("creado con una clave secreta propia." if created_env else "ya existía."))
    print("Base de datos: " + ("restaurada desde demo/." if restored else "ya existía."))
    print(
        "Usuarios: " + (f"creados; claves en {CREDENTIALS_FILE}" if credentials else "ya existían.")
    )
    for line in credentials:
        print("  " + line)
    return 0


def _ensure_env() -> bool:
    """Crea el ``.env`` si no existe. Devuelve ``True`` si lo creó."""
    if ENV_FILE.exists():
        return False
    overrides = {**ENV_OVERRIDES, "APP_SECRET_KEY": secrets.token_urlsafe(SECRET_BYTES)}
    ENV_FILE.write_text(
        render_env(ENV_EXAMPLE.read_text(encoding="utf-8"), overrides), encoding="utf-8"
    )
    return True


def _restore_demo(settings: Settings) -> bool:
    """Restaura la base y las imágenes de ``demo/`` si todavía no hay base.

    Returns:
        ``True`` si restauró la demostración.
    """
    url = make_url(settings.database_url)
    snapshot = DEMO_DIR / "portal-demo.db"
    if url.get_backend_name() != "sqlite" or not url.database or not snapshot.is_file():
        return False
    database = Path(url.database)
    if database.exists():
        return False
    database.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(snapshot, database)
    _copy_missing(DEMO_DIR / "renders", settings.renders_dir)
    _copy_missing(DEMO_DIR / "plans", settings.plans_dir)
    return True


def _copy_missing(source: Path, target: Path) -> None:
    """Copia los archivos de ``source`` que no existen en ``target``."""
    target.mkdir(parents=True, exist_ok=True)
    for file in source.glob("*"):
        if file.is_file() and not (target / file.name).exists():
            shutil.copy2(file, target / file.name)


def _migrate() -> None:
    """Aplica las migraciones pendientes de la base."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


def _create_demo_users(settings: Settings) -> list[str]:
    """Crea los usuarios de demostración si la base no tiene ninguno.

    Returns:
        Una línea «usuario / clave» por cada usuario creado; vacío si ya había usuarios.
    """
    engine = create_db_engine(settings.database_url)
    lines: list[str] = []
    try:
        with sessionmaker(engine)() as session, session.begin():
            if session.scalar(select(func.count()).select_from(UserModel)):
                return lines
            service = UserService(SqlUserRepository(session), Argon2PasswordHasher())
            for demo in DEMO_USERS:
                password = secrets.token_urlsafe(PASSWORD_BYTES)
                service.create_agent(
                    username=demo.username,
                    password=password,
                    display_name=demo.display_name,
                    agency_slug=str(DKASA_AGENCY["slug"]),
                    email=None,
                    phone=None,
                    enforce_password_policy=True,
                )
                if demo.is_admin:
                    service.grant_role(demo.username, RoleCode.ADMIN)
                lines.append(f"{demo.username} / {password}")
    finally:
        engine.dispose()
    CREDENTIALS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


if __name__ == "__main__":
    sys.exit(main())
