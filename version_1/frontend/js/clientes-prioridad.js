// Pantallas «Panorama» y «Prioridades» del panel de clientes.
//
// El puntaje (0 a 100) se calcula aquí con lo que el cliente hizo en el portal, usando los
// registros que entrega el servidor. No usa género, edad, distrito, familia ni medio de origen.
// «Visita agendada a la sala» (+30) y «sin contactar +48 h» usan el seguimiento del asesor
// (contactos y visitas a la sala), que se pide al servidor al abrir la pantalla.

const Priority = (() => {
  const DAY_MS = 86400000;
  const HOT_MIN = 70;
  const WARM_MIN = 40;
  const SCHEDULED_STATUSES = ["agendada", "asistio"];
  const RULES = {
    recent: { days: 2, points: 25, label: "Entró en los últimos 2 días" },
    frequent: { visits: 4, days: 14, points: 20, label: "Entró 4 o más veces en 14 días" },
    interest: { points: 15, label: "Marcó interés en una tipología" },
    favorite: { each: 4, max: 16, label: "Guardó favoritas (+4 c/u, máx. 16)" },
    repeat: { views: 2, points: 10, label: "Volvió a la misma tipología 2 veces o más" },
    comeback: { gapDays: 3, withinDays: 14, points: 10, label: "Regresó después de 3 días o más sin entrar" },
    room: { points: 30, label: "Agendó visita a la sala de ventas" },
    stale: { days: 30, points: -10, label: "Más de 30 días sin entrar" },
  };
  const BANDS = { hot: "Caliente", warm: "Tibio", cold: "Frío" };
  const bandOf = (score) => (score >= HOT_MIN ? "hot" : score >= WARM_MIN ? "warm" : "cold");
  const ageDays = (iso, at = Date.now()) => (at - new Date(iso).getTime()) / DAY_MS;
  const upTo = (rec, at) => (rec.actividad || []).filter((e) => new Date(e.t).getTime() <= at);

  function comeback(times, at) {
    for (let i = 1; i < times.length; i++) {
      const gap = (new Date(times[i]) - new Date(times[i - 1])) / DAY_MS;
      if (gap >= RULES.comeback.gapDays && ageDays(times[i], at) <= RULES.comeback.withinDays) return true;
    }
    return false;
  }

  function repeatedTypology(events) {
    const seen = {};
    events.filter((e) => e.tipo === "tipologia-vista").forEach((e) => { seen[e.typId] = (seen[e.typId] || 0) + 1; });
    return Object.values(seen).some((n) => n >= RULES.repeat.views);
  }

  /** ¿Tiene una visita a la sala agendada o ya realizada? (`visits`: las del cliente, del servidor). */
  const hasRoomVisit = (visits, at) => (visits || []).some((v) => SCHEDULED_STATUSES.includes(v.estado) && new Date(v.fecha).getTime() <= at + 30 * DAY_MS);

  /**
   * Puntaje de un cliente con el desglose de lo que sumó o restó.
   * @param {object} rec Registro del cliente (clientes.js).
   * @param {{at?: number, visits?: object[]}} [options] `at`: calcularlo como estaba en esa fecha
   *   (ms); `visits`: sus visitas a la sala de ventas.
   * @returns {{score: number, band: string, factors: {label: string, points: number}[]}}
   */
  function score(rec, { at = Date.now(), visits = [] } = {}) {
    const now = at >= Date.now() - 1000;
    const events = upTo(rec, at);
    const times = events.filter((e) => e.tipo === "visita").map((e) => e.t).sort();
    const last = times.at(-1);
    const favorites = now ? Analytics.savedFavorites(rec) : events.filter((e) => e.tipo === "favorita").length;
    const hasInterest = now ? Analytics.typologiesOfInterest(rec).length > 0 : events.some((e) => e.tipo === "tipologia-interes");
    const factors = [];
    const add = (rule, points) => { if (points) factors.push({ label: rule.label, points }); };
    if (last && ageDays(last, at) <= RULES.recent.days) add(RULES.recent, RULES.recent.points);
    if (times.filter((t) => ageDays(t, at) <= RULES.frequent.days).length >= RULES.frequent.visits) add(RULES.frequent, RULES.frequent.points);
    if (hasInterest) add(RULES.interest, RULES.interest.points);
    add(RULES.favorite, Math.min(favorites * RULES.favorite.each, RULES.favorite.max));
    if (repeatedTypology(events)) add(RULES.repeat, RULES.repeat.points);
    if (comeback(times, at)) add(RULES.comeback, RULES.comeback.points);
    if (hasRoomVisit(visits, at)) add(RULES.room, RULES.room.points);
    if (last && ageDays(last, at) > RULES.stale.days) add(RULES.stale, RULES.stale.points);
    const total = Math.max(0, Math.min(100, factors.reduce((n, f) => n + f.points, 0)));
    return { score: total, band: bandOf(total), factors };
  }

  return { RULES, BANDS, HOT_MIN, WARM_MIN, DAY_MS, ageDays, score };
})();

const ClientsPriority = (() => {
  const $a = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const n0 = (n) => Number(n).toLocaleString("es-PE");
  const PERIODS = [7, 30, 90];
  const ATTENTION_LIMIT = 6;
  const UNOPENED_HOURS = 48;
  const COOLING_DAYS = 3;
  const BAND_FILTERS = [["all", "Todos"], ["hot", "Calientes"], ["warm", "Tibios"], ["cold", "Fríos"]];

  let period = 30;
  let band = "all";
  let bound = false;

  const lastText = (iso) => {
    if (!iso) return "nunca";
    const d = Priority.ageDays(iso);
    return d < 1 ? "hoy" : d < 2 ? "ayer" : `hace ${Math.floor(d)} días`;
  };
  let follow = { clientes: [], tareas: [], visitas: [] }; // seguimiento del servidor (contactos, tareas, visitas)
  const visitsOf = (id) => follow.visitas.filter((v) => v.clienteId === id);
  const lastContact = (id) => follow.clientes.find((x) => x.clienteId === id)?.ultimoContacto || null;
  const scored = (all) => all.map((c) => ({ c, ...Priority.score(c, { visits: visitsOf(c.id) }) }));
  /** Nuevos o calientes a quienes el equipo no ha contactado en las últimas 48 h. */
  const uncontacted = (rows) => rows.filter(({ c, band: b }) => (c.etapa === "nuevo" || b === "hot")
    && !["ganado", "perdido"].includes(c.etapa)
    && Priority.ageDays(c.creado) * 24 >= UNOPENED_HOURS
    && (!lastContact(c.id) || Priority.ageDays(lastContact(c.id)) * 24 >= UNOPENED_HOURS));
  const kpi = (value, label, note, change = "") => `<div class="kpi"><span class="label">${esc(label)}</span><span class="value">${value}</span>${change}${note ? `<span class="hint">${esc(note)}</span>` : ""}</div>`;
  const delta = (now, before) => {
    if (!before) return '<span class="delta flat">Sin periodo anterior con qué comparar</span>';
    const pct = Math.round(((now - before) / before) * 100);
    return `<span class="delta ${pct > 0 ? "up" : pct < 0 ? "down" : "flat"}">${pct >= 0 ? "▲" : "▼"} ${Math.abs(pct)} % frente al periodo anterior</span>`;
  };
  const barRows = (items, empty, alt = "") => (items.length ? `<div class="stack">${items.map((i) => `<div class="bar-row"><span>${esc(i.label)}</span><div class="bar-track"><div class="bar-fill ${alt}" style="width:${Math.round((i.value / items[0].value) * 100)}%"></div></div><span class="bar-val">${n0(i.value)}</span></div>`).join("")}</div>` : `<p class="muted small">${esc(empty)}</p>`);
  const scoreBadge = (r, small = "") => `<span class="score ${small} ${r.band === "cold" ? "" : r.band}" title="${Priority.BANDS[r.band]}">${r.score}</span>`;
  const hoursText = (h) => (h === null ? "—" : h < 1 ? "menos de 1 h" : h < 48 ? `${Math.round(h)} h` : `${Math.round(h / 24)} días`);

  /** Siguiente paso sugerido según lo que el cliente hizo; el asesor decide si lo aplica. */
  function nextStep(rec, band_) {
    if (!Analytics.visitCount(rec)) return "Reenviar su enlace por WhatsApp";
    if (band_ === "hot") return "Llamarlo hoy y proponer una fecha para visitar la sala";
    if (!Analytics.typologiesOfInterest(rec).length) return "Invitarlo a elegir una tipología";
    if (!Analytics.savedFavorites(rec)) return "Invitarlo a guardar sus ambientes favoritos";
    return band_ === "warm" ? "Retomar con una novedad del proyecto" : "Un mensaje de seguimiento";
  }

  function attention(rows) {
    const out = [];
    rows.forEach(({ c, band: b }) => {
      const last = Analytics.lastVisit(c);
      if (!last && Priority.ageDays(c.creado) * 24 >= UNOPENED_HOURS) out.push([2, c, `Se registró hace ${Math.floor(Priority.ageDays(c.creado))} días y no abrió su enlace`, "Reenviarle el enlace"]);
      else if (b === "hot") out.push([0, c, "Cliente caliente: entró hace poco y mostró interés", "Llamarlo hoy"]);
      else if (last && b !== "cold" && Priority.ageDays(last) >= COOLING_DAYS) out.push([1, c, `Se está enfriando: ${lastText(last)} sin entrar`, "Retomar con una novedad"]);
    });
    return out.sort((a, b) => a[0] - b[0]).slice(0, ATTENTION_LIMIT);
  }

  function wants(all) {
    const typ = new Map();
    const room = new Map();
    const pal = new Map();
    const bump = (m, k) => m.set(k, (m.get(k) || 0) + 1);
    all.forEach((c) => {
      Analytics.typologiesOfInterest(c).forEach((id) => bump(typ, TYPOLOGIES.find((t) => t.id === id)?.name || id));
      Object.entries(c.favoritas || {}).forEach(([typId, rooms]) => Object.entries(rooms).forEach(([roomId, key]) => {
        bump(room, TYPOLOGIES.find((t) => t.id === typId)?.rooms.find((r) => r.id === roomId)?.name || roomId);
        const p = Clients.paletteOfFav(typId, roomId, key);
        if (p) bump(pal, PALETTES.find((x) => x.id === p)?.name || p);
      }));
    });
    const items = (m) => [...m].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([label, value]) => ({ label, value }));
    return { typ: items(typ), room: items(room), pal: items(pal) };
  }

  function renderPanorama(all) {
    const root = $a("cli-pan");
    if (!all.length) { root.innerHTML = '<p class="cli-empty">Todavía no hay clientes. Cuando se registren, aquí verás cuántos llegan, cuántos avanzan y qué necesita atención hoy.</p>'; return; }
    const s = Analytics.summary(all, period);
    const prevNew = all.filter((c) => {
      const age = Priority.ageDays(c.creado);
      return age > period && age <= period * 2;
    }).length;
    const rows = scored(all);
    const hot = rows.filter((r) => r.band === "hot").length;
    const unopened = rows.filter((r) => !Analytics.visitCount(r.c)).length;
    const t = Analytics.timeline(all, period);
    const heat = Analytics.heatmap(all);
    const w = wants(all);
    const att = attention(rows);
    root.innerHTML = `
      <div class="head"><div><h2>¿Cómo va el interés?</h2><p class="muted small">Lo que hicieron tus clientes en el portal, para decidir a quién atender hoy.</p></div>
        <div class="controls"><div class="seg" role="group" aria-label="Periodo">${PERIODS.map((d) => `<button type="button" data-pan-period="${d}" class="${d === period ? "on" : ""}" aria-pressed="${d === period}">${d} días</button>`).join("")}</div></div></div>
      <div class="kpis">
        ${kpi(n0(s.nuevos), "Clientes nuevos", "", delta(s.nuevos, prevNew))}
        ${kpi(n0(s.activos), `Activos en ${period} días`, `${n0(unopened)} nunca abrieron su enlace`)}
        ${kpi(n0(hot), "Clientes calientes", `Puntaje de ${Priority.HOT_MIN} o más`)}
        ${kpi(n0(uncontacted(rows).length), "Sin contactar +48 h", "Nuevos o calientes sin contacto del equipo")}
        ${kpi(hoursText(Analytics.hoursToFirstVisit(all)), "Hasta su primer ingreso", "Mediana desde el registro")}
      </div>
      <div class="grid2">
        <section class="card"><header><h3>Embudo</h3><p>Del registro a las favoritas</p></header>${Charts.funnel(Analytics.funnel(all))}</section>
        <section class="card"><header><h3>Registros e ingresos por día</h3><p>Últimos ${period} días</p></header><div class="chart-scroll">${Charts.line({ labels: t.labels, titles: t.labels, series: [{ name: "Clientes nuevos", values: t.registros }, { name: "Ingresos a la plataforma", values: t.ingresos }], summary: `Últimos ${period} días: ${s.nuevos} clientes nuevos y ${s.ingresos} ingresos.` })}</div></section>
      </div>
      <div class="grid2">
        <section class="card"><header><h3>Qué necesita atención hoy</h3><p>Lo más urgente primero</p></header>${att.length ? att.map(([k, c, why, act]) => `<div class="alert"><span class="dot ${k === 0 ? "r" : k === 1 ? "" : "g"}"></span><span>${esc(fullName(c))} · ${esc(why)}. <b>${esc(act)}</b></span><button type="button" class="btn ghost" data-cli-open="${c.id}">Ver ficha</button></div>`).join("") : '<p class="muted small">Nada urgente por ahora.</p>'}</section>
        <section class="card"><header><h3>Cuándo entran</h3><p>Cuanto más intenso, más ingresos</p></header><div class="chart-scroll">${Charts.heatmap({ ...heat, unit: "ingresos", summary: "Ingresos por día de la semana y franja de 3 horas." })}</div></section>
      </div>
      <div class="grid3">
        <section class="card"><header><h3>Interés por tipología</h3></header>${barRows(w.typ, "Aún nadie marcó interés.")}</section>
        <section class="card"><header><h3>Ambientes más guardados</h3></header>${barRows(w.room, "Aún no hay favoritas.", "alt")}</section>
        <section class="card"><header><h3>Paletas favoritas</h3></header>${barRows(w.pal, "Aún no hay favoritas.", "gray")}</section>
      </div>`;
  }

  const WEEK_MS = 7 * Priority.DAY_MS;
  const trendOf = (r) => {
    const before = Priority.score(r.c, { at: Date.now() - WEEK_MS, visits: visitsOf(r.c.id) }).score;
    const d = r.score - before;
    return `<span class="${d > 0 ? "up" : d < 0 ? "down" : "flat"}" title="Cambio en 7 días">${d > 0 ? "▲" : d < 0 ? "▼" : "–"} ${d ? Math.abs(d) : ""}</span>`;
  };
  const factorList = () => Object.values(Priority.RULES).map((r) => { const pts = r.points ?? r.max; return `<div class="factor"><span>${esc(r.label)}</span><b class="${pts < 0 ? "neg" : ""}">${pts > 0 ? "+" : "−"}${Math.abs(pts)}</b></div>`; }).join("");

  function renderPriorities(all) {
    const root = $a("cli-pri");
    const q = ($a("cli-pri-q")?.value || "").trim().toLowerCase();
    const rows = scored(all)
      .filter((r) => (band === "all" || r.band === band) && (!q || [r.c.dni, r.c.nombre, r.c.apellido].join(" ").toLowerCase().includes(q)))
      .sort((a, b) => b.score - a.score || (Analytics.lastVisit(a.c) || "").localeCompare(Analytics.lastVisit(b.c) || ""));
    const body = rows.length ? `<div class="table-scroll"><table><thead><tr><th>Puntaje</th><th>Cliente</th><th>Por qué</th><th>Interés</th><th>Último ingreso</th><th>Etapa</th><th>Siguiente paso</th></tr></thead><tbody>${rows.map((r) => `
      <tr class="row" data-cli-open="${r.c.id}"><td>${scoreBadge(r)} ${trendOf(r)}</td>
      <td><span class="name">${esc(fullName(r.c))}</span><br><span class="muted small">DNI ${esc(r.c.dni)}</span></td>
      <td><span class="reasons">${r.factors.length ? r.factors.map((f) => `<span class="chip plain">${esc(f.label)}</span>`).join("") : '<span class="muted small">Sin actividad</span>'}</span></td>
      <td>${esc(Analytics.typologiesOfInterest(r.c).map((id) => TYPOLOGIES.find((t) => t.id === id)?.name).filter(Boolean).join(", ") || "—")}</td>
      <td>${esc(lastText(Analytics.lastVisit(r.c)))}</td><td><span class="chip ${r.band}">${esc(stageLabel(r.c.etapa))}</span></td><td>${esc(nextStep(r.c, r.band))}</td></tr>`).join("")}</tbody></table></div>` : '<p class="muted small">Ningún cliente coincide.</p>';
    root.innerHTML = `
      <div class="head"><div><h2>A quién llamar primero</h2><p class="muted small">El puntaje (0 a 100) es una guía para ordenar el trabajo, no una predicción. Se calcula solo con lo que el cliente hizo en el portal y lo ve únicamente el equipo de ventas.</p></div>
        <div class="controls"><div class="seg" role="group" aria-label="Rango">${BAND_FILTERS.map(([k, l]) => `<button type="button" data-band="${k}" class="${k === band ? "on" : ""}" aria-pressed="${k === band}">${l}</button>`).join("")}</div>
        <label class="sr" for="cli-pri-q">Buscar por nombre o DNI</label><input id="cli-pri-q" type="search" placeholder="Buscar por nombre o DNI" value="${esc(q)}" autocomplete="off"></div></div>
      <section class="card">${body}</section>
      <div class="grid2">
        <section class="card"><header><h3>Cómo se calcula</h3></header>${factorList()}
          <p class="muted small">Caliente ${Priority.HOT_MIN} o más · Tibio ${Priority.WARM_MIN} a ${Priority.HOT_MIN - 1} · Frío menos de ${Priority.WARM_MIN}.</p></section>
        <section class="card"><header><h3>Lo que el puntaje no usa</h3></header><div class="need"><b>Nunca se usa:</b> género, edad, distrito, si tiene familia ni cómo se enteró. Esos datos sirven para entender al público, no para decidir a quién se atiende primero.</div></section>
      </div>`;
  }

  function bind() {
    $a("cli-pan").addEventListener("click", (e) => {
      const p = e.target.closest("[data-pan-period]");
      if (p) { period = +p.dataset.panPeriod; renderPanorama(Clients.all()); }
      const o = e.target.closest("[data-cli-open]");
      if (o) ClientsPanel.openDetail(o.dataset.cliOpen);
    });
    $a("cli-pri").addEventListener("click", (e) => {
      const b = e.target.closest("[data-band]");
      if (b) { band = b.dataset.band; renderPriorities(Clients.all()); }
      const o = e.target.closest("[data-cli-open]");
      if (o) ClientsPanel.openDetail(o.dataset.cliOpen);
    });
    $a("cli-pri").addEventListener("input", (e) => {
      if (e.target.id !== "cli-pri-q") return;
      const at = e.target.selectionStart;
      renderPriorities(Clients.all());
      const box = $a("cli-pri-q");
      box.focus();
      box.setSelectionRange(at, at);
    });
  }

  return {
    /** Pinta «panorama» o «prioridades» con los clientes actuales. */
    async render(name) {
      if (!bound) { bound = true; bind(); }
      follow = await Clients.overview().catch(() => follow);
      const all = Clients.all();
      if (name === "panorama") renderPanorama(all);
      else renderPriorities(all);
    },
    /** Puntaje de un cliente con sus visitas a la sala (las del último seguimiento cargado). */
    scoreOf: (rec) => Priority.score(rec, { visits: visitsOf(rec.id) }),
    nextStep,
  };
})();
