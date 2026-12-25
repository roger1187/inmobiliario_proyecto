// Arranque del frontend (módulo ES).
//
// 1. Pide el catálogo a la API (GET /api/v1/catalog) y lo publica como los globales
//    PROJECT, TYPOLOGIES, USES y PALETTES, con la misma forma que tenía js/data.js.
// 2. Carga en orden los scripts clásicos que todavía no son módulos.
//
// Mientras tanto se muestra "Cargando…"; si algo falla, se muestra el error con un
// botón para reintentar (nunca una pantalla en blanco).

const CATALOG_URL = "/api/v1/catalog";
const AGENCY_URL = "/api/v1/agencies";
const AGENCY_PATH = /^[a-z0-9-]+$/; // el enlace de cada inmobiliaria: /<identificador>
const UNKNOWN_AGENCY = "Esta dirección no corresponde a ninguna inmobiliaria de Planova. Revisa el enlace que te compartieron.";
const NO_PROJECT_YET = "Esta inmobiliaria todavía no tiene un proyecto cargado en Planova.";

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
  "js/clientes-prioridad.js",
  "js/clientes-ficha.js",
  "js/clientes-seguimiento.js",
  "js/cliente.js",
  "js/departamentos.js",
  "js/proyectos.js",
  "js/usuarios.js",
  "js/app.js",
  "js/tipologias.js",
  "js/visibilidad.js",
];

const BRAND_SCRIPT = "js/marca.js";

/** Error con un mensaje listo para mostrar tal cual; reintentar no lo arregla. */
class StartupError extends Error {}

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
 * Identificador de la inmobiliaria que viene en el enlace (el primer tramo de la dirección).
 * @returns {string | null} `null` si se entró por la dirección principal.
 */
function agencySlugFromPath() {
  const first = location.pathname.split("/").filter(Boolean)[0] || "";
  return AGENCY_PATH.test(first) ? first : null;
}

/**
 * Pide a la API el nombre y la marca de la inmobiliaria del enlace.
 * @param {string} slug identificador de la inmobiliaria.
 * @returns {Promise<{slug: string, name: string}>}
 * @throws {StartupError} si no existe ninguna inmobiliaria con ese identificador.
 * @throws {Error} si la API falla.
 */
async function fetchAgency(slug) {
  const response = await fetch(`${AGENCY_URL}/${slug}`, { headers: { Accept: "application/json" } });
  if (response.status === 404) throw new StartupError(UNKNOWN_AGENCY);
  if (!response.ok) throw new Error(`El servidor respondió ${response.status}.`);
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
  const final = error instanceof StartupError;
  boot.panel.dataset.state = "error";
  boot.message.textContent = final ? error.message : `No se pudo cargar el proyecto. ${error.message}`;
  boot.retry.hidden = final;
}

async function start() {
  showLoading();
  try {
    const slug = agencySlugFromPath();
    const agency = slug ? await fetchAgency(slug) : null;
    const catalog = await fetchCatalog();
    // El catálogo todavía es único: solo la inmobiliaria dueña del proyecto puede usarlo.
    if (agency && agency.name.trim().toLowerCase() !== catalog.project.agency.trim().toLowerCase()) {
      throw new StartupError(NO_PROJECT_YET);
    }
    window.AGENCY_SLUG = slug;
    exposeCatalog(catalog);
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
