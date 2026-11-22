# Prompt para Claude Code: llevar el portal a producción

**Cómo usarlo:** abre la carpeta del proyecto en VS Code, inicia Claude Code, copia **todo lo que está debajo de la línea "COPIAR DESDE AQUÍ"** y pégalo. Todo el desarrollo nuevo se hace en `version_1/` (el mockup no se toca). Tu `.env` irá en `version_1/.env`, copiado de `.env.example`. Claude Code debería ir por hitos, ejecutando y verificando cada uno.

Las dudas abiertas están al final, con una decisión por defecto para que no se bloquee.

---

# COPIAR DESDE AQUÍ

## Rol y contexto

Eres un ingeniero de software senior. Vas a llevar a producción un prototipo web existente: un **portal inmobiliario con visualización de ambientes** para la inmobiliaria Dkasa (proyecto Magna).

**Antes de escribir código, lee:** `README.md` (qué hace el producto, reglas de negocio, estado actual y la arquitectura objetivo) y `CLAUDE.md` (reglas del proyecto), y recorre `index.html`, `js/*.js` y `css/*.css`. El prototipo actual es un frontend estático (JavaScript clásico, sin módulos ni compilación) **sin servidor**: los clientes y sus favoritas viven en `localStorage`, las imágenes de los ambientes son ilustraciones SVG y el asistente del agente es un conjunto de reglas por palabras clave.

## Objetivo

Construir **backend + base de datos SQLite + integración con la API de Claude + generación de imágenes + correo**, y conectar el frontend existente a ese backend, **sin cambiar el diseño ni el comportamiento que el usuario ya ve**. El resultado debe ser **ordenado, escalable, documentado, probado y ejecutable** con comandos simples.

## Regla de carpetas: todo lo nuevo va en `version_1/`
- **Todo el desarrollo nuevo** (backend, frontend migrado, migraciones, pruebas, scripts, datos, `.env.example`, ADRs y README propios) se crea **dentro de `version_1/`**, en la raíz del proyecto.
- **La versión mockup actual se conserva intacta** en la raíz (`index.html`, `js/`, `css/`, `assets/`, `README.md`, `CLAUDE.md`, `docs/PROMPT_PRODUCCION.md`). **No la muevas, no la borres y no la modifiques**: es la referencia de comportamiento y sigue sirviéndose con `python -m http.server 5173`.
- Para crear el frontend de `version_1/frontend/`, **copia** los estáticos del mockup (no los muevas) y migra la copia.
- `version_1/` es autónoma: tiene su propio `.env` (nunca versionado), su `data/` y su `README.md`. El `.gitignore` de la raíz ya cubre `.env`, `data/`, `.venv/` y cachés en cualquier subcarpeta.
- Toda ruta de este documento escrita como `backend/…`, `frontend/…`, `data/…` o `docs/adr/…` se entiende **relativa a `version_1/`**.

## Qué NO es el trabajo (límites)
- No toques la carpeta del mockup (ver regla de carpetas).
- No rediseñes la interfaz: se mantiene la misma apariencia y los mismos flujos.
- No agregues funciones que no estén aquí. Si crees que falta algo, pregunta.
- No uses ni guardes **datos personales reales**; todo con datos de prueba.
- No subas claves a git. Nunca escribas una clave real en un archivo versionado ni en el frontend.

## Aclaración técnica importante: Claude NO genera imágenes
La API de Claude recibe texto e imágenes y **devuelve texto**. No crea imágenes. Por eso el flujo es:

1. **Claude interpreta** el pedido del agente (y, opcionalmente, mira el plano del ambiente) y lo convierte en una **ficha estructurada** (JSON validado).
2. **Claude redacta** la descripción detallada que se envía al generador de imágenes.
3. **Google Gemini** (modelo de generación de imágenes, detrás de la interfaz `ImageGenerator`) **crea** el render.
4. **Claude revisa** el render (visión) y puntúa si respeta lo pedido. Opcional, activable por configuración.

Consulta la **documentación oficial vigente** de cada API antes de usarla (nombres de modelos, parámetros y límites cambian); no uses nombres de memoria sin verificar.

---

## Decisiones de arquitectura (ya tomadas)

- **Backend:** Python 3.12 + **FastAPI** + **SQLAlchemy 2.0** (estilo tipado) + **Alembic** (migraciones) + **pydantic-settings** (configuración desde `.env`).
- **Base de datos:** **SQLite** en `data/portal.db`, con `PRAGMA foreign_keys=ON` y modo WAL. Todo el acceso por SQLAlchemy para poder pasar a PostgreSQL cambiando solo `DATABASE_URL`.
- **Un solo proceso:** el servidor FastAPI expone la API en `/api/v1` y además sirve el frontend (archivos estáticos) en `/`.
- **Frontend:** se mantiene en JavaScript **sin compilación**, pero se migra a **módulos ES** (`<script type="module">`), con JSDoc.
- **Capas (dependencias hacia adentro):** `api` (rutas) → `application` (servicios con la regla de negocio) → `domain` (entidades, enumeraciones, errores) ← `infrastructure` (repositorios SQLite, adaptadores de Claude, imágenes, correo y archivos). El dominio no importa nada de infraestructura.
- **Adaptadores detrás de interfaces (`Protocol`):** `ClaudeClient`, `ImageGenerator`, `EmailSender`, `FileStorage`. Cada uno con una implementación **falsa** para desarrollo y pruebas, y la real configurable por `.env`.

### Estructura objetivo de carpetas

```
proyecto_inmobiliario/
├── (mockup actual: index.html, js/, css/, assets/, README.md, CLAUDE.md, docs/ — NO se toca)
└── version_1/
├── backend/
│   ├── app/
│   │   ├── main.py                    # crea la aplicación FastAPI y monta rutas y estáticos
│   │   ├── config.py                  # Settings (lee .env). Único lugar que lee variables de entorno
│   │   ├── core/                      # logging, seguridad (hash, sesión), dependencias comunes
│   │   ├── api/v1/                    # routers: public.py, agent.py, auth.py, health.py
│   │   │   └── schemas/               # modelos de entrada/salida (pydantic)
│   │   ├── domain/                    # entidades, enumeraciones (EventType, RoomKind…), errores propios
│   │   ├── application/               # servicios: ClientService, CatalogService, PublicationService,
│   │   │                              #   IdeaService, AssistantService, RenderService, FollowUpService
│   │   └── infrastructure/
│   │       ├── db/                    # engine, modelos ORM, repositorios (uno por agregado)
│   │       ├── ai/                    # claude_client.py (+ fake), image/ (base.py, fake.py, gemini.py)
│   │       ├── email/                 # base.py, console.py, smtp.py
│   │       └── storage/               # almacenamiento de renders en disco
│   ├── alembic/                       # migraciones versionadas
│   ├── tests/                         # unit/, integration/, e2e/
│   ├── scripts/                       # seed.py, create_agent.py, backup_db.py
│   ├── pyproject.toml                 # dependencias y configuración de ruff, mypy, pytest
│   └── README.md                      # cómo correr, probar y migrar el backend
├── frontend/                          # index.html, css/, js/ (módulos), assets/  (COPIADOS del mockup y migrados)
├── data/                              # (ignorado por git) portal.db y renders/
├── docs/                              # adr/ (decisiones), api.md si hace falta
├── .env.example                       # copia del de la raíz, adaptada a version_1
└── README.md                          # cómo correr version_1 (el README de la raíz describe el mockup)
```

Frontend objetivo (módulos ES, sin compilar):

```
frontend/js/
├── main.js                  # arranque: carga el catálogo y monta las pantallas
├── api/                     # ApiClient (fetch), y un archivo por grupo de endpoints
├── domain/                  # constantes y modelos (tipos JSDoc)
├── features/
│   ├── agent/               # panel del agente (planos, visualizar, publicar)
│   ├── clients/             # panel de clientes del agente
│   ├── customer/            # versión del cliente (portada, explorador, registro, favoritas)
│   └── publication/         # borrador, flags de publicación, publicar
├── ui/                      # diálogos, avisos, helpers de DOM, ilustraciones SVG
└── config.js                # constantes del frontend (sin secretos)
```

---

## Modelo de datos (SQLite) — fuente de verdad

Puedes ajustar nombres de columnas siguiendo las reglas de estilo, pero **conserva estas entidades, relaciones y restricciones**. Todas las tablas con `id`, `created_at` y, cuando aplique, `updated_at`. Usa enumeraciones (CHECK) para estados y tipos.

**Catálogo** (reemplaza a `js/data.js`; se carga con `scripts/seed.py` con **exactamente los mismos datos** que hoy tiene `data.js`)
- `projects(slug UNIQUE, name, address, status, floors, from_area, from_price_pen, sales_hours, financing, amenities_json, public_url)`
- `typologies(project_id FK, code, name, area, bedrooms, bathrooms, area_note NULL)` — `UNIQUE(project_id, code)`
- `typology_plans(typology_id FK, level, label, image_path, crop_x, crop_y, crop_w, crop_h)`
- `rooms(typology_id FK, code, name, kind NULL, level NULL, width, length, area, default_use NULL, sort_order)` — `UNIQUE(typology_id, code)`. `kind` ∈ `social, cocina, principal, secundario, bano, terraza, estar`; sin `kind` el ambiente solo se lista.
- `palettes(code UNIQUE, name, description, colors_json, sort_order)` — 7 paletas: `estandar, magna, dkasa, calida, fresca, suave, contraste`
- `room_uses(kind, code, name, description, scene, sort_order)` — usos por tipo de ambiente (el primero de cada `kind` es el estándar)

**Contenido del agente**
- `room_drafts(typology_id FK, room_id FK, use_code, palette_code, updated_by FK agents)` — `UNIQUE(room_id)`: un borrador compartido por ambiente.
- `ideas(typology_id FK, name, prompt, scope, created_by FK agents)` y `idea_rooms(idea_id FK, room_id FK, use_code, palette_code)`.
- `publish_flags(room_id FK, option_key, published BOOL)` — solo se guardan las desmarcadas (por defecto todo se publica). `option_key` = `p:<paleta>` o `idea:<id>`.
- `publications(typology_id FK, version, snapshot_json, published_by FK agents, published_at)` — `UNIQUE(typology_id, version)`. **Es la versión que ve el cliente** (la última). Formato del snapshot: ver "Snapshot" más abajo.
- `availability(typology_id PK/FK, available BOOL, updated_by, updated_at)` — por defecto disponible.

**Imágenes**
- `renders(room_id FK, use_code, palette_code, idea_id FK NULL, request_hash UNIQUE, prompt_text, status, image_path NULL, provider, model, cost_usd, quality_score NULL, error NULL, finished_at NULL)` — `status` ∈ `pending, running, done, failed`. `request_hash` = hash del pedido normalizado (sirve para **reutilizar** renders ya generados).

**Clientes**
- `clients(token UNIQUE, dni UNIQUE, first_name, last_name, email, phone, consent BOOL, consent_version, consent_at, origin, last_activity_at)` — `origin` ∈ `web, agent, example`. El `token` es aleatorio de **14 caracteres** (letras minúsculas y dígitos), generado con una fuente criptográficamente segura.
- `client_favorites(client_id FK, typology_id FK, room_id FK, option_key)` — `UNIQUE(client_id, room_id)`.
- `client_typology_interest(client_id FK, typology_id FK)` — `UNIQUE(client_id, typology_id)`.
- `client_events(client_id FK, type, typology_id NULL, room_id NULL, palette_code NULL, payload_json NULL)` — `type` ∈ `registered, reentry_attempt, visited, typology_viewed, favorite_set, favorite_removed, interest_set, interest_removed, link_sent`.

**Operación**
- `agents(username UNIQUE, password_hash, display_name, role, active, last_login_at)` — `role` ∈ `admin, agent`.
- `outbox(kind, to_email, subject, body, status, attempts, last_error NULL, sent_at NULL)` — cola de correos.
- `audit_log(actor_type, actor_id, action, entity, entity_id, detail_json)` — quién cambió qué (publicar, eliminar cliente, cambiar disponibilidad).

Índices: `clients(dni)`, `clients(token)`, `client_events(client_id, created_at)`, `renders(request_hash)`, `publications(typology_id, version)`.

### Snapshot publicado (contrato con el frontend)
Se mantiene **idéntico** al que ya consume el frontend:

```json
{ "typology": "flat-3d", "name": "Flat 3 dormitorios", "area": 67.47, "bedrooms": 3, "bathrooms": 2,
  "rooms": [ { "id": "social", "name": "Sala-comedor", "level": null, "w": 3.4, "l": 5.7, "area": 19,
               "options": [ { "key": "p:calida", "label": "Cálida", "name": "", "use": "Sala",
                              "paletteName": "Cálida", "scene": "sala", "palette": { "wall": "#…", "floor": "#…", "main": "#…", "accent": "#…", "wood": "#…", "textile": "#…", "soft": "#…" },
                              "variant": 0, "renderUrl": null } ] } ],
  "version": 3, "publishedAt": "2026-11-22T14:05:00Z", "publishedBy": "rcaceres" }
```
Nuevo campo opcional `renderUrl`: si hay un render generado para esa opción, el frontend lo muestra; si no, usa la ilustración SVG.

---

## Reglas de negocio (el backend las hace cumplir)

1. **Una sola opción publicada por paleta y ambiente.** Si dos opciones del mismo ambiente comparten paleta, gana la idea más reciente; si no hay ideas, la opción base.
2. **Por defecto se publica todo.** Solo se guardan las opciones desmarcadas.
3. **El cliente solo ve lo publicado** (la última versión). Si no hay nada publicado, ve el catálogo estándar: una opción por paleta con el uso por defecto de cada ambiente.
4. **Publicar** crea una nueva versión (`version + 1`) con el snapshot completo, y registra en `audit_log`.
5. **Registro de cliente:** DNI de exactamente 8 dígitos; nombre y apellido de al menos 2 caracteres; correo válido; celular de 9 a 15 dígitos; autorización obligatoria (se guarda la versión del texto y la fecha).
6. **DNI repetido en el registro público:** responde con un error genérico (`409`) **sin devolver ningún dato ni el enlace** de la persona existente, y registra el evento `reentry_attempt` en ese cliente.
7. **Autocompletado por DNI:** existe **solo** en el endpoint del agente (con sesión). Nunca en endpoints públicos.
8. **Enlace único:** `PUBLIC_BASE_URL + "#cliente-c-" + token`. El frontend lee el código, llama a la API con él y entra como ese cliente. Un código inexistente da `404` genérico.
9. **Actividad:** cada acción del cliente (visitar, ver una tipología, marcar o quitar favorita o interés) crea un evento. Si la acción la hace un agente en vista previa, **no** se registra.
10. **Disponibilidad:** la define el agente por tipología. El mensaje de seguimiento solo ofrece lo disponible; si lo que le gustó está agotado, propone otras opciones.
11. **Cada cliente solo puede ver y modificar su propia información** (a través de su token). Los agentes con sesión ven a todos.
12. **Eliminar un cliente** borra también sus favoritas, intereses y eventos (y deja constancia en `audit_log`).

---

## API v1 (contrato)

Prefijo `/api/v1`. Entradas/salidas con modelos pydantic, errores con un formato único `{ "error": { "code": "...", "message": "..." } }`, paginación en listas, y OpenAPI documentado en `/docs`.

**Salud:** `GET /health` (versión, base de datos accesible).

**Público**
- `GET /catalog` → proyecto, tipologías con ambientes y planos, paletas, usos (misma forma que hoy tienen `PROJECT`, `TYPOLOGIES`, `PALETTES` y `USES` en `data.js`).
- `GET /public/typologies/{code}/options` → snapshot publicado o catálogo estándar (campo `source`: `published | standard`).
- `POST /public/clients` → registro. Devuelve `{ token, link }`. Límite de intentos por IP.
- `GET /public/me` (cabecera `X-Client-Token`) → datos del cliente, favoritas e intereses.
- `PUT /public/me/favorites/{typology}/{room}` y `DELETE …` ; `PUT/DELETE /public/me/interests/{typology}`.
- `POST /public/me/events` → `visited` y `typology_viewed`.

**Autenticación:** `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` (sesión por cookie `HttpOnly`, `SameSite=Lax`).

**Agente (requiere sesión)**
- Clientes: `GET /agent/clients` (búsqueda y paginación), `GET /agent/clients/{id}`, `GET /agent/clients/lookup?dni=`, `POST /agent/clients`, `PATCH /agent/clients/{id}`, `DELETE /agent/clients/{id}`, `GET /agent/clients/insights` (paletas más elegidas, tipologías con más interés, paleta preferida por tipo de ambiente, KPI), `POST /agent/clients/{id}/send-link` (encola correo).
- Disponibilidad: `GET /agent/availability`, `PUT /agent/availability/{typology}`.
- Borrador: `GET/PUT /agent/typologies/{code}/draft`.
- Ideas (asistente): `POST /agent/typologies/{code}/ideas` (recibe el texto y el alcance, usa Claude), `DELETE /agent/ideas/{id}`.
- Publicación: `GET/PUT /agent/typologies/{code}/publish-flags`, `POST /agent/typologies/{code}/publish`, `GET /agent/typologies/{code}/publications`.
- Imágenes: `POST /agent/renders` (encola), `GET /agent/renders/{id}`, `GET /agent/renders?room=`.

---

## Integración con Claude (adaptador `ClaudeClient`)

- Usa el **SDK oficial de Anthropic para Python**. Modelo y límites desde `.env` (`ANTHROPIC_MODEL`, `ANTHROPIC_MAX_TOKENS`). Verifica en la documentación oficial el nombre de modelo vigente.
- **Interpretación:** entrada = texto del agente + ambiente(s) afectado(s) con medidas, usos y paletas disponibles + (opcional) imagen del plano. Salida = **JSON validado con un esquema** (uso por ambiente, paleta, muebles clave, estilo, notas). Usa salida estructurada o uso de herramientas; **valida con pydantic** y reintenta una vez si es inválida.
- **Redacción del prompt de imagen:** a partir de la ficha + medidas + descripción de aberturas. Prompt siempre en un archivo de plantilla versionado (`backend/app/application/prompts/`), no en cadenas sueltas.
- **Revisión (opcional, `CLAUDE_REVIEW_ENABLED`):** envía el render y la ficha; devuelve puntaje 0–100 y observaciones; se guarda en `renders.quality_score`.
- **Sin `ANTHROPIC_API_KEY`:** `AssistantService` usa el **asistente por reglas actual** (portado de `js/assistant.js` al backend) como respaldo, y lo indica en la respuesta (`engine: "rules" | "claude"`).
- Timeouts, reintentos con espera creciente, y errores traducidos a errores de dominio (`AssistantUnavailable`).

## Generación de imágenes (adaptador `ImageGenerator`)

- Interfaz: `generate(request: ImageRequest) -> ImageResult` (bytes + proveedor + modelo + costo estimado).
- Implementa **`FakeImageGenerator`** (devuelve una imagen de relleno determinista) para desarrollo y pruebas, y **`GeminiImageGenerator`** con el SDK oficial de Google (`google-genai`). `IMAGE_PROVIDER` (`gemini` | `fake`) decide cuál se usa; si es `gemini` y falta `GEMINI_API_KEY`, el arranque falla con un mensaje claro que diga qué variable falta.
- **Configuración de Gemini (solo desde `.env`, leída en `config.py`):** `GEMINI_API_KEY`, `GEMINI_IMAGE_MODEL`, `IMAGE_COST_PER_IMAGE_USD` e `IMAGE_DAILY_BUDGET_USD`. **No escribas un nombre de modelo "de memoria":** los nombres de los modelos de imágenes de Gemini cambian con frecuencia. Al arrancar con `gemini`, consulta la lista de modelos que ofrece la API a esa clave, **verifica que `GEMINI_IMAGE_MODEL` exista y soporte generación de imágenes**, y si no, falla indicando las opciones disponibles. Consulta la documentación oficial vigente (<https://ai.google.dev/gemini-api/docs/image-generation>) para la forma exacta de la llamada, la entrada de imágenes de referencia y la salida.
- **Entrada y salida:** el adaptador envía el texto (la descripción redactada por Claude) y, cuando exista, una **imagen de referencia** del ambiente (plano recortado o render base) para respetar mejor la distribución; recibe los bytes de la imagen y los entrega a `FileStorage`. Controla los casos en que la respuesta no trae imagen (bloqueo por seguridad, límite de cuota, tiempo agotado) con errores de dominio claros y reintentos con espera creciente.
- **Costo:** Gemini no devuelve un costo exacto por imagen en la respuesta; usa `IMAGE_COST_PER_IMAGE_USD` como estimación para `renders.cost_usd` y para el tope diario, y deja en `backend/README.md` cómo ajustarlo con la tarifa vigente.
- **Hito de calidad primero (spike):** antes de construir el resto, prueba Gemini con 5–6 ambientes de Magna a partir de lo que haya (plano recortado, medidas, imagen de referencia) y documenta en `docs/adr/` el modelo elegido, el método (por ejemplo, con o sin imagen de referencia) y la calidad lograda. Es sabido que generar desde un plano tiende a inventar proporciones y ventanas.
- **Cola de trabajos** en la base (`renders.status`), con un trabajador en segundo plano dentro del mismo proceso; diseñado para cambiarlo por una herramienta de colas después.
- **Control de costo:** reutiliza renders por `request_hash`; respeta `IMAGE_DAILY_BUDGET_USD` (si se supera, no genera y responde con un error claro); guarda `cost_usd` por render.
- Los archivos se guardan con la interfaz `FileStorage` (hoy disco en `RENDERS_DIR`; mañana la nube).
- El frontend muestra la ilustración SVG mientras el render no esté listo.

## Correo (adaptador `EmailSender`)
- `ConsoleEmailSender` (imprime y guarda el mensaje; es el predeterminado) y `SmtpEmailSender` (configurado por `SMTP_*`). `outbox` con reintentos.
- Plantilla del correo con el enlace único del cliente.

---

## Seguridad y privacidad (obligatorio)
- Claves de agentes con **hash** (argon2 o bcrypt). **Prohibido** conservar `123456`: el primer agente sale de `INITIAL_AGENT_USERNAME` / `INITIAL_AGENT_PASSWORD`; si faltan, el script `create_agent.py` los pide por consola.
- Sesión por cookie segura; en producción `Secure=true`. `APP_SECRET_KEY` larga y aleatoria.
- **Límite de intentos** (rate limit) en registro y login. Mensajes de error que no revelen si un DNI existe.
- Validar y escapar **toda** entrada; no construir SQL con texto del usuario (solo SQLAlchemy con parámetros).
- No registrar en logs DNI, correos ni celulares completos (enmascararlos).
- CORS restringido a los orígenes de `CORS_ORIGINS`.
- Ninguna clave en el frontend ni en el repositorio. Cabeceras de seguridad básicas.
- Texto de autorización versionado (`consent_version`); poder eliminar a un cliente.

---

## Estándares de código (clean code) — cumple TODO esto

1. **Programa solo lo necesario.** Sin código muerto, sin duplicación, sin "por si acaso". Si algo se repite, se extrae.
2. **Una responsabilidad por clase y función.** Nombres que explican qué hacen. Funciones cortas (idealmente < 30 líneas) y con pocos parámetros.
3. **Sin "números o textos mágicos":** constantes y `Enum` (`EventType`, `RoomKind`, `RenderStatus`, `AgentRole`).
4. **Capas estrictas** (ver arquitectura). Las rutas no tienen lógica de negocio; los servicios no conocen FastAPI ni SQL; el dominio no importa infraestructura. Inyección de dependencias por constructor.
5. **Clases bien ordenadas y documentadas.** Orden dentro de una clase: constantes → constructor → métodos públicos → métodos privados. Cada clase, función pública y módulo con **docstring en español** (estilo Google): qué hace, parámetros, qué devuelve, errores que puede lanzar.
6. **Tipos explícitos** en todo el backend (`mypy` sin errores) y **JSDoc** en el frontend.
7. **Errores:** excepciones propias del dominio (`ClientAlreadyRegistered`, `InvalidDni`, `DailyBudgetExceeded`…), traducidas a respuestas HTTP en un único lugar. Nada de `except:` vacíos ni silenciar errores.
8. **Configuración:** solo `config.py` lee el entorno; el resto recibe la configuración inyectada.
9. **Idioma:** **identificadores de código en inglés** (clases, funciones, variables, tablas); **documentación, comentarios, mensajes al usuario y textos de interfaz en español**. (Ver dudas: si se prefiere todo en español, cámbialo y sé consistente.)
10. **Herramientas obligatorias:** `ruff` (formato y análisis), `mypy`, `pytest` con cobertura, y `pre-commit` que los ejecute. Deben pasar antes de dar un hito por terminado.
11. **Migraciones:** todo cambio de esquema por Alembic, con `upgrade` y `downgrade`. Nunca editar la base a mano.
12. **Logging estructurado** (nivel configurable por entorno) con un identificador por petición.
13. **Sin dependencias innecesarias:** justifica cada paquete nuevo en una línea en `backend/README.md`.
14. **Documentación viva:** actualiza `README.md` y `backend/README.md` en cada hito; decisiones importantes en `docs/adr/NNNN-titulo.md` (contexto, decisión, consecuencias). Crea la nota **ADR** de cada decisión de esta lista.

Ejemplo del estilo esperado (resumido):

```python
class PublicationService:
    """Publica el contenido de una tipología para que lo vea el cliente.

    Aplica la regla "una sola opción publicada por paleta y ambiente" y guarda cada
    publicación como una versión nueva e inmutable.
    """

    def __init__(self, publications: PublicationRepository, drafts: DraftRepository, audit: AuditLog) -> None:
        self._publications = publications
        self._drafts = drafts
        self._audit = audit

    def publish(self, typology_code: str, agent_id: int) -> Publication:
        """Crea una nueva versión publicada de la tipología.

        Args:
            typology_code: código de la tipología (por ejemplo, ``"flat-3d"``).
            agent_id: agente que publica.

        Returns:
            La publicación creada, con su número de versión.

        Raises:
            NothingToPublish: si ningún ambiente tiene opciones publicadas.
        """
```

---

## Frontend: cómo conectarlo

- Reemplaza `js/data.js` por la **carga del catálogo** desde `GET /catalog` al arrancar (`main.js` espera el catálogo antes de dibujar). Los objetos `PROJECT`, `TYPOLOGIES`, `USES` y `PALETTES` conservan **exactamente la misma forma** que hoy, para no romper el resto.
- Sustituye los **tres puntos de reemplazo** por adaptadores que llaman a la API, manteniendo las mismas operaciones: `Clients` (`js/clientes.js`), `PubStore` (`js/publicacion.js`) y `generarOpcion` (`js/assistant.js`). Las llamadas pasan a ser **asíncronas**: agrega estados de carga y de error visibles (sin pantallas en blanco) y deshabilita botones mientras se guarda.
- El token del cliente se guarda en `localStorage` (`portal-magna-token`) y se envía en la cabecera `X-Client-Token`. Con `#cliente-c-<token>` se entra como ese cliente.
- Los avisos de "modo de prueba" desaparecen cuando `Clients.mode` pasa a `"server"`.
- El login real reemplaza al de demostración (`USERS` en `js/app.js`): elimínalo.
- Migra los archivos a **módulos ES** y organízalos como en la estructura objetivo, **sin cambiar el aspecto ni los flujos**. Hazlo de forma incremental, dejando la aplicación funcionando en cada paso.
- Mantén las restricciones actuales: rutas con hash plano, diálogos nativos `<dialog>` con limpieza explícita al cerrar (no depender del evento `close`), `#reg` y el aviso fuera de los contenedores ocultos.

---

## Plan de trabajo por hitos

Trabaja **un hito a la vez**. Al terminar cada uno: ejecuta migraciones, carga de datos, pruebas y el servidor; **verifica con peticiones reales** (y abriendo la app); resume qué ejecutaste y el resultado; haz un commit con mensaje claro. **No pases al siguiente si algo falla.**

**H0 — Preparación (sin cambiar comportamiento)**
Crea la carpeta `version_1/` y, dentro, la estructura `backend/` y `frontend/` (**copia** los estáticos del mockup; el mockup queda intacto). Inicializa git en la raíz si aún no existe (`.gitignore` ya existe), copia `.env.example` a `version_1/.env.example`, y crea `pyproject.toml`, `ruff`, `mypy`, `pytest`, `pre-commit`, `Makefile`/scripts equivalentes en PowerShell y bash, y `backend/README.md`. El portal debe verse y funcionar **igual que antes** (servido por FastAPI).
*Aceptación:* `ruff`, `mypy` y `pytest` pasan; la app abre en `http://localhost:8000` y recorre sus pantallas sin errores.

**H1 — Base de datos y catálogo**
Modelos ORM, Alembic, `PRAGMA`s, `scripts/seed.py` con los datos de `data.js`, `GET /catalog` y `/health`. El frontend carga el catálogo desde la API.
*Aceptación:* migración desde cero + seed funcionan; el catálogo de la API es **igual** al de `data.js` (prueba automática que lo compare); las pantallas se ven iguales.

**H2 — Agentes y clientes**
Login real de agentes (hash + sesión), registro público de clientes, enlace único, favoritas, intereses, eventos, panel de clientes del agente (lista, detalle, búsqueda, insights, lookup por DNI, eliminar). Frontend conectado.
*Aceptación:* todas las reglas 5–12 con pruebas automáticas; **un enlace único abre en otro navegador** y carga las favoritas; un DNI repetido en el formulario público no revela nada.

**H3 — Publicación y disponibilidad**
Borradores, `publish_flags`, `publications` versionadas, disponibilidad, `audit_log`. El cliente ve lo **realmente publicado**, incluso sin cuenta de ninguna plataforma.
*Aceptación:* reglas 1–4 y 10 con pruebas; publicar desde el panel del agente y verlo en una ventana privada.

**H4 — Asistente con Claude**
`ClaudeClient` + `AssistantService` + plantillas de prompt, con el respaldo por reglas.
*Aceptación:* con `ANTHROPIC_API_KEY` real, un pedido como "opción para una familia con un bebé" devuelve una ficha válida; **sin clave** funciona con el respaldo; pruebas con `ClaudeClient` falso.

**H5 — Imágenes**
Spike de calidad con Gemini (con ADR), `ImageGenerator` (falso + `GeminiImageGenerator`), cola, `FileStorage`, reutilización por hash, tope diario, `renderUrl` en el snapshot, y revisión opcional con Claude.
*Aceptación:* se genera y se muestra un render; el mismo pedido no se vuelve a generar; superar el tope devuelve un error claro; el frontend usa la ilustración mientras tanto.

**H6 — Correo y seguimiento**
`outbox`, `EmailSender` (consola + SMTP), `POST /agent/clients/{id}/send-link`, evento `link_sent`.
*Aceptación:* enviar el enlace desde el panel deja el correo en la salida de consola (y por SMTP si está configurado).

**H7 — Endurecimiento**
Rate limit, cabeceras, logs sin datos personales, script de respaldo de la base, revisión de `.env`, pruebas de extremo a extremo de los flujos del README, documentación final (README, `backend/README.md`, ADRs). Opcional: `Dockerfile` y CI.
*Aceptación:* todos los flujos de la sección "Cómo funciona" del README pasan de punta a punta; cobertura razonable de servicios y reglas; sin secretos en el repositorio.

---

## Ejecuta de verdad (no solo escribas código)

Eres responsable de **correrlo**. En cada hito:
1. Crea y activa el entorno virtual, instala dependencias, copia `.env.example` a `.env` si no existe y avisa qué variables faltan.
2. Aplica migraciones, carga los datos de ejemplo, ejecuta las pruebas.
3. Arranca el servidor y comprueba los endpoints y las pantallas.
4. Informa el resultado real: qué pasó, qué falló y qué quedó pendiente. Si algo no pudo ejecutarse (por ejemplo, falta una clave), dilo claramente.

Comandos de referencia (Windows PowerShell):

```powershell
cd version_1\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy ..\.env.example ..\.env        # completar las claves reales en version_1\.env
alembic upgrade head
python -m scripts.seed
python -m scripts.create_agent       # crea el primer agente
uvicorn app.main:app --reload --port 8000
pytest
```

## Reglas de trabajo
- Pregunta antes de tomar decisiones que cambien el alcance; si no hay respuesta, usa la **decisión por defecto** de las dudas y déjala escrita en un ADR.
- No inventes textos legales, precios, medidas ni disponibilidad.
- No uses datos personales reales. Los datos de prueba son ficticios.
- Commits pequeños, mensajes que expliquen el porqué.
- Si encuentras un error o una contradicción en este prompt o en el README, repórtalo antes de seguir.

## Dudas abiertas (con decisión por defecto)

| # | Duda | Decisión por defecto |
|---|---|---|
| 1 | ¿Backend en Python/FastAPI o en Node/TypeScript? | Python + FastAPI (Python ya está instalado; no hace falta instalar Node) |
| 2 | Proveedor de generación de imágenes (Claude no genera imágenes) | **Google Gemini** (decidido). Generador falso para desarrollo; el modelo exacto se confirma contra la API y se documenta en un ADR tras el spike de calidad |
| 8 | ¿Usar también Gemini para interpretar pedidos y revisar renders (una sola clave) o mantener Claude? | Claude para interpretar y revisar; sin `ANTHROPIC_API_KEY`, el respaldo por reglas. La interfaz `ClaudeClient` permite cambiarlo después |
| 3 | ¿Identificadores en inglés o en español? | Código en inglés; documentación y textos de interfaz en español |
| 4 | ¿La demo en claude.ai se mantiene tras pasar a producción? | Se conserva como demo aparte; el producto vive en el servidor propio |
| 5 | ¿Dónde se aloja en producción? ¿SQLite alcanza? | SQLite para desarrollo y un piloto pequeño; el diseño queda listo para PostgreSQL |
| 6 | ¿Qué cuenta o servicio de correo se usará? | Correo por consola en desarrollo; SMTP configurable por `.env` |
| 7 | Texto de autorización de datos y política de privacidad | Texto genérico versionado; debe validarlo el área legal de Dkasa antes de usar datos reales |

# FIN DEL PROMPT
