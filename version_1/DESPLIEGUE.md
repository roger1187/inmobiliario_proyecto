# Cómo desplegar el portal en una computadora nueva

Guía paso a paso para dejar `version_1/` (backend FastAPI + SQLite + frontend estático) funcionando desde cero. Los comandos son de **PowerShell (Windows)**; al final hay los equivalentes para macOS y Linux.

> **Qué es esto:** un entorno de desarrollo o de demostración en una sola máquina. No es una guía de producción (no cubre HTTPS, servicio permanente, respaldos ni PostgreSQL).

## Inicio rápido (un solo comando)

El repositorio trae una **instantánea de demostración** (`version_1/demo/`: el catálogo de Magna, sus imágenes y opciones de diseño, sin datos de personas). Con Python 3.12+ y Git instalados:

```powershell
git clone -b dev_roger https://github.com/roger1187/inmobiliario_proyecto.git
cd inmobiliario_proyecto\version_1
.\iniciar.ps1          # en macOS o Linux: ./iniciar.sh
```

La primera vez tarda unos minutos (instala las dependencias). El script, que se puede repetir sin problema:
1. crea el entorno de Python e instala las dependencias;
2. crea el `.env` con una clave secreta propia y `IMAGE_PROVIDER=fake` (no pide claves de Google ni de Anthropic);
3. restaura la base y las imágenes de `demo/`;
4. crea los usuarios `rcaceres` (administrador) y `arubio` con **claves aleatorias**, que muestra en pantalla y guarda en `version_1\data\credenciales-demo.txt`;
5. arranca el servidor en <http://localhost:8000>.

Para generar imágenes nuevas con IA, agrega `GEMINI_API_KEY` (y `ANTHROPIC_API_KEY` para los nombres) en `version_1\.env`, cambia `IMAGE_PROVIDER=gemini` y reinicia. Las claves nunca se suben a git.

**Qué NO viene en el repositorio, a propósito:** el `.env` y las claves, los usuarios y sus claves, las sesiones, la bitácora, los chats del asistente y los clientes (estos viven en el navegador). Por eso el clon crea sus propios usuarios.

**Actualizar la instantánea** (cuando cambie el catálogo o las imágenes que quieres compartir): con el entorno activo, `python -m scripts.export_demo` desde `version_1\backend`, y sube `version_1/demo/`.

Si prefieres hacerlo paso a paso, o con tus propios datos, sigue las secciones siguientes.

## 1. Requisitos

| Programa | Versión | Para qué |
|---|---|---|
| Python | **3.12 o superior** | Backend y scripts |
| Git | cualquiera reciente | Descargar el código |

No hace falta Node ni compilar nada: el frontend es estático y lo sirve el propio backend.
Verifica en una terminal: `python --version` y `git --version`.

Claves externas (opcionales, ver el paso 4):
- **Google Gemini** (`GEMINI_API_KEY`): genera las imágenes realistas. <https://aistudio.google.com/apikey>
- **Anthropic** (`ANTHROPIC_API_KEY`): Claude interpreta los pedidos, propone el nombre de cada opción y propone la ficha de cada ambiente leyendo el plano. La clave se crea en <https://platform.claude.com> (Settings → API Keys); la API es prepago, así que hay que cargar créditos en Billing.

## 2. Descargar el código

```powershell
git clone https://github.com/roger1187/inmobiliario_proyecto.git
cd inmobiliario_proyecto
git checkout dev_roger
```

Todo el desarrollo nuevo está en `version_1/`. La raíz es el mockup original.

## 3. Instalar el backend

```powershell
cd version_1\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Si PowerShell bloquea la activación: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentarlo.

## 4. Configurar el `.env`

El archivo `.env` va en `version_1/` (no en `backend/`) y **nunca se sube a git**.

```powershell
cd ..                              # ahora en version_1\
copy .env.example .env
```

Edita `.env` y cambia como mínimo:

| Variable | Qué poner |
|---|---|
| `APP_SECRET_KEY` | Una clave larga y aleatoria (con `APP_ENV=production` se exigen 32 caracteres como mínimo). Genera una con `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `PUBLIC_BASE_URL` | La dirección con la que se abrirá el portal, por ejemplo `http://localhost:8000`. Los enlaces únicos de clientes se arman con ella |
| `CORS_ORIGINS` | La misma dirección |
| `INITIAL_AGENT_USERNAME` / `INITIAL_AGENT_PASSWORD` | Usuario y clave del primer agente (clave de **12 caracteres o más**). Si los dejas vacíos, el script los pide |
| `GEMINI_API_KEY` | Tu clave de Gemini. Sin ella, las imágenes quedan como «fallidas» con un aviso |
| `ANTHROPIC_API_KEY` | Tu clave de Claude. Sin ella, los nombres de las opciones salen de las primeras 5 palabras del pedido y la ficha de cada ambiente se escribe a mano |
| `CLAUDE_REVIEW_ENABLED` | `true` para que Claude revise cada imagen referencial contra el plano y la regenere si la contradice (necesita `ANTHROPIC_API_KEY`). Con `CLAUDE_REVIEW_MAX_ATTEMPTS` (2 por defecto) eliges cuántas imágenes se pueden generar por ambiente: cada una se paga y cuenta para el tope diario |

Para probar **sin claves y sin costo**, usa `IMAGE_PROVIDER=fake`: genera imágenes de relleno.

Los nombres de modelo (`GEMINI_IMAGE_MODEL`, `ANTHROPIC_MODEL`, `ANTHROPIC_BRIEF_MODEL`, `ANTHROPIC_REVIEW_MODEL`) cambian con frecuencia. Confírmalos en la documentación oficial antes de usarlos y no los copies de memoria.

## 5. Crear la base de datos y los datos iniciales

Desde `version_1\backend`, con el entorno virtual activo:

```powershell
cd backend
alembic upgrade head              # crea las tablas (migraciones 0001 a 0009)
python -m scripts.seed            # carga el catálogo: proyecto Magna, tipologías y ambientes
python -m scripts.create_agent    # crea el primer agente (usa INITIAL_AGENT_* del .env)
python -m scripts.grant_role NOMBRE_DE_USUARIO admin    # da el rol de administrador
```

- `data/` se crea sola. Está **fuera de git**: la base `portal.db`, los planos, las imágenes generadas y el logo no viajan con el repositorio.
- El rol `admin` es el que puede editar proyectos y la marca desde la pantalla inicial.
- `scripts.seed` vuelve a cargar el catálogo y **descarta lo editado en pantalla**. Córrelo solo en una instalación nueva.

## 6. Generar las imágenes de los ambientes

La base nueva no trae imágenes. Con la clave de Gemini (o `IMAGE_PROVIDER=fake`) en el `.env`, entra como administrador a **Visualizar** y, en cada ambiente, pulsa «Preparar ambiente» junto al plano: marca su contorno y la cámara, completa la ficha (o pulsa «Proponer ficha con Claude» y revísala) y pulsa «Validar y generar imagen». La imagen se genera en segundo plano.

Para reintentar las imágenes que fallaron de los ambientes ya preparados:

```powershell
python -m scripts.generate_renders
```

Hay un tope diario de gasto (`IMAGE_DAILY_BUDGET_USD`, 5 por defecto): si lo alcanzas, el resto queda pendiente hasta el día siguiente o hasta que lo subas.

## 7. Arrancar el servidor

```powershell
uvicorn app.main:app --port 8000
```

Abre <http://localhost:8000>. Entra con el usuario del paso 5. Para desarrollo, agrega `--reload` (reinicia al cambiar código).

Para que otra computadora de la misma red lo vea: `uvicorn app.main:app --host 0.0.0.0 --port 8000`, abre el puerto 8000 en el firewall de Windows y pon en `PUBLIC_BASE_URL` y `CORS_ORIGINS` la dirección IP de esta máquina (por ejemplo `http://192.168.1.20:8000`).

## 8. Comprobar que quedó bien

```powershell
# En version_1\backend, con el entorno activo
ruff check . ; mypy app ; pytest
```

Luego, a mano:
1. `http://localhost:8000/api/v1/health` responde que está sano.
2. Inicias sesión y ves la pantalla **Proyectos**.
3. En **Planos** y **Visualizar** aparece Magna con sus tipologías.
4. En **Clientes → Registro** puedes registrar un cliente de prueba; se abre su vista en una pestaña nueva.

## 9. Llevar los datos de otra computadora

Si quieres conservar lo que ya tenías (clientes de prueba, imágenes, logo), copia la carpeta `version_1\data\` completa de la máquina anterior a la nueva **antes** del paso 5, y corre solo `alembic upgrade head`. No corras `scripts.seed`, porque reemplazaría el catálogo.

Ten en cuenta que los **clientes y lo publicado** aún viven en el navegador (`localStorage`), no en el servidor. No se copian con `data/` y los enlaces únicos solo abren en el navegador donde se crearon.

## 10. Problemas frecuentes

| Síntoma | Qué revisar |
|---|---|
| `python` no se reconoce | Reinstala Python marcando «Add to PATH», o usa `py -3.12` |
| El puerto 8000 está ocupado | Usa otro: `--port 8001` y actualiza `PUBLIC_BASE_URL` y `CORS_ORIGINS` |
| El servidor no arranca por la configuración | Falta el `.env` (va en `version_1\`), o hay un valor inválido; con `APP_ENV=production`, `APP_SECRET_KEY` debe ser propia y de 32 caracteres o más |
| No puedo iniciar sesión | Corre `python -m scripts.create_agent` de nuevo y revisa que la clave tenga 12 caracteres o más |
| No veo los botones de editar proyectos | El usuario no tiene el rol `admin` (paso 5) |
| Las imágenes salen «fallidas» | Falta `GEMINI_API_KEY`, la clave es inválida o se alcanzó el tope diario. Corrige el `.env`, reinicia y corre `python -m scripts.generate_renders` |
| Un cambio del frontend no se ve | El navegador guarda los scripts en caché: `Ctrl+F5` |
| `alembic` falla por una base antigua | Haz una copia de `data\portal.db` y vuelve a empezar desde una base vacía |

## Equivalentes para macOS y Linux

```bash
git clone https://github.com/roger1187/inmobiliario_proyecto.git && cd inmobiliario_proyecto
git checkout dev_roger
cd version_1/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cd .. && cp .env.example .env      # editar .env como en el paso 4
cd backend
alembic upgrade head
python -m scripts.seed
python -m scripts.create_agent
python -m scripts.grant_role NOMBRE_DE_USUARIO admin
uvicorn app.main:app --port 8000
```

`make install`, `make migrate`, `make run` y `make check` (en `backend/`) hacen lo mismo que los pasos 3, 5, 7 y 8.
