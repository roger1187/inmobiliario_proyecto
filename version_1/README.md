# version_1 — Planova, portal inmobiliario con servidor

Desarrollo de producción de **Planova**, la plataforma que usa cada inmobiliaria con su propia marca (hoy, Dkasa con el proyecto Magna). **El mockup de la raíz del repositorio no se modifica**: es la referencia de comportamiento y se sigue sirviendo con `python -m http.server 5173`.

## Estado
- **H0 completado:** el frontend (copia del mockup) lo sirve un backend FastAPI con configuración por `.env`, SQLite y ruta de salud.
- **H1 completado:** el catálogo (proyecto, tipologías, ambientes, usos y paletas) vive en la base de datos y el frontend lo carga de `GET /api/v1/catalog`, con la misma forma que tenía `data.js`. Los clientes y su actividad ya se guardan en la base de datos (tablas `clients`, `client_visits`, etc.; ver `docs/MODELO_DATOS_CLIENTES.md`); lo publicado sigue en `localStorage` hasta H3.
- **Login real de agentes:** la pantalla de login valida contra la base (`POST /api/v1/auth/login`, cookie `HttpOnly`). Los agentes se crean con `python -m scripts.create_agent`. Cada ingreso, salida e intento fallido queda en `audit_log`.
- **Agregar tipologías desde la interfaz:** el botón «Agregar tipología» de la pantalla Planos envía un título, el plano (PDF de una página o imagen JPG o PNG) y el DXF con los ambientes a `POST /api/v1/typologies` (solo agentes con sesión). Se guarda en `typologies`, `typology_plans` y `rooms`, y la lista se actualiza sin recargar. El alta queda en `audit_log` (`typology_created`; requiere la migración 0005).
- **Imágenes realistas por ambiente:** cada ambiente con `tipo` tiene una imagen referencial generada con Gemini (tabla `room_renders`, migración 0006). Solo se genera cuando el ambiente está **preparado**: un administrador marca en Visualizar su contorno y la cámara sobre el plano y valida su ficha (tabla `room_scenes`, migración 0010). Se genera en segundo plano; la pantalla Visualizar la muestra como «Opciones de diseño». Las imágenes quedan en `data/renders/` (servidas en `/media/renders`).
- **Chat del asistente (Visualizar):** el agente escribe qué quiere ver en un ambiente y el servidor genera una imagen nueva a partir de la imagen original (migración 0007, tablas `room_chat_messages` y `room_renders.in_options`). La imagen queda como borrador del chat, ampliable, hasta que el agente pulsa «Agregar como alternativa»: entonces pasa a «Opciones de diseño». Cada pedido y cada alternativa agregada quedan en `audit_log`.

## Un enlace por inmobiliaria
Cada inmobiliaria entra por su propio enlace: `http://localhost:8000/dkasa` (el primer tramo es el `slug` de la inmobiliaria). La pantalla de ingreso muestra «Planova» y el nombre o logo de la inmobiliaria, y solo deja entrar a usuarios de esa inmobiliaria (`POST /api/v1/auth/login` recibe `agency`; ante un usuario de otra se responde el mismo `401` genérico). `GET /api/v1/agencies/<slug>` es público y solo entrega nombre y marca, nunca datos de contacto. Una dirección que no corresponde a ninguna inmobiliaria muestra un aviso claro. La dirección principal (`/`) sigue funcionando como antes.
- **Pendiente:** el catálogo todavía es único (el proyecto Magna). Una segunda inmobiliaria vería el aviso «todavía no tiene un proyecto cargado» hasta que el catálogo, las tipologías y las imágenes se separen por inmobiliaria.
- El paquete de Python se sigue llamando `dkasa-portal` (cambiarlo obligaría a reinstalar el entorno); solo cambió lo que ve el usuario.

## Cómo correrlo
En una computadora nueva basta con clonar y correr `.\iniciar.ps1` (o `./iniciar.sh`) desde `version_1/`: instala, restaura la demostración de `demo/`, crea los usuarios y arranca. Detalle en [`DESPLIEGUE.md`](DESPLIEGUE.md). Más detalle del backend en [`backend/README.md`](backend/README.md). Resumen:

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
| `data/` | (ignorada por git) `portal.db` y `plans/` (imágenes PNG de los PDF subidos, que se sirven en `/media/planos`; carpeta configurable con `PLANS_DIR`) |
| `docs/adr/` | Decisiones de arquitectura |
| `.env.example` | Variables de entorno; copiar como `.env` (nunca se sube a git) |

## Proyectos y marca (pantalla inicial)

Después del login se abre `#proyectos`: las tarjetas de los proyectos de la inmobiliaria, solo de lectura, con «Entrar al proyecto» a la derecha de cada tarjeta. El nombre del proyecto aparece arriba solo cuando se está dentro de uno (planos y Agente IA), porque una inmobiliaria puede tener varios. Lo que se edita ahí (nombre, dirección, pisos, precios y horario referenciales, teléfonos de la sala de ventas, áreas comunes, datos de la inmobiliaria) aparece en planos, visualizar y en la versión del cliente.

- **Quién edita:** solo usuarios con el rol `admin`. Un usuario puede tener varios roles. Para dar el rol: `python -m scripts.grant_role rcaceres admin`. Los asesores ven los proyectos sin botones de edición y no ven el grupo «Administrador» (el servidor responde `403`; el RUC y el contacto de la empresa son solo del administrador).
- **Marca por empresa:** color principal, secundario y de acento (opcional), tipografía (lista fija de Google Fonts) y logo (PNG, JPG o WebP de hasta 1 MB, en `data/brand/`, servido en `/media/marca`, configurable con `BRAND_DIR`). Los colores relacionados (claro, tinte, fondo suave) se calculan solos. El formulario avisa si el texto blanco no se lee sobre el color principal.
- **API:** `GET /api/v1/projects`, `PUT /api/v1/projects/{slug}`, `GET` y `PUT /api/v1/agency` (solo administrador), `PUT` y `DELETE /api/v1/agency/logo`. Cada cambio queda en `audit_log` (solo los nombres de los campos cambiados).
- **Frontend:** `js/proyectos.js` (pantalla y formularios) y `js/marca.js` (aplica la marca y los textos marcados con `data-bind` en `index.html`).
- **Ojo:** `python -m scripts.seed` vuelve a cargar el catálogo y deja los datos de Magna y los colores de Dkasa como en `data.js`, descartando lo editado en pantalla.

## Menú y administración (solo el administrador)

Orden del menú izquierdo:

- **Administrador** (solo rol `admin`): `#admin-usuarios` Gestión de usuarios, `#admin-inmobiliaria` Gestión de inmobiliaria (datos de la empresa y marca; los colores se eligen con la paleta y los códigos son de solo lectura; el secundario tiñe los fondos y títulos del panel y el acento pinta lo activo del menú y las pestañas) y `#admin-proyectos` Gestión de proyectos (editar datos, `#admin-proyectos-<slug>`). Un asesor que escribe esas rutas vuelve a `#proyectos`.
- **Proyectos:** `#planos` Gestión de planos y `#visualizar` Agente IA.
- **Clientes:** Gestión de clientes, Resumen y Detallado.

**Gestión de usuarios:** alta y edición de trabajadores. Todos los datos son obligatorios salvo la contraseña al editar: nombres y apellidos por separado, DNI de 8 dígitos, celular de 9 a 15 dígitos, correo válido, perfil, proyecto asociado (solo asesores) y contraseña de al menos 12 caracteres con confirmación (con ojo para verla mientras se escribe). El usuario se arma solo: inicial del nombre más el primer apellido, sin espacios ni tildes (`rdelsolar` para Rosa Del Solar; si ya existe se agrega un número). Al guardar, la pantalla lista todos los errores a la vez. La papelera **da de baja** (el trabajador queda inactivo con la fecha de baja y no se borra); editarlo y marcar «Puede ingresar» lo reactiva. Solo puede haber **un administrador por inmobiliaria**, y no se le puede dar de baja ni degradar. API: `GET` y `POST /api/v1/users`, `PUT` y `DELETE /api/v1/users/{id}`; la bitácora registra `user_created` y `user_updated` sin datos personales. Si tu base viene de una versión anterior, corre `python -m alembic upgrade head` (migraciones 0012 y 0013).

**Cambiar mi contraseña:** cualquier usuario con sesión (asesor o administrador) tiene el botón «Contraseña» junto a «Salir». Pide la actual, la nueva (mínimo 12 caracteres, distinta de la actual) y su confirmación. API: `POST /api/v1/auth/password`. Queda en la bitácora como `user_updated` con el campo `password`, sin la clave.

**Aviso por correo:** al guardar se intenta avisar al trabajador con su usuario y el enlace de su inmobiliaria; **la contraseña nunca viaja por correo** y se entrega por otro medio. El correo solo sale si el `.env` define `SMTP_HOST` y `SMTP_SENDER` (más `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS`; ver `.env.example`). Si no, el trabajador igual se guarda y la pantalla avisa que el correo **no** se envió. Pendiente de validar: el texto del correo.

## Qué opciones ve el cliente

En Visualizar, cada opción de diseño lista tiene la casilla «Visible para el cliente», y el botón «Elegir qué ve el cliente» abre un panel con todas las opciones de la tipología (con «Marcar todas» y «Quitar todas» por ambiente). La elección se guarda en el servidor (`room_renders.client_visible`, por defecto visible) con `PUT /api/v1/typologies/{código}/visibility`, y queda en `audit_log`. Al publicar solo viajan las opciones marcadas; un ambiente sin opciones visibles no se le muestra al cliente.

- **Pendiente:** lo *publicado* (la copia que ve el cliente) todavía se guarda en el navegador (`PubStore`), no en el servidor. Hasta moverlo, el cliente solo ve lo publicado desde el mismo navegador.

## Clientes: registro, resumen y detallado

El menú «Clientes» se despliega con tres secciones (`#clientes-registro`, `#clientes-resumen`, `#clientes-detalle`).

- **Registro:** lo mínimo es DNI, nombre, celular, correo y la autorización; apellido y los datos de perfil (distrito, edad por rango, género, si tiene familia y cómo se enteró) son opcionales y solo los llena el asesor. Desde el detalle de un cliente se pueden completar después.
- **Resumen:** indicadores por periodo (7, 30 o 90 días), registros e ingresos por día, embudo (registro → enlace → tipología → interés → favoritas), últimos movimientos y perfil de los clientes, más disponibilidad y gustos.
- **Detallado:** filtros (DNI o nombre, género, edad, distrito, familia, veces que ingresó, tipología, fechas), gráficos de comportamiento (ingresos por día, veces que entró cada cliente y mapa de calor de cuándo entran) y tabla ordenable.
- **Código:** `js/analitica.js` (cálculos), `js/graficos.js` (gráficos SVG), `js/clientes-analitica.js` (pantallas) y `js/clientes.js` (datos y registro).
- **Enlace único del cliente:** al registrar un cliente nuevo se abre su vista en una pestaña nueva con `#cliente-c-<código>`. El código (14 caracteres al azar, no sale del DNI) se guarda en su ficha y se queda en la dirección: se puede copiar, recargar y compartir, y lo que se marque ahí (interés, favoritas) se guarda en su ficha. Desde Registro está «Copiar enlace»; en el detalle, «Abrir como este cliente» abre la pestaña nueva. Un código inválido avisa y vuelve a la vista general.
- **Clientes en el servidor:** el registro, el enlace único (`#cliente-c-<código de 24 caracteres>`), los ingresos, las tipologías vistas, el interés y las favoritas se guardan en la base de datos con la API `/api/v1/projects/{slug}/clients` (asesor, con sesión) y `/api/v1/portal/{slug}/clients/{código}` (cliente, con su enlace). Si un asesor abre el enlace de un cliente, lo que haga se guarda marcado como suyo y no cuenta en los indicadores. **Panorama, Prioridades, Ficha y Seguimiento** (menú Clientes) usan esos datos más el seguimiento del asesor (`/api/v1/projects/{slug}/clients/{id}/follow-up`, `notes`, `contacts`, `stage`, `tasks`, `room-visits`, y `/projects/{slug}/follow-up` para el tablero): contactos, notas, cambios de etapa, tareas y visitas a la sala se guardan en el servidor. El puntaje (0 a 100) se calcula en el navegador (`js/clientes-prioridad.js`), no se guarda; las reglas están en `docs/PUNTAJE_CLIENTES.md`. Pendiente: límite de intentos en las rutas públicas; borrar un cliente a pedido; bitácora de quién abre una ficha; filtro por asesor. El texto legal de autorización para los datos de perfil está pendiente de validar.
- **Clientes de prueba:** `python -m scripts.seed_demo_clients --base-url http://<IP de la computadora>:8000` crea 10 clientes inventados con actividad y escribe sus enlaces en `data/clientes-prueba.txt`; `--remove` los borra. Para abrirlos desde el celular, el servidor debe aceptar la red local (`uvicorn app.main:app --host 0.0.0.0 --port 8000`).

## Departamentos (CSV por proyecto, solo el administrador)

En **Gestión de proyectos · Editar datos**, sección «Departamentos»: se descarga la plantilla y se carga un CSV con un departamento por fila. Primero hay una **vista previa** (no guarda nada) con la matriz piso × tipología (cantidad y rango de precios; al pulsar el rango se abre el detalle del piso y la tipología) y un pie con m², niveles (1 o 2) y si el plano está cargado. Solo «Guardar carga» **reemplaza** todos los departamentos del proyecto.

- Columnas obligatorias: `dpto`, `tipologia`, `piso`, `area_m2`. Opcionales: `precio` (soles, entero), `estado` (`provisional` por defecto u `oficial`) y `niveles` (1 o 2). Acepta UTF-8 o Windows, coma o punto y coma, y decimales con coma. Máximo 512 KB y 2000 filas. Si hay errores se listan todos, por fila.
- Las tipologías se emparejan por nombre (sin distinguir mayúsculas). Las que no existen se crean **pendientes de plano** y no aparecen en el catálogo hasta tener plano: se completan creándolas en Gestión de planos con **el mismo título**.
- Precios y áreas son referenciales: quedan «provisional» hasta validarlos. Ejemplo: `demo/magna-departamentos-demo.csv` (44 departamentos).
- API: `GET /api/v1/projects/{slug}/units`, `POST .../units/preview`, `PUT .../units`. Bitácora: `units_imported`. Requiere la migración 0014 (`python -m alembic upgrade head`).

## Plano y DXF (tipologías)
Al agregar una tipología se cargan **dos archivos** (el CSV de ambientes ya no se usa):

- **Plano:** PDF de una página, o imagen JPG o PNG (máximo 10 MB). Se guarda como imagen PNG recortada sin márgenes en blanco.
- **DXF:** de él salen los ambientes y sus medidas (máximo 10 MB; texto UTF-8 o Windows-1252). Se leen los textos de la capa `A-AREA-IDEN`, **tres seguidos por ambiente**: el nombre (`Dormitorio principal`), las medidas (`3.39 x 2.16 m`) y el área (`7.3 m2`), en metros. Lo implementa `app/application/typology_dxf.py` (librería `ezdxf`).
- **`tipo` de cada ambiente:** se deduce del nombre (principal, dormitorio → `principal`/`secundario`; baño → `bano`; cocina; terraza o balcón; sala o comedor → `social`; estar). Lo que no se reconoce (closet, lavandería, hall…) queda sin tipo y solo se lista en Planos; solo los ambientes con tipo se visualizan.
- **Datos que se calculan:** el área total es la suma de las áreas de los ambientes; los dormitorios son los de tipo `principal` o `secundario`; los baños, los de tipo `bano`.
- **Limitaciones actuales:** una sola planta por tipología (un plano de más de una página se rechaza); el DXF no trae el contorno de cada ambiente, así que los ambientes quedan sin ubicación en el plano. El formato de rótulos es el de los DXF de demostración de Magna y está **pendiente de validar** con archivos reales del arquitecto.
- **Al guardar se preparan solas las escenas y las imágenes** (con `ANTHROPIC_API_KEY`): ver el punto 1b de «Imágenes realistas». Sin la clave, se preparan a mano en Visualizar.
- **Ejemplo:** `frontend/assets/muestras/flat-1d-tipo-b.pdf` y `flat-1d-tipo-b-ambientes.dxf` (medidas estimadas, DXF simulado solo para demostraciones).
- Un título repetido se rechaza. Si vuelves a correr `python -m scripts.seed`, el catálogo se reemplaza y las tipologías agregadas desde la interfaz se borran.

## Imágenes realistas (Gemini)
1. En `.env`: `IMAGE_PROVIDER=gemini`, `GEMINI_API_KEY=<tu clave>` y `GEMINI_IMAGE_MODEL` (verifica el nombre vigente en la [documentación](https://ai.google.dev/gemini-api/docs/image-generation); cambia con frecuencia). Reinicia el servidor.
1b. **Preparación automática al cargar una tipología** (con `ANTHROPIC_API_KEY`): al guardar el plano y el DXF, el servidor sigue solo, después de responder (`prepare_typology_scenes` en `app/core/render_jobs.py`, servicio `app/application/scene_autoprep.py`): (1) Claude ve la planta con una cuadrícula de coordenadas y propone el contorno y la cámara de cada ambiente con tipo (un pedido por planta; prompt `prompts/room_layout_proposal.txt`; `ClaudeLayoutProposer`); (2) por cada ambiente propone su ficha con las mismas instrucciones del botón «Proponer ficha»; (3) valida la escena (se acerca la cámara al centro si cayó fuera del contorno) y pide la imagen referencial; (4) Gemini la genera y, con `CLAUDE_REVIEW_ENABLED=true`, Claude la revisa y se regenera hasta `CLAUDE_REVIEW_MAX_ATTEMPTS` veces (máximo 5). Cada ambiente va en su transacción: si uno falla queda sin escena para prepararlo a mano en Visualizar, y los demás siguen. Sin `ANTHROPIC_API_KEY` no se hace nada y todo es manual. Las escenas automáticas quedan **validadas** (no en borrador) y registradas en la bitácora con `automatic: true`; el administrador puede corregirlas con «Editar escena». Cada ambiente consume tokens de Claude (ubicación, ficha y revisiones) y de 1 a 5 imágenes de Gemini, dentro del tope diario `IMAGE_DAILY_BUDGET_USD`.
2. **Preparar un ambiente** (solo administradores, desde una computadora): en Visualizar, botón «Preparar ambiente» junto al plano. Se marcan las esquinas del ambiente (admite formas en L), se ubica la cámara y se arrastra hacia dónde mira, y se completa la ficha (cámara, primer plano, paredes izquierda y derecha, fondo y lo que no existe). «Proponer ficha con Claude» la llena leyendo el plano marcado (`POST .../scene/brief-proposal`, no guarda nada): el administrador la revisa contra el plano y, si ya había escrito algo, puede «Restaurar la ficha anterior». Claude recibe las mismas dos imágenes que Gemini y el prompt `backend/app/application/prompts/room_brief_proposal.txt`, con la orientación ya calculada (qué lado del plano queda a la izquierda y a la derecha de la foto, en `brief_proposal.py`). Usa `ANTHROPIC_BRIEF_MODEL` (vacío = el modelo por defecto del código, uno fuerte en razonamiento espacial); sin `ANTHROPIC_API_KEY` el botón avisa que la ficha se escribe a mano. «Guardar borrador» no genera nada; «Validar y generar imagen» guarda la escena (`PUT /api/v1/typologies/<tipología>/rooms/<ambiente>/scene`) y pide la imagen. Si el ambiente ya tenía una, la regenera: las opciones creadas con el asistente se conservan marcadas como «basadas en la versión anterior». En el celular y para los agentes, la escena es de solo lectura.
3. **Qué recibe Gemini:** la planta ampliada con el contorno del ambiente en rojo, una ampliación con la cámara y su cono de visión (`backend/app/infrastructure/images/plan_annotator.py`) y el prompt de `backend/app/application/prompts/room_render.txt`, que se relee en cada generación. Marcadores: `{typology_name}`, `{room_name}`, `{width}`, `{length}`, `{area}`, `{brief}` (la ficha) y `{forbidden}` (lo que el ambiente no tiene). El prompt usado queda guardado en `room_renders.prompt`.
4. **Revisión por Claude** (opcional, `CLAUDE_REVIEW_ENABLED=true` y `ANTHROPIC_API_KEY`): Claude compara cada imagen referencial con la planta marcada, la ampliación con la cámara y la ficha (prompt `backend/app/application/prompts/render_review.txt`, con la orientación ya calculada). Devuelve un puntaje de 0 a 100 y las contradicciones con el plano (ventanas o puertas inventadas o faltantes, paredes cambiadas de lado, lo que la ficha prohíbe); el estilo y la decoración no cuentan. Si encuentra contradicciones, la imagen se vuelve a generar agregando sus correcciones al prompt (`prompts/room_render_correction.txt`), hasta `CLAUDE_REVIEW_MAX_ATTEMPTS` imágenes por ambiente (2 por defecto; 1 = solo revisar) o hasta el tope diario, y se guarda la mejor. El puntaje, las contradicciones que quedaron y los intentos se guardan en `room_renders` (`review_score`, `review_issues`, `image_attempts`) y el administrador los ve debajo del plano, en el panel de la escena (`GET .../scenes`; el catálogo público no los incluye). Si Claude falla, la imagen se guarda sin revisión. Usa `ANTHROPIC_REVIEW_MODEL` (vacío = el modelo por defecto del código). Solo se revisa la imagen referencial, no las opciones del asistente.
5. Sin clave, cada imagen queda como «fallida» con un aviso. Para reintentar las que fallaron de los ambientes ya preparados: `python -m scripts.generate_renders [--typology <código>]`.
6. `IMAGE_DAILY_BUDGET_USD` e `IMAGE_COST_PER_IMAGE_USD` ponen un tope diario de gasto; cuentan también las imágenes que la revisión descartó. `IMAGE_PROVIDER=fake` dibuja una imagen de relleno, sin costo, para probar.
7. La planta de la tipología se envía a Google junto con el prompt; con la revisión activa, la planta y la imagen generada se envían también a Anthropic.

## Chat del asistente: cómo funciona
1. `POST /api/v1/typologies/<tipología>/rooms/<ambiente>/chat` guarda el pedido y responde de inmediato; la imagen se genera en segundo plano y el frontend consulta el avance (`GET` a la misma ruta).
2. **Claude interpreta y enriquece el pedido** (título de hasta 5 palabras, instrucciones visuales y una respuesta breve). Si el título coincide con el de otra opción del mismo ambiente, la opción se llama «Opción 1», «Opción 2», etc. Requiere `ANTHROPIC_API_KEY` en `.env`; `ANTHROPIC_MODEL` vacío usa el modelo por defecto (verifícalo en la documentación al agregar la clave). Sin clave, o si Claude falla, se usa el texto del agente tal cual.
3. **Gemini genera la imagen** partiendo de la imagen original del ambiente (la primera opción lista) más el prompt de `backend/app/application/prompts/room_variation.txt` (marcadores `{typology_name}`, `{room_name}`, `{width}`, `{length}`, `{area}`, `{instructions}`, `{brief}` y `{forbidden}`: la ficha validada del ambiente entra en «qué debe conservarse»). El prompt que interpreta Claude vive en `request_interpreter.txt`. Ambos se releen en cada pedido.
4. Cada pedido parte siempre de la imagen original (no de la última generada) y se limita a un ambiente. Mientras una imagen se genera no se acepta otro pedido en ese ambiente.
5. Cuenta para el tope diario `IMAGE_DAILY_BUDGET_USD`, igual que las imágenes de las tipologías.
6. Los ambientes sin imagen original (sin preparar, o si falló su generación) muestran el chat deshabilitado: prepara el ambiente o, si falló, ejecuta `python -m scripts.generate_renders`.

## Publicar cambios y vista del cliente
- **Qué se publica:** todas las opciones de diseño listas (imágenes realistas) de cada ambiente de la tipología. El diálogo «Publicar cambios» cuenta esas opciones; al agregar una alternativa desde el chat, la barra pasa a «Cambios sin publicar».
- **Vista del cliente (`#cliente`):** muestra lo publicado; si una tipología no está publicada, las imágenes listas del catálogo (y, si un ambiente no tiene imágenes, la ilustración de siempre con una opción por paleta).
- **Pendiente:** el panel de clientes sigue contando favoritas por paleta; las favoritas sobre imágenes realistas todavía no entran en esas estadísticas.
