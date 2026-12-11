// Portal del vendedor: pantalla de planos y pantalla de visualización.
// Estado: tipología y ambiente activos, y la imagen realista que se ve en cada ambiente.

const $ = (id) => document.getElementById(id);
const fmt = (n) => String(n).replace(".", ",");
const dim = (n) => (Math.round(n * 100) % 10 ? n.toFixed(2) : n.toFixed(1)).replace(".", ",");

const state = {
  typ: TYPOLOGIES[1].id,
  room: null,
  renderPick: {}, // { "<tipología>:<ambiente>": id del render que se está viendo }
};

const typology = () => TYPOLOGIES.find((t) => t.id === state.typ);
const viewRooms = (t) => t.rooms.filter((r) => r.kind);

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Ilustración de siempre (uso y paleta estándar) para las tipologías sin imágenes realistas.
const imageOf = (room) => sceneSvg((USES[room.kind].find((u) => u.id === room.defaultUse) || USES[room.kind][0]).scene, PALETTES[0].p, 0);
const sizeText = (r) => `${dim(r.w)} × ${dim(r.l)} m · ${fmt(r.area)} m² aprox.`;

// --- Planos: recorta la planta y, si el plano tiene fondo negro, lo vuelve transparente ---

const DARK_SUM = 110; // R+G+B por debajo de esto se considera fondo oscuro

// El fondo es oscuro si lo es la esquina superior izquierda de la imagen completa.
function hasDarkBackground(img) {
  const probe = document.createElement("canvas");
  probe.width = probe.height = 1;
  const g = probe.getContext("2d");
  g.drawImage(img, 0, 0, 1, 1, 0, 0, 1, 1);
  const [r, gr, b] = g.getImageData(0, 0, 1, 1).data;
  return r + gr + b < DARK_SUM;
}

const planCache = {};
function planImage(plan) {
  return (planCache[plan.img] ??= new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      const [x, y, w, h] = plan.crop;
      const c = document.createElement("canvas");
      c.width = w; c.height = h;
      const g = c.getContext("2d");
      g.drawImage(img, x, y, w, h, 0, 0, w, h);
      if (hasDarkBackground(img)) {
        const d = g.getImageData(0, 0, w, h);
        for (let i = 0; i < d.data.length; i += 4) {
          if (d.data[i] + d.data[i + 1] + d.data[i + 2] < DARK_SUM) d.data[i + 3] = 0;
        }
        g.putImageData(d, 0, 0);
      }
      resolve(c.toDataURL());
    };
    img.onerror = () => resolve(plan.img);
    img.src = plan.img;
  }));
}
function fillPlans(root) {
  root.querySelectorAll("img[data-plan]").forEach((el) => {
    const [typId, i] = el.dataset.plan.split(":");
    planImage(TYPOLOGIES.find((t) => t.id === typId).plans[+i]).then((src) => { el.src = src; });
  });
}

// --- Pantalla 1: planos ---

// Resumen de las imágenes realistas de una tipología, para su tarjeta de Planos.
function renderSummaryHtml(t) {
  const renders = t.rooms.flatMap((r) => r.renders || []);
  if (!renders.length) return "";
  const ready = renders.filter((r) => r.status === "ready").length;
  const failed = renders.filter((r) => r.status === "failed");
  if (renders.some((r) => r.status === "pending")) {
    return `<p class="render-status">Generando imágenes realistas… ${ready} de ${renders.length} listas</p>`;
  }
  if (failed.length) {
    return `<p class="render-status render-status-warn">${ready} de ${renders.length} imágenes realistas listas. ${failed.length} no se pudieron generar: ${esc(failed[0].error || "error desconocido")}</p>`;
  }
  return `<p class="render-status render-status-ok">✓ ${ready} imágenes realistas listas</p>`;
}

function renderPlanos() {
  const nPlans = TYPOLOGIES.reduce((n, t) => n + t.plans.length, 0);
  $("planos-tag").textContent = `${PROJECT.name} · ${PROJECT.address}`;
  $("upload-banner").innerHTML = `<b>✓ ${nPlans} planos cargados correctamente</b> · ${TYPOLOGIES.length} tipologías identificadas`;

  $("typology-cards").innerHTML = TYPOLOGIES.map((t) => `
    <article class="typ-card">
      <header>
        <div>
          <h2>${t.name}</h2>
          <ul class="facts">
            <li><b>${fmt(t.area)}</b> m²</li>
            <li><b>${t.bedrooms}</b> ${t.bedrooms === 1 ? "dormitorio" : "dormitorios"}</li>
            <li><b>${t.bathrooms}</b> ${t.bathrooms === 1 ? "baño" : "baños"}</li>
            <li><b>${t.rooms.length}</b> ambientes</li>
          </ul>
          ${t.areaNote ? `<p class="note">${t.areaNote}</p>` : ""}
          ${renderSummaryHtml(t)}
        </div>
        <span class="status-ok">✓ Cargado correctamente</span>
      </header>
      <div class="typ-body">
        <div class="plans plans-${t.plans.length}">
          ${t.plans.map((p, i) => `
            <figure>
              <img data-plan="${t.id}:${i}" alt="Plano ${t.name}, ${p.label}">
              <figcaption>${p.label}</figcaption>
            </figure>`).join("")}
        </div>
        <div class="rooms-table">
          <table>
            <thead><tr><th>Ambiente</th><th>Medidas aprox.</th><th>Área</th></tr></thead>
            <tbody>
              ${t.rooms.map((r) => `
                <tr>
                  <td>${r.name}${r.level ? ` <small>nivel ${r.level}</small>` : ""}</td>
                  <td>${dim(r.w)} × ${dim(r.l)} m</td>
                  <td>${fmt(r.area)} m²</td>
                </tr>`).join("")}
            </tbody>
          </table>
          <a class="btn btn-primary" href="#visualizar-${t.id}">Ver cómo se vería →</a>
        </div>
      </div>
    </article>`).join("");
  fillPlans($("typology-cards"));
}

// --- Pantalla 2: visualizar ---
// Cada ambiente con tipo tiene una o más imágenes realistas (opciones de diseño) que
// genera el servidor. Las tipologías anteriores a eso muestran la ilustración de siempre.

const renderKey = (t, room) => t.id + ":" + room.id;
const roomRenders = (room) => room.renders || [];

// La opción que se está viendo: la elegida, si no la primera lista y, si no, la primera.
function renderOf(t, room) {
  const list = roomRenders(room);
  return list.find((r) => r.id === state.renderPick[renderKey(t, room)])
    || list.find((r) => r.status === "ready")
    || list[0]
    || null;
}

const RENDER_STATUS_TEXT = { ready: "Imagen realista", pending: "Generando…", failed: "No se pudo generar" };
const OUTDATED_TEXT = "Basada en la versión anterior de la imagen referencial";

function roomImageHtml(t, room, render) {
  if (!render) return imageOf(room); // tipología sin imágenes realistas
  if (render.status === "ready") return `<img class="room-photo" src="${esc(render.img)}" alt="${esc(room.name)}, ${esc(render.name)}">`;
  if (render.status === "pending") return `<div class="image-note"><b>Generando la imagen realista…</b><span>Puede tardar unos segundos. Se mostrará sola cuando esté lista.</span></div>`;
  return `<div class="image-note image-note-error"><b>No se pudo generar la imagen.</b><span>${esc(render.error || "Inténtalo de nuevo más tarde.")}</span></div>`;
}

function designListHtml(room, render) {
  const list = roomRenders(room);
  if (!list.length) return `<p class="design-empty">Este ambiente aún no tiene imagen realista. Se genera al preparar el ambiente sobre el plano.</p>`;
  return list.map((r) => `
    <div class="pick-row">
      <button class="pick" data-render="${r.id}" aria-pressed="${render && r.id === render.id}">
        <span class="design-thumb">${r.status === "ready" ? `<img src="${esc(r.img)}" alt="">` : ""}</span>
        <span><strong>${esc(r.name)}</strong><small>${RENDER_STATUS_TEXT[r.status] || ""}</small>${r.outdated ? `<small class="outdated">${OUTDATED_TEXT}</small>` : ""}</span>
        <span class="check-mark">✓</span>
      </button>
      ${r.status === "ready" ? `<label class="vis-toggle"><input type="checkbox" data-vis="${r.id}"${r.visible !== false ? " checked" : ""}> Visible para el cliente</label>` : ""}
    </div>`).join("");
}

function renderVisualizar() {
  const t = typology();
  const rooms = viewRooms(t);
  const room = rooms.find((r) => r.id === state.room) || rooms[0] || null;
  state.room = room ? room.id : null;

  $("typ-tabs").innerHTML = TYPOLOGIES.map((x) => `
    <button class="tab" role="tab" data-typ="${x.id}" aria-selected="${x.id === t.id}">${x.name} · ${fmt(x.area)} m²</button>`).join("");

  $("room-tabs").innerHTML = rooms.map((r) => `
    <button class="tab" role="tab" data-room="${r.id}" aria-selected="${r.id === state.room}">${esc(r.name)}</button>`).join("");

  const planIndex = room && room.level ? room.level - 1 : 0;
  $("plan-mini-label").textContent = `Plano · ${t.plans[planIndex].label}`;
  $("plan-mini").innerHTML = `<div class="plan-stack"><img data-plan="${t.id}:${planIndex}" alt="Plano ${esc(t.name)}"></div>`;
  fillPlans($("plan-mini"));

  if (!room) {
    $("room-image").innerHTML = `<div class="image-note"><b>Esta tipología no tiene ambientes para visualizar.</b><span>Agrega la columna «tipo» en el CSV de ambientes.</span></div>`;
    $("image-badge").textContent = t.name;
    $("image-size").textContent = "";
    $("design-list").innerHTML = "";
    ScenePanel.render(t, null);
    AssistantPanel.render(t.id, null, null);
    renderPublishBar();
    return;
  }

  const render = renderOf(t, room);
  $("room-image").innerHTML = roomImageHtml(t, room, render);
  $("image-badge").textContent = `${room.name} · ${render ? render.name : "Ilustración referencial"}`;
  $("image-size").textContent = sizeText(room);
  $("design-list").innerHTML = designListHtml(room, render);
  ScenePanel.render(t, room);
  AssistantPanel.render(t.id, room, roomRenders(room).find((r) => r.status === "ready" && r.img) || null);
  renderPublishBar();
}

// Al agregar una imagen del chat como alternativa: se actualiza el catálogo y se muestra esa opción.
// Al validar una escena se pide su imagen: se actualiza el catálogo para seguir el avance.
ScenePanel.init({ onSaved: () => refreshTypologies() });

AssistantPanel.init({
  onAdded: async (render) => {
    state.renderPick[renderKey(typology(), typology().rooms.find((r) => r.id === state.room))] = render.id;
    await refreshTypologies();
    renderVisualizar();
  },
});

$("typ-tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-typ]");
  if (b) location.hash = "#visualizar-" + b.dataset.typ;
});
$("room-tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-room]");
  if (b) { state.room = b.dataset.room; renderVisualizar(); }
});
$("design-list").addEventListener("click", (e) => {
  const b = e.target.closest("[data-render]");
  if (!b) return;
  state.renderPick[renderKey(typology(), typology().rooms.find((r) => r.id === state.room))] = +b.dataset.render;
  renderVisualizar();
});

// --- Navegación entre pantallas ---

// El menú «Clientes» de la barra lateral se despliega con sus tres secciones al entrar en ellas.
const clientsGroup = $("side-clientes");
function syncClientsMenu(inClients) {
  const open = inClients && !clientsGroup.classList.contains("collapsed");
  clientsGroup.classList.toggle("open", open);
  $("side-clientes-parent").setAttribute("aria-expanded", String(open));
}
$("side-clientes-parent").addEventListener("click", (e) => {
  // Estando ya en Clientes, pulsar el título pliega o despliega el menú en vez de navegar.
  if ($("view-clientes").hidden) { clientsGroup.classList.remove("collapsed"); return; }
  e.preventDefault();
  clientsGroup.classList.toggle("collapsed");
  syncClientsMenu(true);
});

function route() {
  // Rutas: #proyectos (pantalla inicial), #planos, #visualizar o #visualizar-<tipología>, #clientes
  const hash = location.hash.slice(1);
  const view = hash.startsWith("planos") ? "planos"
    : hash.startsWith("visualizar") ? "visualizar"
    : hash.startsWith("clientes") ? "clientes"
    : "proyectos";
  const typId = hash.slice("visualizar-".length);
  if (view === "visualizar" && TYPOLOGIES.some((t) => t.id === typId) && typId !== state.typ) {
    state.typ = typId;
    state.room = null;
  }
  $("view-proyectos").hidden = view !== "proyectos";
  $("view-planos").hidden = view !== "planos";
  $("view-visualizar").hidden = view !== "visualizar";
  $("view-clientes").hidden = view !== "clientes";
  document.querySelectorAll("[data-nav]").forEach((a) => {
    const active = a.dataset.nav === view;
    a.classList.toggle("active", active);
    if (active) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (view === "proyectos") ProjectsPanel.render();
  if (view === "visualizar") renderVisualizar();
  if (view === "clientes") ClientsPanel.render(hash.slice("clientes-".length));
  syncClientsMenu(view === "clientes");
  window.scrollTo(0, 0);
}

// --- Publicar cambios: borrador vs. versión publicada ---
// El borrador es todo lo que el agente hace en esta pantalla. El cliente solo
// verá la versión publicada, que se arma al pulsar "Publicar cambios".

const canon = (v) =>
  Array.isArray(v) ? v.map(canon)
  : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, canon(v[k])]))
  : v;
const sig = (v) => JSON.stringify(canon(v));

// Registro autosuficiente: cada opción lleva su imagen, sin depender del catálogo.
// Se publican las opciones de diseño listas que el agente dejó visibles para el cliente.
function buildSnapshot(t) {
  const rooms = viewRooms(t).map((r) => {
    const options = roomRenders(r)
      .filter((x) => x.status === "ready" && x.img && x.visible !== false)
      .map((x) => ({ key: "r:" + x.id, label: x.name, name: "", img: x.img, use: "", paletteName: "" }));
    return { id: r.id, name: r.name, level: r.level ?? null, w: r.w, l: r.l, area: r.area, options };
  });
  return { typology: t.id, name: t.name, area: t.area, bedrooms: t.bedrooms, bathrooms: t.bathrooms, rooms };
}

function publishState(t) {
  const draft = buildSnapshot(t);
  const pub = PubStore.get(t.id);
  if (!pub) return { draft, pub: null, changed: draft.rooms.map((r) => r.name), same: false };
  const before = Object.fromEntries((pub.rooms || []).map((r) => [r.id, r]));
  const changed = draft.rooms.filter((r) => sig(r) !== sig(before[r.id] ?? null)).map((r) => r.name);
  return { draft, pub, changed, same: changed.length === 0 };
}

const when = (iso) => new Date(iso).toLocaleString("es-PE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const listNames = (names, max = 3) => (names.length > max ? `${names.slice(0, max).join(", ")} y ${names.length - max} más` : names.join(", "));

function renderPublishBar() {
  if ($("view-visualizar").hidden) return;
  const t = typology();
  const st = publishState(t);
  const total = st.draft.rooms.reduce((n, r) => n + r.options.length, 0);
  const { info } = PubStore;

  let kind, label, text;
  if (info.loading) {
    kind = "none"; label = "Cargando"; text = "Buscando lo que ya está publicado…";
  } else if (!st.pub) {
    kind = "none"; label = "Sin publicar"; text = "El cliente todavía no ve esta tipología.";
  } else if (st.same) {
    kind = "ok"; label = "Publicado"; text = `Versión ${st.pub.version} · ${when(st.pub.publishedAt)} · ${st.pub.publishedBy}`;
  } else {
    kind = "pending"; label = "Cambios sin publicar";
    text = `${st.changed.length === 1 ? "Cambió" : "Cambiaron"}: ${listNames(st.changed)} · Versión publicada: ${st.pub.version}`;
  }
  $("pub-state").className = "state state-" + kind;
  $("pub-state").textContent = label;
  $("pub-meta").textContent = text;
  $("pub-where").textContent = info.mode === "db"
    ? "Se guarda en la base compartida del artefacto."
    : "Se guarda solo en este navegador.";

  const btn = $("btn-publish");
  btn.disabled = info.loading || st.same || total === 0 || !info.canWrite;
  btn.textContent = st.same ? "Todo publicado" : "Publicar cambios";
  btn.title = !info.canWrite ? "Tu cuenta no puede publicar: pide acceso de Editor al dueño del artefacto."
    : total === 0 ? "Esta tipología aún no tiene imágenes listas para publicar."
    : "";
}

const publishDialog = $("publish-dialog");
$("btn-publish").addEventListener("click", () => {
  const t = typology();
  const st = publishState(t);
  $("pd-typ").textContent = t.name;
  $("pd-list").innerHTML = st.draft.rooms.map((r) => {
    const n = r.options.length;
    return `<li>${esc(r.name)}<span>${n ? `${n} ${n === 1 ? "opción" : "opciones"}` : "ninguna"}${st.pub && st.changed.includes(r.name) ? " · cambió" : ""}</span></li>`;
  }).join("");
  const empty = st.draft.rooms.filter((r) => !r.options.length).map((r) => r.name);
  $("pd-warn").hidden = !empty.length;
  $("pd-warn").textContent = empty.length ? `El cliente no verá estos ambientes: ${empty.join(", ")}.` : "";
  $("pd-note").textContent = PubStore.info.mode === "db"
    ? "Se guarda en la base compartida del artefacto y reemplaza la versión anterior."
    : "Se guarda solo en este navegador y reemplaza la versión anterior.";
  $("pd-error").hidden = true;
  $("pd-confirm").disabled = false;
  publishDialog.showModal();
});
$("pd-cancel").addEventListener("click", () => publishDialog.close());
$("pd-confirm").addEventListener("click", async () => {
  const t = typology();
  const st = publishState(t);
  $("pd-confirm").disabled = true;
  $("pd-error").hidden = true;
  const record = {
    ...st.draft,
    version: (st.pub?.version || 0) + 1,
    publishedAt: new Date().toISOString(),
    publishedBy: getSession()?.user || "agente",
  };
  try {
    await PubStore.write(t.id, record);
    publishDialog.close();
  } catch (err) {
    $("pd-error").textContent = err.message;
    $("pd-error").hidden = false;
    $("pd-confirm").disabled = false;
  }
});

// --- Login (contra la API) ---
// La sesión vive en una cookie HttpOnly que entrega el servidor (POST /api/v1/auth/login):
// el navegador no guarda ni ve la clave ni el token.

const AUTH_URL = "/api/v1/auth";
const LOGIN_ERRORS = {
  invalid: "Usuario o contraseña incorrectos.",
  server: "No se pudo iniciar sesión. Intenta de nuevo.",
  network: "No hay conexión con el servidor.",
};

let currentSession = null; // { user: nombre de usuario, name: nombre para mostrar, isAdmin }

const getSession = () => currentSession;
const sessionFrom = (u) => ({ user: u.username, name: u.display_name, isAdmin: !!u.is_admin });

// Pregunta al servidor si hay una sesión vigente (por ejemplo, al recargar la página).
async function loadSession() {
  try {
    const response = await fetch(`${AUTH_URL}/me`);
    currentSession = response.ok ? sessionFrom(await response.json()) : null;
  } catch {
    currentSession = null;
  }
}

// La versión para el cliente (#cliente, #cliente-<tipología>) es pública: no pide sesión.
const isClientHash = () => /^cliente($|-)/.test(location.hash.slice(1));

function gate() {
  if (isClientHash()) {
    $("login").hidden = true;
    $("app").hidden = true;
    Client.show();
    return;
  }
  Client.hide();
  const session = getSession();
  $("login").hidden = !!session;
  $("app").hidden = !session;
  if (session) {
    $("user-chip").textContent = session.name;
    route();
  } else {
    $("login-user").focus({ preventScroll: true });
  }
}

// Envía las credenciales. Devuelve el texto del error, o null si el ingreso fue correcto.
async function submitLogin(username, password) {
  try {
    const response = await fetch(`${AUTH_URL}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (response.status === 401) return LOGIN_ERRORS.invalid;
    if (!response.ok) return LOGIN_ERRORS.server;
    currentSession = sessionFrom(await response.json());
    return null;
  } catch {
    return LOGIN_ERRORS.network;
  }
}

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const button = e.target.querySelector('button[type="submit"]');
  button.disabled = true;
  const error = await submitLogin($("login-user").value.trim(), $("login-pass").value);
  button.disabled = false;
  $("login-error").hidden = !error;
  if (error) {
    $("login-error").textContent = error;
    return;
  }
  $("login-pass").value = "";
  location.hash = "#proyectos"; // la pantalla inicial después del login
  gate();
});

$("btn-logout").addEventListener("click", async () => {
  try {
    await fetch(`${AUTH_URL}/logout`, { method: "POST" });
  } catch {
    // Sin conexión: igual se cierra la sesión en pantalla; el servidor la vence sola.
  }
  currentSession = null;
  $("login-user").value = "";
  gate();
});

renderPlanos();
window.addEventListener("hashchange", gate);
PubStore.onChange(renderPublishBar);
PubStore.init(TYPOLOGIES.map((x) => x.id));
loadSession().then(gate);
