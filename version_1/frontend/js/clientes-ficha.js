// Pestaña «Ficha» del panel de clientes: todo lo de un cliente en una pantalla.
//
// Junta lo que el cliente hizo en el portal (registro de `Clients`) con lo que el equipo hizo con
// él (contactos, notas, etapas, tareas y visitas a la sala, que vienen del servidor). Todo lo que
// el asesor anota aquí se guarda en el servidor.

const ClientsFicha = (() => {
  const $a = (id) => document.getElementById(id);
  const U = () => ClientsPanel.util;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const CHANNELS = [["whatsapp", "WhatsApp"], ["llamada", "Llamada"], ["correo", "Correo"], ["presencial", "Presencial"]];
  const OUTCOMES = [["", "Sin resultado"], ["respondio", "Respondió"], ["sin_respuesta", "No contestó"], ["interesado", "Interesado"], ["no_interesado", "No interesado"], ["reprogramar", "Reprogramar"]];
  const VISIT_STATUS = [["agendada", "Agendada"], ["asistio", "Asistió"], ["no_asistio", "No asistió"], ["cancelada", "Cancelada"], ["reprogramada", "Reprogramada"]];
  const label = (list, value) => list.find((o) => o[0] === value)?.[1] || value || "—";
  const SPARK_POINTS = 12;
  const SPARK_DAYS = 30;
  const FILTERS = [["all", "Todo"], ["portal", "Portal"], ["team", "Contacto del equipo"]];
  const ICONS = { visita: "→", "tipologia-vista": "▢", "tipologia-interes": "★", favorita: "♥", contacto: "✆", sala: "⌂", etapa: "⇢", nota: "✎", default: "＋" };
  const PRE_CONTACT_STAGES = ["nuevo"];

  const EMPTY_HINT = "Busca un cliente por nombre o por DNI para ver su ficha.";
  const DNI_LENGTH = 8;
  const plain = (t) => String(t ?? "").normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

  let selected = null;
  let data = null; // seguimiento del servidor del cliente abierto
  let filter = "all";
  let message = "";
  let bound = false;

  const optionOptions = (list, current) => list.map(([v, l]) => `<option value="${v}"${v === current ? " selected" : ""}>${esc(l)}</option>`).join("");
  const initials = (c) => (c.nombre[0] + (c.apellido?.[0] || "")).toUpperCase();
  const dayText = (iso) => new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "short" });
  const localInput = (offsetHours) => {
    const d = new Date(Date.now() + offsetHours * 3600000);
    d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 16);
  };

  /** Lo que le gusta al cliente: por tipología, los ambientes y paletas que guardó. */
  function likesHtml(rec) {
    const u = U();
    const rows = u.favRows(rec);
    const ids = u.interest(rec);
    if (!ids.length) return '<p class="cli-hint">Todavía no eligió ninguna tipología ni paleta.</p>';
    return ids.map((id) => {
      const t = u.typ(id);
      const free = Clients.isAvailable(id);
      const mine = rows.filter((r) => r.typId === id);
      const snap = PubStore.get(id);
      const items = mine.map((r) => {
        const room = u.roomOf(id, r.roomId);
        const opt = snap?.rooms?.find((x) => x.id === r.roomId)?.options?.find((o) => o.key === r.key) || null;
        const pal = PALETTES.find((p) => p.id === r.paleta);
        const scene = opt?.img ? `<img src="${esc(opt.img)}" alt="" loading="lazy">`
          : opt ? sceneSvg(opt.scene, opt.palette, opt.variant || 0) : (pal && room ? sceneSvg(USES[room.kind][0].scene, pal.p, 0) : "");
        return `<li><span class="t">${scene}</span><div><strong>${esc(room?.name || r.roomId)}</strong><small>${opt?.img ? esc(opt.label) : "Paleta " + esc(u.palName(r.paleta))}</small></div></li>`;
      }).join("");
      return `<div class="cd-typ"><header><strong>${esc(t.name)}</strong><span class="pill-av ${free ? "ok" : "off"}">${free ? "Disponible" : "Agotada"}</span></header>
        ${mine.length ? `<ul>${items}</ul>` : '<p class="cli-hint">Marcó la tipología, pero todavía no eligió paletas.</p>'}</div>`;
    }).join("");
  }

  /** Línea de tiempo: lo del portal y lo del equipo, del más reciente al más antiguo. */
  function timelineItems(rec) {
    const portal = rec.actividad.map((e) => ({ t: e.t, team: false, ico: ICONS[e.tipo] || ICONS.default, text: ClientsPanel.eventText(e) }));
    const team = [
      ...data.contactos.map((c) => ({ t: c.t, team: true, ico: ICONS.contacto, text: `${c.autor} · ${label(CHANNELS, c.canal)} ${c.direccion === "entrante" ? "(entrante)" : ""}${c.resultado ? " · " + label(OUTCOMES, c.resultado) : ""}${c.resumen ? ": " + c.resumen : ""}` })),
      ...data.notas.map((n) => ({ t: n.t, team: true, ico: ICONS.nota, text: `${n.autor} anotó: ${n.texto}` })),
      ...data.etapas.map((e) => ({ t: e.t, team: true, ico: ICONS.etapa, text: `${e.autor || "El sistema"} movió a «${stageLabel(e.hasta)}»${e.motivo ? " (" + e.motivo + ")" : ""}` })),
      ...data.visitas.map((v) => ({ t: v.fecha, team: true, ico: ICONS.sala, text: `Visita a la sala: ${label(VISIT_STATUS, v.estado).toLowerCase()}` })),
    ];
    return [...portal, ...team].filter((i) => filter === "all" || (filter === "team") === i.team).sort((a, b) => b.t.localeCompare(a.t));
  }

  function sparkline(rec) {
    const step = SPARK_DAYS / (SPARK_POINTS - 1);
    const pts = Array.from({ length: SPARK_POINTS }, (_, i) => Priority.score(rec, { at: Date.now() - (SPARK_POINTS - 1 - i) * step * Priority.DAY_MS, visits: data.visitas }).score);
    const path = pts.map((v, i) => `${i ? "L" : "M"}${(i / (SPARK_POINTS - 1)) * 270 + 5},${55 - (v / 100) * 50}`).join(" ");
    return `<svg class="chart" viewBox="0 0 280 60" role="img" aria-label="Evolución del puntaje en ${SPARK_DAYS} días: de ${pts[0]} a ${pts.at(-1)}"><path d="${path}" fill="none" stroke="#C10230" stroke-width="2.5"/></svg>`;
  }

  const timelineHtml = (items) => {
    if (!items.length) return '<p class="muted small">Sin movimientos.</p>';
    let day = "";
    return `<div class="timeline">${items.map((i) => {
      const d = new Date(i.t).toLocaleDateString("es-PE", { weekday: "long", day: "numeric", month: "long" });
      const head = d !== day ? `<div class="day">${esc(d)}</div>` : "";
      day = d;
      const time = new Date(i.t).toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" });
      return `${head}<div class="ev"><span class="time">${esc(time)}</span><span class="ico ${i.team ? "p" : ""}">${i.ico}</span><span>${esc(i.text)}</span></div>`;
    }).join("")}</div>`;
  };

  function html(rec) {
    const u = U();
    const sc = Priority.score(rec, { visits: data.visitas });
    const last = Analytics.lastVisit(rec);
    const link = Clients.linkFor(rec);
    const tasks = data.tareas.filter((t) => !t.hecha);
    const kv = (k, v) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`;
    return `
      <div class="profile">
        <div class="stack-col">
          <section class="card">
            <div class="who"><span class="avatar" aria-hidden="true">${esc(initials(rec))}</span>
              <div><h2>${esc(fullName(rec))}</h2><p class="muted small">DNI ${esc(rec.dni)} · ${rec.origen === "web" ? "Se registró solo" : "Lo registró un asesor"} · ${u.when(rec.creado)}</p></div></div>
            <div class="row-wrap"><span class="chip ${sc.band}">${Priority.BANDS[sc.band]} · ${sc.score}</span><span class="chip plain">${esc(stageLabel(rec.etapa))}</span>${rec.medio ? `<span class="chip plain">${esc(optionLabel("medio", rec.medio))}</span>` : ""}</div>
            <dl class="kv">
              ${kv("Correo", rec.email)}${kv("Celular", rec.celular)}${kv("Distrito", rec.distrito || "Sin completar")}
              ${kv("Edad", optionLabel("edad", rec.edad) || "Sin completar")}${kv("Género", optionLabel("genero", rec.genero) || "Sin completar")}
              ${kv("Familia", optionLabel("familia", rec.familia) || "Sin completar")}${kv("Autorizó sus datos", rec.consentimiento ? "Sí" : "No")}
              ${kv("Veces que ingresó", Analytics.visitCount(rec))}${kv("Último ingreso", last ? u.when(last) : "Todavía no ingresó")}
            </dl>
            <div class="row-wrap">
              <a class="btn" target="_blank" rel="noopener" href="https://wa.me/${Clients.waNumber(rec)}">WhatsApp</a>
              <button class="btn ghost" type="button" data-fi="copy">Copiar enlace único</button>
              <button class="btn ghost" type="button" data-fi="as">Abrir como este cliente</button>
              <button class="btn ghost" type="button" data-fi="edit">Completar o editar datos</button>
            </div>
            <input type="text" id="fi-link" readonly value="${esc(link)}" aria-label="Enlace único del cliente">
          </section>

          <section class="card">
            <header><h3>Etapa</h3></header>
            <form class="form" data-fi-form="stage">
              <label for="fi-stage" class="sr">Etapa</label>
              <select id="fi-stage">${optionOptions(CLIENT_STAGES, rec.etapa)}</select>
              <input id="fi-stage-why" type="text" maxlength="300" placeholder="Motivo (opcional)" aria-label="Motivo del cambio">
              <button class="btn ghost" type="submit">Cambiar etapa</button>
            </form>
            ${data.etapas.length ? `<p class="muted small">Último cambio: ${esc(stageLabel(data.etapas[0].desde))} → ${esc(stageLabel(data.etapas[0].hasta))}, ${esc(dayText(data.etapas[0].t))}.</p>` : ""}
          </section>

          <section class="card">
            <header><h3>Registrar un contacto</h3></header>
            <form class="form" data-fi-form="contact">
              <select id="fi-channel" aria-label="Canal">${optionOptions(CHANNELS, "whatsapp")}</select>
              <select id="fi-direction" aria-label="Quién inició"><option value="saliente">Yo le escribí o llamé</option><option value="entrante">Él me escribió o llamó</option></select>
              <select id="fi-outcome" aria-label="Resultado">${optionOptions(OUTCOMES, "")}</select>
              <input id="fi-summary" type="text" maxlength="500" placeholder="Qué se habló (opcional)" aria-label="Qué se habló">
              <button class="btn" type="submit">Guardar contacto</button>
            </form>
          </section>
        </div>

        <div class="stack-col">
          <section class="next">
            <h3>Siguiente paso sugerido</h3>
            <p><b>${esc(ClientsPriority.nextStep(rec, sc.band))}</b></p>
            <textarea class="wa" id="fi-msg" rows="4" aria-label="Mensaje sugerido">${esc(u.followText(rec))}</textarea>
            <p class="muted small">Texto sugerido: revísalo y envíalo tú; no se envía solo.</p>
            <div class="row-wrap"><a class="btn" id="fi-wa" target="_blank" rel="noopener" href="#">Enviar por WhatsApp</a><button class="btn ghost" type="button" data-fi="copymsg">Copiar mensaje</button></div>
          </section>

          <div class="grid2">
            <section class="card">
              <header><h3>Puntaje</h3><p>${sc.score} de 100</p></header>
              <div class="who"><span class="score ${sc.band === "cold" ? "" : sc.band}">${sc.score}</span><p class="muted small">Es una guía para ordenar el trabajo, no una predicción.</p></div>
              <div>${sc.factors.length ? sc.factors.map((f) => `<div class="factor"><span>${esc(f.label)}</span><b class="${f.points < 0 ? "neg" : ""}">${f.points > 0 ? "+" : "−"}${Math.abs(f.points)}</b></div>`).join("") : '<p class="muted small">Todavía no suma nada.</p>'}</div>
              ${sparkline(rec)}<p class="muted small">Evolución del puntaje en ${SPARK_DAYS} días</p>
            </section>
            <section class="card">
              <header><h3>Notas del asesor</h3></header>
              ${data.notas.length ? data.notas.map((n) => `<p class="note">${esc(n.texto)}<span class="muted small">${esc(n.autor)} · ${esc(dayText(n.t))}</span></p>`).join("") : '<p class="muted small">Todavía no hay notas. Anota presupuesto, financiamiento y quién decide la compra.</p>'}
              <form class="form" data-fi-form="note"><textarea id="fi-note" rows="2" maxlength="2000" placeholder="Agregar una nota…" aria-label="Nota" required></textarea><button class="btn ghost" type="submit">Guardar nota</button></form>
            </section>
          </div>

          <div class="grid2">
            <section class="card">
              <header><h3>Visitas a la sala de ventas</h3></header>
              ${data.visitas.length ? `<ul class="list">${data.visitas.map((v) => `<li><span>${esc(new Date(v.fecha).toLocaleString("es-PE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</span>
                <select data-fi-visit="${v.id}" aria-label="Estado de la visita">${optionOptions(VISIT_STATUS, v.estado)}</select></li>`).join("")}</ul>` : '<p class="muted small">Todavía no tiene visitas agendadas.</p>'}
              <form class="form" data-fi-form="visit"><label class="sr" for="fi-visit-at">Fecha y hora</label><input id="fi-visit-at" type="datetime-local" value="${localInput(24)}" required><button class="btn ghost" type="submit">Agendar visita</button></form>
            </section>
            <section class="card">
              <header><h3>Tareas</h3></header>
              ${tasks.length ? tasks.map((t) => `<div class="task"><input type="checkbox" data-fi-task="${t.id}" aria-label="Hecha: ${esc(t.titulo)}"><span>${esc(t.titulo)}</span><span class="muted small">${esc(dayText(t.vence))}</span></div>`).join("") : '<p class="muted small">Sin tareas pendientes.</p>'}
              <form class="form" data-fi-form="task"><input id="fi-task" type="text" maxlength="200" placeholder="Qué hay que hacer" aria-label="Tarea" required><input id="fi-task-at" type="datetime-local" value="${localInput(24)}" aria-label="Para cuándo" required><button class="btn ghost" type="submit">Agregar tarea</button></form>
            </section>
          </div>

          <section class="card"><header><h3>Lo que le gusta</h3></header><div class="likes">${likesHtml(rec)}</div></section>
          <section class="card">
            <header><h3>Línea de tiempo</h3>
              <div class="seg" role="group" aria-label="Filtro">${FILTERS.map(([k, l]) => `<button type="button" data-fi-filter="${k}" class="${k === filter ? "on" : ""}" aria-pressed="${k === filter}">${l}</button>`).join("")}</div></header>
            ${timelineHtml(timelineItems(rec))}
          </section>
        </div>
      </div>`;
  }

  function syncWhatsApp() {
    const a = $a("fi-wa");
    if (a && selected) a.href = `https://wa.me/${Clients.waNumber(selected)}?text=${encodeURIComponent($a("fi-msg").value)}`;
  }

  async function reload() {
    data = await Clients.followUp(selected);
    paint();
  }

  function paint() {
    const rec = selected && Clients.byId(selected.id);
    $a("fi-body").innerHTML = rec && data ? html(rec) : `<p class="cli-empty">${Clients.all().length ? EMPTY_HINT : "Todavía no hay clientes."}</p>`;
    $a("fi-msg-box").textContent = message;
    if (rec) $a("fi-q").value = fullName(rec);
    syncWhatsApp();
  }

  /** Guarda en el servidor y vuelve a pintar la ficha; si falla, muestra el motivo. */
  async function save(action, done = "") {
    try {
      await action();
      message = done;
      await reload();
    } catch (error) {
      message = error.message;
      $a("fi-msg-box").textContent = message;
    }
  }

  const value = (id) => $a(id).value.trim();

  const FORMS = {
    stage: () => save(() => Clients.changeStage(selected, $a("fi-stage").value, value("fi-stage-why")), "Etapa actualizada."),
    contact: () => save(async () => {
      await Clients.addContact(selected, { canal: $a("fi-channel").value, direccion: $a("fi-direction").value, resultado: $a("fi-outcome").value || null, resumen: value("fi-summary") || null });
      if (PRE_CONTACT_STAGES.includes(selected.etapa) && $a("fi-direction").value === "saliente") await Clients.changeStage(selected, "contactado", "Primer contacto");
    }, "Contacto guardado."),
    note: () => save(() => Clients.addNote(selected, value("fi-note")), "Nota guardada."),
    task: () => save(() => Clients.addTask(selected, value("fi-task"), new Date($a("fi-task-at").value).toISOString()), "Tarea creada."),
    visit: () => save(async () => {
      await Clients.scheduleVisit(selected, new Date($a("fi-visit-at").value).toISOString());
      if (["nuevo", "contactado", "interesado"].includes(selected.etapa)) await Clients.changeStage(selected, "visita_agendada", "Visita agendada");
    }, "Visita agendada."),
  };

  /** Clientes cuyo nombre o apellido contiene lo escrito, o cuyo DNI empieza con esos dígitos; sin texto, todos. */
  function matches() {
    const text = $a("fi-q").value.trim();
    const name = plain(text);
    const digits = text.replace(/\D/g, "");
    if (!text) return Clients.all();
    return Clients.all().filter((c) => plain(fullName(c)).includes(name) || (digits && c.dni.startsWith(digits)));
  }

  /** Lista de coincidencias (todos los clientes mientras no se escriba nada); se desplaza si es larga. */
  function showResults() {
    const box = $a("fi-results");
    const list = matches();
    box.hidden = false;
    box.innerHTML = list.length
      ? list.map((c) => `<li role="option"><button type="button" data-fi-pick="${c.id}"><strong>${esc(fullName(c))}</strong><small>DNI ${esc(c.dni)} · ${esc(stageLabel(c.etapa))}</small></button></li>`).join("")
      : `<li class="muted">${Clients.all().length ? "Ningún cliente coincide." : "Todavía no hay clientes."}</li>`;
  }

  /** Muestra la ficha del cliente elegido en la búsqueda. */
  function pick(id) {
    select(id);
    message = "";
    $a("fi-results").hidden = true;
    render();
  }

  function bind() {
    $a("fi-q").addEventListener("input", () => {
      showResults();
      const only = /^\d+$/.test($a("fi-q").value.trim()) && $a("fi-q").value.trim().length === DNI_LENGTH ? matches() : [];
      if (only.length === 1) pick(only[0].id); // DNI completo y único: se abre solo
    });
    $a("fi-q").addEventListener("focus", () => { $a("fi-q").select(); showResults(); });
    $a("fi-results").addEventListener("click", (e) => {
      const b = e.target.closest("[data-fi-pick]");
      if (b) pick(b.dataset.fiPick);
    });
    $a("fi-body").addEventListener("submit", (e) => {
      e.preventDefault();
      FORMS[e.target.dataset.fiForm]?.();
    });
    $a("fi-body").addEventListener("change", (e) => {
      if (e.target.dataset.fiVisit) save(() => Clients.setVisitStatus(e.target.dataset.fiVisit, e.target.value), "Visita actualizada.");
      if (e.target.dataset.fiTask && e.target.checked) save(() => Clients.completeTask(e.target.dataset.fiTask), "Tarea hecha.");
    });
    $a("fi-body").addEventListener("input", (e) => { if (e.target.id === "fi-msg") syncWhatsApp(); });
    $a("fi-body").addEventListener("click", async (e) => {
      const f = e.target.closest("[data-fi]")?.dataset.fi;
      const flt = e.target.closest("[data-fi-filter]");
      if (flt) { filter = flt.dataset.fiFilter; paint(); }
      if (f === "copy" || f === "copymsg") {
        const btn = e.target;
        const text = f === "copy" ? Clients.linkFor(selected) : $a("fi-msg").value;
        const original = btn.textContent;
        try { await navigator.clipboard.writeText(text); btn.textContent = "Copiado"; } catch { btn.textContent = "No se pudo copiar"; }
        setTimeout(() => { btn.textContent = original; }, 2500);
      }
      if (f === "as") Client.openAs(selected);
      if (f === "edit") Client.registerClient(() => render(), selected.dni);
    });
  }

  /** Elige el cliente que se muestra (por su id); sin id válido, no hay ninguno. */
  function select(id) {
    selected = Clients.byId(id) || null;
    data = null;
    filter = "all";
  }

  /** Pinta la ficha del cliente elegido; sin elegir ninguno, solo la búsqueda. */
  async function render() {
    if (!bound) { bound = true; bind(); }
    selected = selected ? Clients.byId(selected.id) : null;
    if (!selected) {
      data = null;
      $a("fi-q").value = "";
      paint();
      showResults();
      return;
    }
    try { data = await Clients.followUp(selected); } catch (error) { message = error.message; data = null; }
    paint();
  }

  return { render, select };
})();
