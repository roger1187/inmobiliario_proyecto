# version_1 — portal inmobiliario con servidor

Desarrollo de producción del portal de Dkasa (proyecto Magna). **El mockup de la raíz del repositorio no se modifica**: es la referencia de comportamiento y se sigue sirviendo con `python -m http.server 5173`.

## Estado
- **H0 completado:** el frontend (copia del mockup) lo sirve un backend FastAPI con configuración por `.env`, SQLite y ruta de salud.
- **H1 completado:** el catálogo (proyecto, tipologías, ambientes, usos y paletas) vive en la base de datos y el frontend lo carga de `GET /api/v1/catalog`, con la misma forma que tenía `data.js`. Los clientes y lo publicado siguen en `localStorage` hasta H2 y H3.
- **Login real de agentes:** la pantalla de login valida contra la base (`POST /api/v1/auth/login`, cookie `HttpOnly`). Los agentes se crean con `python -m scripts.create_agent`. Cada ingreso, salida e intento fallido queda en `audit_log`.

## Cómo correrlo
Ver [`backend/README.md`](backend/README.md). Resumen:

```powershell
cd version_1\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

## Carpetas

| Carpeta | Contenido |
|---|---|
| `backend/` | API, base de datos, migraciones, pruebas y scripts |
| `frontend/` | Copia del mockup; arranca con `js/main.js` (módulo ES que pide el catálogo a la API); el resto sigue en scripts clásicos y se migra por hitos |
| `data/` | (ignorada por git) `portal.db` y, más adelante, los renders |
| `docs/adr/` | Decisiones de arquitectura |
| `.env.example` | Variables de entorno; copiar como `.env` (nunca se sube a git) |
