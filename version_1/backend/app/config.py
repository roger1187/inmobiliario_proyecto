"""Configuración de la aplicación.

Es el **único** módulo que lee variables de entorno y el archivo ``version_1/.env``.
El resto del código recibe un objeto :class:`Settings` por inyección.
"""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

VERSION_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = VERSION_DIR / "frontend"
SECRET_KEY_PLACEHOLDER = "cambia-esto-por-una-clave-larga-y-aleatoria"
MIN_SECRET_KEY_LENGTH = 32
IN_MEMORY_SQLITE = ":memory:"


class AppEnv(StrEnum):
    """Entorno de ejecución de la aplicación."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Ajustes de la aplicación, leídos de variables de entorno y de ``version_1/.env``.

    Attributes:
        app_env: entorno de ejecución.
        app_host: dirección en la que escucha el servidor.
        app_port: puerto del servidor.
        app_secret_key: clave que firma las sesiones.
        public_base_url: base de los enlaces únicos de clientes.
        cors_origins: orígenes permitidos por CORS (separados por coma en el ``.env``).
        database_url: URL de la base de datos; las rutas SQLite relativas se
            interpretan respecto a ``version_1/``.
        log_level: nivel de logging.
        session_ttl_hours: horas que dura una sesión de agente.
        initial_agent_username: usuario del primer agente (lo usa ``scripts.create_agent``).
        initial_agent_password: clave del primer agente; nunca se muestra en logs.
    """

    model_config = SettingsConfigDict(
        env_file=VERSION_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: AppEnv = AppEnv.DEVELOPMENT
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_secret_key: str = SECRET_KEY_PLACEHOLDER
    public_base_url: str = "http://localhost:8000"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:8000"]
    database_url: str = "sqlite:///./data/portal.db"
    log_level: str = "INFO"
    session_ttl_hours: int = 12
    initial_agent_username: str = ""
    initial_agent_password: SecretStr = SecretStr("")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        """Convierte una lista separada por comas en una lista de orígenes."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def _absolutize_sqlite_path(cls, value: str) -> str:
        """Hace absoluta la ruta de un archivo SQLite relativo a ``version_1/``."""
        url = make_url(value)
        if url.get_backend_name() != "sqlite" or url.database in (None, "", IN_MEMORY_SQLITE):
            return value
        path = Path(str(url.database))
        if path.is_absolute():
            return value
        return f"sqlite:///{(VERSION_DIR / path).resolve().as_posix()}"

    @model_validator(mode="after")
    def _require_real_secret_in_production(self) -> "Settings":
        """Impide arrancar en producción con la clave de ejemplo o una clave corta.

        Raises:
            ValueError: si ``APP_ENV=production`` y ``APP_SECRET_KEY`` no es segura.
        """
        weak = (
            self.app_secret_key == SECRET_KEY_PLACEHOLDER
            or len(self.app_secret_key) < MIN_SECRET_KEY_LENGTH
        )
        if self.app_env is AppEnv.PRODUCTION and weak:
            raise ValueError(
                f"APP_SECRET_KEY debe tener al menos {MIN_SECRET_KEY_LENGTH} caracteres "
                "y no puede ser la clave de ejemplo cuando APP_ENV=production."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Devuelve los ajustes de la aplicación (se leen una sola vez).

    Returns:
        Los ajustes validados.

    Raises:
        pydantic.ValidationError: si algún valor del entorno no es válido.
    """
    return Settings()
