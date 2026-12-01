// Clientes: registros, actividad y panel de seguimiento del agente.
//
// SIMULADO en esta fase: todo se guarda en el navegador (localStorage), así que
// los datos no viajan entre dispositivos. `Clients` es el único punto de acceso
// a los datos: cuando haya servidor, solo se reemplaza su implementación y las
// pantallas no cambian.
//
// Un registro de cliente:
//   { id, token, dni, nombre, apellido, email, celular, consentimiento, origen,
//     creado, actualizado, ultima,
//     favoritas: { [tipología]: { [ambiente]: clave de la opción } },
//     tipologias: { [tipología]: true },
//     actividad: [ { t, tipo, ...datos } ] }

const Clients = (() => {
  const KEY = "portal-" + PROJECT.id + "-clientes";
  const ACTIVE_KEY = "portal-" + PROJECT.id + "-cliente-activo";
  const STOCK_KEY = "portal-" + PROJECT.id + "-disponibilidad";

  const read = (key, fallback) => {
    try {
      const v = JSON.parse(localStorage.getItem(key));
      return v ?? fallback;
    } catch {
      return fallback;
    }
  };
  const write = (key, value) => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {}
  };

  let db = read(KEY, {});
  const persist = () => write(KEY, db);
  const now = () => new Date().toISOString();
  const newId = () => "c" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  // Código largo y aleatorio: no se puede adivinar ni deducir del DNI.
  const newToken = () => {
    const a = new Uint8Array(14);
    crypto.getRandomValues(a);
    return Array.from(a, (b) => (b % 36).toString(36)).join("");
  };
  const baseUrl = () => (/^(localhost|127\.0\.0\.1)$/.test(location.hostname) ? location.href.split("#")[0] : PROJECT.publicUrl);

  // Disponibilidad de cada tipología (por defecto todas disponibles)
  let stock = read(STOCK_KEY, {});

  // Paleta (id) que corresponde a una opción favorita
  function paletteOfFav(typId, roomId, key) {
    if (!key) return null;
    if (key.startsWith("p:")) return key.slice(2);
    const name = PubStore.get(typId)?.rooms?.find((r) => r.id === roomId)?.options?.find((o) => o.key === key)?.paletteName;
    return PALETTES.find((p) => p.name === name)?.id || null;
  }

  return {
    mode: "local",
    all: () => Object.values(db).sort((a, b) => (b.ultima || b.actualizado || "").localeCompare(a.ultima || a.actualizado || "")),
    byId: (id) => (id ? db[id] || null : null),
    byDni: (dni) => Object.values(db).find((c) => c.dni === dni) || null,
    byToken: (token) => Object.values(db).find((c) => c.token === token) || null,
    create(data) {
      const t = now();
      const rec = {
        id: newId(), token: newToken(),
        dni: data.dni, nombre: data.nombre, apellido: data.apellido, email: data.email, celular: data.celular,
        consentimiento: !!data.consentimiento, origen: data.origen || "web",
        creado: t, actualizado: t, ultima: t,
        favoritas: {}, tipologias: {}, actividad: [],
      };
      db[rec.id] = rec;
      persist();
      return rec;
    },
    save(rec) {
      rec.actualizado = now();
      db[rec.id] = rec;
      persist();
    },
    event(rec, tipo, data) {
      rec.actividad.push({ t: now(), tipo, ...(data || {}) });
      if (rec.actividad.length > 300) rec.actividad.splice(0, rec.actividad.length - 300);
      rec.ultima = now();
      db[rec.id] = rec;
      persist();
    },
    remove(id) {
      delete db[id];
      if (read(ACTIVE_KEY, null) === id) write(ACTIVE_KEY, null);
      persist();
    },
    removeWhere(fn) {
      Object.values(db).filter(fn).forEach((c) => delete db[c.id]);
      persist();
    },
    activeId: () => read(ACTIVE_KEY, null),
    setActive: (id) => write(ACTIVE_KEY, id),
    linkFor: (rec) => baseUrl() + "#cliente-c-" + rec.token,
    isAvailable: (typId) => stock[typId] !== false,
    setAvailable(typId, yes) {
      if (yes) delete stock[typId];
      else stock[typId] = false;
      write(STOCK_KEY, stock);
    },
    paletteOfFav,
    // Datos de contacto para WhatsApp: celular peruano de 9 dígitos -> 51 + número
    waNumber(rec) {
      const d = String(rec.celular || "").replace(/\D/g, "");
      return d.length === 9 ? "51" + d : d;
    },
  };
})();

// ---------------------------------------------------------------------------
// Panel de clientes (solo para el agente)
// ---------------------------------------------------------------------------

const ClientsPanel = (() => {
  const $p = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const area2 = (n) => Number(n).toFixed(2).replace(".", ",");
  const KIND_LABEL = { social: "Sala-comedor", estar: "Sala de estar", principal: "Dormitorio principal", secundario: "Dormitorios", cocina: "Cocina", bano: "Baños", terraza: "Terraza y balcón" };
  const ORIGIN = { web: "Web", agente: "Agente", ejemplo: "Ejemplo" };
  const typ = (id) => TYPOLOGIES.find((t) => t.id === id);
  const palName = (id) => PALETTES.find((p) => p.id === id)?.name || id;
  const roomOf = (typId, roomId) => typ(typId)?.rooms.find((r) => r.id === roomId);
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

  function ago(iso) {
    if (!iso) return "—";
    const s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 90) return "ahora";
    if (s < 3600) return `hace ${Math.round(s / 60)} min`;
    if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
    if (s < 172800) return "ayer";
    if (s < 86400 * 14) return `hace ${Math.round(s / 86400)} días`;
    return new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "short" });
  }
  const when = (iso) => new Date(iso).toLocaleString("es-PE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

  // Favoritas de un cliente: [{ typId, roomId, key, paleta }]
  function favRows(rec) {
    const out = [];
    for (const [typId, rooms] of Object.entries(rec.favoritas || {})) {
      for (const [roomId, key] of Object.entries(rooms)) {
        out.push({ typId, roomId, key, paleta: Clients.paletteOfFav(typId, roomId, key) });
      }
    }
    return out;
  }
  // Tipologías que le interesan: las que marcó y las que tienen favoritas
  const interest = (rec) => TYPOLOGIES.map((t) => t.id).filter((id) => rec.tipologias?.[id] || Object.keys(rec.favoritas?.[id] || {}).length);

  // --- Disponibilidad ---
  function renderStock() {
    $p("cli-stock").innerHTML = TYPOLOGIES.map((t) => {
      const yes = Clients.isAvailable(t.id);
      return `<button class="stock-chip" type="button" data-stock="${t.id}" aria-pressed="${yes}">
        <span class="dot ${yes ? "ok" : "off"}"></span>
        <span><strong>${esc(t.name)}</strong><small>${yes ? "Disponible" : "Agotada"}</small></span>
      </button>`;
    }).join("");
  }

  // --- Gustos de todos los clientes ---
  function renderInsights(all) {
    const rows = all.flatMap(favRows).filter((r) => r.paleta);
    const byPal = {};
    const byKind = {};
    rows.forEach((r) => {
      byPal[r.paleta] = (byPal[r.paleta] || 0) + 1;
      const kind = roomOf(r.typId, r.roomId)?.kind;
      if (kind) ((byKind[kind] ??= {})[r.paleta] = (byKind[kind][r.paleta] || 0) + 1);
    });
    const palRank = PALETTES.map((p) => [p.id, byPal[p.id] || 0]).sort((a, b) => b[1] - a[1]);
    const maxPal = palRank[0]?.[1] || 0;
    const typRank = TYPOLOGIES.map((t) => [t, all.filter((c) => interest(c).includes(t.id)).length]).sort((a, b) => b[1] - a[1]);
    const maxTyp = typRank[0]?.[1] || 0;
    const week = all.filter((c) => Date.now() - new Date(c.creado).getTime() < 7 * 86400000).length;
    const withFav = all.filter((c) => favRows(c).length).length;
    const kinds = Object.keys(byKind).map((k) => {
      const top = Object.entries(byKind[k]).sort((a, b) => b[1] - a[1])[0];
      return `<li><span>${esc(KIND_LABEL[k] || k)}</span><strong>${esc(palName(top[0]))}</strong><small>${plural(top[1], "voto", "votos")}</small></li>`;
    });

    $p("cli-insights").innerHTML = `
      <h2 id="ins-title">Gustos de los clientes</h2>
      <div class="kpis">
        <div><strong>${all.length}</strong><span>clientes registrados</span></div>
        <div><strong>${withFav}</strong><span>ya eligieron favoritas</span></div>
        <div><strong>${week}</strong><span>nuevos en 7 días</span></div>
        <div><strong>${rows.length}</strong><span>favoritas guardadas</span></div>
      </div>
      ${rows.length || maxTyp ? `
      <div class="ins-grid">
        <div>
          <h3>Paletas más elegidas</h3>
          <ul class="bars">${palRank.map(([id, n]) => `<li><span>${esc(palName(id))}</span><div class="bar"><i style="width:${maxPal ? Math.round((n / maxPal) * 100) : 0}%"></i></div><b>${n}</b></li>`).join("")}</ul>
        </div>
        <div>
          <h3>Tipologías con más interés</h3>
          <ul class="bars">${typRank.map(([t, n]) => `<li><span>${esc(t.name)}${Clients.isAvailable(t.id) ? "" : ' <em class="tag-off">agotada</em>'}</span><div class="bar"><i style="width:${maxTyp ? Math.round((n / maxTyp) * 100) : 0}%"></i></div><b>${n}</b></li>`).join("")}</ul>
        </div>
        <div>
          <h3>La paleta preferida por ambiente</h3>
          ${kinds.length ? `<ul class="kinds">${kinds.join("")}</ul>` : '<p class="cli-hint">Aún no hay favoritas.</p>'}
        </div>
      </div>` : '<p class="cli-hint">Cuando los clientes marquen favoritas, aquí verás qué paletas y tipologías prefieren.</p>'}`;
  }

  // --- Lista ---
  function renderList(list, total) {
    if (!total) {
      $p("cli-list").innerHTML = `<p class="cli-empty">Todavía no hay clientes. Usa <strong>Registrar cliente</strong> para crear uno de prueba, o carga unos ejemplos para ver cómo se ve el panel.</p>`;
    } else if (!list.length) {
      $p("cli-list").innerHTML = `<p class="cli-empty">Ningún cliente coincide con la búsqueda.</p>`;
    } else {
      $p("cli-list").innerHTML = list.map((c) => {
        const ids = interest(c);
        const nFav = favRows(c).length;
        return `
        <article class="cli-row">
          <div class="cli-who"><strong>${esc(c.nombre)} ${esc(c.apellido)}</strong><small>DNI ${esc(c.dni)} · ${esc(ORIGIN[c.origen] || c.origen)}</small></div>
          <div class="cli-contact"><span>${esc(c.email)}</span><span>${esc(c.celular)}</span></div>
          <div class="cli-like">
            ${ids.length ? ids.map((id) => `<span class="chip ${Clients.isAvailable(id) ? "" : "off"}">${esc(typ(id).name)}${Clients.isAvailable(id) ? "" : " · agotada"}</span>`).join("") : '<span class="cli-none">Sin elegir todavía</span>'}
            ${nFav ? `<small>${plural(nFav, "favorita", "favoritas")}</small>` : ""}
          </div>
          <div class="cli-last"><small>Última actividad</small><span>${ago(c.ultima)}</span></div>
          <div class="cli-act"><button class="btn btn-ghost" type="button" data-cli-open="${c.id}">Ver detalle</button></div>
        </article>`;
      }).join("");
    }
    const examples = Clients.all().filter((c) => c.origen === "ejemplo").length;
    $p("cli-samples").innerHTML = examples
      ? `Hay ${plural(examples, "cliente de ejemplo", "clientes de ejemplo")}. <button class="link-btn" type="button" id="cli-clear-samples">Borrar ejemplos</button>`
      : `<button class="link-btn" type="button" id="cli-load-samples">Cargar clientes de ejemplo</button>`;
  }

  function render() {
    const all = Clients.all();
    const q = $p("cli-q").value.trim().toLowerCase();
    const list = q ? all.filter((c) => [c.dni, c.nombre, c.apellido, c.email, c.celular].join(" ").toLowerCase().includes(q)) : all;
    renderStock();
    renderInsights(all);
    renderList(list, all.length);
  }

  // --- Detalle de un cliente ---
  let current = null;
  let confirmDelete = false;

  function eventText(e) {
    const t = typ(e.typId)?.name;
    const room = roomOf(e.typId, e.roomId)?.name;
    switch (e.tipo) {
      case "registro": return "Se registró";
      case "reingreso": return "Sus datos se actualizaron desde el panel";
      case "reingreso-intento": return "Alguien intentó registrarse de nuevo con su DNI";
      case "visita": return "Abrió su enlace";
      case "tipologia-vista": return `Recorrió el ${t}`;
      case "favorita": return `Eligió la paleta ${palName(e.paleta)} para ${room} (${t})`;
      case "favorita-quitada": return `Quitó su favorita de ${room} (${t})`;
      case "tipologia-interes": return `Marcó que le interesa el ${t}`;
      case "tipologia-quitada": return `Quitó el interés en el ${t}`;
      default: return e.tipo;
    }
  }

  function followText(rec) {
    const link = Clients.linkFor(rec);
    const ids = interest(rec);
    const free = ids.filter((id) => Clients.isAvailable(id));
    const hi = `Hola ${rec.nombre}, te escribe tu asesor de ${PROJECT.agency}. `;
    if (!ids.length) {
      return `${hi}Vi que te registraste para conocer ${PROJECT.name}. ¿Te gustaría que coordinemos una visita a la sala de ventas en ${PROJECT.address}? Aquí tienes tu enlace para seguir viendo opciones: ${link}`;
    }
    if (!free.length) {
      return `${hi}El departamento que te gustó ya no está disponible, pero tenemos otras tipologías en ${PROJECT.name} que pueden encajar con lo que buscas. ¿Te cuento cuáles? Tu enlace: ${link}`;
    }
    const t = typ(free[0]);
    const likes = favRows(rec).filter((r) => r.typId === t.id && r.paleta).slice(0, 3).map((r) => `${palName(r.paleta)} en ${roomOf(t.id, r.roomId)?.name.toLowerCase()}`);
    return `${hi}Vi que te gustó el ${t.name} (${area2(t.area)} m²) de ${PROJECT.name}${likes.length ? ", con la paleta " + likes.join(", ") : ""}. Sigue disponible. ¿Coordinamos una visita para verlo en persona? Tu enlace: ${link}`;
  }

  function renderDetail() {
    const rec = current;
    const ids = interest(rec);
    const rows = favRows(rec);
    $p("cd-sub").textContent = `DNI ${rec.dni} · ${ORIGIN[rec.origen] || rec.origen} · registrado el ${when(rec.creado)}`;
    $p("cd-title").textContent = `${rec.nombre} ${rec.apellido}`;
    const link = Clients.linkFor(rec);
    const wa = Clients.waNumber(rec);
    $p("cd-body").innerHTML = `
      <section class="cd-sec">
        <h3>Contacto</h3>
        <dl class="cd-dl">
          <dt>Correo</dt><dd>${esc(rec.email)}</dd>
          <dt>Celular</dt><dd>${esc(rec.celular)}</dd>
          <dt>Autorizó el uso de sus datos</dt><dd>${rec.consentimiento ? "Sí" : "No"}</dd>
        </dl>
      </section>

      <section class="cd-sec">
        <h3>Enlace único</h3>
        <p class="cli-hint">Solo muestra la información de este cliente. Puedes enviárselo las veces que quieras.</p>
        <input class="cd-input" id="cd-link" readonly value="${esc(link)}" aria-label="Enlace único del cliente">
        <div class="cd-actions">
          <button class="btn btn-primary" type="button" id="cd-copy">Copiar enlace</button>
          <button class="btn btn-ghost" type="button" id="cd-as">Abrir como este cliente</button>
        </div>
      </section>

      <section class="cd-sec">
        <h3>Lo que le gusta</h3>
        ${ids.length ? ids.map((id) => {
          const t = typ(id);
          const free = Clients.isAvailable(id);
          const mine = rows.filter((r) => r.typId === id);
          const snap = PubStore.get(id);
          return `<div class="cd-typ">
            <header><strong>${esc(t.name)}</strong><span class="pill-av ${free ? "ok" : "off"}">${free ? "Disponible" : "Agotada"}</span></header>
            ${mine.length ? `<ul>${mine.map((r) => {
              const room = roomOf(id, r.roomId);
              const opt = snap?.rooms?.find((x) => x.id === r.roomId)?.options?.find((o) => o.key === r.key) || null;
              const pal = PALETTES.find((p) => p.id === r.paleta);
              const scene = opt?.img ? `<img src="${esc(opt.img)}" alt="" loading="lazy">`
                : opt ? sceneSvg(opt.scene, opt.palette, opt.variant || 0) : (pal && room ? sceneSvg(USES[room.kind][0].scene, pal.p, 0) : "");
              return `<li><span class="t">${scene}</span><div><strong>${esc(room?.name || r.roomId)}</strong><small>${opt?.img ? esc(opt.label) : "Paleta " + esc(palName(r.paleta))}</small></div></li>`;
            }).join("")}</ul>` : '<p class="cli-hint">Marcó la tipología, pero todavía no eligió paletas.</p>'}
          </div>`;
        }).join("") : '<p class="cli-hint">Todavía no eligió ninguna tipología ni paleta.</p>'}
      </section>

      <section class="cd-sec">
        <h3>Seguimiento sugerido</h3>
        <p class="cli-hint">Mensaje armado con lo que le gustó y lo que sigue disponible. Edítalo antes de enviarlo.</p>
        <textarea class="cd-input" id="cd-msg" rows="5">${esc(followText(rec))}</textarea>
        <div class="cd-actions">
          <a class="btn btn-primary" id="cd-wa" target="_blank" rel="noopener" href="#">Enviar por WhatsApp a ${esc(rec.celular)}</a>
          <button class="btn btn-ghost" type="button" id="cd-copy-msg">Copiar mensaje</button>
        </div>
      </section>

      <section class="cd-sec">
        <h3>Actividad reciente</h3>
        ${rec.actividad.length ? `<ol class="cd-log">${rec.actividad.slice(-15).reverse().map((e) => `<li><time>${when(e.t)}</time><span>${esc(eventText(e))}</span></li>`).join("")}</ol>` : '<p class="cli-hint">Sin actividad todavía.</p>'}
      </section>

      <section class="cd-sec cd-danger">
        <button class="btn btn-ghost" type="button" id="cd-del">${confirmDelete ? "¿Seguro? Pulsa de nuevo para eliminar" : "Eliminar cliente"}</button>
      </section>`;
    syncWa();
    void wa;
  }
  function syncWa() {
    const a = $p("cd-wa");
    if (!a || !current) return;
    const n = Clients.waNumber(current);
    a.href = `https://wa.me/${n}?text=${encodeURIComponent($p("cd-msg").value)}`;
  }

  function openDetail(id) {
    current = Clients.byId(id);
    if (!current) return;
    confirmDelete = false;
    renderDetail();
    if (!$p("cli-detail").open) $p("cli-detail").showModal();
  }
  function closeDetail() {
    if ($p("cli-detail").open) $p("cli-detail").close();
    current = null;
    render();
  }

  // --- Clientes de ejemplo para ver el panel con datos ---
  function seed() {
    const people = [["María", "Quispe"], ["Carlos", "Rojas"], ["Lucía", "Vargas"], ["Jorge", "Salazar"], ["Rosa", "Huamán"], ["Diego", "Campos"]];
    const likes = ["calida", "suave", "estandar", "fresca", "magna", "dkasa", "contraste"];
    const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
    people.forEach(([nombre, apellido], i) => {
      const dni = "7000000" + (i + 1);
      if (Clients.byDni(dni)) return;
      const rec = Clients.create({ dni, nombre, apellido, email: `ejemplo${i + 1}@correo.com`, celular: `90000000${i + 1}`, consentimiento: true, origen: "ejemplo" });
      const base = Date.now() - (i * 1.3 + 0.2) * 86400000;
      const at = (h) => new Date(base + h * 3600000).toISOString();
      rec.creado = at(0);
      rec.actividad.push({ t: at(0), tipo: "registro" });
      const typs = TYPOLOGIES.slice().sort(() => Math.random() - 0.5).slice(0, 1 + (i % 2));
      typs.forEach((t, k) => {
        rec.actividad.push({ t: at(1 + k), tipo: "tipologia-vista", typId: t.id });
        if (i % 3 !== 2) { rec.tipologias[t.id] = true; rec.actividad.push({ t: at(1.5 + k), tipo: "tipologia-interes", typId: t.id }); }
        const rooms = t.rooms.filter((r) => r.kind).sort(() => Math.random() - 0.5).slice(0, 2 + (i % 3));
        rooms.forEach((r, j) => {
          const pal = j === 0 ? pick(["calida", "suave", "calida", "estandar"]) : pick(likes);
          (rec.favoritas[t.id] ??= {})[r.id] = "p:" + pal;
          rec.actividad.push({ t: at(2 + k + j * 0.2), tipo: "favorita", typId: t.id, roomId: r.id, paleta: pal });
        });
      });
      rec.ultima = at(3);
      Clients.save(rec);
      rec.ultima = at(3);
      Clients.event(rec, "visita");
      rec.ultima = at(3 + i);
      Clients.save(rec);
    });
  }

  function bind() {
    $p("cli-q").addEventListener("input", render);
    $p("cli-new").addEventListener("click", () => Client.registerClient(() => render()));
    $p("cli-stock").addEventListener("click", (e) => {
      const b = e.target.closest("[data-stock]");
      if (!b) return;
      Clients.setAvailable(b.dataset.stock, b.getAttribute("aria-pressed") !== "true");
      render();
    });
    $p("cli-list").addEventListener("click", (e) => {
      const b = e.target.closest("[data-cli-open]");
      if (b) openDetail(b.dataset.cliOpen);
    });
    $p("cli-samples").addEventListener("click", (e) => {
      if (e.target.closest("#cli-load-samples")) { seed(); render(); }
      if (e.target.closest("#cli-clear-samples")) { Clients.removeWhere((c) => c.origen === "ejemplo"); render(); }
    });
    $p("cd-close").addEventListener("click", closeDetail);
    $p("cli-detail").addEventListener("cancel", () => setTimeout(closeDetail, 0));
    $p("cli-detail").addEventListener("click", (e) => { if (e.target === $p("cli-detail")) closeDetail(); });
    $p("cd-body").addEventListener("input", (e) => { if (e.target.id === "cd-msg") syncWa(); });
    $p("cd-body").addEventListener("click", async (e) => {
      if (e.target.closest("#cd-copy")) {
        $p("cd-link").select();
        try { await navigator.clipboard.writeText($p("cd-link").value); e.target.textContent = "Enlace copiado"; } catch { e.target.textContent = "Selecciona y copia el enlace"; }
      }
      if (e.target.closest("#cd-copy-msg")) {
        try { await navigator.clipboard.writeText($p("cd-msg").value); e.target.textContent = "Mensaje copiado"; } catch { e.target.textContent = "Selecciona y copia el mensaje"; }
      }
      if (e.target.closest("#cd-as")) { const rec = current; closeDetail(); Client.openAs(rec); }
      if (e.target.closest("#cd-del")) {
        if (!confirmDelete) { confirmDelete = true; renderDetail(); return; }
        Clients.remove(current.id);
        closeDetail();
      }
    });
  }

  let bound = false;
  return {
    render() {
      if (!bound) { bound = true; bind(); }
      render();
    },
  };
})();
