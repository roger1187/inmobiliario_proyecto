// Proyectos de la inmobiliaria (pantalla inicial) y su gestión por el administrador.
//
// Rutas (hash): #proyectos (lista de solo lectura, con «Entrar al proyecto»), y solo para el
// administrador: #admin-proyectos (Gestión de proyectos), #admin-proyectos-<proyecto> (editar los
// datos de uno) y #admin-inmobiliaria (Gestión de inmobiliaria: datos de la empresa, colores,
// tipografía y logo).
//
// El servidor vuelve a comprobar el rol y valida cada dato: esta pantalla solo muestra sus
// mensajes. Al guardar se vuelve a pedir el catálogo y se repinta el portal con los datos nuevos.
//
// API: GET /api/v1/projects, PUT /api/v1/projects/<slug>, GET/PUT /api/v1/agency (solo
//      administrador), PUT/DELETE /api/v1/agency/logo.

const ProjectsPanel = (() => {
  const API = "/api/v1";
  const MANAGE_HASH = "admin-proyectos";
  const BRAND_HASH = "admin-inmobiliaria";
  const MAX_LOGO_BYTES = 1024 * 1024;
  const LOGO_TYPES = ["image/png", "image/jpeg", "image/webp"];
  const MESSAGES = {
    session: "Tu sesión venció. Inicia sesión de nuevo.",
    forbidden: "Solo un administrador puede hacer este cambio.",
    network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
    server: "No se pudo completar la operación. Inténtalo de nuevo.",
    load: "No se pudieron cargar los datos del proyecto.",
    saved: "✓ Cambios guardados. Ya se ven en todo el portal.",
    stale: "Se guardaron, pero no se pudo actualizar la pantalla. Recarga la página.",
    logoType: "El logo debe ser una imagen PNG, JPG o WebP.",
    logoSize: "El logo pesa más de 1 MB.",
    logoSaved: "✓ Logo guardado.",
    logoRemoved: "✓ Logo quitado.",
    contrast: (ratio) =>
      `El texto blanco sobre el color principal es difícil de leer (contraste ${ratio.toFixed(1).replace(".", ",")}:1; lo recomendado es ${Brand.MIN_CONTRAST.toString().replace(".", ",")}:1 o más). Prueba un tono más oscuro.`,
  };
  const money = new Intl.NumberFormat("es-PE");
  const el = (id) => document.getElementById(id);
  const text = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  let projects = [];
  let agency = null;
  let options = null; // opciones de los selectores y de las áreas comunes (GET /projects/options)
  let flash = "";

  const isAdmin = () => !!getSession()?.isAdmin;

  // --- API ---

  async function request(path, options = {}) {
    try {
      const response = await fetch(`${API}${path}`, { headers: { Accept: "application/json" }, ...options });
      const body = response.status === 204 ? null : await response.json().catch(() => null);
      return { ok: response.ok, status: response.status, body };
    } catch {
      return { ok: false, status: 0, body: null };
    }
  }

  /** Mensaje en español para una respuesta que falló. */
  function errorText(result) {
    if (result.status === 0) return MESSAGES.network;
    if (result.status === 401) return MESSAGES.session;
    if (result.status === 403) return MESSAGES.forbidden;
    return result.body?.error?.message || MESSAGES.server;
  }

  async function load() {
    const [list, choices, owner] = await Promise.all([
      request("/projects"),
      request("/projects/options"),
      isAdmin() ? request("/agency") : Promise.resolve(null), // los datos de la empresa son solo del administrador
    ]);
    const failed = [list, choices, owner].find((r) => r && !r.ok);
    if (failed) return errorText(failed) || MESSAGES.load;
    projects = list.body;
    options = choices.body;
    agency = owner ? owner.body : null;
    return null;
  }

  /** Vuelve a pedir el catálogo para que planos, visualizar y cliente muestren los datos nuevos. */
  async function refreshPortal() {
    const result = await request("/catalog");
    if (!result.ok) return false;
    window.PROJECT = result.body.project;
    Brand.apply(PROJECT);
    renderPlanos();
    return true;
  }

  // --- Lista ---

  const factHtml = (value, label) => `<div><dt>${text(label)}</dt><dd>${text(value)}</dd></div>`;

  function contactHtml(project) {
    const rows = [];
    if (project.sales_phone) rows.push(`Teléfono: ${text(project.sales_phone)}`);
    if (project.sales_whatsapp) rows.push(`WhatsApp: ${text(project.sales_whatsapp)}`);
    return rows.length ? `<p class="pj-line">${rows.join(" · ")}</p>` : "";
  }

  /** Tarjeta de un proyecto; `action` es el botón que va a la derecha, aparte de los beneficios. */
  function projectCardHtml(project, action) {
    const amenities = project.amenities.map((a) => `<li>${text(a)}</li>`).join("");
    return `
      <article class="pj-card pj-card--split">
        <div class="pj-card-main">
          <div class="pj-card-head"><h2>${text(project.name)}</h2><span class="pj-status">${text(project.status)}</span></div>
          <p class="pj-addr">${text(project.address)}</p>
          <dl class="pj-facts">
            ${factHtml(project.floors, "Pisos")}
            ${factHtml(project.bedrooms_label, "Dormitorios")}
            ${factHtml(`${String(project.from_area).replace(".", ",")} m²`, "Áreas desde")}
            ${factHtml(`S/ ${money.format(project.from_price_pen)}`, "Precios desde")}
          </dl>
          <p class="pj-line">Atención: ${text(project.sales_hours)}</p>
          <p class="pj-line">Financiamiento: ${text(project.financing)}</p>
          ${contactHtml(project)}
          ${amenities ? `<ul class="pj-chips" aria-label="Áreas comunes">${amenities}</ul>` : ""}
        </div>
        <div class="pj-card-side">${action}</div>
      </article>`;
  }

  const enterAction = '<a class="btn btn-primary" href="#planos">Entrar al proyecto</a>';
  const editAction = (project) => `<a class="btn btn-primary" href="#${MANAGE_HASH}-${text(project.slug)}">Editar datos</a>`;

  function swatchesHtml(brand) {
    return Brand.relatedColors(brand)
      .map(({ name, hex }) => `<li><span style="background:${text(hex)}"></span><b>${text(name)}</b><code>${text(hex)}</code></li>`)
      .join("");
  }

  function renderList() {
    el("pj-tag").textContent = PROJECT.agency;
    el("pj-cards").innerHTML = projects.map((p) => projectCardHtml(p, enterAction)).join("");
    renderUnits();
  }

  /** Gráfico y matriz de departamentos de cada proyecto; la sección de uno sin cargar queda oculta. */
  function renderUnits() {
    const box = el("pj-units");
    box.replaceChildren();
    projects.forEach((p) => {
      const section = document.createElement("section");
      section.className = "un-section";
      section.hidden = true;
      section.innerHTML = `<h2>Departamentos · ${text(p.name)}</h2><p class="un-note">Precios y áreas referenciales: valídalos con la sala de ventas.</p><div class="un-body"></div>`;
      box.append(section);
      UnitsPanel.showReadOnly(section, p.slug);
    });
  }

  function renderManage() {
    el("pj-manage-cards").innerHTML = projects.map((p) => projectCardHtml(p, editAction(p))).join("");
  }

  // --- Formulario del proyecto ---

  const field = (id) => el(id);
  const clean = (id) => field(id).value.trim();
  const orNull = (value) => (value ? value : null);

  /** Llena un selector; si el valor guardado no está en la lista, se agrega para no perderlo a la vista. */
  function fillSelect(id, choices, current) {
    const values = choices.includes(current) ? choices : [current, ...choices];
    field(id).innerHTML = values.map((v) => `<option value="${text(v)}">${text(v)}</option>`).join("");
    field(id).value = current;
  }

  function fillAmenities(selected) {
    const all = [...options.amenities, ...selected.filter((a) => !options.amenities.includes(a))];
    field("pj-amenities").innerHTML = all
      .map((a) => `<label class="check"><input type="checkbox" value="${text(a)}"${selected.includes(a) ? " checked" : ""}> ${text(a)}</label>`)
      .join("");
  }

  const checkedAmenities = () => [...field("pj-amenities").querySelectorAll("input:checked")].map((i) => i.value);

  function fillProjectForm(project) {
    el("pj-edit-title").textContent = project.name;
    field("pj-name").value = project.name;
    fillSelect("pj-status", options.statuses, project.status);
    field("pj-address").value = project.address;
    field("pj-floors").value = project.floors;
    fillSelect("pj-bedrooms", options.bedrooms, project.bedrooms_label);
    field("pj-area").value = project.from_area;
    field("pj-price").value = project.from_price_pen;
    fillSelect("pj-hours", options.sales_hours, project.sales_hours);
    fillSelect("pj-financing", options.financing, project.financing);
    field("pj-phone").value = project.sales_phone || "";
    field("pj-whatsapp").value = project.sales_whatsapp || "";
    field("pj-url").value = project.public_url;
    fillAmenities(project.amenities);
    field("pj-registro").checked = project.registration_required;
    showFormError("pj-form-error", "");
  }

  function projectBody() {
    return {
      name: clean("pj-name"),
      status: field("pj-status").value,
      address: clean("pj-address"),
      floors: Number(field("pj-floors").value),
      bedrooms_label: field("pj-bedrooms").value,
      from_area: Number(field("pj-area").value),
      from_price_pen: Number(field("pj-price").value),
      sales_hours: field("pj-hours").value,
      financing: field("pj-financing").value,
      sales_phone: orNull(clean("pj-phone")),
      sales_whatsapp: orNull(clean("pj-whatsapp")),
      public_url: clean("pj-url"),
      amenities: checkedAmenities(),
      registration_required: field("pj-registro").checked,
    };
  }

  function showFormError(id, message) {
    el(id).hidden = !message;
    el(id).textContent = message || "";
  }

  async function submitProject(slug) {
    const button = el("pj-submit");
    button.disabled = true;
    const result = await request(`/projects/${encodeURIComponent(slug)}`, jsonRequest("PUT", projectBody()));
    button.disabled = false;
    if (!result.ok) return showFormError("pj-form-error", errorText(result));
    await finishSave(MANAGE_HASH);
  }

  const jsonRequest = (method, body) => ({ method, headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(body) });

  /** Tras guardar: repinta el portal con el catálogo nuevo y vuelve a `hash` mostrando el aviso. */
  async function finishSave(hash) {
    flash = (await refreshPortal()) ? MESSAGES.saved : MESSAGES.stale;
    if (location.hash.slice(1) === hash) await render(); // ya estamos ahí: no habría cambio de ruta
    else location.hash = "#" + hash;
  }

  // --- Formulario de inmobiliaria y marca ---

  const COLOR_FIELDS = ["primary", "secondary", "accent"];
  const DERIVED_KEY = { primary: "brand", secondary: "secondary", accent: "accent" }; // clave en Brand.derive

  function brandFromForm() {
    return Object.fromEntries(COLOR_FIELDS.map((name) => [name, clean(`br-${name}`)]));
  }

  /** El valor del texto siempre sale de la paleta: no se escribe a mano. */
  function syncColor(name) {
    el(`br-${name}`).value = el(`br-${name}-pick`).value.toUpperCase();
    updatePreview();
  }

  function updatePreview() {
    const brand = brandFromForm();
    const preview = el("br-preview");
    Object.entries(Brand.cssVariables(brand)).forEach(([name, value]) => preview.style.setProperty(name, value));
    preview.style.setProperty("--font-brand", Brand.fontStack(field("br-font").value));
    Brand.loadFont(field("br-font").value);
    el("br-swatches").innerHTML = swatchesHtml(brand);
    const primary = Brand.isHex(brand.primary) ? brand.primary : null;
    const ratio = primary ? Brand.contrast(primary, "#FFFFFF") : null;
    const low = ratio !== null && ratio < Brand.MIN_CONTRAST;
    el("br-contrast").hidden = !low;
    el("br-contrast").textContent = low ? MESSAGES.contrast(ratio) : "";
  }

  function renderLogo() {
    const box = el("br-logo-box");
    box.replaceChildren();
    if (agency.logo_path) {
      const img = document.createElement("img");
      img.src = agency.logo_path;
      img.alt = `Logo de ${agency.name}`;
      box.append(img);
    } else {
      box.textContent = "Sin logo";
    }
    el("br-logo-remove").hidden = !agency.logo_path;
    el("br-sample-logo").textContent = agency.name;
  }

  function fillBrandForm() {
    field("br-name").value = agency.name;
    field("br-legal").value = agency.legal_name || "";
    field("br-ruc").value = agency.tax_id || "";
    field("br-web").value = agency.website_url || "";
    field("br-email").value = agency.contact_email || "";
    field("br-phone").value = agency.contact_phone || "";
    field("br-address").value = agency.address || "";
    const colors = { primary: agency.brand_primary_color, secondary: agency.brand_secondary_color, accent: agency.brand_accent_color };
    COLOR_FIELDS.forEach((name) => {
      const value = colors[name] || Brand.derive(colors)[DERIVED_KEY[name]]; // sin acento guardado, se parte del calculado
      field(`br-${name}`).value = value;
      el(`br-${name}-pick`).value = value;
    });
    field("br-font").innerHTML = agency.available_fonts
      .map((font) => `<option value="${text(font)}">${text(font)}</option>`)
      .join("");
    field("br-font").value = agency.brand_font || agency.available_fonts[0];
    el("br-logo-msg").hidden = true;
    showFormError("br-form-error", "");
    renderLogo();
    updatePreview();
  }

  function agencyBody() {
    return {
      name: clean("br-name"),
      legal_name: orNull(clean("br-legal")),
      tax_id: orNull(clean("br-ruc")),
      website_url: orNull(clean("br-web")),
      contact_email: orNull(clean("br-email")),
      contact_phone: orNull(clean("br-phone")),
      address: orNull(clean("br-address")),
      brand_primary_color: orNull(clean("br-primary")),
      brand_secondary_color: orNull(clean("br-secondary")),
      brand_accent_color: orNull(clean("br-accent")),
      brand_font: orNull(field("br-font").value),
    };
  }

  async function submitAgency() {
    const button = el("br-submit");
    button.disabled = true;
    const result = await request("/agency", jsonRequest("PUT", agencyBody()));
    button.disabled = false;
    if (!result.ok) return showFormError("br-form-error", errorText(result));
    await finishSave(BRAND_HASH);
  }

  function showLogoMessage(message) {
    el("br-logo-msg").hidden = !message;
    el("br-logo-msg").textContent = message;
  }

  async function uploadLogo(file) {
    if (!LOGO_TYPES.includes(file.type)) return showLogoMessage(MESSAGES.logoType);
    if (file.size > MAX_LOGO_BYTES) return showLogoMessage(MESSAGES.logoSize);
    const form = new FormData();
    form.append("logo", file);
    const result = await request("/agency/logo", { method: "PUT", body: form });
    await afterLogoChange(result, MESSAGES.logoSaved);
  }

  async function removeLogo() {
    await afterLogoChange(await request("/agency/logo", { method: "DELETE" }), MESSAGES.logoRemoved);
  }

  async function afterLogoChange(result, success) {
    if (!result.ok) return showLogoMessage(errorText(result));
    agency = result.body;
    renderLogo();
    showLogoMessage((await refreshPortal()) ? success : MESSAGES.stale);
  }

  // --- Pantalla ---

  function sectionFor(hash) {
    if (hash === BRAND_HASH) return "brand";
    if (hash === MANAGE_HASH) return "manage";
    return hash.startsWith(`${MANAGE_HASH}-`) ? "edit" : "list";
  }

  function showSection(name) {
    el("pj-list-view").hidden = name !== "list";
    el("pj-manage-view").hidden = name !== "manage";
    el("pj-edit-view").hidden = name !== "edit";
    el("pj-brand-view").hidden = name !== "brand";
  }

  let editingSlug = null;

  /** Muestra la pantalla que corresponde al hash actual (las de administración, solo para administradores). */
  async function render() {
    const hash = location.hash.slice(1);
    const section = isAdmin() ? sectionFor(hash) : "list";
    const failure = await load();
    el("pj-error").hidden = !failure;
    el("pj-error").textContent = failure || "";
    el("pj-saved").hidden = !flash;
    el("pj-saved").textContent = flash;
    flash = "";
    if (failure) return showSection("list");
    if (section === "edit") {
      const slug = hash.slice(MANAGE_HASH.length + 1);
      const project = projects.find((p) => p.slug === slug) || projects[0];
      editingSlug = project.slug;
      fillProjectForm(project);
      UnitsPanel.show(project.slug);
    }
    if (section === "brand") fillBrandForm();
    if (section === "manage") renderManage();
    if (section === "list") renderList();
    showSection(section);
  }

  el("pj-form").addEventListener("submit", (e) => {
    e.preventDefault();
    submitProject(editingSlug);
  });
  el("br-form").addEventListener("submit", (e) => {
    e.preventDefault();
    submitAgency();
  });
  COLOR_FIELDS.forEach((name) => {
    const picker = el(`br-${name}-pick`);
    picker.addEventListener("input", () => syncColor(name));
    el(`br-${name}`).addEventListener("click", () => picker.showPicker?.()); // tocar el texto abre la paleta
  });
  el("br-font").addEventListener("change", updatePreview);
  el("br-logo-file").addEventListener("change", (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) uploadLogo(file);
  });
  el("br-logo-remove").addEventListener("click", removeLogo);

  return { render };
})();
