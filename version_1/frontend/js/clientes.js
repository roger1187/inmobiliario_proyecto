// Clientes: registros, actividad y panel de seguimiento del agente.
//
// Los clientes y su actividad se guardan en el servidor (base de datos). `Clients` es el único
// punto de acceso: lee de una copia en memoria que se refresca con `refresh()` (asesor) o `load()`
// (cliente con su enlace), y escribe con llamadas al servidor. Solo la disponibilidad por
// tipología sigue en el navegador.
//
// Un registro de cliente (la forma que devuelve la API):
//   { id, token, dni, nombre, apellido (opcional), email, celular, consentimiento, origen,
//     distrito, edad (rango), genero, familia ("si" | "no"), medio (cómo se enteró): opcionales,
//     creado, actualizado, ultima,
//     favoritas: { [tipología]: { [ambiente]: clave de la opción } },
//     tipologias: { [tipología]: true },
//     actividad: [ { t, tipo, ...datos } ] }

// Opciones de los datos opcionales del cliente (selectores del registro y filtros del análisis).
// Un dato sin completar se guarda como "" y en los gráficos aparece como «Sin dato».
const CLIENT_OPTIONS = {
  distrito: [
    "Ancón", "Ate", "Barranco", "Breña", "Carabayllo", "Cercado de Lima", "Chaclacayo", "Chorrillos", "Cieneguilla",
    "Comas", "El Agustino", "Independencia", "Jesús María", "La Molina", "La Victoria", "Lince", "Los Olivos",
    "Lurigancho-Chosica", "Lurín", "Magdalena del Mar", "Miraflores", "Pachacámac", "Pucusana", "Pueblo Libre",
    "Puente Piedra", "Punta Hermosa", "Punta Negra", "Rímac", "San Bartolo", "San Borja", "San Isidro",
    "San Juan de Lurigancho", "San Juan de Miraflores", "San Luis", "San Martín de Porres", "San Miguel",
    "Santa Anita", "Santa María del Mar", "Santa Rosa", "Santiago de Surco", "Surquillo", "Villa El Salvador",
    "Villa María del Triunfo", "Callao", "Otro lugar",
  ],
  edad: [["18-24", "18 a 24 años"], ["25-34", "25 a 34 años"], ["35-44", "35 a 44 años"], ["45-54", "45 a 54 años"], ["55+", "55 años o más"]],
  genero: [["F", "Femenino"], ["M", "Masculino"], ["O", "Otro"], ["N", "Prefiere no decirlo"]],
  familia: [["si", "Sí, tiene familia"], ["no", "No"]],
  medio: [["redes", "Redes sociales"], ["web", "Página web"], ["referido", "Referido"], ["visita", "Visita directa"], ["otro", "Otro"]],
};
/** Etapas del seguimiento comercial, en orden: [valor del servidor, texto]. */
const CLIENT_STAGES = [["nuevo", "Nuevo"], ["contactado", "Contactado"], ["interesado", "Interesado"], ["visita_agendada", "Visita agendada"], ["negociacion", "Negociación"], ["ganado", "Ganado"], ["perdido", "Perdido"]];
const stageLabel = (value) => CLIENT_STAGES.find((s) => s[0] === value)?.[1] || value || "—";
const PROFILE_FIELDS = ["distrito", "edad", "genero", "familia", "medio"];
const NO_DATA = "Sin dato";
/** Texto de una opción (por ejemplo, «25-34» → «25 a 34 años»); vacío si no se completó. */
const optionLabel = (field, value) => {
  const option = CLIENT_OPTIONS[field].find((o) => (Array.isArray(o) ? o[0] : o) === value);
  return Array.isArray(option) ? option[1] : option || value || "";
};
/** Nombre completo del cliente (el apellido es opcional). */
const fullName = (c) => [c.nombre, c.apellido].filter(Boolean).join(" ");

/** Error de una llamada al servidor de clientes (con el mensaje en español para mostrar). */
class ClientsError extends Error {
  /** @param {number} status código HTTP @param {string} message explicación en español */
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const Clients = (() => {
  const ACTIVE_KEY = "portal-" + PROJECT.id + "-cliente-activo"; // código del enlace del cliente que usa este navegador
  const STOCK_KEY = "portal-" + PROJECT.id + "-disponibilidad";
  const API = `/api/v1/projects/${encodeURIComponent(PROJECT.id)}/clients`;
  const PORTAL = `/api/v1/portal/${encodeURIComponent(PROJECT.id)}/clients`;
  const GENERIC_ERROR = "No se pudo conectar con el servidor. Inténtalo de nuevo.";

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

  // Copia de lo último que devolvió el servidor: las pantallas leen de aquí, de forma síncrona.
  let db = {};
  const keep = (rec) => {
    db[rec.id] = rec;
    return rec;
  };
  const baseUrl = () => (/^(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)$/.test(location.hostname) ? location.href.split("#")[0] : PROJECT.publicUrl);
  const deviceType = () => (/iPad|Tablet/i.test(navigator.userAgent) ? "tablet" : /Mobi|Android|iPhone/i.test(navigator.userAgent) ? "mobile" : "desktop");

  /** Llama al servidor y devuelve el JSON (o null si no hay cuerpo); lanza ClientsError si falla. */
  async function call(url, method = "GET", body) {
    let response;
    try {
      response = await fetch(url, {
        method,
        headers: { Accept: "application/json", ...(body ? { "Content-Type": "application/json" } : {}) },
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch {
      throw new ClientsError(0, GENERIC_ERROR);
    }
    if (response.status === 204) return null;
    const json = await response.json().catch(() => null);
    if (!response.ok) throw new ClientsError(response.status, json?.error?.message || GENERIC_ERROR);
    return json;
  }

  // Disponibilidad de cada tipología (por defecto todas disponibles). Todavía en el navegador:
  // el estado vendido/disponible por departamento está en la base, pero aún no se usa aquí.
  let stock = read(STOCK_KEY, {});

  // Paleta (id) que corresponde a una opción favorita
  function paletteOfFav(typId, roomId, key) {
    if (!key) return null;
    if (key.startsWith("p:")) return key.slice(2);
    const name = PubStore.get(typId)?.rooms?.find((r) => r.id === roomId)?.options?.find((o) => o.key === key)?.paletteName;
    return PALETTES.find((p) => p.name === name)?.id || null;
  }

  return {
    mode: "server",
    all: () => Object.values(db).sort((a, b) => (b.ultima || b.actualizado || "").localeCompare(a.ultima || a.actualizado || "")),
    byId: (id) => (id ? db[id] || null : null),
    byDni: (dni) => Object.values(db).find((c) => c.dni === dni) || null,
    byToken: (token) => Object.values(db).find((c) => c.token === token) || null,

    /** Trae del servidor todos los clientes del proyecto (solo para asesores con sesión). */
    async refresh() {
      db = {};
      (await call(API)).forEach(keep);
      return this.all();
    },
    /** Trae al cliente dueño de un enlace único; lanza ClientsError (404) si no existe. */
    async load(token) {
      return keep(await call(`${PORTAL}/${encodeURIComponent(token)}`));
    },
    /**
     * Registra a un cliente (el asesor, o el propio cliente desde el formulario público).
     * Devuelve `{ rec, created }`; lanza ClientsError con el mensaje a mostrar.
     */
    async register(data, agent) {
      const known = agent && this.byDni(data.dni);
      const rec = keep(await call(agent ? API : `${API}/register`, "POST", data));
      return { rec, created: !known };
    },
    /** Registra un ingreso con el enlace del cliente; si lo abre un asesor con sesión, queda marcado como suyo. */
    async trackVisit(rec) {
      return keep(await call(`${PORTAL}/${encodeURIComponent(rec.token)}/visits`, "POST", { device: deviceType() }));
    },
    /** Registra que el cliente recorrió una tipología. */
    trackTypology: (rec, typId) => call(`${PORTAL}/${encodeURIComponent(rec.token)}/typology-views`, "POST", { typology: typId }),
    /** Marca o quita el interés en una tipología. */
    setInterest: (rec, typId, on) => call(`${PORTAL}/${encodeURIComponent(rec.token)}/interests/${encodeURIComponent(typId)}`, on ? "PUT" : "DELETE"),
    /** Guarda la favorita de un ambiente; con `key` vacío la quita. */
    setFavorite(rec, typId, roomId, key) {
      const base = `${PORTAL}/${encodeURIComponent(rec.token)}/favorites`;
      return key
        ? call(base, "PUT", { typology: typId, room: roomId, option: key })
        : call(`${base}/${encodeURIComponent(typId)}/${encodeURIComponent(roomId)}`, "DELETE");
    },
    // --- Seguimiento del asesor (solo con sesión): contactos, notas, etapas, tareas y visitas ---
    followUp: (rec) => call(`${API}/${rec.id}/follow-up`),
    /** Seguimiento de todos los clientes: contactos y notas por cliente, tareas pendientes y visitas a la sala. */
    overview: () => call(`/api/v1/projects/${encodeURIComponent(PROJECT.id)}/follow-up`),
    addNote: (rec, texto) => call(`${API}/${rec.id}/notes`, "POST", { texto }),
    addContact: (rec, contact) => call(`${API}/${rec.id}/contacts`, "POST", contact),
    /** Mueve al cliente de etapa y actualiza la copia en memoria. */
    async changeStage(rec, etapa, motivo) {
      const change = await call(`${API}/${rec.id}/stage`, "PUT", { etapa, motivo: motivo || null });
      if (db[rec.id]) db[rec.id].etapa = etapa;
      return change;
    },
    addTask: (rec, titulo, vence) => call(`${API}/${rec.id}/tasks`, "POST", { titulo, vence }),
    completeTask: (id) => call(`/api/v1/projects/${encodeURIComponent(PROJECT.id)}/tasks/${id}/done`, "PUT"),
    scheduleVisit: (rec, fecha) => call(`${API}/${rec.id}/room-visits`, "POST", { fecha }),
    setVisitStatus: (id, estado) => call(`/api/v1/projects/${encodeURIComponent(PROJECT.id)}/room-visits/${id}`, "PUT", { estado }),
    activeToken: () => read(ACTIVE_KEY, null),
    setActive: (rec) => write(ACTIVE_KEY, rec ? rec.token : null),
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
  const ORIGIN = { web: "Web", agente: "Agente" };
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
  // Línea con los datos de perfil que se completaron (por ejemplo, «San Miguel · 25 a 34 años · Con familia»)
  function profileLine(c) {
    const parts = [c.distrito, optionLabel("edad", c.edad), optionLabel("genero", c.genero), c.familia === "si" ? "Con familia" : c.familia === "no" ? "Sin familia" : ""].filter(Boolean);
    return parts.length ? `<small>${esc(parts.join(" · "))}</small>` : '<small class="cli-nodata">Perfil sin completar</small>';
  }

  function renderList(list, total) {
    if (!total) {
      $p("cli-list").innerHTML = `<p class="cli-empty">Todavía no hay clientes. Usa <strong>Registrar cliente</strong> para crear el primero; también aparecen aquí los que se registran solos desde el portal.</p>`;
    } else if (!list.length) {
      $p("cli-list").innerHTML = `<p class="cli-empty">Ningún cliente coincide con la búsqueda.</p>`;
    } else {
      $p("cli-list").innerHTML = list.map((c) => {
        const ids = interest(c);
        const nFav = favRows(c).length;
        return `
        <article class="cli-row">
          <div class="cli-who"><strong>${esc(fullName(c))}</strong><small>DNI ${esc(c.dni)} · ${esc(ORIGIN[c.origen] || c.origen)}</small>${profileLine(c)}</div>
          <div class="cli-contact"><span>${esc(c.email)}</span><span>${esc(c.celular)}</span></div>
          <div class="cli-like">
            ${ids.length ? ids.map((id) => `<span class="chip ${Clients.isAvailable(id) ? "" : "off"}">${esc(typ(id).name)}${Clients.isAvailable(id) ? "" : " · agotada"}</span>`).join("") : '<span class="cli-none">Sin elegir todavía</span>'}
            ${nFav ? `<small>${plural(nFav, "favorita", "favoritas")}</small>` : ""}
          </div>
          <div class="cli-last"><small>Última actividad</small><span>${ago(c.ultima)}</span></div>
          <div class="cli-act">
            <button class="btn btn-ghost" type="button" data-cli-open="${c.id}">Ver detalle</button>
            <button class="btn btn-ghost" type="button" data-cli-copy="${c.id}" title="Copia su enlace único para enviárselo">Copiar enlace</button>
          </div>
        </article>`;
      }).join("");
    }
    $p("cli-samples").innerHTML = "";
  }

  // Las tres secciones del menú Clientes: registro, resumen y detallado.
  const SECTIONS = {
    registro: ["Registro de clientes", "Registra a cada cliente con lo mínimo (DNI, nombre, celular y correo) y completa su perfil cuando puedas: distrito, edad, género y si tiene familia."],
    panorama: ["Panorama", "Cuánta gente llega, cuánta avanza y qué necesita atención hoy. Cada cifra se calcula con lo que los clientes hacen en el portal."],
    prioridades: ["Prioridades", "A quién llamar primero: cada cliente recibe un puntaje según lo que hizo en el portal."],
    ficha: ["Ficha del cliente", "Todo lo que hizo el cliente, en orden, y qué hacer ahora."],
    seguimiento: ["Tablero de seguimiento", "Cada cliente está en una etapa. Muévelo arrastrando su tarjeta a otra columna. También avanza sola al registrar un primer contacto o agendar una visita."],
    resumen: ["Resumen de uso", "El vistazo general: cuántos clientes se registran, cuántos entran a la plataforma, qué tan lejos llegan y quiénes son."],
    detalle: ["Análisis detallado", "Filtra por DNI, nombre, género, edad, distrito o número de ingresos, y mira cómo se comporta ese grupo."],
  };
  let section = "registro";

  function showSection() {
    Object.keys(SECTIONS).forEach((k) => { $p("cli-view-" + k).hidden = k !== section; });
    $p("cli-title").textContent = SECTIONS[section][0];
    $p("cli-lead").textContent = SECTIONS[section][1];
    document.querySelectorAll("[data-cli-tab], [data-sub]").forEach((a) => {
      const active = (a.dataset.cliTab || a.dataset.sub) === section;
      a.classList.toggle("active", active);
      if (active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
  }

  function render() {
    const all = Clients.all();
    showSection();
    if (section === "registro") {
      const q = $p("cli-q").value.trim().toLowerCase();
      const list = q ? all.filter((c) => [c.dni, c.nombre, c.apellido, c.email, c.celular].join(" ").toLowerCase().includes(q)) : all;
      renderList(list, all.length);
    } else if (section === "panorama" || section === "prioridades") {
      ClientsPriority.render(section);
    } else if (section === "ficha") {
      ClientsFicha.render();
    } else if (section === "seguimiento") {
      ClientsBoard.render();
    } else if (section === "resumen") {
      renderStock();
      renderInsights(all);
      ClientsAnalytics.render("resumen");
    } else {
      ClientsAnalytics.render("detalle");
    }
  }

  function eventText(e) {
    const t = typ(e.typId)?.name;
    const room = roomOf(e.typId, e.roomId)?.name;
    switch (e.tipo) {
      case "registro": return "Se registró";
      case "reingreso": return "Sus datos se actualizaron desde el panel";
      case "reingreso-intento": return "Alguien intentó registrarse de nuevo con su DNI";
      case "visita": return "Abrió su enlace";
      case "tipologia-vista": return `Recorrió el ${t}`;
      case "favorita": return e.paleta ? `Eligió la paleta ${palName(e.paleta)} para ${room} (${t})` : `Eligió una imagen para ${room} (${t})`;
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

  /** Abre la ficha de un cliente (pestaña «Ficha»). */
  function openDetail(id) {
    ClientsFicha.select(id);
    if (location.hash === "#clientes-ficha") render();
    else location.hash = "#clientes-ficha";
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
    $p("cli-list").addEventListener("click", async (e) => {
      const b = e.target.closest("[data-cli-open]");
      if (b) openDetail(b.dataset.cliOpen);
      const copy = e.target.closest("[data-cli-copy]");
      const rec = copy && Clients.byId(copy.dataset.cliCopy);
      if (!rec) return;
      try { await navigator.clipboard.writeText(Clients.linkFor(rec)); copy.textContent = "Enlace copiado"; } catch { copy.textContent = "No se pudo copiar"; }
      setTimeout(() => { copy.textContent = "Copiar enlace"; }, 2500);
    });
  }

  let bound = false;
  return {
    /** Pinta una sección: "registro" (por omisión), "resumen" o "detalle". */
    async render(name) {
      section = SECTIONS[name] ? name : "registro";
      if (!bound) { bound = true; bind(); }
      try {
        await Clients.refresh();
      } catch (error) {
        $p("cli-list").innerHTML = `<p class="cli-empty">${esc(error.message)}</p>`;
        return;
      }
      render();
    },
    openDetail,
    eventText,
    /** Ayudas que comparten las pantallas de clientes. */
    util: { esc, when, ago, favRows, interest, typ, roomOf, palName, followText, plural },
  };
})();
