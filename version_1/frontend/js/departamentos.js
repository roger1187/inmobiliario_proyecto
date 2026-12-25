// Departamentos del proyecto (Administrador): cargar un CSV y ver la matriz piso × tipología.
//
// Vive dentro de «Gestión de proyectos · Editar datos». El archivo se revisa en el servidor sin
// guardar (vista previa) y solo al pulsar «Guardar carga» reemplaza los departamentos del proyecto.
// Las tipologías que no existan se crean «pendientes de plano»; el plano se sube en Gestión de planos.
// Los precios y las áreas son referenciales: se marcan «provisional» hasta validarlos.
//
// En «Proyectos» (solo lectura, cualquier usuario) se muestra el gráfico del proyecto (la matriz queda en Editar datos);
// si no hay departamentos cargados, esa sección se oculta.
//
// API: GET /api/v1/projects/<slug>/units, POST .../units/preview y PUT .../units (archivo CSV).

const UnitsPanel = (() => {
  const API = "/api/v1";
  const MESSAGES = {
    session: "Tu sesión venció. Inicia sesión de nuevo.",
    forbidden: "Solo un administrador puede cargar departamentos.",
    network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
    server: "No se pudo completar la operación. Inténtalo de nuevo.",
    empty: "Todavía no hay departamentos cargados. Descarga la plantilla, complétala y cárgala.",
    preview: "Vista previa del archivo: todavía NO se guardó nada. Revísala y pulsa «Guardar carga».",
    saved: "✓ Departamentos guardados.",
    problems: (n) => `El archivo tiene ${n === 1 ? "un problema" : `${n} problemas`}. No se guardó nada; corrígelos y vuelve a cargarlo.`,
    tooBig: "El archivo pesa más de 512 KB.",
    confirmReplace: "Al guardar se reemplazan todos los departamentos que ya estaban cargados en este proyecto.",
  };
  const MAX_BYTES = 512 * 1024;
  const TEMPLATE_NAME = "plantilla-departamentos.csv";
  const TEMPLATE =
    "dpto,tipologia,piso,precio,area_m2,estado,niveles\r\n" +
    "101,Flat 1 dormitorio,1,250000,35.10,provisional,1\r\n" +
    "102,Flat 3 dormitorios,1,400000,67.47,provisional,1\r\n";
  // Colores de la marca elegidos en Gestión de inmobiliaria (variables de marca.js); a partir de la
  // cuarta tipología se usan versiones más claras de los mismos colores.
  const TYPOLOGY_COLORS = [
    "var(--brand)",
    "var(--accent)",
    "var(--secondary)",
    "color-mix(in srgb, var(--brand) 55%, #fff)",
    "color-mix(in srgb, var(--accent) 55%, #fff)",
    "color-mix(in srgb, var(--secondary) 55%, #fff)",
  ];
  const colorOf = (index) => TYPOLOGY_COLORS[index % TYPOLOGY_COLORS.length];
  const STATUS = { provisional: "Provisional", oficial: "Oficial" };
  const money = new Intl.NumberFormat("es-PE");
  const decimal = new Intl.NumberFormat("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const el = (id) => document.getElementById(id);
  const text = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  let slug = null;
  let pending = null; // archivo ya revisado, a la espera de «Guardar carga»
  let overview = null;

  async function request(path, options = {}, projectSlug = slug) {
    try {
      const response = await fetch(`${API}/projects/${encodeURIComponent(projectSlug)}/units${path}`, { headers: { Accept: "application/json" }, ...options });
      return { ok: response.ok, status: response.status, body: await response.json().catch(() => null) };
    } catch {
      return { ok: false, status: 0, body: null };
    }
  }

  const failureText = (r) => (r.status === 0 ? MESSAGES.network : r.status === 401 ? MESSAGES.session : r.status === 403 ? MESSAGES.forbidden : r.body?.error?.message || MESSAGES.server);

  function showMessage(message, kind = "") {
    const box = el("un-message");
    box.hidden = !message;
    box.className = `pj-alert un-message${kind ? ` ${kind}` : ""}`;
    box.textContent = message || "";
  }

  function showProblems(result) {
    const list = result.body?.error?.details;
    const box = el("un-problems");
    box.hidden = !Array.isArray(list);
    box.innerHTML = Array.isArray(list) ? list.map((p) => `<li>${text(p)}</li>`).join("") : "";
    showMessage(Array.isArray(list) ? MESSAGES.problems(list.length) : failureText(result));
  }

  // --- Matriz ---

  const range = (values, format) => {
    const low = Math.min(...values);
    const high = Math.max(...values);
    return low === high ? format(low) : `${format(low)} – ${format(high)}`;
  };

  const priceText = (units) => {
    const prices = units.map((u) => u.price_pen).filter((p) => p !== null);
    return prices.length ? `S/ ${range(prices, (v) => money.format(v))}` : "Sin precio";
  };

  function cellHtml(floor, typology, units) {
    if (!units.length) return '<td class="un-empty">—</td>';
    const label = `Ver precios del piso ${floor} · ${typology.name}`;
    return `<td><strong>${units.length}</strong><button type="button" class="un-link" data-floor="${floor}" data-typology="${text(typology.code)}" aria-label="${text(label)}">${text(priceText(units))}</button></td>`;
  }

  /** Distribución: una barra por piso dividida por tipología, con el total al lado. */
  function barsHtml({ units, typologies }) {
    const floors = [...new Set(units.map((u) => u.floor))].sort((a, b) => b - a);
    const counts = (floor) => typologies.map((t) => units.filter((u) => u.floor === floor && u.typology_code === t.code).length);
    const widest = Math.max(...floors.map((f) => counts(f).reduce((a, b) => a + b, 0)));
    const legend = typologies.map((t, i) => `<span><i style="background:${colorOf(i)}"></i>${text(t.name)}</span>`).join("");
    const rows = floors
      .map((floor) => {
        const row = counts(floor);
        const total = row.reduce((a, b) => a + b, 0);
        const segments = row.map((n, i) => (n ? `<span style="flex:${n};background:${colorOf(i)}" title="${text(typologies[i].name)}: ${n}">${n}</span>` : "")).join("");
        return `<div class="un-floor"><span>Piso ${floor}</span><div class="un-bar" style="width:${(total / widest) * 100}%">${segments}</div><strong>${total}</strong></div>`;
      })
      .join("");
    return `<div class="un-legend">${legend}</div><div class="un-floors">${rows}</div>`;
  }

  function matrixHtml({ units, typologies }) {
    const floors = [...new Set(units.map((u) => u.floor))].sort((a, b) => b - a);
    const at = (floor, code) => units.filter((u) => u.floor === floor && u.typology_code === code);
    const head = typologies.map((t, i) => `<th scope="col"><i class="un-dot" style="background:${colorOf(i)}"></i>${text(t.name)}</th>`).join("");
    const rows = floors
      .map((floor) => {
        const cells = typologies.map((t) => cellHtml(floor, t, at(floor, t.code))).join("");
        const total = units.filter((u) => u.floor === floor).length;
        return `<tr><th scope="row">Piso ${floor}</th>${cells}<td class="un-total">${total}</td></tr>`;
      })
      .join("");
    const totals = typologies.map((t) => `<td>${units.filter((u) => u.typology_code === t.code).length}</td>`).join("");
    return `<div class="un-scroll"><table class="un-table"><thead><tr><th scope="col">Piso</th>${head}<th scope="col">Total</th></tr></thead><tbody>${rows}</tbody><tfoot><tr><th scope="row">Total</th>${totals}<td class="un-total">${units.length}</td></tr></tfoot></table></div>`;
  }

  function footerHtml({ units, typologies }) {
    return typologies
      .map((t) => {
        const own = units.filter((u) => u.typology_code === t.code);
        const levels = t.levels === 1 ? "1 piso" : `${t.levels} pisos`;
        const plan = t.has_plan ? "Plano cargado" : "Plano pendiente";
        return `<li><strong>${text(t.name)}</strong><span>${range(own.map((u) => u.area_m2), (v) => decimal.format(v))} m²</span><span>${levels}</span><span>${own.length} departamentos</span><span class="un-plan${t.has_plan ? " ok" : ""}">${plan}</span></li>`;
      })
      .join("");
  }

  function draw(data) {
    overview = data;
    const hasUnits = data.units.length > 0;
    el("un-result").hidden = !hasUnits;
    el("un-empty").hidden = hasUnits;
    if (!hasUnits) return;
    el("un-bars").innerHTML = barsHtml(data);
    el("un-matrix").innerHTML = matrixHtml(data);
    el("un-footer").innerHTML = footerHtml(data);
  }

  // --- Ventana con los precios de un piso y una tipología ---

  function openPrices(data, floor, code) {
    const typology = data.typologies.find((t) => t.code === code);
    const rows = data.units.filter((u) => u.floor === floor && u.typology_code === code);
    el("un-dialog-title").textContent = `Piso ${floor} · ${typology.name}`;
    el("un-dialog-rows").innerHTML = rows
      .map((u) => `<tr><th scope="row">${text(u.code)}</th><td>${u.price_pen === null ? "Sin precio" : `S/ ${money.format(u.price_pen)}`}</td><td>${decimal.format(u.area_m2)} m²</td><td>${STATUS[u.data_status] || text(u.data_status)}</td></tr>`)
      .join("");
    el("un-dialog").showModal();
  }

  // --- Acciones ---

  function downloadTemplate() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob(["﻿" + TEMPLATE], { type: "text/csv;charset=utf-8" }));
    link.download = TEMPLATE_NAME;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  const formOf = (file) => {
    const data = new FormData();
    data.append("file", file);
    return { method: "POST", body: data };
  };

  async function chooseFile(file) {
    pending = null;
    el("un-problems").hidden = true;
    el("un-save").hidden = true;
    if (file.size > MAX_BYTES) return showMessage(MESSAGES.tooBig);
    showMessage("Revisando el archivo…", "pj-alert--warn");
    const result = await request("/preview", formOf(file));
    if (!result.ok) return showProblems(result);
    pending = file;
    draw(result.body);
    el("un-save").hidden = false;
    showMessage(`${MESSAGES.preview} ${MESSAGES.confirmReplace}`, "pj-alert--warn");
  }

  async function save() {
    if (!pending) return;
    el("un-save").disabled = true;
    const result = await request("", { ...formOf(pending), method: "PUT" });
    el("un-save").disabled = false;
    if (!result.ok) return showProblems(result);
    pending = null;
    el("un-save").hidden = true;
    draw(result.body);
    showMessage(MESSAGES.saved, "un-ok");
  }

  /** Pide los departamentos guardados del proyecto y los muestra (al abrir «Editar datos»). */
  async function show(projectSlug) {
    slug = projectSlug;
    pending = null;
    el("un-save").hidden = true;
    el("un-problems").hidden = true;
    showMessage("");
    const result = await request("");
    if (!result.ok) return showMessage(failureText(result));
    draw(result.body);
  }

  el("un-template").addEventListener("click", downloadTemplate);
  el("un-file").addEventListener("change", (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) chooseFile(file);
  });
  el("un-save").addEventListener("click", save);
  /** Al pulsar un rango de precios dentro de `container` se abre el detalle de ese piso y tipología. */
  function bindPrices(container, getData) {
    container.addEventListener("click", (e) => {
      const button = e.target.closest(".un-link");
      if (button) openPrices(getData(), Number(button.dataset.floor), button.dataset.typology);
    });
  }
  bindPrices(el("un-matrix"), () => overview);
  el("un-dialog-close").addEventListener("click", () => el("un-dialog").close());

  /** Solo lectura: pinta el gráfico (sin la matriz) en `section`; si el proyecto no tiene departamentos, la oculta. */
  async function showReadOnly(section, projectSlug) {
    section.hidden = true;
    const result = await request("", {}, projectSlug);
    if (!result.ok || !result.body.units.length) return;
    const data = result.body;
    section.querySelector(".un-body").innerHTML =
      `<h3 class="un-sub">Distribución por piso</h3>${barsHtml(data)}<ul class="un-footer">${footerHtml(data)}</ul>`;
    section.hidden = false;
  }

  return { show, showReadOnly };
})();
