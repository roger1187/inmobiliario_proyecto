// Arranque del frontend (módulo ES).
//
// 1. Pide el catálogo a la API (GET /api/v1/catalog) y lo publica como los globales
//    PROJECT, TYPOLOGIES, USES y PALETTES, con la misma forma que tenía js/data.js.
// 2. Carga en orden los scripts clásicos que todavía no son módulos.
//
// Mientras tanto se muestra "Cargando…"; si algo falla, se muestra el error con un
// botón para reintentar (nunca una pantalla en blanco).

const CATALOG_URL = "/api/v1/catalog";

// El orden importa: cada script usa lo que definen los anteriores.
const CLASSIC_SCRIPTS = [
  "js/marca.js",
  "js/illustrations.js",
  "js/asistente.js",
  "js/escenas.js",
  "js/publicacion.js",
  "js/clientes.js",
  "js/graficos.js",
  "js/analitica.js",
  "js/clientes-analitica.js",
  "js/cliente.js",
  "js/proyectos.js",
  "js/app.js",
  "js/tipologias.js",
  "js/visibilidad.js",
];

const BRAND_SCRIPT = "js/marca.js";

const boot = {
  panel: document.getElementById("boot"),
  message: document.getElementById("boot-message"),
  retry: document.getElementById("boot-retry"),
};

/**
 * Pide el catálogo a la API.
 * @returns {Promise<{project: object, typologies: object[], uses: object, palettes: object[]}>}
 * @throws {Error} si la API no responde o devuelve un error.
 */
async function fetchCatalog() {
  const response = await fetch(CATALOG_URL, { headers: { Accept: "application/json" } });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.error?.message || `El servidor respondió ${response.status}.`);
  }
  return response.json();
}

/**
 * Publica el catálogo como globales, para los scripts clásicos.
 * @param {{project: object, typologies: object[], uses: object, palettes: object[]}} catalog
 */
function exposeCatalog(catalog) {
  window.PROJECT = catalog.project;
  window.TYPOLOGIES = catalog.typologies;
  window.USES = catalog.uses;
  window.PALETTES = catalog.palettes;
}

/**
 * Carga un script clásico y espera a que termine de ejecutarse.
 * @param {string} src ruta del script.
 * @returns {Promise<void>}
 */
function loadClassicScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.async = false;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`No se pudo cargar ${src}.`));
    document.body.append(script);
  });
}

function showLoading() {
  boot.panel.hidden = false;
  boot.panel.dataset.state = "loading";
  boot.message.textContent = "Cargando el proyecto…";
  boot.retry.hidden = true;
}

function showError(error) {
  boot.panel.dataset.state = "error";
  boot.message.textContent = `No se pudo cargar el proyecto. ${error.message}`;
  boot.retry.hidden = false;
}

async function start() {
  showLoading();
  try {
    exposeCatalog(await fetchCatalog());
    for (const src of CLASSIC_SCRIPTS) {
      await loadClassicScript(src);
      if (src === BRAND_SCRIPT) Brand.apply(PROJECT); // colores y textos antes de que se pinte nada
    }
    boot.panel.hidden = true;
  } catch (error) {
    showError(error);
  }
}

boot.retry.addEventListener("click", () => window.location.reload());
start();
