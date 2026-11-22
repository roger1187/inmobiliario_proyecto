"""Punto de entrada: crea la aplicación FastAPI, monta la API y sirve el frontend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker

from app import __version__
from app.api.errors import register_error_handlers
from app.api.v1 import router as api_v1_router
from app.config import FRONTEND_DIR, Settings, get_settings
from app.core.logging import configure_logging, request_id_middleware
from app.infrastructure.db.engine import create_db_engine

APP_TITLE = "Portal inmobiliario Dkasa"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construye la aplicación.

    Args:
        settings: ajustes a usar; si se omite, se leen del entorno y de ``version_1/.env``.

    Returns:
        La aplicación con la API en ``/api/v1`` y el frontend estático en ``/``.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.engine = create_db_engine(settings.database_url)
        app.state.session_factory = sessionmaker(app.state.engine, expire_on_commit=False)
        try:
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(title=APP_TITLE, version=__version__, lifespan=lifespan)
    app.middleware("http")(request_id_middleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins)
    register_error_handlers(app)
    app.include_router(api_v1_router)
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    return app


app = create_app()
