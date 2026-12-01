// Pantallas de análisis de clientes: «Resumen» (el vistazo general) y «Detallado» (filtros,
// gráficos de comportamiento y tabla). Los cálculos están en analitica.js y los gráficos en
// graficos.js. Al abrir un cliente se usa el detalle de ClientsPanel (clientes.js).

const ClientsAnalytics = (() => {
  const $a = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const n0 = (n) => Number(n).toLocaleString("es-PE");
  const PERIODS = [7, 30, 90];
  const TOP_DISTRICTS = 8;
  const RECENT_LIMIT = 8;
  const PAGE_SIZE = 25;
  const DETAIL_DAYS = 30;
  const FILTER_IDS = ["q", "genero", "edad", "distrito", "familia", "ingresos", "tipologia", "desde", "hasta"];
  const SORTS = {
    nombre: (c) => fullName(c).toLowerCase(),
    genero: (c) => optionLabel("genero", c.genero),
    edad: (c) => c.edad || "",
    distrito: (c) => c.distrito || "",
    ingresos: (c) => Analytics.visitCount(c),
    primera: (c) => Analytics.firstVisit(c) || "",
    ultima: (c) => Analytics.lastVisit(c) || "",
    favoritas: (c) => Analytics.savedFavorites(c),
  };
  const COLUMNS = [["nombre", "Cliente"], ["genero", "Género"], ["edad", "Edad"], ["distrito", "Distrito"], ["ingresos", "Ingresos"], ["primera", "Primera vez"], ["ultima", "Última vez"], ["favoritas", "Favoritas"]];

  let period = 30;
  let sort = { key: "ultima", dir: -1 };
  let limit = PAGE_SIZE;
  let bound = false;

  const dateText = (iso) => (iso ? new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "short" }) : "—");
  const familyText = (c) => (c.familia === "si" ? "Con familia" : c.familia === "no" ? "Sin familia" : "—");
  const hoursText = (h) => (h === null ? "—" : h < 1 ? "menos de 1 h" : h < 48 ? `${Math.round(h)} h` : `${Math.round(h / 24)} días`);
  const kpi = (value, label, note) => `<div><strong>${value}</strong><span>${esc(label)}</span>${note ? `<small>${esc(note)}</small>` : ""}</div>`;

  // --- Resumen ---

  /** Distrito: los más frecuentes y, junto, «Otros distritos» y «Sin dato». */
  function districtItems(all) {
    const rows = Analytics.distribution(all, "distrito");
    const named = rows.filter((r) => r.value);
    const top = named.slice(0, TOP_DISTRICTS);
    const others = named.slice(TOP_DISTRICTS).reduce((n, r) => n + r.count, 0);
    const items = top.map((r) => ({ label: r.label, value: r.count }));
    if (others) items.push({ label: "Otros distritos", value: others });
    return [...items, { label: NO_DATA, value: rows.at(-1).count, muted: true }];
  }

  const profileBlock = (title, items, empty) => `<div><h3>${esc(title)}</h3>${Charts.hbars(items, empty)}</div>`;
  const fieldItems = (all, field) => Analytics.distribution(all, field).map((r) => ({ label: r.label, value: r.count, muted: r.muted }));

  function recentHtml(all) {
    const rows = Analytics.recentEvents(all, RECENT_LIMIT);
    if (!rows.length) return '<p class="cli-hint">Todavía no hay movimientos.</p>';
    return `<ol class="recent">${rows.map(({ t, client, event }) => `<li><time>${new Date(t).toLocaleString("es-PE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</time><span><strong>${esc(fullName(client))}</strong> · ${esc(ClientsPanel.eventText(event))}</span></li>`).join("")}</ol>`;
  }

  function renderSummary(all) {
    if (!all.length) {
      $a("cli-an-summary").innerHTML = `<h2>Resumen de uso</h2><p class="cli-empty">Todavía no hay clientes. Registra uno en la sección <a href="#clientes-registro">Registro</a> o carga clientes de ejemplo para ver cómo se ve el análisis.</p>`;
      return;
    }
    const s = Analytics.summary(all, period);
    const t = Analytics.timeline(all, period);
    const first = Analytics.hoursToFirstVisit(all);
    $a("cli-an-summary").innerHTML = `
      <div class="an-head">
        <h2>Resumen de uso</h2>
        <div class="period" role="group" aria-label="Periodo">${PERIODS.map((d) => `<button type="button" class="tab" data-period="${d}" aria-pressed="${d === period}">${d} días</button>`).join("")}</div>
      </div>
      <div class="kpis">
        ${kpi(n0(s.total), "clientes registrados", `${n0(s.nuevos)} nuevos en ${period} días`)}
        ${kpi(n0(s.activos), `entraron en ${period} días`, "clientes distintos")}
        ${kpi(n0(s.ingresos), `ingresos en ${period} días`, "veces que abrieron su enlace")}
        ${kpi(s.activacion + "%", "abrió su enlace", "desde que se registró")}
        ${kpi(s.perfilCompleto + "%", "con perfil completo", "distrito, edad, género, familia y medio")}
      </div>
      <h3>Registros e ingresos por día</h3>
      ${Charts.line({
        labels: t.labels, titles: t.labels,
        series: [{ name: "Clientes nuevos", values: t.registros }, { name: "Ingresos a la plataforma", values: t.ingresos }],
        summary: `Línea de tiempo de los últimos ${period} días: ${s.nuevos} clientes nuevos y ${s.ingresos} ingresos.`,
      })}
      <p class="cli-hint">La primera vez que entran, la mitad lo hace en ${hoursText(first)} o menos después de registrarse.</p>
      <div class="ins-grid an-two">
        <div><h3>Del registro a las favoritas</h3>${Charts.funnel(Analytics.funnel(all))}</div>
        <div><h3>Últimos movimientos</h3>${recentHtml(all)}</div>
      </div>
      <h3>Quiénes son</h3>
      <div class="ins-grid">
        ${profileBlock("Distrito", districtItems(all))}
        ${profileBlock("Edad", fieldItems(all, "edad"))}
        ${profileBlock("Género", fieldItems(all, "genero"))}
        ${profileBlock("¿Tiene familia?", fieldItems(all, "familia"))}
        ${profileBlock("Cómo se enteraron", fieldItems(all, "medio"))}
      </div>`;
  }

  // --- Detallado ---

  const filters = () => Object.fromEntries(FILTER_IDS.map((id) => [id, $a("fl-" + id).value]));

  function fillSelect(id, options, keepNone = true) {
    const el = $a("fl-" + id);
    const current = el.value;
    const rows = options.map((o) => (Array.isArray(o) ? o : [o, o]));
    el.innerHTML = `<option value="">Todos</option>${rows.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("")}${keepNone ? `<option value="${Analytics.NONE}">${NO_DATA}</option>` : ""}`;
    if ([...el.options].some((o) => o.value === current)) el.value = current;
  }

  function fillFilters() {
    fillSelect("genero", CLIENT_OPTIONS.genero);
    fillSelect("edad", CLIENT_OPTIONS.edad);
    fillSelect("distrito", CLIENT_OPTIONS.distrito);
    fillSelect("familia", CLIENT_OPTIONS.familia);
    fillSelect("ingresos", Analytics.VISIT_BUCKETS.map(([label]) => [label, label]), false);
    fillSelect("tipologia", TYPOLOGIES.map((t) => [t.id, t.name]), false);
  }

  function sorted(list) {
    const get = SORTS[sort.key];
    return list.slice().sort((a, b) => {
      const x = get(a);
      const y = get(b);
      return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
    });
  }

  function tableHtml(list) {
    if (!list.length) return '<p class="cli-empty">Ningún cliente coincide con los filtros.</p>';
    const head = COLUMNS.map(([key, label]) => `<th scope="col" aria-sort="${sort.key === key ? (sort.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" data-sort="${key}">${esc(label)}<span aria-hidden="true">${sort.key === key ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</span></button></th>`).join("");
    const rows = sorted(list).slice(0, limit).map((c) => `
      <tr>
        <td><strong>${esc(fullName(c))}</strong><small>DNI ${esc(c.dni)} · ${esc(familyText(c))}</small></td>
        <td>${esc(optionLabel("genero", c.genero) || "—")}</td>
        <td>${esc(optionLabel("edad", c.edad) || "—")}</td>
        <td>${esc(c.distrito || "—")}</td>
        <td class="num">${Analytics.visitCount(c)}</td>
        <td>${dateText(Analytics.firstVisit(c))}</td>
        <td>${dateText(Analytics.lastVisit(c))}</td>
        <td class="num">${Analytics.savedFavorites(c)}</td>
        <td><button class="btn btn-ghost" type="button" data-cli-open="${c.id}">Ver detalle</button></td>
      </tr>`).join("");
    const more = list.length > limit ? `<button class="btn btn-ghost" type="button" id="fl-more">Mostrar más (${n0(list.length - limit)} restantes)</button>` : "";
    return `<div class="tbl-wrap"><table class="tbl"><thead><tr>${head}<th scope="col"><span class="sr">Acciones</span></th></tr></thead><tbody>${rows}</tbody></table></div>${more}`;
  }

  function renderResults(all) {
    const list = Analytics.filter(all, filters());
    const visits = list.reduce((n, c) => n + Analytics.visitCount(c), 0);
    const back = list.filter((c) => Analytics.visitCount(c) >= 2).length;
    const t = Analytics.timeline(list, DETAIL_DAYS);
    const heat = Analytics.heatmap(list);
    const hist = Analytics.visitHistogram(list);
    $a("fl-count").textContent = `${n0(list.length)} de ${n0(all.length)} clientes`;
    $a("fl-results").innerHTML = `
      <div class="kpis">
        ${kpi(n0(list.length), "clientes con estos filtros")}
        ${kpi(n0(visits), "ingresos en total")}
        ${kpi(list.length ? (visits / list.length).toFixed(1).replace(".", ",") : "—", "ingresos por cliente")}
        ${kpi(list.length ? Math.round((back / list.length) * 100) + "%" : "—", "volvieron (2 o más ingresos)")}
        ${kpi(hoursText(Analytics.hoursToFirstVisit(list)), "hasta su primer ingreso", "mediana desde el registro")}
      </div>
      <div class="ins-grid an-two">
        <div>
          <h3>Ingresos por día (últimos ${DETAIL_DAYS} días)</h3>
          ${Charts.columns({ labels: t.labels, values: t.ingresos, unit: "ingresos", summary: `Ingresos por día de los últimos ${DETAIL_DAYS} días: ${t.ingresos.reduce((a, b) => a + b, 0)} en total.` })}
        </div>
        <div>
          <h3>Cuántas veces entró cada cliente</h3>
          ${Charts.columns({ labels: hist.map((h) => h.label), values: hist.map((h) => h.count), unit: "clientes", summary: "Clientes según el número de veces que ingresaron." })}
        </div>
      </div>
      <h3>Cuándo entran</h3>
      <p class="cli-hint">Cuanto más oscuro el cuadro, más ingresos. Sirve para elegir cuándo llamar o escribir.</p>
      ${Charts.heatmap({ ...heat, unit: "ingresos", summary: "Ingresos por día de la semana y franja de 3 horas." })}
      <h3>Clientes</h3>
      ${tableHtml(list)}`;
  }

  function renderDetail(all) {
    fillFilters();
    renderResults(all);
  }

  // --- Eventos ---

  function bind() {
    $a("cli-an-summary").addEventListener("click", (e) => {
      const b = e.target.closest("[data-period]");
      if (!b) return;
      period = +b.dataset.period;
      renderSummary(Clients.all());
    });
    const refresh = () => { limit = PAGE_SIZE; renderResults(Clients.all()); };
    FILTER_IDS.forEach((id) => $a("fl-" + id).addEventListener(id === "q" ? "input" : "change", refresh));
    $a("fl-clear").addEventListener("click", () => {
      FILTER_IDS.forEach((id) => { $a("fl-" + id).value = ""; });
      refresh();
    });
    $a("fl-results").addEventListener("click", (e) => {
      const open = e.target.closest("[data-cli-open]");
      if (open) return ClientsPanel.openDetail(open.dataset.cliOpen);
      const by = e.target.closest("[data-sort]");
      if (by) {
        sort = { key: by.dataset.sort, dir: sort.key === by.dataset.sort ? -sort.dir : 1 };
        return renderResults(Clients.all());
      }
      if (e.target.closest("#fl-more")) { limit += PAGE_SIZE; renderResults(Clients.all()); }
    });
  }

  return {
    /** Pinta «Resumen» o «Detallado» con los clientes actuales. */
    render(sub) {
      if (!bound) { bound = true; bind(); }
      const all = Clients.all();
      if (sub === "resumen") renderSummary(all);
      if (sub === "detalle") renderDetail(all);
    },
  };
})();
