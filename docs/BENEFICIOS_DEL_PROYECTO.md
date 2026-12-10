# Beneficios del proyecto: portal inmobiliario con visualización de ambientes

Documento para entender **qué valor aporta** el portal y a quién. Parte de lo que el proyecto hace hoy (demo con el proyecto Magna de Dkasa) y distingue entre lo que ya existe y lo que todavía debe validarse.

> **Alcance de las afirmaciones.** Los beneficios descritos son consecuencias de cómo está construido el portal. **Todavía no hay mediciones reales** (visitas, conversión, costo por lead). Donde se habla de impacto comercial es una hipótesis a comprobar con un piloto. Las cifras de precios del proyecto Magna son referenciales y se confirman con la sala de ventas.

---

## 1. El problema que resuelve

Un plano no deja imaginar el departamento. El comprador ve líneas y medidas, y el asesor no sabe qué se imagina esa persona hasta la visita. Eso genera:

- visitas con poca intención clara;
- conversaciones genéricas, sin saber qué le gustó al cliente;
- mucho trabajo manual para preparar material por tipología.

## 2. La solución, en una frase

El portal toma los **planos** de cada tipología y muestra **cada ambiente amoblado**, con distintas paletas de color y usos (dormitorio, cuarto de bebé, escritorio…). El cliente elige sus favoritas y el asesor llega sabiendo qué le gustó.

## 3. Beneficios por quién lo usa

### 3.1 Para el comprador

| Beneficio | Cómo se logra |
|---|---|
| **Imaginar su futuro hogar** antes de visitarlo | Cada ambiente se ve con varias paletas y usos, no solo como plano |
| **Elegir a su ritmo, desde su casa** | Un enlace único por cliente le permite volver y seguir eligiendo |
| **Decidir con menos esfuerzo** | Explorador en ventana grande, con flechas, teclado y deslizar en celular |
| **Comunicar lo que le gustó** | Envía su selección al asesor por WhatsApp con un solo paso |
| **Privacidad** | La autorización de uso de datos es obligatoria; un DNI repetido no da acceso a datos de otra persona |

### 3.2 Para el asesor

| Beneficio | Cómo se logra |
|---|---|
| **Leads con intención clara** | Ve qué tipologías y paletas marcó cada cliente |
| **Seguimiento a la medida** | El panel de Clientes arma un mensaje de seguimiento (por ejemplo, «te gustó el Flat 3 dormitorios en paleta cálida y sigue disponible») |
| **Menos trabajo manual** | Registra clientes por DNI y les envía su enlace; el autocompletado es solo para agentes |
| **Control de lo que se muestra** | Decide qué opciones se publican; el cliente solo ve lo publicado |
| **Nuevas opciones sin diseñador** | Pide al asistente una opción («más enfocada a una familia con un bebé») y decide si vale para un ambiente o para todo el departamento |

### 3.3 Para la inmobiliaria (Dkasa)

| Beneficio | Cómo se logra |
|---|---|
| **Información de gustos para decidir** | Los gustos agregados por tipología y paleta orientan acabados y mensajes comerciales |
| **Marca coherente** | Colores, tipografía y logo de la empresa se configuran una vez y se reflejan en todas las pantallas |
| **Disponibilidad al día** | El agente marca cada tipología como disponible o agotada |
| **Trazabilidad** | Cada ingreso, pedido y cambio queda en la bitácora (`audit_log`) |
| **Control de acceso** | Roles: solo quien tiene `admin` edita proyecto y marca |
| **Escala por proyecto** | El modelo (proyecto → tipologías → ambientes → opciones) sirve para otros proyectos, no solo para Magna |

## 4. Beneficios técnicos y de operación

| Beneficio | Detalle |
|---|---|
| **Imágenes generadas por IA, a demanda** | Gemini genera la imagen de cada ambiente desde la planta de referencia; Claude interpreta pedidos y redacta nombres. Claude no genera imágenes |
| **Costo bajo control** | Existe un tope diario de gasto de imágenes (`IMAGE_DAILY_BUDGET_USD`) |
| **Arquitectura ordenada** | Rutas → servicios → repositorios y adaptadores, con el generador de imágenes detrás de una interfaz que permite cambiar de proveedor |
| **Base versionada** | El esquema cambia solo por migraciones (Alembic), con respaldo antes de cada actualización |
| **Despliegue repetible** | `actualizar.sh` respalda, actualiza, migra, reinicia y verifica; hay restauración de la base |
| **Respaldo diario** | Copia nocturna de la base al bucket de Google Cloud |
| **HTTPS** | Certificado automático con Caddy |
| **Arranque con un comando** | `iniciar.ps1` deja un entorno local con datos de demostración, sin datos de personas |
| **Sin dependencias pesadas en el frontend** | Sin Node ni compilación: archivos estáticos servidos por el propio backend |

## 5. Lo que ya existe y lo que falta

| Área | Estado |
|---|---|
| Pantallas del agente (proyectos, planos, visualizar, clientes) | Funcional |
| Versión del cliente (portada, explorador, registro, favoritas, enlace único) | Funcional |
| Login real de agentes y roles | Hecho en `version_1` |
| Catálogo y renders en base de datos | Hecho |
| Generación de imágenes con IA | Hecha en `version_1` (requiere claves y tiene costo) |
| Producción en Google Cloud | Desplegada |
| Envío de correos | Pendiente |
| Pruebas con clientes reales y medición de resultados | Pendiente |
| Texto legal (Ley 29733) | Genérico; **pendiente de validación del área legal de Dkasa** |
| Inventario por unidad | Pendiente: la disponibilidad se marca por tipología |

## 6. Cómo comprobar el beneficio (piloto sugerido)

Para pasar de hipótesis a evidencia, medir durante un periodo acordado:

1. **Registros** de clientes en el portal frente a los contactos habituales.
2. **Porcentaje de clientes que marcan favoritas** y que envían su selección al asesor.
3. **Visitas a sala de ventas** de clientes que usaron el portal, frente a los que no.
4. **Tiempo del asesor** por cliente en preparación y seguimiento.
5. **Costo de imágenes** (Gemini) por proyecto y por mes.

Sin estas mediciones no se debe prometer un aumento de ventas ni un costo por lead menor.

## 7. Modelo comercial (propuesta, sin validar)

La propuesta de análisis de negocio es una **tarifa fija por proyecto**, con USD 10,000 como cifra de partida. Es una propuesta de trabajo, no un precio acordado. Debe revisarse con el costo real de operación (VM, Gemini, soporte) una vez que termine la prueba gratuita de Google Cloud.

## 8. Límites y cuidados

- Las imágenes son **referenciales**: no son fotografías del departamento terminado.
- Los precios y la disponibilidad son referenciales y los confirma la sala de ventas.
- Con datos reales de clientes, aplican la Ley 29733 y la política de privacidad de Dkasa. El repositorio es público: **ningún dato de personas, `.env` ni credencial se sube a git**.
- La marca correcta es **dkasa.com.pe**; dkasa.pe es otra empresa.
