# Portal inmobiliario con visualización de ambientes (demo: proyecto Magna)

Portal web para inmobiliarias y asesores. Parte de los **planos** de cada tipología de departamento y permite **ver cómo se vería cada ambiente** con distintas paletas de color y usos (dormitorio, cuarto de bebé, escritorio…). Después acompaña al cliente: lo registra, guarda sus favoritas y le da al asesor información para hacer un seguimiento a la medida.

> **Estado: prototipo funcional (Fase 1).** Todas las pantallas y flujos existen y funcionan, pero **no hay servidor ni base de datos**: los clientes se guardan solo en el navegador, y las imágenes de los ambientes son **ilustraciones de ejemplo**. El siguiente paso es llevarlo a producción: ver [Hacia producción](#9-hacia-producción) y el prompt listo para Claude Code en [`docs/PROMPT_PRODUCCION.md`](docs/PROMPT_PRODUCCION.md).

La inmobiliaria del demo es **Dkasa** (dkasa.com.pe) y el proyecto es **Magna**, Av. Tacna 650, San Miguel, Lima.

## Contenido

1. [Qué es, en palabras simples](#1-qué-es-en-palabras-simples)
2. [Quién lo usa](#2-quién-lo-usa)
3. [Lo que hemos avanzado](#3-lo-que-hemos-avanzado)
4. [Cómo funciona (nivel funcional)](#4-cómo-funciona-nivel-funcional)
5. [Cómo levantarlo hoy](#5-cómo-levantarlo-hoy)
6. [Estructura del prototipo](#6-estructura-del-prototipo)
7. [Datos que maneja hoy](#7-datos-que-maneja-hoy)
8. [Qué es simulado y qué es real](#8-qué-es-simulado-y-qué-es-real)
9. [Hacia producción](#9-hacia-producción)
10. [Estándares de código y documentación](#10-estándares-de-código-y-documentación)
11. [Cómo ejecutar el trabajo con Claude Code](#11-cómo-ejecutar-el-trabajo-con-claude-code)
12. [Contexto de negocio](#12-contexto-de-negocio)
13. [Publicación de la demo en claude.ai](#13-publicación-de-la-demo-en-claudeai)
14. [Hoja de ruta](#14-hoja-de-ruta)

---

## 1. Qué es, en palabras simples

Un plano no deja imaginar el departamento. Este portal toma los planos de cada tipología y muestra **cada ambiente como se vería amoblado**, en varias paletas de color y con distintos usos. El cliente elige sus favoritas, y el asesor llega a la visita sabiendo qué se imagina esa persona y puede escribirle con lo que realmente le gustó.

Dos caras:

- **Panel del agente (intranet, con login):** carga de planos, creación y publicación de opciones por ambiente, y seguimiento de clientes.
- **Versión del cliente (pública, comercial):** presentación del proyecto, un explorador grande de opciones, registro con DNI, favoritas y un enlace único por cliente.

## 2. Quién lo usa

| Persona | Qué hace | Qué obtiene |
|---|---|---|
| **Agente / asesor** | Prepara las opciones, decide cuáles se publican, ve a sus clientes y sus gustos | Leads con intención clara y mensajes de seguimiento listos |
| **Cliente (comprador)** | Recorre las tipologías, elige sus paletas favoritas y vuelve desde su casa con su enlace único | Imaginar su futuro hogar antes de visitarlo |
| **Inmobiliaria** | Paga por el servicio por proyecto | Más visitas calificadas, menor costo por lead, información de gustos para decidir acabados y precios |

## 3. Lo que hemos avanzado

### Línea de tiempo

1. **Idea y mockup.** Se definió el concepto (visualizar el departamento según los gustos del comprador) y se hizo una primera versión pensada para el comprador con fotos.
2. **Análisis del tríptico comercial de Magna.** Se extrajeron los **4 planos** (3 tipologías: flat de 1 dormitorio, flat de 3 dormitorios y dúplex), se estimaron las medidas de cada ambiente a partir de la escala de los planos y se tomaron los colores del proyecto como una paleta más.
3. **Portal por planos.** Dos pantallas: *Planos* (tipologías cargadas con sus ambientes y medidas) y *Visualizar* (cada ambiente con uso y paleta elegibles, y tres opciones por ambiente que luego se reemplazaron por una por paleta).
4. **Login y marca.** Login de demostración. Colores y tipografía de Dkasa. Se corrigió un error de marca: la empresa es **dkasa.com.pe**, no dkasa.pe (que es de limpieza y usa violeta).
5. **Chat del asistente (simulado).** El agente escribe "una opción para una familia con un bebé", elige si aplica a todo el departamento o a un ambiente, y se crea una opción nueva (con una escena nueva de cuarto de bebé y una paleta suave).
6. **Publicación por ambiente.** Casilla "Publicar" en cada opción (todo publicado por defecto), contadores, y la regla de **una sola opción publicada por paleta** para no mostrar cosas repetidas.
7. **Publicar cambios.** Borrador vs. versión publicada, aviso de cambios pendientes, confirmación y versiones. Lo publicado se guarda en la base compartida de la plataforma donde se publicó la demo.
8. **Versión comercial para el cliente.** Se buscó el proyecto en la web de Dkasa y se usaron sus datos reales (11 pisos, 1 a 3 dormitorios, desde 35,10 m² y S/ 251,500, sala de ventas, horario, financiamiento). Portada con la fachada, tarjetas de tipologías y un **explorador en ventana grande** con flechas, teclado, deslizar en celular y modo ampliado. Se corrigió que la imagen se recortara.
9. **Fase 1 de clientes.** Registro con DNI, favoritas por tipología y por paleta de cada ambiente, **enlace único** por cliente, seguimiento de lo que hace cada cliente, y un **panel de Clientes** para el agente con gustos agregados, disponibilidad por tipología, detalle y mensaje de seguimiento por WhatsApp. Se quitaron secciones que distraían (áreas comunes y presentación del proyecto) para que el cliente se enfoque en las tipologías.
10. **Análisis de negocio.** Se estudió cómo monetizar: tarifa fija por proyecto (propuesta: USD 10,000) y qué datos adicionales ayudarían a demostrar el retorno.
11. **Documentación.** Este README, `CLAUDE.md` y el prompt para llevarlo a producción.

### Estado actual por área

| Área | Estado |
|---|---|
| Pantallas del agente (planos, visualizar, clientes) | Hecho, funcional |
| Versión del cliente (portada, explorador, registro, favoritas, enlace único) | Hecho, funcional |
| Publicación borrador → publicado | Hecho (guarda en la plataforma de la demo) |
| Clientes, favoritas y actividad | Hecho, **simulado en el navegador** |
| Imágenes de ambientes | **Ilustraciones de ejemplo** (pendiente: generación con IA) |
| Interpretación de pedidos del agente | **Reglas simples por palabras clave** (pendiente: Claude) |
| Lectura de planos subidos | **Pendiente** (hoy solo se muestra la vista previa) |
| Servidor y base de datos | **Pendiente** (siguiente paso) |
| Envío de correos | **Pendiente** |
| Login real de agentes | **Pendiente** (hoy es de demostración) |
| Pruebas automáticas | **Pendientes** |

## 4. Cómo funciona (nivel funcional)

### El agente
1. **Entra** con su usuario.
2. **Planos:** revisa las tipologías, sus ambientes y medidas.
3. **Visualizar:** para cada ambiente elige el uso y la paleta, y mira las opciones. Puede pedirle al asistente una opción nueva ("más enfocada a una familia con un bebé") y decidir si vale para todo el departamento o solo para un ambiente.
4. **Decide qué se publica:** marca qué opciones verá el cliente (una por paleta). Al pulsar **Publicar cambios**, esa versión pasa al cliente. Lo demás sigue siendo borrador.
5. **Clientes:** ve quién se registró, qué tipologías y paletas le gustaron, la actividad reciente y un mensaje de seguimiento armado ("te gustó el Flat 3 dormitorios en paleta cálida y sigue disponible"). Marca qué tipologías están **disponibles o agotadas**.
6. **Registra clientes** por DNI (si ya existen, se completan sus datos) y les envía su enlace único.

### El cliente
1. **Abre el enlace** y ve la portada del proyecto con sus datos principales.
2. **Se registra** con DNI, nombre, apellido, correo y celular, y acepta el uso de sus datos. Recibe un **enlace único**, solo suyo.
3. **Explora cada tipología** en una ventana grande: ambiente por ambiente, opción por opción.
4. **Marca favoritas** (una paleta por ambiente) y las tipologías que le interesan. Todo queda guardado en su registro.
5. **Vuelve desde su casa** con su enlace único y sigue eligiendo.
6. **Envía su selección al asesor** por WhatsApp, con su nombre y celular.

### Reglas de negocio que no se deben romper
- **Una sola opción publicada por paleta** en cada ambiente.
- **Por defecto se publica todo;** el agente desmarca lo que no quiere mostrar.
- **El cliente solo ve lo publicado.**
- **El autocompletado por DNI es solo para agentes.** En el formulario público nunca se completan datos: un DNI no es secreto.
- **Un DNI ya registrado no da acceso a nada** a quien lo escribe en el formulario público: ve un aviso y el intento queda en la actividad del cliente.
- **El enlace único** usa un código largo y aleatorio, no deducible del DNI.
- **La autorización de datos es obligatoria** para registrarse.
- **Los precios y la disponibilidad son referenciales** y se confirman con la sala de ventas.

## 5. Cómo levantarlo hoy

No usa Node ni compilación: son archivos estáticos (HTML, CSS y JavaScript) servidos por HTTP.

```bash
# desde la carpeta del proyecto
python -m http.server 5173
```

Abre <http://localhost:5173>. Alternativa: la extensión **Live Server** de VS Code. El archivo `.claude/launch.json` define esta configuración para la vista previa de la app de escritorio de Claude.

**Usuarios de demostración** (en `js/app.js`, constante `USERS`): `rcaceres` y `arubio`, clave `123456`. Es un login solo del navegador: **no protege nada**.

| Dirección | Qué abre |
|---|---|
| `http://localhost:5173/` | Login del agente |
| `http://localhost:5173/#cliente` | Versión del cliente |
| `http://localhost:5173/#clientes` | Panel de clientes (requiere sesión) |

Si no ves un cambio, recarga con `Ctrl+F5` (caché). Para empezar de cero, borra el almacenamiento local del sitio (claves `portal-*`).

## 6. Estructura del prototipo

```
proyecto_inmobiliario/
├── index.html              Una sola página con todas las pantallas
├── css/
│   ├── styles.css          Estilos del panel del agente y tokens de color (paleta Dkasa)
│   └── cliente.css         Estilos de la versión del cliente
├── js/                     Scripts clásicos (sin módulos). EL ORDEN DE CARGA IMPORTA
│   ├── data.js             Proyecto, tipologías, ambientes, usos y paletas
│   ├── illustrations.js    Escenas de cada ambiente en SVG
│   ├── assistant.js        Asistente simulado (palabras clave)
│   ├── publicacion.js      PubStore: guarda y lee lo publicado
│   ├── clientes.js         Clients (almacén) + ClientsPanel (panel del agente)
│   ├── cliente.js          Client: versión del cliente, registro, explorador, favoritas
│   └── app.js              Panel del agente, login, rutas y publicación
├── assets/                 Planos, fachada y plano de prueba de 40 m²
└── docs/PROMPT_PRODUCCION.md   Prompt para llevarlo a producción con Claude Code
```

Orden de carga: `data → illustrations → assistant → publicacion → clientes → cliente → app`. Todo vive en el ámbito global; lo definido en `app.js` (`planImage`, `getSession`, `gate`) lo usan los otros archivos solo al ejecutarse.

**Rutas** (hash plano): `#planos`, `#visualizar-<tipología>`, `#clientes` (agente) y `#cliente`, `#cliente-<tipología>`, `#cliente-c-<código>` (público). `<tipología>` es `flat-1d`, `flat-3d` o `duplex`. `isClientHash` usa `/^cliente($|-)/` para no confundir `#clientes` con `#cliente`.

## 7. Datos que maneja hoy

- **Catálogo** (`js/data.js`): `PROJECT`, `TYPOLOGIES` (ambientes con medidas aproximadas y `kind`: `social`, `cocina`, `principal`, `secundario`, `bano`, `terraza`, `estar`), `USES` (usos por tipo de ambiente) y `PALETTES` (`estandar`, `magna`, `dkasa`, `calida`, `fresca`, `suave`, `contraste`).
- **Opciones:** cada opción de un ambiente tiene una clave: `p:<paleta>` (base) o el id de la idea creada por el agente.
- **Snapshot publicado:** documento autosuficiente por tipología con ambientes y opciones (escena, colores, textos), más `version`, `publishedAt` y `publishedBy`.
- **Cliente:** `{ id, token, dni, nombre, apellido, email, celular, consentimiento, origen, creado, actualizado, ultima, favoritas, tipologias, actividad }`. Eventos: `registro`, `reingreso`, `reingreso-intento`, `visita`, `tipologia-vista`, `favorita`, `favorita-quitada`, `tipologia-interes`, `tipologia-quitada`.
- **Dónde se guarda hoy:** en el navegador (`localStorage`, claves `portal-*`), salvo lo publicado, que en la demo de claude.ai va a la base compartida del artefacto.

## 8. Qué es simulado y qué es real

**Real:** pantallas, flujos, validaciones, enlaces únicos, lógica de publicación, seguimiento de actividad, mensajes de WhatsApp y los datos públicos de Magna.

**Simulado o pendiente:**
- **Sin servidor:** un enlace único solo abre en el navegador donde se creó.
- **No se envían correos** ni se avisa a nadie; los botones abren el correo o WhatsApp del usuario.
- **Imágenes:** ilustraciones SVG, no generadas con IA.
- **Planos subidos:** se muestran pero no se analizan.
- **Asistente:** palabras clave, no un modelo de lenguaje.
- **Login:** sin seguridad real.
- **Disponibilidad:** marcada a mano, sin inventario por unidad.
- **Texto legal:** genérico; debe revisarlo el área legal de Dkasa (Ley 29733).

---

## 9. Hacia producción

### 9.1 Objetivo
Pasar de un prototipo con datos en el navegador a una aplicación con **servidor, base de datos, inicio de sesión real, generación de imágenes y envío de correos**, ordenada para crecer en el tiempo y entendible por cualquier desarrollador.

### 9.2 Arquitectura objetivo
Un solo servidor que expone una **API** y sirve también la página. Capas con responsabilidades separadas:

```
Navegador (frontend)  ──►  API (rutas, validación)  ──►  Servicios (reglas de negocio)
                                                              │
                          ┌───────────────┬───────────────────┼────────────────┐
                          ▼               ▼                   ▼                ▼
                    Base de datos     Claude API        Google Gemini      Correo (SMTP)
                      (SQLite)      (interpreta y     (genera las         y archivos
                                      revisa)           imágenes)
```

- **Rutas (API):** reciben y validan datos, llaman a un servicio y devuelven la respuesta. Sin lógica de negocio.
- **Servicios:** las reglas del negocio (por ejemplo "una opción publicada por paleta", "un DNI repetido no da acceso").
- **Repositorios:** el único lugar que habla con la base de datos. Permiten cambiar SQLite por PostgreSQL sin tocar los servicios.
- **Adaptadores:** cada servicio externo (Claude, generador de imágenes, correo) detrás de una interfaz, para poder cambiarlo o simularlo en pruebas.

Pila propuesta (se puede cambiar; ver las dudas abiertas del prompt): **Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic**, frontend en JavaScript con módulos y sin compilación. Python ya está instalado en el equipo del autor.

### 9.3 Base de datos (SQLite)
SQLite guarda todo en un archivo (`data/portal.db`): perfecto para desarrollo y para un piloto de un proyecto. Se usa SQLAlchemy y migraciones (Alembic) para que pasar a PostgreSQL sea solo cambiar `DATABASE_URL`.

| Grupo | Tablas |
|---|---|
| **Catálogo** (fuente única de verdad, reemplaza a `data.js`) | `projects`, `typologies`, `typology_plans`, `rooms`, `palettes`, `room_uses` |
| **Contenido del agente** | `room_drafts`, `ideas`, `idea_rooms`, `publish_flags`, `publications` (versiones con snapshot JSON), `availability` |
| **Imágenes** | `renders` (estado, ruta, proveedor, costo, hash del pedido) |
| **Clientes** | `clients`, `client_favorites`, `client_typology_interest`, `client_events` |
| **Operación** | `agents` (clave con hash), `outbox` (correos), `audit_log` |

El esquema detallado está en el prompt.

### 9.4 Claude y generación de imágenes

> **Importante:** la API de Claude **no genera imágenes**. Claude recibe texto e imágenes y responde con texto. Para crear los renders de los ambientes se usa **Google Gemini** (sus modelos de generación de imágenes), conectado detrás de una interfaz para poder cambiar de proveedor más adelante. Se necesita una clave de la API de Gemini (ver [`.env.example`](.env.example)).

Cómo se reparten el trabajo:

1. **Claude (interpretar):** convierte el pedido del agente ("opción para una familia con un bebé, tonos suaves") en una **ficha estructurada** (ambientes, uso, paleta, muebles, estilo), usando las medidas del ambiente y, opcionalmente, la imagen del plano.
2. **Claude (redactar):** escribe la descripción detallada que se le envía al generador de imágenes.
3. **Gemini (crear):** produce el render del ambiente. Puede recibir además una imagen de referencia (por ejemplo, el ambiente vacío) para respetar mejor la distribución.
4. **Claude (revisar, opcional):** mira el render y comprueba que respeta lo pedido (medidas, ventanas, muebles) antes de mostrarlo.

Cuidados:
- **Calidad:** generar una imagen fiel a partir de un plano es difícil; el modelo tiende a inventar proporciones y ventanas. Antes de construir todo, hacer una **prueba de calidad** con 5 o 6 ambientes y decidir el método (por ejemplo, generar a partir de una foto o un render base del ambiente vacío).
- **Costo:** guardar cada render con su costo, **reutilizar** los ya generados (mismo pedido = misma imagen) y fijar un **tope diario** de gasto.
- **Asíncrono:** generar en segundo plano (una cola de trabajos) y mostrar mientras tanto la ilustración de ejemplo.
- **Claves:** nunca en el navegador; solo en el servidor, vía `.env`.
- **Sin clave:** el sistema debe funcionar con un generador "falso" para desarrollo y pruebas.

### 9.5 Configuración (`.env`)
Todas las credenciales y ajustes viven en un archivo `.env` (nunca se sube a git). Hay un modelo en [`.env.example`](.env.example):

| Variable | Para qué |
|---|---|
| `APP_ENV`, `APP_HOST`, `APP_PORT`, `APP_SECRET_KEY`, `PUBLIC_BASE_URL` | La aplicación y los enlaces únicos |
| `DATABASE_URL` | Base de datos (`sqlite:///./data/portal.db`) |
| `INITIAL_AGENT_USERNAME`, `INITIAL_AGENT_PASSWORD` | Primer usuario agente (la clave se guarda con hash) |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANTHROPIC_MAX_TOKENS` | Claude |
| `IMAGE_PROVIDER` (`gemini` o `fake`), `GEMINI_API_KEY`, `GEMINI_IMAGE_MODEL`, `IMAGE_COST_PER_IMAGE_USD`, `IMAGE_DAILY_BUDGET_USD`, `RENDERS_DIR` | Generación de imágenes con Gemini |
| `EMAIL_PROVIDER`, `SMTP_*`, `EMAIL_FROM` | Correo |

### 9.6 API (resumen)
Versionada en `/api/v1`. Tres grupos:
- **Público:** catálogo, opciones publicadas, **registro de cliente**, y datos del cliente con su enlace único (favoritas, intereses, eventos).
- **Agente (con sesión):** login, clientes y su actividad, consulta por DNI, disponibilidad, borradores, ideas (con el asistente), publicar, renders y envío del enlace por correo.
- **Salud:** `/health` para saber si el servidor y la base están bien.

La documentación interactiva se genera sola (OpenAPI en `/docs`).

### 9.7 Seguridad y privacidad
- Claves de agentes con **hash** (nunca en texto plano); sesión por cookie segura.
- **Limitar intentos** en el registro y el login.
- El enlace único se busca en el servidor; **nunca** se devuelven datos de un cliente a quien solo conoce su DNI.
- Guardar la **versión del texto de autorización** y la fecha en que cada cliente la aceptó.
- Poder **eliminar a un cliente** y sus datos.
- **No usar datos de clientes reales** hasta tener servidor, respaldo y revisión legal (Ley 29733: finalidad, consentimiento específico para perfilado y publicidad, derecho de oposición; consultar si corresponde registrar el banco de datos).
- Los datos son de la inmobiliaria: no se venden ni se comparten con terceros.

### 9.8 Escalabilidad
- **Base de datos:** SQLite → PostgreSQL cambiando `DATABASE_URL` (migraciones ya listas).
- **Imágenes:** carpeta local → almacenamiento en la nube detrás de la misma interfaz.
- **Trabajos en segundo plano:** cola simple en la base → una herramienta de colas si crece la carga.
- **Varios proyectos:** el modelo ya tiene `projects`; todo cuelga de un proyecto.
- **Versionado de la API** para no romper al frontend cuando cambie.

## 10. Estándares de código y documentación

Principios para que el código lo entienda cualquier persona y crezca sin desorden:

- **Código limpio y necesario:** programar solo lo que se pide; sin código muerto, sin copias de lo mismo, sin "por si acaso".
- **Una responsabilidad por pieza:** cada clase y función hace una cosa y se nombra por lo que hace.
- **Nombres que explican:** sin abreviaturas crípticas; nada de números o textos "mágicos" sueltos (usar constantes y enumeraciones).
- **Funciones cortas** y con pocos parámetros; si no cabe en una pantalla, se divide.
- **Capas ordenadas:** rutas → servicios → repositorios/adaptadores. Las dependencias van hacia adentro; el negocio no conoce la base ni a Claude.
- **Clases bien ordenadas y documentadas:** cada clase con una descripción de su propósito, qué recibe y qué devuelve; cada función pública con su documentación; cada módulo con una cabecera que explica para qué existe.
- **Tipos explícitos** en Python (y JSDoc en el frontend).
- **Errores claros:** excepciones propias con mensajes entendibles; nada de `except` vacíos.
- **Configuración fuera del código:** todo lo que cambia entre entornos va en `.env`.
- **Pruebas:** las reglas de negocio con pruebas automáticas; cada arreglo de un error lleva su prueba.
- **Herramientas:** formateo y análisis automáticos (ruff), tipos (mypy) y pruebas (pytest) corriendo antes de cada cambio.
- **Documentación viva:** README siempre al día, decisiones importantes en `docs/adr/` (una nota corta por decisión) y la API documentada sola (OpenAPI).
- **Cambios pequeños y revisables,** con mensajes de commit que expliquen el porqué.

## 11. Cómo ejecutar el trabajo con Claude Code

1. Abre esta carpeta en **VS Code** y arranca Claude Code.
2. Abre [`docs/PROMPT_PRODUCCION.md`](docs/PROMPT_PRODUCCION.md), copia el contenido de la sección **"Prompt"** y pégalo en Claude Code.
3. Claude Code leerá este README y `CLAUDE.md`, creará el backend con SQLite, lo conectará a Claude y a un generador de imágenes, y **lo ejecutará** (instalar, migrar, cargar datos, pruebas y servidor), avanzando por hitos y verificando cada uno.
4. Antes de empezar, completa tu `.env` a partir de `.env.example` (las claves reales **solo** ahí).

## 12. Contexto de negocio

- **Quién paga:** la inmobiliaria o el asesor. **Quién lo usa:** el comprador, por enlace.
- **Valor de los datos:** contacto con autorización + intención (tipologías y paletas elegidas, actividad) permite priorizar leads, personalizar el seguimiento, entender gustos y recontactar con lo que sigue disponible. Los datos pertenecen a la inmobiliaria.
- **Cobro en estudio:** tarifa fija por proyecto (propuesta: USD 10,000), posiblemente con un bono pequeño por venta atribuida. Para justificarlo conviene medir resultados: leads, visitas agendadas, ventas atribuidas y costo por lead. Faltan datos reales (unidades, precios, margen).
- **Magna** (ficha en dkasa.com.pe, noviembre de 2026): en construcción, 11 pisos, 1 a 3 dormitorios, desde 35,10 m² y S/ 251,500, financia Interbank, sala de ventas de lunes a domingo de 10 a. m. a 6 p. m. **Precios y disponibilidad cambian**: confirmar con la sala de ventas.
- **Medidas por ambiente:** estimadas sobre los planos del tríptico (±10 a 15 cm), no oficiales. El dúplex (129,28 m²) figura en el tríptico pero no en la web ("hasta 68,61 m²"): confirmar con Dkasa.
- **Marca:** carmín `#C10230`, gris carbón `#303030`/`#424041`, fondo `#F4F8FB`, tipografía Kumbh Sans. **dkasa.pe** es otra empresa: no usar sus colores.

El documento de contexto original es `CONTEXTO_PROYECTO.md` (no está en el repositorio; conviene copiarlo a `docs/`).

## 13. Publicación de la demo en claude.ai

El prototipo está publicado como artefacto de claude.ai: <https://claude.ai/artifact/HYajau7P8WwBYkfXZfRwHJ>. Es solo una demo; en producción el portal se aloja en un servidor propio.

- La página publicada es `index.html` **sin** `<!doctype>`, `<html>`, `<head>` ni `<body>`, con un `<title>` y el meta `claude:viewport-fit-sides`.
- Capacidades declaradas al publicar (no están en el código): `db` (lectura para todos, escritura solo para Editores en `published`) y `user`.
- Restricciones de la plataforma: sin `fetch` a otros sitios, scripts solo de CDN permitidos, rutas solo con hash plano.
- Quien abre el enlace sin cuenta de claude.ai no puede leer la base compartida y ve el catálogo estándar.
- `PROJECT.publicUrl` debe coincidir con esa URL para que los enlaces únicos sean correctos.

## 14. Hoja de ruta

- **Fase 1 (hecha):** prototipo completo, simulado en el navegador.
- **Fase 2 (siguiente):** servidor con SQLite, inicio de sesión real, clientes y publicaciones persistentes, enlace único que funciona en cualquier dispositivo, asistente con Claude, generación de imágenes y envío de correos. Ver el prompt.
- **Fase 3:** puntaje de interés de los leads, embudo comercial (visita, separación, venta, perdido), inventario por unidad, tablero de retorno por proyecto y campañas segmentadas con consentimiento. Migración a PostgreSQL si crece la carga.
- **Legal:** validar con Dkasa el texto de autorización y el tratamiento de datos antes de usar datos reales.

## Créditos
Prototipo interno. Las imágenes de la fachada y los planos provienen del tríptico comercial de Magna (Dkasa) y se usan solo con fines de demostración.
