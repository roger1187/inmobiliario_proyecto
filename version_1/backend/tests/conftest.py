import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.application.user_service import UserService
from app.config import VERSION_DIR, ImageProvider, Settings
from app.domain.enums import RoleCode
from app.infrastructure.db.catalog_seeder import CatalogSeeder
from app.infrastructure.db.engine import create_db_engine
from app.infrastructure.db.user_repository import SqlUserRepository
from app.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from app.main import create_app
from scripts.seed import load_seed_document
from tests.scenes import prepare_rooms
from tests.test_typologies_api import CODE, post_typology

BACKEND_DIR = Path(__file__).resolve().parents[1]
MOCKUP_DATA_JS = VERSION_DIR.parent / "js" / "data.js"
CREDENTIALS = {"username": "rcaceres", "password": "123456"}
# Si existe, las pruebas usan una base PostgreSQL temporal por prueba en ese servidor
# (por ejemplo ``postgresql+psycopg://postgres@127.0.0.1:5432/postgres``); si no, SQLite.
POSTGRES_TEST_URL_VARIABLE = "TEST_DATABASE_URL"


def alembic_config(database_url: str) -> Config:
    """Configuración de Alembic apuntando a una base de datos de prueba."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[Settings]:
    """Ajustes de prueba con una base temporal (SQLite o PostgreSQL) y sin leer el .env real."""
    server_url = os.environ.get(POSTGRES_TEST_URL_VARIABLE)
    if server_url is None:
        database_url = f"sqlite:///{tmp_path / 'test.db'}"
    else:
        database_name = f"test_{uuid.uuid4().hex}"
        _run_on_server(server_url, f'CREATE DATABASE "{database_name}"')
        database_url = make_url(server_url).set(database=database_name).render_as_string(False)
    yield Settings(
        _env_file=None,
        database_url=database_url,
        plans_dir=tmp_path / "plans",
        renders_dir=tmp_path / "renders",
        brand_dir=tmp_path / "brand",
        image_provider=ImageProvider.FAKE,
    )
    if server_url is not None:
        _run_on_server(server_url, f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')


def _run_on_server(server_url: str, statement: str) -> None:
    """Ejecuta una sentencia de administración (crear o borrar una base) en el servidor."""
    engine = create_engine(server_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        connection.execute(text(statement))
    engine.dispose()


@pytest.fixture
def migrated_settings(settings: Settings) -> Settings:
    """Ajustes cuya base ya tiene todas las migraciones aplicadas (sin datos)."""
    command.upgrade(alembic_config(settings.database_url), "head")
    return settings


@pytest.fixture
def db_session(migrated_settings: Settings) -> Iterator[Session]:
    """Sesión sobre la base migrada."""
    engine = create_db_engine(migrated_settings.database_url)
    with sessionmaker(engine)() as session:
        yield session
    engine.dispose()


@pytest.fixture
def seeded_settings(migrated_settings: Settings, db_session: Session) -> Settings:
    """Ajustes cuya base está migrada y con el catálogo de ``data.js`` cargado."""
    with db_session.begin():
        CatalogSeeder(db_session).seed(load_seed_document(MOCKUP_DATA_JS))
    return migrated_settings


@pytest.fixture
def seeded_db(seeded_settings: Settings, db_session: Session) -> Session:
    """Sesión sobre la base migrada y con el catálogo cargado (incluye a Dkasa)."""
    return db_session


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """Cliente HTTP con la aplicación completa sobre una base sin migrar."""
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def seeded_client(seeded_settings: Settings) -> Iterator[TestClient]:
    """Cliente HTTP sobre una base migrada y con el catálogo cargado."""
    with TestClient(create_app(seeded_settings)) as test_client:
        yield test_client


@pytest.fixture
def empty_catalog_client(migrated_settings: Settings) -> Iterator[TestClient]:
    """Cliente HTTP sobre una base migrada pero sin catálogo."""
    with TestClient(create_app(migrated_settings)) as test_client:
        yield test_client


@pytest.fixture
def auth_client(seeded_settings: Settings, db_session: Session) -> Iterator[TestClient]:
    """Cliente sobre una base con el catálogo y el agente ``rcaceres`` (clave provisional)."""
    with db_session.begin():
        UserService(SqlUserRepository(db_session), Argon2PasswordHasher()).create_agent(
            "rcaceres",
            "123456",
            "Roger Caceres",
            "dkasa",
            email="rogercaceres1119@gmail.com",
            phone="941380199",
            enforce_password_policy=False,
        )
    with TestClient(create_app(seeded_settings)) as client:
        yield client


@pytest.fixture
def agent_client(auth_client: TestClient) -> TestClient:
    """Cliente con la sesión de un agente iniciada."""
    assert auth_client.post("/api/v1/auth/login", json=CREDENTIALS).status_code == 200
    return auth_client


@pytest.fixture
def admin_client(agent_client: TestClient, db_session: Session) -> TestClient:
    """Cliente con la sesión de ``rcaceres`` iniciada después de darle el rol de administrador."""
    with db_session.begin():
        UserService(SqlUserRepository(db_session), Argon2PasswordHasher()).grant_role(
            "rcaceres", RoleCode.ADMIN
        )
    assert agent_client.post("/api/v1/auth/login", json=CREDENTIALS).status_code == 200
    return agent_client


@pytest.fixture
def prepared_client(admin_client: TestClient) -> TestClient:
    """Administrador con la tipología demo creada y sus ambientes preparados (con imágenes)."""
    assert post_typology(admin_client).status_code == 201
    prepare_rooms(admin_client, CODE)
    return admin_client
