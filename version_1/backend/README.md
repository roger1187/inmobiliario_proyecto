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
python -m scripts.create_agent   # crea un agente (usuario y clave del .env, o los pide)
uvicorn app.main:app --reload --port 8000
```

Abre <http://localhost:8000> (el portal) o <http://localhost:8000/docs> (documentación de la API).

## Comprobaciones de calidad

```powershell
.\scripts\check.ps1       # ruff format, ruff check, mypy y pytest (en bash: make check)
```

Para que se ejecuten solas al hacer commit: `pre-commit install` (una vez, desde la raíz del repositorio y con el entorno virtual activo). Después no hace falta activarlo: los ganchos usan siempre el Python de `.venv` mediante `scripts/venv_run.py`.

## Estructura

| Carpeta | Contenido |
|---|---|
| `app/config.py` | Único lugar que lee `.env` y variables de entorno |
| `app/api/v1/` | Rutas HTTP: `GET /health`, `GET /catalog` y `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` (esquemas en `schemas/`) |
| `app/api/errors.py` | Único lugar que traduce errores del dominio a HTTP (`{"error": {"code", "message"}}`) |
| `app/domain/` | Entidades del catálogo, enumeraciones, errores y las interfaces de repositorio |
| `app/application/` | Servicios: `CatalogService`, `UserService` (crea agentes), `AuthService` (login, sesión y logout) y `AuditLogService` (registra cambios) |
| `app/core/` | Logging con identificador por petición y dependencias comunes |
| `app/infrastructure/db/` | Motor SQLAlchemy (SQLite con `foreign_keys` y WAL), modelos ORM, repositorio y cargador (`CatalogSeeder`) del catálogo |
| `alembic/` | Migraciones: `0001_catalogo` (6 tablas), `0002_inmobiliaria` (`real_estate_agencies` y su llave foránea desde `projects`) y `0003_usuarios_roles_bitacora` (`roles`, `users`, `user_sessions`, `audit_log`) y `0004_telefono_usuario` |
| `tests/` | Pruebas con pytest |
| `scripts/` | `seed.py` (carga el catálogo), `create_agent.py` (crea un agente), `js_catalog.py` (lee `data.js`), `check.ps1` y `run.ps1` |

## Dependencias (una línea de justificación por paquete)

| Paquete | Para qué |
|---|---|
| `fastapi`, `uvicorn` | Framework web y servidor ASGI |
| `pydantic-settings` | Configuración tipada desde `.env` |
| `sqlalchemy`, `alembic`, `psycopg` | Acceso a datos y migraciones (SQLite en local, PostgreSQL / Cloud SQL en la nube) |
| `argon2-cffi` | Hash Argon2id de las claves de los usuarios |
| `pytest`, `pytest-cov`, `httpx2` | Pruebas, cobertura y cliente HTTP de `TestClient` |
| `ruff`, `mypy`, `pre-commit` | Formato y análisis, tipos y ganchos de commit |

## Probar contra PostgreSQL (sin Docker)

El portal y sus 16 migraciones funcionan sobre SQLite y sobre PostgreSQL; el motor sale de `DATABASE_URL`.
Para validar en PostgreSQL en local: `pip install -e ".[dev]"` (incluye `pgserver`, un PostgreSQL embebido),
levantar un servidor con `pgserver.get_server(<carpeta>)` y correr las pruebas con
`TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:<puerto>/postgres pytest`. Cada prueba crea y
borra su propia base. Sin esa variable las pruebas usan SQLite.
