"""Configuración de la aplicación.

Es el **único** módulo que lee variables de entorno y el archivo ``version_1/.env``.
El resto del código recibe un objeto :class:`Settings` por inyección.
"""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

VERSION_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = VERSION_DIR / "frontend"
PLANS_URL_PATH = "media/planos"
RENDERS_URL_PATH = "media/renders"
BRAND_URL_PATH = "media/marca"
DEFAULT_GEMINI_IMAGE_MODEL = "gemini-nano-banana-2.1"
DEFAULT_ANTHROPIC_MODEL = "claude-haiku-5-5"
DEFAULT_ANTHROPIC_BRIEF_MODEL = "claude-opus-5-5"
DEFAULT_ANTHROPIC_REVIEW_MODEL = "claude-opus-5-5"
DEFAULT_REVIEW_MAX_ATTEMPTS = 2
MAX_REVIEW_ATTEMPTS = 5  # cada intento es una imagen más que se paga
SECRET_KEY_PLACEHOLDER = "cambia-esto-por-una-clave-larga-y-aleatoria"
MIN_SECRET_KEY_LENGTH = 32
IN_MEMORY_SQLITE = ":memory:"


class AppEnv(StrEnum):
    """Entorno de ejecución de la aplicación."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"


class ImageProvider(StrEnum):
    """Proveedor que genera las imágenes realistas."""

    GEMINI = "gemini"
    FAKE = "fake"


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
        plans_dir: carpeta donde se guardan las imágenes de los planos subidos; las rutas
            relativas se interpretan respecto a ``version_1/``.
        brand_dir: carpeta donde se guarda el logo de cada inmobiliaria; las rutas relativas se
            interpretan respecto a ``version_1/``.
        image_provider: quién genera las imágenes realistas (``gemini`` o ``fake``, que dibuja
            una imagen de relleno sin costo).
        gemini_api_key: clave de Google AI Studio; nunca se muestra en logs.
        gemini_image_model: nombre del modelo de imagen de Gemini (verifícalo en la
            documentación vigente: cambia con frecuencia).
        image_cost_per_image_usd: costo estimado por imagen, para el tope diario.
        image_daily_budget_usd: gasto máximo diario en imágenes.
        renders_dir: carpeta donde se guardan las imágenes realistas generadas; las rutas
            relativas se interpretan respecto a ``version_1/``.
        anthropic_api_key: clave de Anthropic; si está vacía, el chat usa el texto del agente
            tal cual en lugar de pedirle a Claude que lo enriquezca.
        anthropic_model: modelo de Claude que interpreta los pedidos del chat (verifícalo en la
            documentación vigente: cambia con frecuencia).
        anthropic_max_tokens: tope de tokens de la respuesta de Claude en el chat.
        anthropic_brief_model: modelo de Claude que lee la planta y propone la ficha de cada
            ambiente; conviene uno fuerte en razonamiento espacial (verifícalo en la
            documentación vigente). Sin ``anthropic_api_key``, la ficha se escribe a mano.
        claude_review_enabled: si Claude revisa cada imagen referencial contra el plano y la
            ficha (necesita ``anthropic_api_key``; sin clave, las imágenes no se revisan).
        anthropic_review_model: modelo de Claude que revisa las imágenes (verifícalo en la
            documentación vigente).
        claude_review_max_attempts: cuántas imágenes se pueden generar por ambiente cuando la
            revisión encuentra contradicciones (1 = solo revisar; se guarda la mejor).
        smtp_host: servidor SMTP con el que se envían los correos a los trabajadores; vacío =
            sin envío (el portal lo avisa en pantalla en lugar de decir que se envió).
        smtp_port: puerto del servidor SMTP.
        smtp_username: usuario del servidor SMTP (vacío si no pide autenticación).
        smtp_password: clave del servidor SMTP; nunca se muestra en logs.
        smtp_sender: dirección que aparece como remitente.
        smtp_starttls: si se cifra la conexión con STARTTLS (lo habitual en el puerto 587).
        log_level: nivel de logging.
        session_idle_minutes: minutos sin actividad tras los cuales la sesión se cierra; cada
            petición la renueva, así que no hay un tope que corte a quien trabaja.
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
    plans_dir: Path = Path("data/plans")
    renders_dir: Path = Path("data/renders")
    brand_dir: Path = Path("data/brand")
    image_provider: ImageProvider = ImageProvider.GEMINI
    gemini_api_key: SecretStr = SecretStr("")
    gemini_image_model: str = DEFAULT_GEMINI_IMAGE_MODEL
    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_model: str = DEFAULT_ANTHROPIC_MODEL
    anthropic_max_tokens: int = 1024
    anthropic_brief_model: str = DEFAULT_ANTHROPIC_BRIEF_MODEL
    claude_review_enabled: bool = False
    anthropic_review_model: str = DEFAULT_ANTHROPIC_REVIEW_MODEL
    claude_review_max_attempts: int = Field(
        default=DEFAULT_REVIEW_MAX_ATTEMPTS, ge=1, le=MAX_REVIEW_ATTEMPTS
    )
    image_cost_per_image_usd: float = 0.05
    image_daily_budget_usd: float = 5.0
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_sender: str = ""
    smtp_starttls: bool = True
    log_level: str = "INFO"
    session_idle_minutes: int = Field(default=30, ge=1)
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

    @field_validator(
        "gemini_image_model",
        "anthropic_model",
        "anthropic_brief_model",
        "anthropic_review_model",
        mode="before",
    )
    @classmethod
    def _blank_model_means_default(cls, value: object, info: ValidationInfo) -> object:
        """Un nombre de modelo vacío en el ``.env`` equivale a usar el valor por defecto."""
        if isinstance(value, str) and not value.strip():
            return cls.model_fields[str(info.field_name)].default
        return value

    @field_validator("plans_dir", "renders_dir", "brand_dir")
    @classmethod
    def _absolutize_dirs(cls, value: Path) -> Path:
        """Hace absolutas las carpetas de planos, renders y logo relativas a ``version_1/``."""
        return value if value.is_absolute() else (VERSION_DIR / value).resolve()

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
