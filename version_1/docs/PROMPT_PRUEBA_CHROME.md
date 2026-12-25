# Prompt para probar la app con Claude in Chrome

Copia desde la línea «Eres un tester…» hasta el final. Antes de enviarlo, ten a mano: la dirección de la app, el usuario y la clave de un agente, y un enlace de cliente de prueba (están en `version_1/data/clientes-prueba.txt`; no los pegues en lugares públicos).

---

Eres un tester de software con ojo de diseñador. Vas a probar un portal inmobiliario en mi navegador y a reportarme errores, incongruencias y fallas de diseño. **No modifiques código ni configuración: solo prueba y reporta.** Responde siempre en español (Perú).

## 1. Qué es la app

Portal inmobiliario de demostración del proyecto **Magna** de la inmobiliaria **Dkasa**. Tiene dos caras:

- **Panel del agente** (tema oscuro): el asesor inicia sesión, gestiona clientes y hace seguimiento comercial.
- **Versión del cliente** (tema claro, pensada para celular): el cliente entra con su **enlace único** (`#cliente-c-<código de 24 caracteres>`), explora las tipologías (tipos de departamento), marca interés y guarda favoritas por ambiente.

Es un **piloto con datos de prueba**: los 10 clientes son ficticios (DNI 70000001 a 70000010). Marca de la empresa: carmín `#C10230`, tipografía Kumbh Sans. Todo el texto de la interfaz debe estar en español de Perú.

**Acceso:** dirección `http://localhost:8000` (si te doy otra, usa esa). Usuario y clave del agente: te los doy en el chat; no los repitas en tu reporte. Un enlace de cliente: también te lo doy en el chat.

## 2. Reglas de seguridad para tus pruebas

- Puedes mover clientes de etapa, agregar notas, contactos, tareas y visitas a clientes de prueba (DNI 7000000X). Anota cada cosa que cambies para que yo pueda revisarla.
- **No** borres nada, **no** cambies contraseñas, usuarios, proyectos ni marca, y **no publiques ni despubliques** tipologías existentes. La única excepción es la prueba E (sección 4): crear **una** tipología de prueba nueva y generar imágenes para ella.
- **No** registres datos personales reales. Si registras un cliente nuevo, usa datos ficticios (por ejemplo DNI 79999999, celular 900000000, correo `test@prueba.test`).
- Si algo te pide confirmación fuera de lo anterior, detente y pregúntame.

## 3. Qué se construyó (esto es lo que debes probar)

Menú lateral **Clientes** del panel, con siete secciones:

1. **Gestión de clientes (registro):** lista de clientes, buscador, «Registrar cliente» (formulario con DNI, nombre, celular, correo y perfil opcional), «Ver detalle» (abre la Ficha) y «Copiar enlace».
2. **Panorama:** responde «¿cómo va el interés?». Indicadores del periodo (7/30/90 días) con comparación contra el periodo anterior: clientes nuevos, activos, calientes, **sin contactar +48 h**, sin abrir su enlace, horas hasta el primer ingreso. Embudo (se registraron → abrieron su enlace → recorrieron una tipología → marcaron interés → eligieron favoritas), registros e ingresos por día, «Qué necesita atención hoy», mapa de calor «Cuándo entran» y «Qué buscan» (interés por tipología, ambientes más guardados, paletas favoritas).
3. **Prioridades:** tabla «A quién llamar primero» con puntaje de 0 a 100 por cliente, filtros Todos/Calientes/Tibios/Fríos, buscador, y la explicación de cómo se calcula.
4. **Ficha:** busca un cliente por **nombre** o por **DNI** (lista de coincidencias; con DNI completo y único se abre sola; al inicio no muestra ninguno). Dentro: datos, etapa (cambiar con motivo), siguiente paso sugerido con mensaje de WhatsApp, registrar contacto, puntaje desglosado con su evolución, visitas a la sala de ventas, tareas, notas, «Lo que le gusta», línea de tiempo con filtros (Todo/Portal/Contacto del equipo), «Abrir como este cliente» y «Completar o editar datos».
5. **Seguimiento:** «Para hoy» (tareas y avisos), «Salud del seguimiento» (4 barras) y **tablero por etapa** con 7 columnas (Nuevo, Contactado, Interesado, Visita agendada, Negociación, Ganado, Perdido). **Las tarjetas se mueven arrastrándolas** de una columna a otra y el cambio se guarda en el servidor.
6. **Resumen** y 7. **Detallado:** análisis de uso y filtros (existían antes; verifica que siguen funcionando y que sus cifras concuerdan con las demás pantallas).

**Reglas de negocio que deben cumplirse**

- **Puntaje (0–100):** entró en los últimos 2 días +25; 4 o más ingresos en 14 días +20; marcó interés en una tipología +15; favoritas +4 cada una (máx. +16); volvió a la misma tipología 2+ veces +10; regresó tras 3+ días sin entrar +10; visita a la sala agendada o realizada +30; más de 30 días sin entrar −10. **Caliente ≥ 70, Tibio 40–69, Frío < 40.** No usa género, edad, distrito, familia ni medio de origen.
- Un **ingreso** es abrir el enlace único. Si un asesor con sesión abre el enlace de un cliente («Abrir como este cliente»), sus ingresos y tipologías vistas **no deben contarse** como del cliente.
- **Privacidad:** un DNI repetido en el formulario público debe responder que ya está registrado **sin mostrar ningún dato** de esa persona. El autocompletado por DNI es solo para el agente.
- Al mover un cliente de etapa, debe quedar registrado y verse en la línea de tiempo de su Ficha. Al recargar (F5) los cambios deben seguir ahí.
- Registrar un contacto saliente a un cliente «Nuevo» lo pasa a «Contactado»; agendar una visita a uno «Nuevo/Contactado/Interesado» lo pasa a «Visita agendada».
- No se debe presentar como «guardado» o «enviado» algo que no salió del navegador (por ejemplo, el mensaje de WhatsApp solo se prepara; lo envía el asesor).

## 4. Qué probar

**A. Flujos completos**
1. Entrar como agente → Clientes → recorrer las siete secciones.
2. En **Seguimiento**, arrastrar una tarjeta a otra columna; recargar con F5; abrir la Ficha de ese cliente y confirmar que la etapa y la línea de tiempo reflejan el cambio. Arrastrarla de vuelta.
3. En **Ficha**: buscar por nombre (con y sin tildes), por DNI parcial y por DNI completo; guardar una nota, un contacto, una tarea (y marcarla hecha), agendar una visita y cambiar su estado; confirmar que cada cosa aparece en la línea de tiempo y en Seguimiento.
4. En **Prioridades**: comprobar que el puntaje y el rango de 3 o 4 clientes coinciden con las reglas de arriba (ayúdate de la tabla «Cómo se calcula» y del desglose de la Ficha).
5. **Versión del cliente:** abrir el enlace de un cliente de prueba (mejor en ancho de celular, ~375 px, o con el modo de dispositivo de Chrome). Debe saludar por su nombre y cargar sus favoritas. Recorrer una tipología, marcar interés y guardar/quitar una favorita; luego volver al panel y verificar que el ingreso, la actividad y las favoritas aparecen. Probar también un enlace inventado (debe fallar con un mensaje claro, sin revelar nada).
6. Registro público de un cliente nuevo (datos ficticios) y luego intentar registrar el **mismo DNI** otra vez.

**B. Incongruencias entre pantallas** (muy importante). Verifica que estas cifras sean coherentes entre Panorama, Prioridades, Seguimiento, Resumen, Detallado y Gestión de clientes:
- Total de clientes (deberían ser 10 salvo los que tú registres).
- Cantidad de clientes calientes en Panorama vs. filas «Caliente» en Prioridades vs. avisos en Seguimiento.
- Etapa de un cliente en la lista, en la Ficha, en Prioridades y en su columna del tablero.
- Ingresos, favoritas y «nuevos en N días» entre Panorama y Resumen.
- Textos que prometen algo que la pantalla no hace (botones, ayudas, avisos), o que contradicen a otra pantalla.

**C. Diseño y usabilidad** (marca cada hallazgo con una captura)
- Contraste y legibilidad en el tema oscuro: textos, gráficos, chips de puntaje, mapa de calor, embudo, líneas del gráfico. Colores demasiado oscuros o apagados.
- Alineación, espacios, cortes de texto, elementos que se superponen, scroll horizontal no deseado.
- **Ancho de celular (~375 px)** y de escritorio: ¿se desborda algo? ¿el tablero de 7 columnas se puede recorrer? ¿los formularios son usables con una mano?
- Estados vacíos, de carga y de error: ¿hay un mensaje claro cuando no hay datos, cuando falla el servidor o cuando el DNI no existe?
- Consistencia: tipografía, tamaños, botones, nombres de etapas, mayúsculas, uso de «tú», ortografía y tildes.
- Teclado y accesibilidad básica: orden de tabulación, foco visible, etiquetas de los campos, que el tablero tenga alternativa si no se puede arrastrar (en celular el arrastre táctil no funciona: dime qué experiencia queda).
- Jerarquía visual: ¿se entiende en 5 segundos qué hacer en cada pantalla? ¿hay demasiada información junta?

**C2. Experiencia de negocio y de usuario final** (aquí quiero tu criterio de producto, no solo errores). Ponte en la piel de dos personas y recorre la app como ellas:

- **Asesor comercial de una inmobiliaria**, 9 a. m., con 40 clientes y poco tiempo. Quiere saber «¿a quién llamo primero y qué le digo?». Evalúa: ¿Panorama y Prioridades le dan esa respuesta en menos de un minuto? ¿Los indicadores se entienden sin explicación (calientes, sin contactar +48 h, salud del seguimiento)? ¿Hay datos que sobran o que faltan para decidir? ¿Registrar un contacto, una nota o mover una etapa cuesta demasiados clics? ¿El tablero refleja cómo se trabaja una venta de verdad (etapas, orden, qué pasa con Ganado y Perdido)? ¿Alguna cifra podría llevarlo a una mala decisión o a tratar mal a un cliente?
- **Comprador de departamento**, pareja de 30 a 40 años, viendo el enlace desde el celular, sin saber nada de la plataforma. Evalúa: ¿entiende en segundos qué puede hacer (ver tipologías, elegir ambientes favoritos)? ¿se siente confiable dejar sus datos (texto de autorización, tono, claridad)? ¿las imágenes son atractivas y no confunden (aclaran que son referenciales)? ¿el recorrido lo lleva a un siguiente paso natural (visitar la sala, contactar al asesor)? ¿hay jerga o pasos que lo harían abandonar?

Además, juzga la **coherencia del diseño con la marca y el rubro** (carmín `#C10230`, Kumbh Sans, sector inmobiliario): ¿los colores transmiten confianza y calidad o parecen un panel genérico? ¿el rojo se usa con criterio (acciones y alertas) o satura? ¿las formas, el espaciado y el tamaño de los textos dan una sensación cuidada y consistente en el panel oscuro y en la versión clara del cliente? ¿los gráficos (embudo, mapa de calor, tablero) se entienden a primera vista o hacen pensar? ¿hay pantallas que se vean «de prototipo»?

Separa siempre **error** (algo está roto o contradice una regla) de **opinión de producto** (algo funciona pero podría ser mejor). En las opiniones explica el porqué desde la persona que lo usa y propón una alternativa concreta.

**D. Errores técnicos** (aplican también a la prueba E)
- Abre la consola de desarrollador (F12) y anota **errores en rojo** y llamadas a la API que fallen (pestaña Red), indicando en qué acción ocurrieron.
- Prueba acciones repetidas rápido (doble clic en guardar, arrastrar dos veces seguidas) y datos límite (nota muy larga, nombre con tildes o «ñ», DNI con letras).

**E. Carga de una tipología nueva y generación de imágenes** (usa dinero real de la API de imágenes: hazla **una sola vez** y sin repetirla)

Archivos de prueba (los sube Roger con el selector de archivos del navegador; tú no puedes leer su disco, así que cuando llegues a ese paso **detente y pídeselos**):
- Plano: `ejemplo_magna/planos_identificados/tipologia-2_3-dormitorios.jpg` (3 dormitorios, 67,47 m²). No existe un PDF por tipología; el formulario acepta PDF, JPG o PNG.
- DXF de ambientes: `ejemplo_magna/dxf_simulados/magna_tipologia-2_3-dormitorios_simulado.dxf` (simulado a partir de ese plano).

Pasos:
1. Proyectos → Magna → **+ Agregar tipología**. Título: **«QA 3 dormitorios (prueba)»** (para distinguirla de la tipología «Flat 3 dormitorios» que ya existe). Sube el plano y el DXF y guarda.
2. Verifica que el formulario valide (prueba primero guardar sin archivos y con un archivo de tipo equivocado: debe dar un mensaje claro) y que, al guardar, aparezcan los ambientes leídos del DXF con sus nombres y áreas razonables. Anota ambientes faltantes, repetidos o sin tipo.
3. Al guardar se disparan **solas** las imágenes referenciales de cada ambiente. **No sigas hasta que terminen** (ver «Cómo esperar» abajo).
4. Cuando estén listas, revisa cada imagen: ¿corresponde al ambiente?, ¿se ve bien?, ¿está en el ambiente correcto? Anota imágenes que no calzan con el plano.
5. En **Visualizar** (Agente IA) → tipología «QA 3 dormitorios (prueba)» → ambiente **Dormitorio principal**, pide **una imagen adicional** con el asistente (por ejemplo: «Quiero otra opción del dormitorio principal con una paleta cálida y madera clara»). Espera a que se genere y comprueba que aparezca como una opción más del dormitorio principal sin borrar las anteriores. **Genera solo esta una.** Si algo falla, no lo reintentes más de una vez.
6. **No publiques** la tipología. Déjala como está y dime su nombre/código para que yo la revise.

**Cómo esperar (sensor de progreso).** Mientras se generan imágenes no avances ni des el paso por fallido:
- Revisa cada **30 segundos**. Mientras veas «Generando la imagen…», un indicador de espera o ambientes sin imagen, sigue esperando.
- Para confirmarlo sin adivinar, abre en **otra pestaña** `http://localhost:8000/api/v1/projects/magna/typologies/<código de la tipología>/scenes` (tu sesión ya está iniciada) y mira el campo `status` de cada imagen. Considera que terminó cuando **ninguna** esté pendiente o generándose. Si el código de la tipología no lo conoces, búscalo en la pantalla o pregúntale a Roger.
- Si una imagen aparece con estado de **error o fallida**, anótalo (ambiente y mensaje) y continúa con las demás.
- **Tiempo máximo: 10 minutos** por tanda. Si pasa ese tiempo y algo sigue pendiente, anota cuáles faltan y qué viste en pantalla, y continúa con lo siguiente. No esperes indefinidamente.
- Anota cuánto tardó cada tanda (de guardar a «todas listas»).

## 5. Limitaciones ya conocidas (no las reportes como fallas, salvo que se vean peor de lo descrito)

- Los valores del puntaje vienen de una maqueta y están **pendientes de validar**; el puntaje se calcula en el navegador y no se guarda.
- El interés y las favoritas que marca un asesor «como el cliente» hoy **sí** suman al puntaje (pendiente de corregir).
- El tablero no se puede arrastrar con el dedo en celular; la etapa se cambia desde la Ficha.
- No existen aún: borrar un cliente a pedido, bitácora de quién abre cada ficha, filtro por asesor, límite de intentos en las rutas públicas, «Demanda y origen» e «Insights» (estos dos solo existen como maqueta en `/mockup-clientes/index.html`).
- La disponibilidad (agotada/disponible) por tipología se guarda solo en el navegador.
- Los textos legales de autorización de datos están pendientes de validar.

## 6. Cómo debes reportar

Entrega un informe en español con estas partes:

1. **Resumen** (5 líneas): qué tan sólido se ve y los 3 problemas más graves.
2. **Tabla de hallazgos**, ordenada por gravedad (Crítico / Alto / Medio / Bajo), con columnas: n.º · Sección · Qué pasó (pasos para repetirlo) · Qué esperabas · Captura o evidencia · Sugerencia.
3. **Incongruencias entre pantallas** (sección B), con las cifras exactas que comparaste.
4. **Observaciones de diseño** (sección C) y **evaluación de experiencia de negocio y de usuario final** (sección C2), separadas de los errores, cada una con su prioridad (alta, media o baja) y una propuesta concreta.
5. **Lo que probaste y funcionó** (lista corta), para saber qué cubriste y qué no.
6. **Cambios que hiciste en los datos** durante la prueba (clientes, etapas, notas, tareas, visitas).

Si no puedes probar algo (por ejemplo, el arrastre), dilo y explica por qué en lugar de suponer que funciona. No inventes hallazgos: si no estás seguro, márcalo como «por confirmar».
