# Instrucciones para Claude en este proyecto

Portal inmobiliario (demo: proyecto Magna de Dkasa). **Lee primero `README.md`**: explica qué hace cada pantalla, el modelo de datos, qué es simulado y dónde tocar para cada tarea.

## Cómo correrlo
- Sin Node y sin compilación: `python -m http.server 5173` desde esta carpeta y abrir <http://localhost:5173>.
- Agente de demostración: `rcaceres` o `arubio`, clave `123456`. Versión del cliente: `#cliente`.
- Si un cambio no se ve, el navegador tiene los scripts en caché: `Ctrl+F5`.

## Reglas del proyecto
- Interfaz y textos en **español (Perú)**. Scripts clásicos sin módulos: el **orden de carga** de `index.html` importa (`data → illustrations → assistant → publicacion → clientes → cliente → app`).
- Es un **prototipo sin servidor**: los clientes viven en `localStorage`. No presentar nada como "guardado" o "enviado" si no sale del navegador. Los puntos a reemplazar con un backend son `Clients` (`js/clientes.js`), `PubStore` (`js/publicacion.js`) y `generarOpcion` (`js/assistant.js`).
- **Privacidad:** el autocompletado por DNI es solo para agentes; un DNI repetido en el formulario público no debe revelar ni dar acceso a datos de otra persona; el enlace único usa un código aleatorio. No registrar datos personales reales mientras no haya servidor.
- No inventar textos legales, precios ni disponibilidad: marcar como pendiente de validar. La marca es **dkasa.com.pe** (carmín `#C10230`, Kumbh Sans); **dkasa.pe** es otra empresa.
- No depender del evento `close` de `<dialog>`: llamar a la limpieza explícitamente (`afterClose`/`closeEx` en `cliente.js`). Los diálogos `#reg` y `#cl-toast` van fuera de los contenedores `#client` y `#app`.
- Rutas solo con hash plano (`#nombre` con letras, números y guiones). `isClientHash` es `/^cliente($|-)/` para no confundir `#clientes` con `#cliente`.
- Probar siempre en ancho de escritorio y de celular (~375 px), sin desbordes horizontales.

## Mockup vs. version_1
- La raíz del proyecto es el **mockup**: no se modifica al construir producción. **Todo el desarrollo nuevo** (backend, frontend migrado, `.env`, datos, pruebas) vive en **`version_1/`**. Los estáticos del mockup se **copian**, no se mueven.

## Hacia producción (backend, SQLite, Claude e imágenes)
- El plan completo está en `docs/PROMPT_PRODUCCION.md` y la arquitectura objetivo en la sección 9 del `README.md`. Las variables de entorno están en `.env.example`; las claves reales van **solo** en `.env` (ignorado por git).
- **Claude no genera imágenes:** interpreta pedidos, redacta descripciones y revisa renders. Las imágenes las crea **Google Gemini** detrás de la interfaz `ImageGenerator` (variables `IMAGE_PROVIDER`, `GEMINI_API_KEY` y `GEMINI_IMAGE_MODEL` en `.env`). No escribas nombres de modelo de memoria: cambian con frecuencia; verifícalos contra la API y la documentación vigente.
- Capas: rutas → servicios (reglas de negocio) → repositorios y adaptadores. Sin lógica de negocio en las rutas; el dominio no importa infraestructura.

## Estándares de código (aplican a todo cambio)
- Programa solo lo necesario: sin código muerto ni duplicado. Una responsabilidad por clase y función; funciones cortas; nombres que explican.
- Sin textos o números "mágicos": constantes y enumeraciones.
- Clases ordenadas (constantes → constructor → públicos → privados) y **documentadas**: docstring en español en cada módulo, clase y función pública (qué hace, parámetros, qué devuelve, errores).
- Tipos explícitos (Python con `mypy`, frontend con JSDoc). Errores con excepciones propias, nunca `except` vacío.
- Configuración solo desde `.env` (leída en un único lugar). Esquema de base de datos solo por migraciones (Alembic).
- Código en inglés; documentación, comentarios y textos de interfaz en español.
- Antes de dar un cambio por terminado: `ruff`, `mypy` y `pytest` pasan, y se ejecutó la aplicación y se verificó el flujo afectado.

## Antes de dar algo por terminado (mientras no existan pruebas automáticas)
Recorre a mano los flujos de la sección 4 del `README.md` ("Cómo funciona"), en ancho de escritorio y de celular: agente (login, visualizar, publicar, clientes) y cliente (registro, explorar, favoritas, enlace único).
