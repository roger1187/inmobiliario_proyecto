# Modelo de datos: clientes, seguimiento e insights

> **Estado (23-dic-2026):** las 15 tablas nuevas de las fases 1 a 4 están creadas en `portal.db` con las migraciones `0015` y `0016`. Están vacías: el portal sigue usando el navegador hasta que se escriban la API y los repositorios. Versión dibujada: `modelo-datos-clientes.html`.

Propuesta para llevar a la base de datos (`version_1/data/portal.db`, SQLite + Alembic) lo que hoy vive en el `localStorage` del navegador y lo que piden las pantallas de la maqueta `frontend/mockup-clientes` (Panorama, Prioridades, Ficha del cliente, Seguimiento e Insights). **Es un diseño: no hay migración ni código todavía.** «Demanda y origen» queda fuera por ahora, pero los campos de origen ya están contemplados.

Convenciones (las mismas de `models.py`): nombres de tablas y columnas en inglés y `snake_case`; `id` entero; `created_at` y `updated_at` en todas las tablas salvo las de solo-agregar; estados como enumeraciones con restricción `CHECK`; textos de interfaz en español.

## 1. Cómo se relaciona con lo que ya existe

```mermaid
erDiagram
    real_estate_agencies ||--o{ projects : "comercializa"
    real_estate_agencies ||--o{ users : "emplea (asesores)"
    projects ||--o{ typologies : tiene
    typologies ||--o{ units : "se vende como"
    typologies ||--o{ rooms : tiene
    rooms ||--o{ room_renders : "opciones de imagen"

    projects ||--o{ clients : "pertenecen a"
    users |o--o{ clients : "asesor asignado"
    clients ||--o{ client_visits : "ingresos"
    client_visits ||--o{ client_room_views : "ambientes vistos"
    clients ||--o{ client_typology_views : "tipologías recorridas"
    typologies ||--o{ client_typology_views : ""
    clients ||--o{ client_typology_interests : "interés marcado"
    typologies ||--o{ client_typology_interests : ""
    clients ||--o{ client_favorites : "favoritas"
    rooms ||--o{ client_favorites : ""
    room_renders |o--o{ client_favorites : "opción"
    palettes |o--o{ client_favorites : "paleta"
    clients ||--o{ client_contacts : "contactos"
    users ||--o{ client_contacts : "los hace"
    clients ||--o{ client_notes : "notas"
    clients ||--o{ client_stage_changes : "cambios de etapa"
    clients ||--o{ sales_room_visits : "visitas a la sala"
    units |o--o{ sales_room_visits : "unidad de interés"
    clients ||--o{ client_tasks : "tareas"
    clients ||--o{ client_score_snapshots : "puntaje por día"

    projects ||--o{ insight_runs : "corridas del agente"
    insight_runs ||--o{ insights : "hallazgos"
    insights ||--o{ insight_feedback : "útil o descartado"
    users ||--o{ insight_feedback : ""
```

Regla de pertenencia: **todo cliente tiene `project_id`**. Una misma persona que se registra en dos proyectos es dos filas (una por proyecto), así los datos de un proyecto nunca se mezclan con los de otro. Todo lo demás cuelga del cliente y hereda el proyecto a través de él.

## 2. Tablas nuevas

### 2.1 `clients` (cliente registrado)
| Campo | Tipo | Notas |
|---|---|---|
| `id` | int, PK | |
| `project_id` | FK → `projects.id` | Obligatorio. `ON DELETE RESTRICT`. |
| `assigned_user_id` | FK → `users.id`, nulo | Asesor que lo atiende. Habilita el filtro por asesor. |
| `dni` | texto(8) | Único junto con `project_id`. Dato personal. |
| `first_name`, `last_name` | texto; el apellido es opcional | |
| `email`, `phone` | texto | Celular de 9 dígitos; WhatsApp se arma con +51. |
| `access_token` | texto(32), único | Código largo y aleatorio del enlace único (el «hash» del enlace). Se guarda tal cual para que el asesor pueda copiarlo y reenviarlo. Decisión D1. |
| `consent_accepted` | bool | |
| `consent_at` | fecha y hora | Cuándo aceptó. |
| `consent_text_version` | texto | Versión del texto aceptado. **Texto legal pendiente de validar.** |
| `registration_channel` | enum | `web` (formulario público) o `agent` (lo registró un asesor). Hoy es `origen`. |
| `acquisition_medium` | enum, nulo | Cómo se enteró: `redes`, `web`, `referido`, `visita`, `otro`. Hoy es `medio`. |
| `district` | texto, nulo | Lista cerrada de distritos. |
| `age_range` | enum, nulo | `18-24`, `25-34`, `35-44`, `45-54`, `55+`. |
| `gender` | enum, nulo | `F`, `M`, `O`, `N`. |
| `has_family` | bool, nulo | |
| `stage` | enum | `nuevo`, `contactado`, `interesado`, `visita_agendada`, `negociacion`, `ganado`, `perdido`. Copia de la última fila de `client_stage_changes` para filtrar rápido. |
| `lost_reason` | enum, nulo | Si `perdido`: `precio`, `ubicacion`, `tiempo`, `otro`. |
| `first_visit_at` | fecha y hora, nulo | Primer ingreso. Evita recalcular «horas al primer ingreso». |
| `last_activity_at` | fecha y hora | Hoy es `ultima`. |
| `last_contacted_at` | fecha y hora, nulo | Último contacto del asesor. Habilita «sin contactar +48 h». |
| `anonymized_at` | fecha y hora, nulo | Si se atiende un pedido de borrado (D4). |
| `created_at`, `updated_at` | fecha y hora | |

Índices: `(project_id, dni)` único; `(project_id, stage)`; `(assigned_user_id, stage)`; `(project_id, created_at)`.

### 2.2 `client_visits` (ingresos al portal)
| Campo | Tipo | Notas |
|---|---|---|
| `id` | int, PK | |
| `client_id` | FK → `clients.id` | `ON DELETE CASCADE`. |
| `started_at` | fecha y hora | Hoy es el evento `visita`/`reingreso`. |
| `ended_at` | fecha y hora, nulo | De aquí sale la duración. |
| `device_type` | enum, nulo | `mobile`, `desktop`, `tablet`. **Dato nuevo.** |
| `is_first` | bool | Primer ingreso del cliente. |
| `agent_user_id` | FK → `users.id`, nulo | **Vacío: lo hizo el cliente. Con valor: lo hizo ese asesor «como el cliente»** (sala de ventas o revisando el enlace). Se guarda y se ve en la ficha, pero **no cuenta en ningún indicador**. |

Índice: `(client_id, started_at)`. Todo indicador filtra `agent_user_id IS NULL`. Alimenta embudo, ingresos por día, mapa de calor, recencia y frecuencia del puntaje.

### 2.3 `client_typology_views` (tipologías recorridas)
`id`, `client_id` (FK), `visit_id` (FK → `client_visits`, nulo), `typology_id` (FK → `typologies`), `viewed_at`, `seconds_spent` (nulo). Reemplaza `tipologias` y el evento `tipologia-vista`. Índice `(client_id, typology_id)`. Sirve para «volvió a la misma tipología 2 veces o más».

### 2.4 `client_typology_interests` (interés marcado)
`id`, `client_id` (FK), `typology_id` (FK), `marked_at`, `agent_user_id` (nulo; con valor lo marcó un asesor y no cuenta). Único `(client_id, typology_id)`. Es el «Marcó interés» del puntaje y del embudo.

### 2.5 `client_room_views` (ambiente y opción vista)
`id`, `visit_id` (FK), `client_id` (FK), `room_id` (FK → `rooms`), `render_id` (FK → `room_renders`, nulo: la opción que vio), `seconds_spent`, `viewed_at`. **Dato nuevo.** Habilita «ambiente que más miró», «Vio 4 ambientes · 3 min en Sala-comedor» y la línea de tiempo.

### 2.6 `client_favorites` (favoritas)
`id`, `client_id` (FK), `typology_id` (FK), `room_id` (FK → `rooms`), `render_id` (FK → `room_renders`, nulo), `palette_id` (FK → `palettes`, nulo), `created_at`, `agent_user_id` (nulo; con valor la guardó un asesor y no cuenta). Único `(client_id, room_id)`; quitar una favorita borra la fila. Restricción: debe venir `render_id` o `palette_id` (hoy la clave es una opción de imagen o `p:<paleta>`). Alimenta «ambientes más guardados» y «paletas favoritas».

### 2.7 `client_contacts` (contactos del asesor)
| Campo | Tipo | Notas |
|---|---|---|
| `id` | int, PK | |
| `client_id` | FK → `clients.id` | |
| `user_id` | FK → `users.id` | Asesor que contactó. |
| `channel` | enum | `whatsapp`, `llamada`, `correo`, `presencial`. |
| `direction` | enum | `saliente` o `entrante`. |
| `outcome` | enum, nulo | `sin_respuesta`, `respondio`, `interesado`, `no_interesado`, `reprogramar`. |
| `summary` | texto, nulo | Lo que se habló. |
| `contacted_at` | fecha y hora | |

Alimenta primer contacto en menos de 24 h, calientes contactados en 48 h, «sin contactar» y la línea de tiempo. Al insertar, se actualiza `clients.last_contacted_at`.

### 2.8 `client_notes` (notas del asesor)
`id`, `client_id` (FK), `user_id` (FK), `body` (texto), `created_at`. Solo se agregan (si se edita, queda registro). Alimenta «clientes sin ninguna nota».

### 2.9 `client_stage_changes` (historial de etapas)
`id`, `client_id` (FK), `user_id` (FK, nulo si lo sugiere el sistema), `from_stage`, `to_stage`, `suggested_by_system` (bool), `reason` (texto, nulo), `changed_at`. Solo se agregan. Alimenta el tablero y los cambios de etapa de la línea de tiempo.

### 2.10 `sales_room_visits` (visitas a la sala de ventas)
`id`, `client_id` (FK), `user_id` (FK, asesor que atiende), `unit_id` (FK → `units`, nulo: departamento que quiere ver), `scheduled_at`, `status` (`agendada`, `asistio`, `no_asistio`, `cancelada`, `reprogramada`), `notes`, `created_at`, `updated_at`. Da el +30 del puntaje, «visitas agendadas que asistieron» y la etapa `visita_agendada`.

### 2.11 `client_tasks` («Para hoy»)
`id`, `client_id` (FK), `assigned_user_id` (FK → `users`), `title`, `due_at`, `done_at` (nulo), `origin` (`manual` o `sistema`), `created_at`. Índice `(assigned_user_id, due_at)` y `done_at IS NULL`.

### 2.12 `client_score_snapshots` (puntaje por día)
`id`, `client_id` (FK), `score_date` (fecha), `score` (0–100), `band` (`caliente`, `tibio`, `frio`), `factors_json` (cuántos puntos dio cada regla), `rules_version` (texto). Único `(client_id, score_date)`. Un trabajo diario lo calcula. Alimenta la evolución a 30 días, el desglose de la ficha y la comparación «subió o bajó».

### 2.13 Insights del agente
**`insight_runs`** (una corrida del agente): `id`, `project_id` (FK), `triggered_by_user_id` (FK, nulo si fue programada), `trigger` (`manual` o `programada`), `status` (`en_curso`, `lista`, `fallida`), `started_at`, `finished_at`, `model` (texto), `input_summary_json` (las cifras agregadas enviadas, sin datos personales), `error_message` (nulo).

**`insights`** (un hallazgo): `id`, `run_id` (FK), `project_id` (FK, para filtrar rápido), `category` (`demanda`, `canal`, `embudo`, `seguimiento`, `oportunidad`, `horario`, `calidad_datos`), `severity` (`alta`, `media`, `oportunidad`, `info`), `confidence` (`alta`, `media`, `baja`), `title`, `finding`, `evidence_json` (lista de cifras), `recommended_action`, `data_sources` (texto), `data_ready` (bool: calculado con datos reales o estimado), `fingerprint` (huella para saber si ya salió en la corrida anterior), `is_new` (bool), `created_at`.

**`insight_feedback`**: `id`, `insight_id` (FK), `user_id` (FK), `value` (`util` o `descartado`), `created_at`. Único `(insight_id, user_id)`.

## 3. Cambios a tablas existentes
| Tabla | Cambio | Para qué |
|---|---|---|
| `units` | Agregar `status` (`disponible`, `reservado`, `vendido`), `status_changed_at` y, opcional, `sold_at` | Hoy no se sabe qué departamento está vendido. Hace falta para disponibilidad, demanda frente a oferta y el avance de ventas de los insights. |
| `audit_log` | Agregar acciones `client_viewed`, `client_stage_changed`, `client_contacted` | Bitácora de quién abre una ficha (la tabla ya registra usuario y sesión). Su `CHECK` de acciones se amplía en la migración. |
| `users` | Sin cambios | Los asesores ya existen; `assigned_user_id` y los contactos apuntan a ellos. |

## 4. De dónde sale cada dato de las pantallas
| Pantalla | Tablas que usa |
|---|---|
| Panorama | `clients`, `client_visits`, `client_typology_views`, `client_typology_interests`, `client_favorites`, `client_contacts`, `client_score_snapshots` |
| Prioridades | `client_score_snapshots`, `clients` (etapa, último ingreso), `sales_room_visits` |
| Ficha del cliente | `clients`, `client_visits`, `client_typology_views`, `client_room_views`, `client_favorites`, `client_contacts`, `sales_room_visits`, `client_stage_changes`, `client_notes`, `client_score_snapshots` |
| Seguimiento | `clients` (etapa, asesor), `client_tasks`, `client_contacts`, `sales_room_visits`, `client_notes` |
| Insights | `insight_runs`, `insights`, `insight_feedback`, más cifras agregadas de todo lo anterior y de `units` |

## 5. Equivalencia con lo que hoy está en el navegador
| `localStorage` (`Clients`) | Tabla nueva |
|---|---|
| `id`, `token`, `dni`, `nombre`, `apellido`, `email`, `celular`, `consentimiento` | `clients` |
| `origen` | `clients.registration_channel` |
| `medio`, `distrito`, `edad`, `genero`, `familia` | `clients.acquisition_medium`, `district`, `age_range`, `gender`, `has_family` |
| `creado`, `actualizado`, `ultima` | `created_at`, `updated_at`, `last_activity_at` |
| `actividad` con `visita` y `reingreso` | `client_visits` |
| `tipologias` | `client_typology_views` |
| `favoritas` | `client_favorites` |
| Disponibilidad por tipología (`disponibilidad`) | `units.status` (ahora por departamento) |

## 6. Decisiones que hay que tomar
- **D1. Enlace único del cliente (decidido para la primera versión).** El código se guarda tal cual en `clients.access_token`. En la ficha del cliente el asesor tiene un botón «Copiar enlace» para reenviárselo por WhatsApp. El código debe ser largo y aleatorio (no deducible del DNI), único, y poder **regenerarse** si se filtra o el cliente lo pierde. Nunca se muestra en listados ni en la bitácora. Queda abierto, para una versión posterior, guardar solo un hash y no poder recuperar el enlace.
- **D2. Una fila por proyecto (decidido).** La misma persona en dos proyectos son dos registros de `clients`, cada uno con su enlace, su etapa y su historial. Es más simple y evita mezclar datos entre proyectos, pero no permite ver a una persona entre proyectos. Si más adelante hace falta, se agrega una tabla `persons` por encima de `clients`.
- **D3. Privacidad en Insights.** A Claude solo se le envían cifras agregadas. `input_summary_json` guarda exactamente eso, para poder auditar qué salió.
- **D4. Datos personales y consentimiento (por ahora indiferente, decisión del usuario).** Hay que definir plazo de conservación, borrado a pedido (`anonymized_at`) y quién ve el DNI. Los textos legales y plazos quedan **pendientes de validar** con el área legal; aquí solo se prevé dónde guardarlos.
- **D5. Cálculo del puntaje.** Propuesta: trabajo diario que escribe `client_score_snapshots`, y recálculo al momento solo al abrir una ficha.
- **D7. Acciones de un asesor «como el cliente» (decidido).** Se guardan igual (para mostrarle sus favoritas y lo que vio) pero con `agent_user_id`, que además dice qué asesor fue. En `client_typology_views` basta el `visit_id`: se hereda de la visita.
- **D6. Un asesor por cliente (decidido).** El modelo asume un solo asesor asignado. Si hace falta más de uno, se cambia por una tabla de asignaciones.
## 7. Orden sugerido de migraciones (a partir de la `0015`)
1. `clients`, `client_visits`, `client_typology_views`, `client_typology_interests`, `client_favorites`, y `units.status`. Con esto el portal deja de depender del navegador.
2. `client_contacts`, `client_notes`, `client_stage_changes`, `sales_room_visits`, `client_tasks`. Habilitan Seguimiento y la ficha completa.
3. `client_room_views` y `client_score_snapshots`.
4. `insight_runs`, `insights`, `insight_feedback`.
