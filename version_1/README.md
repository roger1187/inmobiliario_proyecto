# version_1 — portal inmobiliario con servidor

Desarrollo de producción del portal de Dkasa (proyecto Magna). **El mockup de la raíz del repositorio no se modifica**: es la referencia de comportamiento y se sigue sirviendo con `python -m http.server 5173`.

## Estado
**H0 completado:** el frontend (copia idéntica del mockup) lo sirve ahora un backend FastAPI con configuración por `.env`, base SQLite lista y ruta de salud. Aún no hay datos en la base ni login real: eso empieza en H1.

## Cómo correrlo
Ver [`backend/README.md`](backend/README.md). Resumen:

```powershell
cd version_1\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

## Carpetas

| Carpeta | Contenido |
|---|---|
| `backend/` | API, base de datos, migraciones, pruebas y scripts |
| `frontend/` | Copia del mockup; se migra a módulos ES desde H1 |
| `data/` | (ignorada por git) `portal.db` y, más adelante, los renders |
| `docs/adr/` | Decisiones de arquitectura |
| `.env.example` | Variables de entorno; copiar como `.env` (nunca se sube a git) |
