# Propuesta: analítica, prioridad y seguimiento de clientes

Maqueta: [index.html](index.html) (se abre con doble clic o en `http://localhost:8000/mockup-clientes/index.html`).
Alcance: la sección **Clientes sin el Registro**, que no cambia.
Todos los nombres, cifras, estados y notas de la maqueta son **de ejemplo**. Nada se calcula todavía.

## 1. Qué problema resuelve

Hoy el panel de clientes responde «¿cuánta gente hay y qué hizo?», pero no «¿a quién atiendo primero y qué le digo?». Con la misma información que ya guardamos se pueden contestar cuatro preguntas:

1. **¿Cómo va el interés?** Panorama con comparación contra el periodo anterior.
2. **¿A quién llamo primero?** Puntaje de prioridad con el motivo a la vista.
3. **¿Qué hizo este cliente y qué hago ahora?** Ficha con línea de tiempo y siguiente paso sugerido.
4. **¿Qué piden y de dónde vienen?** Demanda frente a oferta (precio y disponibilidad) y origen de los clientes.

## 2. Qué tenemos hoy

De `Clients` y `Analytics` (`js/clientes.js`, `js/analitica.js`):

| Dato | Se guarda hoy |
|---|---|
| Perfil: distrito, edad (rango), género, familia, cómo se enteró | Sí, opcional |
| Registro e ingresos (cada vez que abre su enlace), con fecha y hora | Sí |
| Tipología recorrida, interés marcado y favoritas (ambiente y paleta) | Sí |
| Embudo, horas al primer ingreso, mapa de calor, filtros del detalle | Sí, calculados |
| Tipologías, áreas y precios de los departamentos, disponibilidad | Sí, en el servidor (`units`) |

**Límite importante:** los clientes viven en el navegador (`localStorage`). Para seguimiento entre varios asesores hace falta que pasen al servidor (la fase H2 del README principal). Sin eso, solo la analítica del propio navegador funciona.

## 3. Las pantallas

El menú queda así: **Registro** (sin cambios) · Panorama · Prioridades · Ficha del cliente · Seguimiento · Demanda y origen. El «Detallado» actual se conserva como filtro avanzado dentro de Prioridades.

### 3.1 Panorama (mejora del Resumen)
- Cinco indicadores, cada uno con la diferencia frente a los días previos: nuevos, activos, **calientes**, **sin contactar más de 48 h** y horas al primer ingreso.
- Embudo con el **% que pasa de un paso al siguiente** y cuántos se pierden (hoy solo muestra el total por paso).
- Bloque «Qué necesita atención hoy»: cinco avisos accionables, cada uno con enlace a la ficha.
- El mapa de calor, ahora con un uso claro: elegir cuándo llamar.
- «Qué buscan» pasa de «favoritas por paleta» a interés por tipología, ambientes más guardados y paletas.

### 3.2 Prioridades
Lista ordenada por puntaje (0 a 100) con **el porqué** en etiquetas, la etapa y el siguiente paso. Filtros por rango (caliente, tibio, frío) y búsqueda. Detalle del cálculo en la sección 4.

### 3.3 Ficha del cliente (trazabilidad)
- **Línea de tiempo** agrupada por día: registro, ingresos (dispositivo y duración), tipologías recorridas, interés, favoritas, contactos del equipo, visitas a la sala, cambios de etapa y notas. Se puede filtrar entre portal y contacto del equipo.
- **Puntaje desglosado** (cuántos puntos da cada hecho) y su evolución en 30 días.
- **Siguiente paso sugerido** con un texto de WhatsApp para que el asesor lo revise. No se envía solo.
- Resumen de interés y notas del asesor.

### 3.4 Seguimiento
Tablero por etapa (**Nuevo → Contactado → Interesado → Visita agendada → Negociación**), lista «Para hoy» y cuatro indicadores de disciplina comercial (primer contacto en 24 h, calientes contactados en 48 h, asistencia a visitas, clientes sin notas). El asesor mueve la etapa a mano; el sistema solo **sugiere** el cambio.

### 3.5 Demanda y origen
- Por tipología: interesados, con favoritas, calientes, **departamentos disponibles** y precio desde, con una lectura («alta demanda, quedan pocos»). Es el cruce entre clientes y la carga de departamentos.
- Por medio de captación: cuántos entran, muestran interés y agendan visita. Dice qué canal trae mejores clientes y no solo más.
- Zonas de procedencia y calidad del perfil.

### 3.6 Insights (maqueta, solo para presentar)
Consejos para que **el asesor comercial mejore sus ventas**. Un agente con Claude revisa la cartera y la actividad del asesor, la compara con sus semanas anteriores y con el promedio del equipo (sin nombres), y escribe consejos con prioridad, confianza, cifras, **qué hacer** y los datos que usó (por ejemplo: clientes calientes sin contactar, tiempo de primer contacto, clientes estancados antes de la visita, mejores horarios y canales). «Analizar mi actividad» simula una nueva corrida; los consejos se filtran, se marcan como útiles o se descartan. Todo es de ejemplo y **no se construirá todavía** en el servidor. Pendientes de definir: qué ve la jefatura comercial y cómo se usan estas cifras para evaluar al equipo. A Claude solo viajarían cifras agregadas, y el agente sugiere, no actúa.

## 4. Cómo se prioriza (puntaje de interés)

Es un conjunto de **reglas simples y visibles**, no un modelo de predicción, porque todavía no hay ventas con las que entrenarlo.

| Señal | Puntos |
|---|---|
| Entró en los últimos 2 días | +25 |
| 4 o más ingresos en 14 días | +20 |
| Marcó interés en una tipología | +15 |
| Favoritas guardadas (+4 cada una, máximo 16) | hasta +16 |
| Volvió a la misma tipología 2 veces o más | +10 |
| Regresó después de 3 días o más sin entrar | +10 |
| Agendó visita a la sala de ventas (dato nuevo) | +30 |
| Más de 30 días sin entrar | −10 |

Rangos: **caliente** 70 o más, **tibio** 40 a 69, **frío** menos de 40. El puntaje máximo es 100.

- **No usa** género, edad, distrito, familia ni cómo se enteró. Esos datos sirven para entender al público, no para decidir a quién se atiende primero.
- **Se mide si sirve:** cada semana, qué % de calientes agenda visita frente a tibios y fríos. Si no hay diferencia, se ajustan las reglas.
- **Cuándo pasar a un modelo estadístico:** con unas 30 a 50 ventas cerradas y su historial. Antes sería aparentar precisión que no existe. Por eso la maqueta lo llama «guía», no «probabilidad de compra».

## 5. Qué datos nuevos hacen falta

| Dato | Para qué | Cómo se obtiene |
|---|---|---|
| Opción vista y tiempo en cada una | Saber en qué se detuvo | Evento desde la vista del cliente |
| Dispositivo y duración de cada ingreso | Línea de tiempo y análisis | Evento de ingreso |
| Contactos del asesor (llamada, WhatsApp) | Trazabilidad y «sin contactar» | El asesor los registra con un clic |
| Etapa del cliente y cambios de etapa | Tablero y embudo comercial | Manual, con sugerencias |
| Visita a la sala y asistencia | La señal más fuerte de intención | Manual |
| Notas y tareas | Seguimiento | Manual |
| Unidad vista (piso, precio) | Ofrecer un departamento concreto | Evento desde la vista del cliente |
| Presupuesto y motivo de pérdida | Entender por qué se pierde | Campos opcionales del asesor |

### Propuesta técnica (para cuando exista servidor)
- Una tabla **solo de inserción** `client_events` (cliente, tipo, datos, fecha, quién lo generó), igual en espíritu a `audit_log`. La línea de tiempo y el puntaje se calculan a partir de ella.
- Tablas `client_stage` (etapa vigente), `client_notes` y `client_tasks`.
- Servicio de puntaje en el backend (una función por regla, con constantes), para que el frontend solo lo muestre.
- Migraciones con Alembic. Rutas finas, reglas en servicios.

## 6. Privacidad y trato justo
- Los datos del cliente son personales (el DNI incluido). Solo los ve el equipo de la inmobiliaria; **quién abre una ficha queda en la bitácora**.
- El puntaje es interno: no se muestra al cliente ni se usa para negarle información.
- El texto legal de autorización para tratar datos de perfil sigue **pendiente de validar** con un abogado; esta propuesta no lo cambia.
- Definir cuánto tiempo se conserva la actividad de un cliente que no responde (propuesta: 12 meses sin actividad).

## 7. Propuesta por fases

| Fase | Contenido | Depende de |
|---|---|---|
| 1 | Panorama mejorado y Demanda y origen, con los datos actuales y el cruce con departamentos | Nada nuevo (funciona en el navegador) |
| 2 | Clientes y eventos en el servidor | H2 del plan de producción |
| 3 | Prioridades y ficha con línea de tiempo | Fase 2 |
| 4 | Seguimiento: etapas, contactos, notas, tareas | Fase 2 y decisiones del equipo comercial |
| 5 | Ajuste del puntaje con ventas reales | Ventas cerradas acumuladas |

## 8. Preguntas para decidir
1. ¿Las etapas del tablero son las correctas o el equipo usa otras?
2. ¿Un cliente tiene un asesor asignado o cualquiera lo atiende?
3. ¿Quién puede ver el puntaje: todo el equipo o solo administradores?
4. ¿Cuánto debe pesar una visita agendada frente a la actividad en el portal? En la maqueta pesa 30 puntos.
5. ¿Se quiere enviar los textos de WhatsApp desde el portal o solo copiarlos?

## 9. Cómo revisar la maqueta
1. Abre `index.html`. El menú de la izquierda cambia de pantalla.
2. En **Prioridades**, haz clic en una fila para abrir su ficha; en la ficha, el selector cambia de cliente.
3. Revísala también en ancho de celular (~375 px).
4. Las marcas «nuevo» indican lo que necesita datos que hoy no se guardan.
