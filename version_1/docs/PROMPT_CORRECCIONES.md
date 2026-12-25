# Correcciones del portal Magna (Dkasa / Planova)

Eres el desarrollador de este proyecto. Vas a corregir los problemas que salieron en una prueba manual hecha el 24/12/2026 en `http://localhost:8000`, con sesión de administrador. Responde siempre en español (Perú).

La prueba se hizo desde el navegador, sin ver el código. Lo que dice «Evidencia» se observó en pantalla o en las respuestas de la API. Lo que dice «Causa probable» es una suposición: confírmala en el código antes de corregir.

## 1. Antes de empezar

Lee `version_1/README.md` y, en `version_1/docs/`, `PUNTAJE_CLIENTES.md`, `PENDIENTES_AUTOSUFICIENCIA.md`, `MODELO_DATOS_CLIENTES.md` y `PROMPT_PRUEBA_CHROME.md`.

Archivos que el README señala como relevantes:
- `version_1/frontend/js/clientes-prioridad.js`: reglas y cálculo del puntaje.
- `version_1/frontend/js/clientes.js`, `analitica.js`, `graficos.js`, `clientes-analitica.js`: clientes, cálculos y gráficos.
- `version_1/frontend/js/marca.js`: colores de la marca.
- `version_1/backend/`: API, modelos, migraciones y pruebas.

## 2. Reglas de trabajo

- **No** modifiques el mockup de la raíz del repositorio; trabaja solo en `version_1/`.
- **No** ejecutes `python -m scripts.seed`: reemplaza el catálogo, borra las tipologías agregadas y descarta lo editado en pantalla.
- **No** generes imágenes ni llames a Gemini o Anthropic: gasta crédito real. Si necesitas probar, usa `IMAGE_PROVIDER=fake`.
- **No** borres clientes ni datos. Respalda `version_1/data/portal.db` antes de cualquier migración.
- **No** implementes lo que está en `PENDIENTES_AUTOSUFICIENCIA.md`, salvo que un punto de abajo lo pida.
- **No** cambies los valores del puntaje (25, 20, 15, 30…): solo corrige por qué no se aplican.
- No hagas commit ni push sin que te lo pida.
- Respeta el estilo del código existente y haz cambios pequeños.

## 3. Forma de trabajo

1. Revisa el código y muéstrame un plan corto: causa real de cada punto, archivos que tocarás y riesgos.
2. Espera mi visto bueno antes de la Fase 1, porque puede requerir una migración de datos.
3. Avanza por fases, en orden. Al cerrar cada una, corre las pruebas y dime qué cambió, qué probaste y qué quedó pendiente.
4. Agrega una prueba automática por cada error de las fases 1 y 2, cuando sea posible. En las del puntaje usa una fecha fija: el resultado cambia con el paso de los días.
   - Ojo: el puntaje se calcula **en el navegador** y el proyecto no tiene pruebas automáticas de JavaScript (no hay Node), así que un error de sintaxis puede pasar sin ser detectado. Mientras no se decida otra cosa (ver «Decisiones que son mías»), prueba el puntaje con un navegador sin interfaz (por ejemplo Edge en modo `--headless`) y agrega una verificación de que los scripts de `frontend/js/` cargan sin errores.

---

## FASE 1. Crítico: horas y puntaje

### 1.1 Las horas salen adelantadas 5 horas
- **Evidencia:**
  - Agendé visitas a la sala para el 20 y el 28 de diciembre a las 10:00 a. m. La API las devolvió como `2026-12-20T15:00:00` y `2026-12-28T15:00:00`, y la Ficha muestra 3:00 p. m.
  - Un contacto registrado a la 1:48 p. m. aparece en la línea de tiempo a las 6:48 p. m.
  - En el mapa de calor, ingresos hechos cerca de las 2 p. m. del jueves caen en la franja 18-21.
- **Causa probable:** el servidor guarda en UTC y entrega la fecha sin zona horaria; el navegador la interpreta como hora local.
- **Qué hacer:** definir una sola convención (guardar en UTC, entregar con `Z` y mostrar en `America/Lima`) y aplicarla en visitas, contactos, notas, tareas, etapas, ingresos, registros, gráficos por día y mapa de calor.
  - Corrígelo en **un solo punto**: la salida de la API (por ejemplo, un tipo de columna de SQLAlchemy que siempre devuelva fechas en UTC con zona), en lugar de parchar cada pantalla.
  - En el navegador, agrupa por día y por franja horaria usando `America/Lima` de forma explícita (hoy `analitica.js` y los gráficos usan la hora local de la computadora), para que el resultado no cambie según el equipo.
- **Sobre los datos existentes:** toda la base está en UTC, porque tanto el servidor como `scripts/seed_demo_clients.py` guardan con `datetime.now(UTC)`. Lo que no cuadra es la **intención** de las horas del seed: usa horas como 18 o 19 pensando en hora de Lima, pero se guardan como UTC. Son datos de prueba: **no apliques un desfase a la base**. Si hace falta, ajusta el script para que convierta desde Lima y vuelve a generar solo esos 10 clientes de prueba (con respaldo previo y sin tocar los datos que dejó la prueba, ver más abajo). Explícame el plan antes de tocar datos.
- **Listo cuando:** una visita agendada a las 10:00 a. m. se ve a las 10:00 a. m. en la Ficha y el tablero, también después de recargar, y una acción hecha ahora muestra la hora actual de Lima.

### 1.2 Quien acaba de entrar sale «Frío»
- **Evidencia:** Miguel Torres (DNI 70000006) entró tres veces ese momento, marcó interés y guardó una favorita. Salió con **29, Frío**: solo sumaron interés (+15), favorita (+4) y misma tipología (+10).
- **Esperado:** **84, Caliente**. Faltaron ingreso reciente (+25), 4 o más ingresos en 14 días (+20) y regreso tras 3 días o más (+10).
- **Causa (confirmada en el código):** la misma de 1.1. `Priority.score` en `clientes-prioridad.js` descarta los eventos con fecha posterior a «ahora» (función `upTo`), y con las horas adelantadas 5 horas los ingresos recién hechos quedan «en el futuro».
- **Qué hacer:** corregir 1.1 y, además, revisar esa exclusión: debe seguir sirviendo para calcular la evolución de 30 días de la Ficha, pero un reloj levemente desfasado no debe borrar ingresos recientes.
- **Listo cuando:** un ingreso recién hecho suma de inmediato en Prioridades, Panorama, Ficha y Seguimiento.

---

## FASE 2. Alto

**Orden dentro de la fase:** empieza por **2.3**, porque es un tema de privacidad (un enlace inválido deja ver los datos del cliente anterior en ese navegador). Si esa computadora la comparten varias personas, trátalo como Fase 1.

### 2.1 Se ignora el interés en tipologías sin plano
- **Evidencia:** Jorge Salazar (70000002) y Rosa Huamán (70000005) tienen interés guardado en `flat-3-dormitorios`, que está pendiente de plano y no aparece en el catálogo.
  - Prioridades muestra «—» y sugiere «Invitarlo a elegir una tipología».
  - Jorge sale con 45 y debía tener 60. Rosa sale con 20 y debía tener 35 (al 24/12/2026).
  - El embudo contaba 5 clientes con interés; los datos del servidor daban 7.
- **Qué hacer:** contar el interés aunque la tipología no esté en el catálogo publicado, en el puntaje, el embudo, «Interés por tipología», la lista de clientes, la Ficha y el paso sugerido.

### 2.2 La línea de tiempo dice «undefined»
- **Evidencia:** «Recorrió el undefined» y «Marcó que le interesa el undefined» en las fichas de Jorge y de Diego Campos (tipologías `flat-3-dormitorios` y `duplex`).
- **Qué hacer:** mostrar el nombre real de la tipología y, si no se encuentra, un texto claro. Nunca «undefined».

### 2.3 Un enlace inválido muestra al cliente anterior (privacidad)
- **Pasos:** en un navegador sin sesión de asesor, abrir el enlace de un cliente y después `#cliente-c-` con un código inventado.
- **Evidencia:** aparece «No encontramos este enlace», pero sigue «Hola, Miguel» con sus favoritas, y además se le registra un ingreso. El cliente activo queda en `localStorage` (`portal-magna-cliente-activo`).
- **Qué hacer:** ante un enlace inválido, limpiar el cliente activo, mostrar la vista general y no registrar ingresos. Agregar una opción visible para salir («No soy yo»).

### 2.4 El aviso de enlace inválido no se ve sin sesión previa
- **Evidencia:** el formulario de registro se abre encima y el aviso no se alcanza a ver.
- **Qué hacer:** mostrar el motivo dentro del formulario.

### 2.5 «Enviar mi selección por WhatsApp» no tiene destinatario
- **Evidencia:** el enlace es `https://wa.me/?text=…`. El proyecto tiene `sales_whatsapp` en `null`.
- **Qué hacer:** usar el WhatsApp de la sala de ventas. Si no está cargado, ocultar el botón al cliente y avisar al administrador. No inventes un número.

### 2.6 Los enlaces para clientes apuntan a `localhost`
- **Evidencia:** el mensaje sugerido de la Ficha lleva `http://localhost:8000/#cliente-c-…`, aunque el proyecto tiene el campo «Dirección web pública (para los enlaces de clientes)».
- **Qué hacer:** usar `public_url` en todos los enlaces de cliente (mensaje, copiar enlace, correo). Si falta, o si el asesor está entrando por `localhost` o por una IP de la red local, usar la dirección actual **y avisar en pantalla que es un enlace de pruebas**.
  - No lo elimines del todo: `baseUrl()` en `clientes.js` usa la dirección actual a propósito, para que los enlaces de los clientes de prueba funcionen desde el celular en la red local. Debe seguir permitiéndolo.
  - Según la prueba, `public_url` hoy contiene la dirección de una página de claude.ai (no lo verifiqué). No la cambies; yo te daré la correcta. Valida el formato al guardarla (que sea el portal y no otra página).

### 2.7 El buscador de la Ficha se traba al cambiar de cliente
- **Pasos:** abrir la ficha de Jorge y escribir el DNI de Diego (70000004).
- **Evidencia:** «Ningún cliente coincide», mientras la ficha de Jorge sigue visible. Si se borra el nombre, se vuelve a llenar solo. El asesor podría anotar en el cliente equivocado.
- **Qué hacer:** que un DNI completo abra a ese cliente aunque el nombre tenga texto. Preferible: un solo campo para nombre o DNI.

### 2.8 Textos y líneas ilegibles en el panel oscuro
- **Evidencia:** la curva «Evolución del puntaje», las iniciales del cliente, «Magna» y el aviso «Cliente ya registrado. Datos completados; puedes corregirlos.» se ven marrón casi negro sobre negro (contraste calculado cercano a 1,1:1).
- **Causa probable:** usan directamente el color principal de la marca, hoy `#230E01`.
- **Qué hacer:** derivar una variante clara para el tema oscuro, con al menos 4,5:1 en textos y 3:1 en gráficos, sea cual sea el color de la marca. Ojo: el carmín `#C10230` tampoco alcanza 4,5:1 sobre ese fondo.
- **Incluye lo ya parchado:** `css/agente-oscuro.css` fija `--chart-main: #C10230` para el embudo, las barras, el mapa de calor y la línea de «Ingresos». Sobre el fondo oscuro da cerca de 2,7:1, por debajo del 3:1 exigido para gráficos. Reemplázalo por una variante más clara.

---

## FASE 3. Medio

1. **Duplicados por doble clic.** Un doble clic en «Agregar tarea» creó dos tareas, y dos clics seguidos en «Guardar nota», dos notas. Bloquear el botón mientras guarda y revisar los demás formularios de la Ficha.
2. **Fechas de visita sin validar.** Se puede agendar en el pasado y marcar «Asistió» en una visita futura. Pedir confirmación en el primer caso e impedir el segundo, también en el servidor.
3. **Paso sugerido incoherente.** A Carmen Ríos (con visita agendada) y a Sergio Ramos (en Negociación, ya asistió) les sugiere «proponer una fecha para visitar la sala». Debe depender de la etapa y de las visitas, igual que el mensaje de WhatsApp.
4. **«Sin contactar +48 h» pierde clientes.** Al mover a un cliente nunca contactado de «Nuevo» a «Interesado», deja de contarse. Contar a todo cliente activo sin contacto, sin incluir Ganado ni Perdido.
5. **El embudo ignora el periodo.** Muestra lo mismo en 7, 30 y 90 días, en Panorama y Resumen. Propón filtrarlo o rotularlo «histórico».
6. **«Hoy» y «ayer» mal calculados.** El 24 de diciembre, un ingreso del 22 decía «ayer» y uno del 23, «hoy». Comparar días de calendario de Lima. También difieren Gestión de clientes y Prioridades: «hace 3 días» frente a «hace 2 días» para la misma clienta.
7. **Desborde en Gestión de clientes.** Cerca de 1050 px de ancho se cortan «Ver detalle» y «Copiar enlace», y aparece scroll horizontal. A 375 y 1440 px no pasa.
8. **Errores de red silenciosos (por confirmar).** Simulando una caída del servidor, el menú no cambió de pantalla ni mostró un mensaje. Reproducirlo con el servidor apagado y, si se confirma, mostrar un error con «Reintentar».
9. **Cifras que no cuadran.**
   - Resumen decía «9 favoritas guardadas» y la suma de Detallado era 13, porque no se cuentan las de imágenes realistas. Como mínimo, corregir el rótulo.
   - El Flat 1 dormitorio tiene 31,80 m² en planos y 35,10 m² en departamentos, y la portada dice «Áreas desde 35,10 m²». No elijas el valor: muéstrame de dónde sale cada uno.
   - El panel dice 6 ambientes y el cliente ve 4. Aclarar que son los visualizables.

---

## FASE 4. Bajo: textos y detalles

1. Mapa de calor: «Cuanto más oscuro el cuadro, más ingresos» es al revés en el tema oscuro. Usar «Cuanto más intenso».
2. Seguimiento dice que el portal «nunca cambia la etapa solo», pero sí lo hace al registrar un contacto o agendar una visita. El comportamiento es correcto; corregir el texto.
3. El registro público dice «Tus datos y tus favoritas se guardan en este dispositivo», pero van al servidor. Corregirlo sin redactar textos legales nuevos.
4. Crear y completar una tarea debe aparecer en la línea de tiempo.
5. En Agente IA, las etiquetas del ambiente y de las medidas se superponen sobre la imagen.
6. «24 dic..» con doble punto, «No contestó: No contestó» repetido, y «1 planos» y «1 tipologías» sin singular.
7. «Llamarlo» e «Invitarlo» también salen para clientas. Usar formas neutras: «Llamar», «Invitar».
8. La portada promete «distintas paletas de color», pero casi todos los ambientes tienen una sola imagen. Ajustar el texto a lo que hay.
9. En «Mis favoritas», la imagen realista elegida se muestra como un cuadro marrón. Mostrar la miniatura.

---

## FASE 5. Mejoras de diseño y experiencia

Son opiniones de producto, no errores. **No las implementes sin que yo elija cuáles.** Propón primero cómo las harías.

**Panel del asesor**
- Alta: en Prioridades, resumir «Por qué» a dos motivos y dejar visibles el siguiente paso, «WhatsApp» y «Registrar contacto».
- Alta: dar a los campos de la Ficha y al buscador de Prioridades el mismo estilo que los de Detallado.
- Media: subir las acciones principales de la Ficha y darle una dirección propia por cliente, para no perderla al recargar.
- Media: que Ganado y Perdido se vean sin desplazarse a 1440 px, o en un bloque plegable.
- Media: con muestras pequeñas, mostrar «10 frente a 1» en lugar de «▲ 900 %».
- Media: agrupar ingresos muy seguidos, porque recargar la página suma ingresos y puede inflar el puntaje.
- Baja: textos de los gráficos de al menos 12 px.

**Versión del cliente**
- Alta: dejar mirar antes de pedir el DNI, y enlazar la política de privacidad cuando exista.
- Alta: un botón siempre visible para agendar una visita o hablar con un asesor.
- Media: cambiar la jerga: «tipología» por «departamento», «Marcar tipología» por «Me interesa», «Referencial» por «Imagen referencial».
- Media: mostrar el precio referencial en la tarjeta de cada departamento.
- Baja: que el saludo no tape el botón principal ni el precio.

---

## Documentación por actualizar

- `MODELO_DATOS_CLIENTES.md` dice que las tablas están vacías y que no hay código; ya están en uso.
- `README.md` habla de tres secciones en Clientes (son siete) y de códigos de 14 y de 24 caracteres.
- `PROMPT_PRUEBA_CHROME.md` da por existente el «Flat 3 dormitorios», que está sin plano.

## Decisiones que son mías

Pregúntame cuando llegues a cada una; no las asumas:
1. Color de la marca: los documentos dicen `#C10230` y la app tiene `#230E01`.
2. WhatsApp de la sala de ventas y dirección web pública.
3. Área correcta del Flat 1 dormitorio.
4. Embudo filtrado por periodo o histórico.
5. Cliente «Cesa Valencia»: no es de los 10 ficticios y podría tener datos reales. No lo toques. Averigua **quién lo creó y cuándo** (en la tabla `clients`, solo lectura) y avísame sin repetir sus datos en el chat: si es una persona real, hay que decidir qué hacer porque el proyecto no admite datos personales reales mientras no haya servidor en producción.
6. Dónde se calcula el puntaje: hoy en el navegador (`clientes-prioridad.js`). Moverlo al servidor permitiría probarlo con fecha fija en `pytest` y usar la tabla `client_score_snapshots` para guardar su historial, pero es un cambio de alcance. Dame las dos opciones con su costo antes de elegir.

## Datos que dejó la prueba

Sirven para reproducir los errores. No los borres:
- **Diego Campos (70000004):** en Contactado, con 1 contacto, 2 notas iguales, 3 tareas «QA» y 2 visitas (no asistió y cancelada).
- **Miguel Torres (70000006):** en Nuevo, con 3 ingresos, 1 favorita e interés del 24 de diciembre.
- **Ñandú Peña QA (79999999):** cliente ficticio nuevo.

## Lo que ya funciona y no debe romperse

- Arrastrar tarjetas en el tablero y que el cambio persista al recargar.
- Contacto saliente a un cliente «Nuevo» → «Contactado»; visita agendada → «Visita agendada».
- Lo que mira un asesor «como el cliente» no suma ingresos ni tipologías vistas. **Excepción conocida y pendiente:** el interés y las favoritas que marque un asesor sí aparecen en el registro del cliente y hoy suman al puntaje (está en `PUNTAJE_CLIENTES.md`). No lo des por resuelto.
- Un DNI repetido en el registro público no revela ningún dato.
- Búsqueda con y sin tildes, y filtros de Prioridades y Detallado.
- Panel sin desborde de página a 375 px.

Empieza por leer los documentos y el código, y muéstrame el plan. No corrijas nada todavía.
