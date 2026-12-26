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

## Decisiones propias de H1
- **Solo el catálogo:** `0001_catalogo` crea las 6 tablas del catálogo. Las demás tablas (clientes, publicaciones, renders…) llegan con su hito, cada una en su propia migración.
- **Columnas añadidas a `projects`** respecto al esquema del prompt, para que el catálogo salga idéntico a `data.js`: `bedrooms_label` (el texto "1 a 3") y `registration_required`. También `sort_order` en tipologías, ambientes, paletas y usos, porque el orden se muestra tal cual.
- **El campo `agent` de `PROJECT` no está en la API:** era un texto de relleno (`[NOMBRE DEL ASESOR]`) que ningún script usa; en el producto el asesor sale del agente con sesión (H2). La prueba de equivalencia lo excluye de forma explícita.
- **Fuente del seed:** `scripts/seed.py` lee `js/data.js` del mockup (con `scripts/js_catalog.py`, que convierte el literal JavaScript a JSON). Si algún día se retira el mockup, el catálogo se pasa a un JSON propio.
- **Frontend:** `data.js` se eliminó de `version_1/frontend`. `js/main.js` (módulo ES) pide el catálogo, lo publica como los globales `PROJECT`, `TYPOLOGIES`, `USES` y `PALETTES` y carga en orden los scripts clásicos. Mientras tanto se ve "Cargando…"; si falla, el mensaje del error con un botón para reintentar. El resto de archivos sigue como scripts clásicos hasta que empiecen a llamar a la API (H2 y H3), que es cuando conviene convertirlos a módulos.
- **Lint:** se ignora la regla `N818` de ruff, porque el prompt fija nombres de errores de dominio sin sufijo `Error` (`ClientAlreadyRegistered`, `InvalidDni`…).

## Inmobiliaria como entidad propia (migración `0002`)
- **Tabla `real_estate_agencies`** (todo en inglés): `slug` único, `name`, `legal_name`, `tax_id`, `website_url`, `contact_email`, `contact_phone`, `address`, `brand_primary_color`, `brand_secondary_color` y las marcas de tiempo. Una inmobiliaria tiene varios proyectos (`projects.agency_id`, obligatorio, `ON DELETE RESTRICT`: no se puede borrar una inmobiliaria que aún tiene proyectos).
- **Reemplaza** a la columna de texto `projects.agency`. La migración conserva los datos: cada nombre ya escrito en `projects` pasa a ser una fila de la nueva tabla, y el `downgrade` lo devuelve a texto.
- **Datos de Dkasa:** solo se cargan los que se conocen por su sitio público (nombre, <https://www.dkasa.com.pe> y los colores de marca). Razón social, RUC, correo, teléfono y dirección de oficina quedan vacíos (`NULL`) hasta que Dkasa los confirme; no se inventan.
- **La API no cambia:** `project.agency` sigue siendo el nombre ("Dkasa"), como en `data.js`.
- **El seed** recibe los datos de la inmobiliaria con la clave `AGENCY` (constante `DKASA_AGENCY` en `scripts/seed.py`) y actualiza la fila existente en vez de duplicarla; al reemplazar el catálogo no se borra la inmobiliaria.

## Usuarios, roles y bitácora (migración `0003`)
- **`roles`:** `code` único, `name` y `description`. La migración carga una sola fila, `real_estate_agent` ("Agente inmobiliario"). Reemplaza al texto `admin | agent` del prompt: un rol nuevo será una fila más, sin cambiar el esquema.
- **`users`:** `role_id` y `agency_id` obligatorios (FK `RESTRICT`: no se borra un rol ni una inmobiliaria con usuarios), `username` único, `password_hash` (Argon2id), `display_name`, `email` opcional, `is_active` y `last_login_at`. Un usuario con historial no se borra: se desactiva.
- **`user_sessions`:** guarda el hash del token de la cookie (nunca el token), vencimiento, última actividad, revocación, IP enmascarada y navegador. Las tablas existen; el login y logout que las usan llegan en H2.
- **`audit_log`:** quién (`user_id`), en qué sesión (`session_id`), qué (`action`, `entity`, `entity_id`) y el detalle (`detail_json`). Es de **solo inserción**: triggers de SQLite rechazan `UPDATE` y `DELETE`, y el repositorio solo ofrece `add`. En PostgreSQL habrá que crear un trigger equivalente; y cualquier migración que recree la tabla en SQLite (modo *batch*) debe volver a crearlos.
- **Registro explícito:** cada servicio llama a `AuditLogService.record(...)` dentro de su transacción. No hay captura automática de todos los cambios, para controlar qué se guarda. `record` rechaza claves de datos personales o secretos (`dni`, `email`, `phone`, `username`, `password`, `token`…), en cualquier nivel del detalle.
- **Acciones hoy:** `login`, `logout` y `login_failed`. Un login fallido se guarda sin usuario y sin el nombre escrito (no se registran contraseñas mal tipeadas ni nombres). Cada hito agrega sus acciones (publicar, borrar cliente, disponibilidad…) con una migración que amplía el CHECK.
- **`scripts/create_agent.py`:** crea el agente con `INITIAL_AGENT_USERNAME` e `INITIAL_AGENT_PASSWORD`, o los pide por consola. Reglas: usuario de 3 a 40 caracteres (minúsculas, dígitos, `.`, `_`, `-`) y clave de al menos 12. **No se cargan** los usuarios de demostración del mockup (`123456`).

## Login real de agentes (migración `0004`)
- **`users.phone`** (opcional, 9 a 15 dígitos) y correo con formato validado.
- **Rutas:** `POST /api/v1/auth/login` (crea la sesión y entrega la cookie `portal_session`: `HttpOnly`, `SameSite=Lax`, `Secure` en producción), `POST /api/v1/auth/logout` (revoca la sesión y borra la cookie) y `GET /api/v1/auth/me`. La sesión no tiene tope de duración: vence tras `SESSION_IDLE_MINUTES` (30 por omisión) sin actividad, y cada petición la renueva; la cookie dura hasta cerrar el navegador.
- **Respuesta genérica:** usuario inexistente, desactivado o clave incorrecta devuelven el mismo `401` con el mismo mensaje, y un usuario inexistente igual cuesta una verificación de clave (sin diferencia de tiempo evidente).
- **Token:** se genera con una fuente criptográfica y solo se guarda su hash SHA-256 en `user_sessions`. La IP se guarda enmascarada (`192.168.1.x`).
- **Bitácora:** `login` y `logout` con usuario y sesión; `login_failed` sin usuario ni nombre escrito.
- **Transacción por petición:** `get_session` confirma al terminar bien y deshace si falla; por eso el login fallido responde `401` sin lanzar excepción, para que su registro en la bitácora se confirme.
- **Frontend:** `app.js` ya no tiene la lista de usuarios; pide `/auth/me` al cargar y hace el login y logout contra la API. La sesión ya no se guarda en `localStorage`.
- **Claves provisionales:** `create_agent --allow-weak-password` omite el largo mínimo (12) y avisa. Se usó para crear `rcaceres`, `arubio` y `ccaceres` con la clave `123456` a pedido del dueño del proyecto. **Pendiente:** cambiar esas claves antes de usar datos reales; no hay aún una pantalla ni un comando para cambiarlas.
- **Pendiente (H7):** límite de intentos de login por IP (`LOGIN_RATE_LIMIT`). Con claves débiles esto importa más.
