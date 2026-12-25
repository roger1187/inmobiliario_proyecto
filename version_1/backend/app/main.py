"""Punto de entrada: crea la aplicación FastAPI, monta la API y sirve el frontend."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse, Response
from starlette.types import Scope

from app import __version__
from app.api.errors import register_error_handlers
from app.api.v1 import router as api_v1_router
from app.config import (
    BRAND_URL_PATH,
    FRONTEND_DIR,
    PLANS_URL_PATH,
    RENDERS_URL_PATH,
    Settings,
    get_settings,
)
from app.core.logging import configure_logging, request_id_middleware
from app.infrastructure.db.engine import create_db_engine

APP_TITLE = "Planova"
REVALIDATE = "no-cache"
INDEX_FILE = "index.html"
AGENCY_PATH = re.compile(r"[a-z0-9-]+")  # el enlace de cada inmobiliaria: /<identificador>


class RevalidatedStaticFiles(StaticFiles):
    """Archivos estáticos que el navegador revalida en cada carga y enlaces por inmobiliaria.

    Una dirección de un solo tramo que no es un archivo (``/dkasa``) es el enlace de una
    inmobiliaria: entrega la misma página principal, y es el navegador quien consulta a la
    API si esa inmobiliaria existe.

    Sin esto, el navegador puede seguir usando una copia vieja de un script o de una página
    después de un cambio (por ejemplo, un ``app.js`` viejo con un ``index.html`` nuevo).
    Con ``ETag`` la revalidación es barata: si el archivo no cambió, responde ``304``.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Entrega el archivo pedido o, si es el enlace de una inmobiliaria, la página principal.

        Args:
            path: ruta pedida, sin la barra inicial.
            scope: ámbito de la petición.

        Returns:
            El archivo, la página principal para ``/<identificador>``, o una redirección de
            ``/<identificador>/`` a ``/<identificador>`` (las rutas relativas de la página
            solo funcionan sin la barra final).

        Raises:
            HTTPException: ``404`` si no es un archivo ni el enlace de una inmobiliaria.
        """
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            if not AGENCY_PATH.fullmatch(path):
                raise
            if scope["path"].endswith("/"):  # ``path`` ya viene sin la barra final
                return RedirectResponse(f"/{path}")
            return await super().get_response(INDEX_FILE, scope)

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        """Agrega ``Cache-Control: no-cache`` a la respuesta del archivo.

        Args:
            *args: argumentos de :meth:`StaticFiles.file_response`.
            **kwargs: argumentos de :meth:`StaticFiles.file_response`.

        Returns:
            La respuesta del archivo, con la cabecera de revalidación.
        """
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = REVALIDATE
        return response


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
    for url_path, directory in (
        (PLANS_URL_PATH, settings.plans_dir),
        (RENDERS_URL_PATH, settings.renders_dir),
        (BRAND_URL_PATH, settings.brand_dir),
    ):
        directory.mkdir(parents=True, exist_ok=True)
        app.mount(f"/{url_path}", StaticFiles(directory=directory), name=url_path)
    app.mount("/", RevalidatedStaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    return app


app = create_app()
