# Backend de `version_1`

API (FastAPI) y servidor del frontend del portal inmobiliario de Dkasa. Estado: **H0** (estructura, configuración, salud, frontend servido). Las reglas de negocio llegan en H1–H7 (ver `docs/PROMPT_PRODUCCION.md` en la raíz).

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
| `app/api/v1/` | Rutas HTTP (hoy solo `GET /api/v1/health`) |
| `app/core/` | Logging con identificador por petición y dependencias comunes |
| `app/infrastructure/db/` | Motor SQLAlchemy (SQLite con `foreign_keys` y WAL) y base declarativa |
| `alembic/` | Migraciones (aún sin revisiones: el esquema llega en H1) |
| `tests/` | Pruebas con pytest |
| `scripts/` | `check.ps1`, `run.ps1` y, más adelante, `seed.py` y `create_agent.py` |

Las capas `domain/` y `application/` se crearán cuando haya reglas de negocio que alojar (H1 en adelante).

## Dependencias (una línea de justificación por paquete)

| Paquete | Para qué |
|---|---|
| `fastapi`, `uvicorn` | Framework web y servidor ASGI |
| `pydantic-settings` | Configuración tipada desde `.env` |
| `sqlalchemy`, `alembic` | Acceso a datos y migraciones (SQLite hoy, PostgreSQL mañana) |
| `pytest`, `pytest-cov`, `httpx2` | Pruebas, cobertura y cliente HTTP de `TestClient` |
| `ruff`, `mypy`, `pre-commit` | Formato y análisis, tipos y ganchos de commit |
