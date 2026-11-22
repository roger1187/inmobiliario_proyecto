# Backend de `version_1`

API (FastAPI) y servidor del frontend del portal inmobiliario de Dkasa. Estado: **H1** (catálogo en base de datos y `GET /api/v1/catalog`). Las reglas de negocio llegan en H2–H7 (ver `docs/PROMPT_PRODUCCION.md` en la raíz).

## Requisitos
Python 3.12 o superior. No hace falta Node.

## Puesta en marcha (PowerShell)

```powershell
cd version_1\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy ..\.env.example ..\.env     # una sola vez; completa las claves reales en version_1\.env
alembic upgrade head
python -m scripts.seed           # carga el catálogo de Magna (lee ..\..\js\data.js del mockup)
uvicorn app.main:app --reload --port 8000
```

Abre <http://localhost:8000> (el portal) o <http://localhost:8000/docs> (documentación de la API).

## Comprobaciones de calidad

```powershell
.\scripts\check.ps1       # ruff format, ruff check, mypy y pytest (en bash: make check)
```

Para que se ejecuten solas al hacer commit: `pre-commit install` (desde la raíz del repositorio, con el entorno virtual activo).

## Estructura

| Carpeta | Contenido |
|---|---|
| `app/config.py` | Único lugar que lee `.env` y variables de entorno |
| `app/api/v1/` | Rutas HTTP: `GET /api/v1/health` y `GET /api/v1/catalog` (con sus esquemas en `schemas/`) |
| `app/api/errors.py` | Único lugar que traduce errores del dominio a HTTP (`{"error": {"code", "message"}}`) |
| `app/domain/` | Entidades del catálogo, enumeraciones, errores y las interfaces de repositorio |
| `app/application/` | Servicios (hoy `CatalogService`) |
| `app/core/` | Logging con identificador por petición y dependencias comunes |
| `app/infrastructure/db/` | Motor SQLAlchemy (SQLite con `foreign_keys` y WAL), modelos ORM, repositorio y cargador (`CatalogSeeder`) del catálogo |
| `alembic/` | Migraciones: `0001_catalogo` (6 tablas del catálogo) y `0002_inmobiliaria` (tabla `real_estate_agencies` y llave foránea desde `projects`) |
| `tests/` | Pruebas con pytest |
| `scripts/` | `seed.py` (carga el catálogo), `js_catalog.py` (lee `data.js`), `check.ps1` y `run.ps1`; `create_agent.py` llega en H2 |

## Dependencias (una línea de justificación por paquete)

| Paquete | Para qué |
|---|---|
| `fastapi`, `uvicorn` | Framework web y servidor ASGI |
| `pydantic-settings` | Configuración tipada desde `.env` |
| `sqlalchemy`, `alembic` | Acceso a datos y migraciones (SQLite hoy, PostgreSQL mañana) |
| `pytest`, `pytest-cov`, `httpx2` | Pruebas, cobertura y cliente HTTP de `TestClient` |
| `ruff`, `mypy`, `pre-commit` | Formato y análisis, tipos y ganchos de commit |
