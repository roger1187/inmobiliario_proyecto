# Prompt para crear la presentación del proyecto (Claude para PowerPoint)

Cómo usarlo:
1. Abre Claude para PowerPoint con una presentación en blanco.
2. Adjunta los archivos de la lista «Archivos que debes adjuntar» (abajo).
3. Pega todo el texto del bloque «Prompt» (entre las líneas de comillas triples).
4. Revisa el resultado antes de compartirlo, sobre todo cifras y textos legales.

## Archivos que debes adjuntar

Adjunta estos archivos desde la carpeta del proyecto (`proyecto_inmobiliario`):

| Archivo o carpeta | Para qué |
|---|---|
| `docs/BENEFICIOS_DEL_PROYECTO.md` | Contenido principal: beneficios, estado, piloto, límites |
| `README.md` | Contexto, funcionamiento y reglas de negocio |
| `version_1/README.md` | Estado técnico real de `version_1` |
| `assets/proyecto/fachada.jpg` | Portada y cierre |
| `assets/planos/` (`flat-1d.jpg`, `flat-3d.jpg`, `duplex-n1.jpg`, `duplex-n2.jpg`) | El «antes»: lo que hoy ve el comprador |
| `version_1/demo/plans/` (2 PNG) | Planos de referencia de la demo |
| `version_1/demo/renders/` (40 JPG, nombres como `flat-3d-dorm1-NN.jpg`, `duplex-social-13.jpg`) | El «después»: lo que se logra con el portal |

Si la herramienta limita la cantidad de adjuntos, sube primero los dos Markdown, la fachada, un plano por tipología y entre 8 y 12 renders (dormitorio, sala, cocina y baño de cada tipología).

## Prompt

```text
Eres un diseñador de presentaciones comerciales en español (Perú). Crea una presentación
en PowerPoint de 12 a 14 diapositivas que explique los beneficios del portal inmobiliario
con visualización de ambientes (demo: proyecto Magna de Dkasa).

FUENTES (léelas completas antes de empezar)
1. docs/BENEFICIOS_DEL_PROYECTO.md: es la fuente principal del mensaje.
2. README.md y version_1/README.md: contexto, flujos y estado real.
3. Las imágenes adjuntas: fachada, planos y renders de ambientes.
Usa SOLO la información de esas fuentes. No inventes cifras, clientes, resultados,
precios ni testimonios.

PÚBLICO Y OBJETIVO
- Público: directivos y equipo comercial de una inmobiliaria.
- Objetivo: que entiendan qué problema resuelve el portal, qué ven el cliente y el
  asesor, y qué se necesita para un piloto. Tono claro, comercial y sin tecnicismos.

ESTRUCTURA SUGERIDA (puedes ajustar el orden si mejora el relato)
1. Portada: título, subtítulo y la fachada del proyecto.
2. El problema: un plano no deja imaginar el departamento.
3. La solución en una frase: del plano al ambiente amoblado.
4. Del plano a la imagen: un plano junto a un render del mismo ambiente.
5. Qué ve el cliente: explorar, elegir favoritas, enlace único, enviar selección por WhatsApp.
6. Qué ve el asesor: panel de clientes, gustos, mensaje de seguimiento.
7. Qué obtiene la inmobiliaria: información de gustos, marca propia, trazabilidad, escala por proyecto.
8. Galería de ejemplos: 6 a 9 renders (sala, cocina, dormitorio y baño de distintas tipologías).
9. Cómo se crea una opción nueva: el asesor la pide en lenguaje natural y se genera la imagen.
10. Cómo funciona por dentro (una sola diapositiva, sin jerga): base de datos, imágenes con IA,
    despliegue en la nube, respaldo diario. Aclara que Claude interpreta pedidos y que las
    imágenes las genera Google Gemini.
11. Estado actual: qué ya funciona y qué falta (usa la tabla de estado del documento de beneficios).
12. Cómo comprobar el beneficio: el piloto sugerido con sus 5 métricas.
13. Límites y cuidados: imágenes referenciales, precios y disponibilidad a confirmar con la
    sala de ventas, privacidad de datos (Ley 29733), texto legal pendiente de validación.
14. Próximos pasos y cierre.

USO DE LAS IMÁGENES
- Usa los renders reales adjuntos como ejemplos de lo que se puede lograr. No los redibujes
  ni los modifiques.
- En la diapositiva 4, empareja un plano con renders de la misma tipología (por ejemplo,
  flat-3d con flat-3d-*, duplex con duplex-*).
- Mantén la proporción de cada imagen: sin deformar ni recortar de forma que se pierda el ambiente.
- Pon un pie de imagen corto («Imagen referencial generada con IA»).

DISEÑO
- Identidad de Dkasa: color principal carmín #C10230, tipografía Kumbh Sans (si no está
  disponible, usa una sans-serif limpia). La marca es dkasa.com.pe; dkasa.pe es otra empresa:
  no la menciones ni uses su violeta.
- Fondos claros, mucho espacio en blanco, una idea por diapositiva.
- Máximo 6 líneas por diapositiva y títulos que digan la conclusión (no solo el tema).
- Texto legible: mínimo 18 pt en el cuerpo. Buen contraste (texto blanco solo sobre carmín oscuro).
- Notas del orador en cada diapositiva, 2 a 4 frases, con lo que habría que decir en voz alta.

REGLAS DE CONTENIDO (importantes)
- No afirmes que el portal aumenta las ventas ni reduce el costo por lead: aún no hay
  mediciones. Preséntalo como hipótesis a validar con un piloto.
- Los USD 10,000 por proyecto son solo una propuesta de trabajo sin validar. Si los
  mencionas, di claramente que no es un precio acordado. Si dudas, déjalos fuera.
- No incluyas credenciales, direcciones IP, ID de proyecto de nube, correos ni claves.
- No muestres datos personales de ninguna persona.
- Marca como «pendiente de validar» cualquier dato legal, de precios o de disponibilidad.

ENTREGA
- La presentación completa en el archivo abierto.
- Al terminar, dime en 5 líneas: qué diapositivas llevan imágenes, qué supuestos hiciste
  y qué datos debo revisar antes de presentarla.
```

## Antes de presentar

- Confirma con Dkasa el uso de su marca, el nombre del proyecto y la fachada.
- Revisa que ninguna diapositiva afirme resultados comerciales que no estén medidos.
- Los renders son imágenes generadas con IA: indícalo en la presentación.
