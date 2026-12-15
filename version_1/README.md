# version_1 — portal inmobiliario con servidor

Desarrollo de producción del portal de Dkasa (proyecto Magna). **El mockup de la raíz del repositorio no se modifica**: es la referencia de comportamiento y se sigue sirviendo con `python -m http.server 5173`.

## Estado
- **H0 completado:** el frontend (copia del mockup) lo sirve un backend FastAPI con configuración por `.env`, SQLite y ruta de salud.
- **H1 completado:** el catálogo (proyecto, tipologías, ambientes, usos y paletas) vive en la base de datos y el frontend lo carga de `GET /api/v1/catalog`, con la misma forma que tenía `data.js`. Los clientes y lo publicado siguen en `localStorage` hasta H2 y H3.
- **Login real de agentes:** la pantalla de login valida contra la base (`POST /api/v1/auth/login`, cookie `HttpOnly`). Los agentes se crean con `python -m scripts.create_agent`. Cada ingreso, salida e intento fallido queda en `audit_log`.
- **Agregar tipologías desde la interfaz:** el botón «Agregar tipología» de la pantalla Planos envía un título, el plano en PDF y un CSV de ambientes a `POST /api/v1/typologies` (solo agentes con sesión). Se guarda en `typologies`, `typology_plans` y `rooms`, y la lista se actualiza sin recargar. El alta queda en `audit_log` (`typology_created`; requiere la migración 0005).
- **Imágenes realistas por ambiente:** cada ambiente con `tipo` tiene una imagen referencial generada con Gemini (tabla `room_renders`, migración 0006). Solo se genera cuando el ambiente está **preparado**: un administrador marca en Visualizar su contorno y la cámara sobre el plano y valida su ficha (tabla `room_scenes`, migración 0010). Se genera en segundo plano; la pantalla Visualizar la muestra como «Opciones de diseño». Las imágenes quedan en `data/renders/` (servidas en `/media/renders`).
- **Chat del asistente (Visualizar):** el agente escribe qué quiere ver en un ambiente y el servidor genera una imagen nueva a partir de la imagen original (migración 0007, tablas `room_chat_messages` y `room_renders.in_options`). La imagen queda como borrador del chat, ampliable, hasta que el agente pulsa «Agregar como alternativa»: entonces pasa a «Opciones de diseño». Cada pedido y cada alternativa agregada quedan en `audit_log`.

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

Después del login se abre `#proyectos`: las tarjetas de los proyectos de la inmobiliaria y su marca. Lo que se edita ahí (nombre, dirección, pisos, precios y horario referenciales, teléfonos de la sala de ventas, áreas comunes, datos de la inmobiliaria) aparece en planos, visualizar y en la versión del cliente.

- **Quién edita:** solo usuarios con el rol `admin`. Un usuario puede tener varios roles. Para dar el rol: `python -m scripts.grant_role rcaceres admin`. Los agentes sin ese rol ven los datos, sin botones de edición (el servidor también responde `403`).
- **Marca por empresa:** color principal, secundario y de acento (opcional), tipografía (lista fija de Google Fonts) y logo (PNG, JPG o WebP de hasta 1 MB, en `data/brand/`, servido en `/media/marca`, configurable con `BRAND_DIR`). Los colores relacionados (claro, tinte, fondo suave) se calculan solos. El formulario avisa si el texto blanco no se lee sobre el color principal.
- **API:** `GET /api/v1/projects`, `PUT /api/v1/projects/{slug}`, `GET` y `PUT /api/v1/agency`, `PUT` y `DELETE /api/v1/agency/logo`. Cada cambio queda en `audit_log` (solo los nombres de los campos cambiados).
- **Frontend:** `js/proyectos.js` (pantalla y formularios) y `js/marca.js` (aplica la marca y los textos marcados con `data-bind` en `index.html`).
- **Ojo:** `python -m scripts.seed` vuelve a cargar el catálogo y deja los datos de Magna y los colores de Dkasa como en `data.js`, descartando lo editado en pantalla.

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
- **Límite actual:** los clientes y sus ingresos viven en el navegador (`Clients`); solo cuentan lo que ocurre en ese navegador. El texto legal de autorización para los datos de perfil está pendiente de validar.

## CSV de ambientes (tipologías)
Una fila por ambiente. Columnas: `codigo`, `nombre`, `ancho_m`, `largo_m` (obligatorias) y `nivel`, `area_m2`, `tipo`, `uso_inicial` (opcionales). Separador coma o punto y coma; UTF-8 o Windows-1252.

- **Varios pisos:** `nivel` (1, 2…) indica el piso de cada ambiente y debe coincidir con las páginas del PDF (una página por nivel, hasta 4).
- **`tipo`:** `social`, `cocina`, `principal`, `secundario`, `bano`, `terraza` o `estar`. Solo los ambientes con tipo se visualizan en «Así se vería».
- **Datos que se calculan:** el área total es la suma de `area_m2` (o ancho × largo si falta); los dormitorios son los de tipo `principal` o `secundario`; los baños, los de tipo `bano`.
- **Ejemplo:** `frontend/assets/muestras/flat-1d-tipo-b.pdf` y `flat-1d-tipo-b-ambientes.csv` (medidas ficticias de demostración; la vista previa está en `flat-1d-tipo-b.png`).
- Un título repetido se rechaza. Si vuelves a correr `python -m scripts.seed`, el catálogo se reemplaza y las tipologías agregadas desde la interfaz se borran.

## Imágenes realistas (Gemini)
1. En `.env`: `IMAGE_PROVIDER=gemini`, `GEMINI_API_KEY=<tu clave>` y `GEMINI_IMAGE_MODEL` (verifica el nombre vigente en la [documentación](https://ai.google.dev/gemini-api/docs/image-generation); cambia con frecuencia). Reinicia el servidor.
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
