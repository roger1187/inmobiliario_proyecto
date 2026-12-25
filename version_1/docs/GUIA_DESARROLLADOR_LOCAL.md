# Guía para trabajar el portal en tu máquina (rama `dev_jonathan`)

Para quien recibe el proyecto, lo clona de GitHub y lo trabaja **en su computadora**, apoyándose en Claude Code. El portal (backend FastAPI + SQLite + frontend estático) queda corriendo en `http://localhost:8000`, con datos de demostración.

> **Alcance.** Esta guía es solo para desarrollo local. **No** da acceso al servidor de producción en Google Cloud ni a ninguna clave: eso lo gestiona el dueño del proyecto. Si necesitas desplegar en la nube, pídeselo a él.

## 1. Qué necesitas instalar

| Programa | Versión | Para qué |
|---|---|---|
| Python | **3.12 o superior** | Backend y scripts (en Windows, marca «Add to PATH») |
| Git | cualquiera reciente | Clonar el código |
| VS Code + extensión de Claude Code | la vigente | Trabajar con el prompt de la sección 5 |

No hace falta Node ni compilar: el frontend es estático y lo sirve el propio backend. Comprueba con `python --version` y `git --version`.

## 2. Clonar y arrancar (un comando)

```powershell
git clone -b dev_jonathan https://github.com/roger1187/inmobiliario_proyecto.git
cd inmobiliario_proyecto\version_1
.\iniciar.ps1          # en macOS o Linux: ./iniciar.sh
```

La primera vez tarda unos minutos. El script, que se puede repetir sin problema:

1. crea el entorno de Python e instala las dependencias;
2. crea el `.env` con una clave secreta propia y `IMAGE_PROVIDER=fake` (no pide claves de Google ni de Anthropic);
3. restaura la base y las imágenes de `version_1/demo/` y aplica las migraciones;
4. crea los usuarios `rcaceres` (administrador) y `arubio` con **claves aleatorias**, que muestra en pantalla y guarda en `version_1\data\credenciales-demo.txt`;
5. arranca el servidor en <http://localhost:8000>.

Si PowerShell bloquea el script: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentarlo.

## 3. Clientes de prueba (opcional)

La demostración no trae clientes. Para ver las pantallas de **Clientes** (Panorama, Prioridades, Ficha, Seguimiento) con datos, desde `version_1\backend` con el entorno activo (`.\.venv\Scripts\Activate.ps1`):

```powershell
python -m scripts.seed_demo_clients
```

Crea 10 clientes **inventados** (DNI 70000001 al 70000010) y escribe sus enlaces en `version_1\data\clientes-prueba.txt`. Es repetible; `--remove` los borra. **No registres personas reales** mientras no haya un servidor de producción.

## 4. Dónde está cada cosa

Lee primero, en este orden: `CLAUDE.md` (reglas del proyecto), `version_1/README.md` (qué hace cada pantalla y dónde tocar) y `version_1/docs/`:

| Documento | Para qué |
|---|---|
| `MODELO_DATOS_CLIENTES.md` | Tablas y decisiones del módulo de clientes |
| `PUNTAJE_CLIENTES.md` | Regla del puntaje de prioridad |
| `PENDIENTES_AUTOSUFICIENCIA.md` | Lo que falta para que el negocio sea autosuficiente |
| `PROMPT_CORRECCIONES.md` | Lista de errores y mejoras de una prueba manual (**requiere visto bueno del dueño antes de corregir**) |

- **Backend:** `version_1/backend/app/` en capas: rutas (`api/`) → servicios (`application/`) → repositorios (`infrastructure/`). La lógica de negocio no va en las rutas.
- **Frontend:** `version_1/frontend/`. Scripts clásicos sin módulos; el orden de carga está en `js/main.js`. Si un cambio no se ve, `Ctrl+F5`.
- **Mockup de la raíz del repositorio:** no se modifica.
- **Base de datos:** el esquema solo cambia con migraciones (Alembic, hoy hasta la `0016`). Nunca a mano.

## 5. Prompt para Claude Code

Abre la carpeta `inmobiliario_proyecto` en VS Code, abre el chat de Claude Code y pega esto:

```text
Eres mi ayudante de desarrollo en este proyecto (portal inmobiliario Magna, Dkasa). Responde siempre en español (Perú).

Antes de tocar nada:
1. Lee CLAUDE.md, version_1/README.md y version_1/docs/GUIA_DESARROLLADOR_LOCAL.md.
2. Comprueba que tengo Python 3.12 o superior y Git. No instales nada fuera de este proyecto sin avisarme.
3. Desde version_1, ayúdame a correr .\iniciar.ps1 (o ./iniciar.sh en macOS o Linux) y a abrir http://localhost:8000.
4. Verifica que http://localhost:8000/api/v1/health responda "ok".
5. Si quiero ver clientes, corre python -m scripts.seed_demo_clients desde version_1/backend con el entorno activo.
6. Explícame qué variables de version_1/.env debo llenar y cuáles no (sección 7 de la guía), sin leer mi .env. Yo escribo mis propias claves, solo en ese archivo.

Reglas:
- Trabaja solo dentro de version_1/. No modifiques el mockup de la raíz.
- No leas, muestres ni edites el archivo .env ni data/credenciales-demo.txt, y no imprimas claves en el chat. Si necesito una clave, dime en qué archivo está.
- No ejecutes python -m scripts.seed salvo que yo lo pida: reemplaza el catálogo y descarta lo editado en pantalla.
- No generes imágenes ni llames a Gemini o Anthropic: gasta crédito real. Para pruebas usa IMAGE_PROVIDER=fake.
- No hagas commit ni push sin que yo lo pida. No toques ramas que no sean la mía.
- No despliegues en Google Cloud ni te conectes a ningún servidor. Eso lo hace solo el dueño del proyecto.
- No registres datos de personas reales.
- Antes de dar un cambio por terminado: ruff, mypy y pytest pasan (desde version_1/backend), y probé el flujo afectado en escritorio y en celular (~375 px).

Cuando termines los pasos 1 al 6, dime qué quedó funcionando y qué falló.
```

## 6. Comprobar que quedó bien

Desde `version_1\backend`, con el entorno activo:

```powershell
ruff check . ; mypy app tests scripts ; pytest
```

`pytest` tarda **unos 25 minutos** la suite completa. Para ir más rápido mientras desarrollas: `pytest tests/test_frontend.py tests/test_js_catalog.py` (menos de un minuto).

A mano:
1. `http://localhost:8000/api/v1/health` responde que está sano.
2. Inicias sesión con una de las claves de `data\credenciales-demo.txt` y ves **Proyectos**.
3. En **Planos** y **Visualizar** aparece Magna con sus tipologías.
4. En **Clientes** ves las siete pestañas; con los clientes de prueba, Panorama muestra cifras.

## 7. Tu archivo `.env`: qué llenar y qué no

`iniciar.ps1` crea `version_1\.env` solo. Es **tu** archivo: vive únicamente en tu máquina y git lo ignora. La plantilla con todos los nombres, sin ninguna clave, es `version_1\.env.example` (está en el repositorio). Para trabajar en local **no necesitas llenar nada**.

| Variable | ¿La llenas? | Qué pasa si no |
|---|---|---|
| `APP_SECRET_KEY` | No: `iniciar.ps1` genera una propia | — |
| `IMAGE_PROVIDER` | Déjala en `fake` | Con `gemini` se gasta crédito real |
| `PUBLIC_BASE_URL`, `CORS_ORIGINS` | Solo si abres el portal desde otra máquina (por ejemplo el celular): pon la IP de tu PC | Los enlaces de clientes salen con `localhost` |
| `GEMINI_API_KEY` | **Tuya, solo si quieres generar imágenes de verdad** (<https://aistudio.google.com/apikey>) | Las imágenes salen de relleno (`fake`) |
| `ANTHROPIC_API_KEY` | **Tuya, solo si quieres que Claude proponga fichas y nombres** (<https://platform.claude.com>, Settings → API Keys, API prepago) | Los nombres salen de las primeras palabras del pedido y la ficha se escribe a mano |
| `SMTP_*` / `EMAIL_*` | No | Los avisos por correo no salen; en local se muestran en la consola |
| `INITIAL_AGENT_*` | No: el script crea `rcaceres` y `arubio` con claves aleatorias | — |

Reglas:
- Las claves de Google y de Anthropic son **personales y de pago**. Usa las tuyas; no pidas ni compartas las de otra persona.
- Se escriben **solo en `version_1\.env`**, nunca en el chat de Claude Code, en un commit ni en la documentación.
- Para generar imágenes de verdad: pon tu `GEMINI_API_KEY`, cambia `IMAGE_PROVIDER=gemini` y reinicia el servidor. Cada imagen cuesta; el tope diario es `IMAGE_DAILY_BUDGET_USD` (5 por defecto).
- Los nombres de los modelos (`GEMINI_IMAGE_MODEL`, `ANTHROPIC_MODEL`…) cambian con frecuencia: verifícalos en la documentación oficial antes de modificarlos.

## 8. Problemas frecuentes

| Síntoma | Qué revisar |
|---|---|
| `python` no se reconoce | Reinstala Python marcando «Add to PATH», o usa `py -3.12` |
| El puerto 8000 está ocupado | Cierra el otro servidor, o arranca con `--port 8001` |
| No puedo iniciar sesión | Las claves están en `version_1\data\credenciales-demo.txt` (se generan al azar en cada instalación) |
| Un cambio del frontend no se ve | `Ctrl+F5` |
| Clientes sale vacío | Corre `python -m scripts.seed_demo_clients` (sección 3) |
| `alembic` falla | Copia `data\portal.db` aparte y vuelve a correr `.\iniciar.ps1` desde cero |

## 9. Reglas del equipo

- **Código en inglés; documentación, comentarios y textos de pantalla en español (Perú).**
- Rutas → servicios → repositorios. Sin código muerto ni duplicado; funciones cortas; constantes en lugar de números o textos «mágicos».
- Nada de claves, `.env`, bases de datos ni datos personales en git. El repositorio es **público**.
- Trabaja en tu rama. Para llevar tus cambios a otra, abre un pull request y que lo revise el dueño.
