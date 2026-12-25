// Marca de la inmobiliaria: colores, tipografía, logo y textos del proyecto.
//
// Nada de esto está fijo en el código: los valores salen de PROJECT (GET /api/v1/catalog) y
// los edita un administrador en "Proyectos". `Brand.apply(PROJECT)` se llama al arrancar y
// otra vez cada vez que se guardan cambios, y actualiza todas las pantallas a la vez.
//
// Los textos del HTML que dependen del proyecto llevan `data-bind="<clave>"` (y, si es un
// atributo en vez del texto, `data-bind-attr="<atributo>"`). Las claves están en `bindings()`.

const Brand = (() => {
  const PLATFORM_NAME = "Planova";
  const DEFAULT_FONT = "Kumbh Sans";
  const FONT_FALLBACK = "Inter, system-ui, sans-serif";
  const FONT_LINK_ID = "brand-font-link";
  const MIN_CONTRAST = 4.5; // mínimo WCAG AA para texto normal
  const WHITE = "#FFFFFF";
  const BLACK = "#000000";
  const MIX = { dark: 0.22, light: 0.4, tint: 0.9, soft: 0.95, accentDark: 0.25 };

  // --- Color ---

  const clamp = (n) => Math.max(0, Math.min(255, Math.round(n)));
  const toRgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const toHex = (rgb) => "#" + rgb.map((c) => clamp(c).toString(16).padStart(2, "0")).join("").toUpperCase();
  const isHex = (value) => /^#[0-9A-Fa-f]{6}$/.test(value || "");

  /** Mezcla `hex` con `other`; `amount` es la parte de `other` (0 a 1). */
  function mix(hex, other, amount) {
    const a = toRgb(hex);
    const b = toRgb(other);
    return toHex(a.map((c, i) => c + (b[i] - c) * amount));
  }

  function luminance(hex) {
    const [r, g, b] = toRgb(hex).map((c) => {
      const v = c / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  /** Relación de contraste WCAG entre dos colores (de 1 a 21). */
  function contrast(hexA, hexB) {
    const [hi, lo] = [luminance(hexA), luminance(hexB)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
  }

  /**
   * Colores relacionados que se calculan a partir de los colores base.
   * @param {{primary?: string, secondary?: string, accent?: string}} brand
   * @returns {{brand: string, dark: string, accent: string, light: string, tint: string, soft: string, secondary: string, onBrand: string}}
   */
  function derive(brand) {
    const primary = isHex(brand.primary) ? brand.primary.toUpperCase() : "#C10230";
    const secondary = isHex(brand.secondary) ? brand.secondary.toUpperCase() : "#303030";
    const accent = isHex(brand.accent) ? brand.accent.toUpperCase() : mix(primary, BLACK, MIX.accentDark);
    return {
      brand: primary,
      dark: secondary,
      secondary,
      accent,
      light: mix(primary, WHITE, MIX.light),
      tint: mix(primary, WHITE, MIX.tint),
      soft: mix(primary, WHITE, MIX.soft),
      onBrand: contrast(primary, WHITE) >= MIN_CONTRAST ? WHITE : BLACK,
    };
  }

  /** Lista de colores relacionados, con su nombre, para mostrarlos al editar la marca. */
  function relatedColors(brand) {
    const c = derive(brand);
    return [
      ["Principal", c.brand],
      ["Secundario", c.secondary],
      ["Acento", c.accent],
      ["Principal claro", c.light],
      ["Tinte", c.tint],
      ["Fondo suave", c.soft],
    ].map(([name, hex]) => ({ name, hex }));
  }

  /** Variables CSS de la marca (las mismas que usa styles.css). */
  function cssVariables(brand) {
    const c = derive(brand);
    return {
      "--brand": c.brand,
      "--brand-dark": c.dark,
      "--secondary": c.secondary,
      "--accent": c.accent,
      "--accent-hover": c.accent,
      "--brand-tint": c.tint,
      "--brand-soft": c.soft,
      "--on-dark-2": c.tint,
    };
  }

  // --- Tipografía ---

  function loadFont(name) {
    if (!name || name === DEFAULT_FONT) return; // la de Dkasa ya viene en index.html
    let link = document.getElementById(FONT_LINK_ID);
    if (!link) {
      link = document.createElement("link");
      link.id = FONT_LINK_ID;
      link.rel = "stylesheet";
      document.head.append(link);
    }
    link.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(name).replace(/%20/g, "+")}:wght@400;600;700&display=swap`;
  }

  const fontStack = (name) => `"${name || DEFAULT_FONT}", ${FONT_FALLBACK}`;

  // --- Textos y logo del proyecto ---

  const districtOf = (address) => String(address || "").split(",").pop().trim();

  /** Texto de cada clave `data-bind`, calculado con los datos actuales del proyecto. */
  function bindings(project) {
    const info = project.info;
    return {
      agency: project.agency,
      project: project.name,
      eyebrow: `${info.status} · ${districtOf(project.address)}`,
      chip: `${project.name} · ${districtOf(project.address)}`,
      "hero-alt": `Fachada del edificio ${project.name}`,
      "visit-title": `Conoce ${project.name} en la sala de ventas`,
      "visit-lead": `Te esperamos en ${project.address}. Horario de atención: ${info.hours} Ven con tu selección de ambientes y resolvemos tus dudas.`,
      "foot-project": `Proyecto ${project.name}, ${project.address}.`,
      consent: `Acepto el tratamiento de mis datos personales para recibir información sobre ${project.name}.`,
    };
  }

  function logoNode(project) {
    const logo = project.brand?.logo;
    if (!logo) return document.createTextNode(project.agency);
    const img = document.createElement("img");
    img.src = logo;
    img.alt = project.agency;
    return img;
  }

  function applyBindings(project) {
    const texts = bindings(project);
    document.querySelectorAll("[data-bind]").forEach((el) => {
      const key = el.dataset.bind;
      if (key === "logo") {
        el.replaceChildren(logoNode(project));
        el.setAttribute("aria-label", project.agency);
        return;
      }
      if (key === "project-agency") {
        const name = document.createElement("span");
        name.textContent = `· ${project.name}`;
        el.replaceChildren(document.createTextNode(`${project.agency} `), name);
        return;
      }
      if (!(key in texts)) return;
      const attr = el.dataset.bindAttr;
      if (attr) el.setAttribute(attr, texts[key]);
      else el.textContent = texts[key];
    });
  }

  /**
   * Aplica la marca y los textos del proyecto a toda la página.
   * @param {object} project el PROJECT del catálogo
   */
  function apply(project) {
    const brand = project.brand || {};
    const root = document.documentElement.style;
    Object.entries(cssVariables(brand)).forEach(([name, value]) => root.setProperty(name, value));
    loadFont(brand.font);
    root.setProperty("--font-brand", fontStack(brand.font));
    document.title = `${PLATFORM_NAME} · ${project.agency}`;
    applyBindings(project);
  }

  return { apply, derive, relatedColors, cssVariables, contrast, isHex, fontStack, loadFont, MIN_CONTRAST };
})();
