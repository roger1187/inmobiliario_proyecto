# ADR 0001 — Decisiones iniciales de `version_1`

**Estado:** aceptada (valores por defecto del prompt; se pueden cambiar con un ADR nuevo).

## Contexto
`version_1/` convierte el mockup (raíz del proyecto, que no se modifica) en una aplicación con servidor, base de datos, IA y correo. El prompt `docs/PROMPT_PRODUCCION.md` deja dudas abiertas con una decisión por defecto; como no hubo respuesta, se aplican esas decisiones.

## Decisiones
| # | Duda | Decisión |
|---|---|---|
| 1 | Lenguaje del backend | Python 3.12 + FastAPI (no hace falta instalar Node) |
| 2 | Imágenes | Google Gemini detrás de `ImageGenerator`; generador falso en desarrollo. El modelo exacto se confirma tras el spike de calidad (H5) |
| 3 | Idioma del código | Identificadores en inglés; documentación, comentarios y textos de interfaz en español |
| 4 | Demo en claude.ai | Se conserva aparte; el producto vive en el servidor propio |
| 5 | Hosting y base de datos | SQLite en desarrollo y piloto; el diseño queda listo para PostgreSQL (`DATABASE_URL`) |
| 6 | Correo | Consola en desarrollo; SMTP configurable por `.env` (H6) |
| 7 | Texto legal | Texto genérico versionado; lo valida el área legal de Dkasa antes de usar datos reales |
| 8 | IA para interpretar y revisar | Claude; sin `ANTHROPIC_API_KEY`, respaldo por reglas |

## Decisiones propias de H0
- **Intérprete:** en este equipo no existe el lanzador `py`; se usa `python` (3.12.10) y `python -m venv`.
- **Frontend:** `version_1/frontend/` es una **copia idéntica** del mockup (clásico, sin módulos). La migración a módulos ES se hace de forma incremental desde H1, cuando el frontend empiece a llamar a la API.
- **Base de datos desde H0:** se incluyen motor SQLAlchemy (con `foreign_keys=ON` y WAL), base declarativa y Alembic sin migraciones todavía, para que `/api/v1/health` compruebe la base real. Los modelos llegan en H1.
- **Configuración:** solo `app/config.py` lee el entorno; solo declara las variables que el código ya usa. El resto del `.env.example` está marcado con el hito que las usará.
- **Dependencias de prueba:** `httpx2` en lugar de `httpx`, porque Starlette marca el uso de `httpx` como obsoleto.
- **Rutas SQLite relativas** (`sqlite:///./data/portal.db`) se interpretan respecto a `version_1/`, sin importar desde dónde se ejecute.

## Consecuencias
Cambiar cualquiera de estas decisiones no exige reescribir capas: los adaptadores están detrás de interfaces y la base se accede solo por SQLAlchemy.
