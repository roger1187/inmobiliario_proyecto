// Pestaña «Seguimiento»: tablero por etapa, tareas de hoy y salud del seguimiento.
//
// Cada cliente es una tarjeta en la columna de su etapa. Se mueve arrastrándola (en el celular, con el
// selector de etapa de la Ficha); el cambio se guarda en el servidor y queda en la ficha del cliente.

const ClientsBoard = (() => {
  const $a = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const HOT_CONTACT_HOURS = 48;
  const HOUR_MS = 3600000;
  const CLOSED = ["ganado", "perdido"];
  const PERIODS = [[7, "Últimos 7 días"], [30, "Últimos 30 días"], [90, "Últimos 90 días"], [0, "Todos"]]; // por fecha de registro
  const dayText = (iso) => new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "short" });
  const timeText = (iso) => new Date(iso).toLocaleString("es-PE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

  let follow = { clientes: [], tareas: [], visitas: [] };
  let period = 30; // 0 = sin filtro
  let message = "";
  let bound = false;

  const stats = (id) => follow.clientes.find((x) => x.clienteId === id) || { contactos: 0, notas: 0, ultimoContacto: null };
  const visitsOf = (id) => follow.visitas.filter((v) => v.clienteId === id);
  const scoreOf = (c) => Priority.score(c, { visits: visitsOf(c.id) });
  const name = (id) => { const c = Clients.byId(id); return c ? fullName(c) : "Cliente"; };
  const hoursSince = (iso) => (Date.now() - new Date(iso).getTime()) / HOUR_MS;

  function card(c, sc) {
    const st = stats(c.id);
    const next = visitsOf(c.id).find((v) => v.estado === "agendada");
    const last = Analytics.lastVisit(c);
    return `<article class="tcard" draggable="true" data-bd-card="${c.id}">
      <div class="row1"><button type="button" class="link name" data-cli-open="${c.id}">${esc(fullName(c))}</button><span class="score sm ${sc.band === "cold" ? "" : sc.band}" title="${Priority.BANDS[sc.band]}">${sc.score}</span></div>
      <span class="muted small">${last ? "Entró " + esc(dayText(last)) : "Aún no entra"} · ${st.ultimoContacto ? "Contacto " + esc(dayText(st.ultimoContacto)) : "Sin contacto"}</span>
      ${next ? `<span class="chip warn">Visita: ${esc(timeText(next.fecha))}</span>` : ""}
    </article>`;
  }

  function board(all) {
    const shownAll = period ? all.filter((c) => Priority.ageDays(c.creado) <= period) : all;
    const filters = `<div class="board-filter"><span class="muted small">Registrados en el portal:</span><div class="seg" role="group" aria-label="Fecha de registro">${PERIODS.map(([d, l]) => `<button type="button" data-bd-period="${d}" class="${d === period ? "on" : ""}" aria-pressed="${d === period}">${l}</button>`).join("")}</div><span class="muted small">${shownAll.length} de ${all.length} clientes</span></div>`;
    const cols = CLIENT_STAGES.map(([stage, label]) => {
      const rows = shownAll.filter((c) => (c.etapa || "nuevo") === stage).map((c) => [c, scoreOf(c)]).sort((a, b) => b[1].score - a[1].score);
      return `<section class="col" data-bd-col="${stage}" aria-label="${esc(label)}"><h3>${esc(label)} <span class="chip plain">${rows.length}</span></h3>
        <div class="col-cards">${rows.map(([c, sc]) => card(c, sc)).join("") || '<p class="muted small">Sin clientes</p>'}</div></section>`;
    }).join("");
    return `${filters}<div class="board">${cols}</div>`;
  }

  /** Tareas vencidas o de hoy, más los avisos que calcula el portal. */
  function today(all) {
    const endOfDay = new Date();
    endOfDay.setHours(23, 59, 59, 999);
    const tasks = follow.tareas.filter((t) => new Date(t.vence) <= endOfDay);
    const alerts = [];
    all.filter((c) => !CLOSED.includes(c.etapa)).forEach((c) => {
      const sc = scoreOf(c);
      const last = stats(c.id).ultimoContacto;
      if (sc.band === "hot" && (!last || hoursSince(last) >= HOT_CONTACT_HOURS)) alerts.push([c, `Es un cliente caliente y ${last ? "hace más de 48 h que no lo contactas" : "nadie lo ha contactado"}`]);
      const visit = visitsOf(c.id).find((v) => v.estado === "agendada" && new Date(v.fecha) <= endOfDay);
      if (visit) alerts.push([c, `Visita a la sala: ${timeText(visit.fecha)}`]);
    });
    const list = [
      ...tasks.map((t) => `<div class="task"><input type="checkbox" data-bd-task="${t.id}" aria-label="Hecha: ${esc(t.titulo)}"><span>${esc(t.titulo)}<br><button type="button" class="link name" data-cli-open="${t.clienteId}">${esc(name(t.clienteId))}</button></span><span class="muted small">${esc(dayText(t.vence))}</span></div>`),
      ...alerts.map(([c, why]) => `<div class="alert"><span class="dot r"></span><span><button type="button" class="link name" data-cli-open="${c.id}">${esc(fullName(c))}</button> · ${esc(why)}</span><button type="button" class="btn ghost" data-cli-open="${c.id}">Ver ficha</button></div>`),
    ];
    return list.length ? list.join("") : '<p class="muted small">Nada pendiente para hoy.</p>';
  }

  const pct = (n, d) => (d ? Math.round((n / d) * 100) : null);
  const bar = (label, n, d) => {
    const p = pct(n, d);
    return `<div class="bar-row"><span>${esc(label)}</span><div class="bar-track"><div class="bar-fill" style="width:${p ?? 0}%"></div></div><span class="bar-val">${p === null ? "—" : `${n} de ${d}`}</span></div>`;
  };

  function health(all) {
    const open = all.filter((c) => !CLOSED.includes(c.etapa));
    const hot = open.filter((c) => scoreOf(c).band === "hot");
    const hotOk = hot.filter((c) => stats(c.id).ultimoContacto && hoursSince(stats(c.id).ultimoContacto) < HOT_CONTACT_HOURS);
    const done = follow.visitas.filter((v) => ["asistio", "no_asistio"].includes(v.estado));
    return `<div class="stack">${bar("Clientes ya contactados por el equipo", open.filter((c) => stats(c.id).contactos > 0).length, open.length)
      + bar("Calientes contactados en 48 h", hotOk.length, hot.length)
      + bar("Visitas agendadas que asistieron", done.filter((v) => v.estado === "asistio").length, done.length)
      + bar("Clientes con al menos una nota", open.filter((c) => stats(c.id).notas > 0).length, open.length)}</div>`;
  }

  function paint() {
    const all = Clients.all();
    $a("bd-today").innerHTML = today(all);
    $a("bd-health").innerHTML = health(all);
    $a("bd-board").innerHTML = all.length ? board(all) : '<p class="muted small">Todavía no hay clientes. Cuando se registren, aparecerán aquí.</p>';
    $a("bd-msg").textContent = message;
  }

  /** Cambia de etapa guardando en el servidor; si falla, deja la tarjeta donde estaba. */
  async function move(id, stage) {
    const rec = Clients.byId(id);
    if (!rec || rec.etapa === stage) return;
    try {
      await Clients.changeStage(rec, stage, null);
      message = `${fullName(rec)} pasó a «${stageLabel(stage)}».`;
    } catch (error) {
      message = error.message;
    }
    paint();
  }

  function bind() {
    const root = $a("bd-root");
    root.addEventListener("dragstart", (e) => {
      const c = e.target.closest("[data-bd-card]");
      if (!c) return;
      e.dataTransfer.setData("text/plain", c.dataset.bdCard);
      e.dataTransfer.effectAllowed = "move";
      c.classList.add("dragging");
    });
    root.addEventListener("dragend", (e) => e.target.closest?.("[data-bd-card]")?.classList.remove("dragging"));
    root.addEventListener("dragover", (e) => {
      const col = e.target.closest("[data-bd-col]");
      if (!col) return;
      e.preventDefault();
      col.classList.add("over");
    });
    root.addEventListener("dragleave", (e) => e.target.closest?.("[data-bd-col]")?.classList.remove("over"));
    root.addEventListener("drop", (e) => {
      const col = e.target.closest("[data-bd-col]");
      if (!col) return;
      e.preventDefault();
      col.classList.remove("over");
      move(e.dataTransfer.getData("text/plain"), col.dataset.bdCol);
    });
    root.addEventListener("change", async (e) => {
      if (e.target.dataset.bdTask && e.target.checked) {
        try { await Clients.completeTask(e.target.dataset.bdTask); follow = await Clients.overview(); message = "Tarea hecha."; } catch (error) { message = error.message; }
        paint();
      }
    });
    root.addEventListener("click", (e) => {
      const per = e.target.closest("[data-bd-period]");
      if (per) { period = +per.dataset.bdPeriod; paint(); return; }
      const open = e.target.closest("[data-cli-open]");
      if (open) ClientsPanel.openDetail(open.dataset.cliOpen);
    });
  }

  return {
    /** Pinta el tablero con los clientes y el seguimiento actuales. */
    async render() {
      if (!bound) { bound = true; bind(); }
      message = "";
      follow = await Clients.overview().catch((error) => { message = error.message; return follow; });
      paint();
    },
  };
})();
