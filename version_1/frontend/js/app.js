// Portal del vendedor: pantalla de planos y pantalla de visualización.
// Estado: tipología y ambiente activos, y la imagen realista que se ve en cada ambiente.

const $ = (id) => document.getElementById(id);
const fmt = (n) => String(n).replace(".", ",");
const dim = (n) => (Math.round(n * 100) % 10 ? n.toFixed(2) : n.toFixed(1)).replace(".", ",");

const state = {
  typ: (TYPOLOGIES[1] || TYPOLOGIES[0])?.id ?? null, // sin tipologías (carga limpia) queda vacío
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

/** Sin tipologías con plano (carga limpia): no hay nada que visualizar todavía. */
function renderVisualizarVacio() {
  $("typ-tabs").innerHTML = "";
  $("room-tabs").innerHTML = "";
  $("plan-mini-label").textContent = "";
  $("plan-mini").innerHTML = "";
  $("room-image").innerHTML = `<div class="image-note"><b>Todavía no hay tipologías con plano.</b><span>Carga los departamentos y luego sube los planos en Gestión de planos.</span></div>`;
  $("image-badge").textContent = "";
  $("image-size").textContent = "";
  $("design-list").innerHTML = "";
}

function renderVisualizar() {
  const t = typology();
  if (!t) return renderVisualizarVacio();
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
    $("room-image").innerHTML = `<div class="image-note"><b>Esta tipología no tiene ambientes para visualizar.</b><span>Ningún ambiente del DXF se reconoce como dormitorio, baño, cocina, sala o terraza: revisa los nombres de los rótulos.</span></div>`;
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
//
// Rutas (hash): #proyectos (lista, solo lectura), #planos (Gestión de planos) y #visualizar o
// #visualizar-<tipología> (Agente IA), estas dos solo dentro de un proyecto; #clientes-<sección>;
// y, solo para el administrador, #admin-usuarios, #admin-inmobiliaria y #admin-proyectos
// (#admin-proyectos-<proyecto> para editar uno). El servidor vuelve a comprobar el rol.

/** Secciones de cada grupo del menú: [hash, nombre]. Alimentan la barra lateral y las pestañas. */
const SUBNAV = {
  admin: [
    ["admin-usuarios", "Gestión de usuarios"],
    ["admin-inmobiliaria", "Gestión de inmobiliaria"],
    ["admin-proyectos", "Gestión de proyectos"],
  ],
  proyecto: [
    ["planos", "Gestión de planos"],
    ["visualizar", "Agente IA"],
  ],
};

const IN_PROJECT_VIEWS = ["planos", "visualizar"];
const sideGroup = (name) => $("side-" + name);

function renderSubnavs() {
  document.querySelectorAll("[data-subnav]").forEach((box) => {
    box.innerHTML = SUBNAV[box.dataset.subnav]
      .map(([hash, label]) => `<a href="#${hash}" data-route="${hash}">${label}</a>`)
      .join("");
  });
}

// Grupo del menú al que pertenece cada pantalla.
const groupOf = (view) => ({ usuarios: "admin", gestion: "admin", proyectos: "proyectos", planos: "proyectos", visualizar: "proyectos", clientes: "clientes" })[view];

// Cada grupo se despliega al entrar en él. «Proyectos» solo muestra sus secciones dentro de un proyecto.
// Los grupos plegables (Administrador y Clientes) se pliegan al pulsar su título estando ya dentro.
function syncSidebar(view, hash) {
  const active = groupOf(view);
  document.querySelectorAll(".side-group").forEach((group) => {
    const name = group.id.replace("side-", "");
    const isActive = name === active;
    const showsSub = isActive && (name !== "proyectos" || IN_PROJECT_VIEWS.includes(view));
    const open = showsSub && !group.classList.contains("collapsed");
    group.classList.toggle("no-sub", name === "proyectos" && !IN_PROJECT_VIEWS.includes(view)); // sin flecha si no hay desplegable
    group.classList.toggle("open", open);
    const parent = group.querySelector(".side-parent");
    parent.classList.toggle("active", isActive);
    parent.setAttribute("aria-expanded", String(open));
    if (isActive) parent.setAttribute("aria-current", "page");
    else parent.removeAttribute("aria-current");
    if (!isActive) group.classList.remove("collapsed");
  });
  document.querySelectorAll("[data-route]").forEach((a) => {
    const on = hash === a.dataset.route || hash.startsWith(a.dataset.route + "-");
    a.classList.toggle("active", on);
    if (on) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
}

document.querySelectorAll(".side-group[data-collapsible] .side-parent").forEach((parent) => {
  parent.addEventListener("click", (e) => {
    const group = parent.closest(".side-group");
    if (groupOf(currentView) !== group.id.replace("side-", "")) return; // desde fuera, entra al grupo
    e.preventDefault(); // estando dentro, pulsar el título pliega o despliega el menú
    group.classList.toggle("collapsed");
    syncSidebar(currentView, location.hash.slice(1));
  });
});

const isAdminUser = () => !!getSession()?.isAdmin;
let currentView = "proyectos";

function viewOf(hash) {
  if (hash.startsWith("admin-usuarios")) return "usuarios";
  if (hash.startsWith("admin-")) return "gestion";
  if (hash.startsWith("planos")) return "planos";
  if (hash.startsWith("visualizar")) return "visualizar";
  if (hash.startsWith("clientes")) return "clientes";
  return "proyectos";
}

function route() {
  const hash = location.hash.slice(1);
  if (hash.startsWith("admin-") && !isAdminUser()) {
    location.replace("#proyectos"); // las pantallas de administración no son para asesores
    return;
  }
  const view = viewOf(hash);
  currentView = view;
  const typId = hash.slice("visualizar-".length);
  if (view === "visualizar" && TYPOLOGIES.some((t) => t.id === typId) && typId !== state.typ) {
    state.typ = typId;
    state.room = null;
  }
  $("view-proyectos").hidden = view !== "proyectos" && view !== "gestion";
  $("view-usuarios").hidden = view !== "usuarios";
  $("view-planos").hidden = view !== "planos";
  $("view-visualizar").hidden = view !== "visualizar";
  $("view-clientes").hidden = view !== "clientes";
  $("side-admin").hidden = !isAdminUser();
  $("project-chip").hidden = !IN_PROJECT_VIEWS.includes(view); // el proyecto se nombra solo al estar dentro
  if (view === "proyectos" || view === "gestion") ProjectsPanel.render();
  if (view === "usuarios") UsersPanel.render();
  if (view === "visualizar") renderVisualizar();
  if (view === "clientes") ClientsPanel.render(hash.slice("clientes-".length));
  syncSidebar(view, hash);
  window.scrollTo(0, 0);
}

renderSubnavs();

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

let currentSession = null; // { user: nombre de usuario, name: nombre para mostrar, isAdmin, idleMinutes }

const getSession = () => currentSession;
const sessionFrom = (u) => ({ user: u.username, name: u.display_name, isAdmin: !!u.is_admin, idleMinutes: u.idle_timeout_minutes });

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
    IdleWatch.start(session.idleMinutes);
    route();
  } else {
    IdleWatch.stop();
    $("login-user").focus({ preventScroll: true });
  }
}

// Envía las credenciales. Devuelve el texto del error, o null si el ingreso fue correcto.
async function submitLogin(username, password) {
  try {
    const response = await fetch(`${AUTH_URL}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password, agency: window.AGENCY_SLUG ?? undefined }),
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

// --- Cierre por inactividad ---
// El servidor es quien manda: vence la sesión tras IDLE minutos sin peticiones (SESSION_IDLE_MINUTES
// en el .env) y cada petición la renueva. Esto solo avisa antes y lleva al inicio de sesión; mientras
// la persona usa la pantalla, avisa al servidor (GET /auth/me) para que no la cierre por error.
const IdleWatch = (() => {
  const ACTIVITY_EVENTS = ["pointerdown", "keydown", "wheel", "touchstart", "scroll"];
  const CHECK_MS = 15000;
  const WARNING_MS = 60000;
  const MESSAGES = {
    warning: "Tu sesión se cerrará en un minuto por inactividad.",
    closed: "Tu sesión se cerró por inactividad. Inicia sesión de nuevo.",
  };
  let idleMs = 0;
  let lastActivity = 0;
  let lastPing = 0;
  let timer = null;

  const markActivity = () => {
    lastActivity = Date.now();
    $("idle-warning").hidden = true;
  };

  // Avisa al servidor de que la persona sigue aquí; si ya la cerró, termina la sesión en pantalla.
  async function ping() {
    lastPing = Date.now();
    try {
      const response = await fetch(`${AUTH_URL}/me`);
      if (response.status === 401) expire();
    } catch {
      // Sin conexión: no se cierra nada; se reintenta más adelante.
    }
  }

  function expire() {
    stop();
    currentSession = null;
    $("login-user").value = "";
    gate();
    $("login-error").textContent = MESSAGES.closed;
    $("login-error").hidden = false;
  }

  async function check() {
    const idleFor = Date.now() - lastActivity;
    if (idleFor >= idleMs) {
      try {
        await fetch(`${AUTH_URL}/logout`, { method: "POST" });
      } catch {
        // Sin conexión: el servidor la vence solo.
      }
      expire();
    } else if (idleFor >= idleMs - WARNING_MS) {
      $("idle-warning-text").textContent = MESSAGES.warning;
      $("idle-warning").hidden = false;
    } else if (lastActivity > lastPing && Date.now() - lastPing >= idleMs / 3) {
      await ping();
    }
  }

  function start(minutes) {
    if (timer || !minutes) return;
    idleMs = minutes * 60000;
    lastActivity = lastPing = Date.now();
    ACTIVITY_EVENTS.forEach((name) => window.addEventListener(name, markActivity, { passive: true, capture: true }));
    timer = setInterval(check, CHECK_MS);
  }

  function stop() {
    if (!timer) return;
    clearInterval(timer);
    timer = null;
    ACTIVITY_EVENTS.forEach((name) => window.removeEventListener(name, markActivity, { capture: true }));
    $("idle-warning").hidden = true;
  }

  $("idle-warning-keep").addEventListener("click", async () => {
    markActivity();
    await ping();
  });

  return { start, stop };
})();

// --- Cambiar la propia contraseña (cualquier usuario con sesión) ---

const PASSWORD_MIN = 12;
const PASSWORD_MESSAGES = {
  wrong: "La contraseña actual no es correcta.",
  short: `La contraseña nueva debe tener al menos ${PASSWORD_MIN} caracteres.`,
  same: "La contraseña nueva debe ser distinta de la actual.",
  mismatch: "La confirmación no coincide con la contraseña nueva.",
  empty: "Escribe tu contraseña actual.",
  session: "Tu sesión venció. Inicia sesión de nuevo.",
  network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
  server: "No se pudo cambiar la contraseña. Inténtalo de nuevo.",
};

function showPasswordErrors(messages) {
  const box = $("pw-error");
  box.hidden = messages.length === 0;
  box.innerHTML = messages.length ? `<ul>${messages.map((m) => `<li>${m}</li>`).join("")}</ul>` : "";
}

function resetPasswordDialog() {
  ["pw-current", "pw-new", "pw-confirm"].forEach((id) => {
    $(id).value = "";
    $(id).type = "password";
  });
  document.querySelectorAll("#pw-form .pw-eye").forEach((b) => {
    b.setAttribute("aria-pressed", "false");
    b.setAttribute("aria-label", "Mostrar contraseña");
  });
  showPasswordErrors([]);
  $("pw-done").hidden = true;
}

function closePasswordDialog() {
  resetPasswordDialog();
  if ($("pw-dialog").open) $("pw-dialog").close();
}

/** Todos los problemas de los campos, juntos (el servidor solo comprueba que la actual sea la correcta). */
function passwordProblems() {
  const problems = [];
  const [current, next, again] = ["pw-current", "pw-new", "pw-confirm"].map((id) => $(id).value);
  if (!current) problems.push(PASSWORD_MESSAGES.empty);
  if (next.length < PASSWORD_MIN) problems.push(PASSWORD_MESSAGES.short);
  else if (next === current) problems.push(PASSWORD_MESSAGES.same);
  if (next !== again) problems.push(PASSWORD_MESSAGES.mismatch);
  return problems;
}

async function submitPasswordChange() {
  const problems = passwordProblems();
  showPasswordErrors(problems);
  if (problems.length) return;
  $("pw-submit").disabled = true;
  let status = 0;
  try {
    const response = await fetch(`${AUTH_URL}/password`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ current_password: $("pw-current").value, new_password: $("pw-new").value }),
    });
    status = response.status;
    body = await response.json().catch(() => null);
  } catch {
    status = 0;
  }
  $("pw-submit").disabled = false;
  if (status === 204) {
    resetPasswordDialog();
    $("pw-done").hidden = false;
    $("pw-cancel").textContent = "Cerrar";
    return;
  }
  const code = body?.error?.code;
  const message = status === 0 ? PASSWORD_MESSAGES.network
    : status === 401 ? PASSWORD_MESSAGES.session
    : code === "wrong_current_password" ? PASSWORD_MESSAGES.wrong
    : body?.error?.message || PASSWORD_MESSAGES.server;
  showPasswordErrors([message]);
}

$("btn-password").addEventListener("click", () => {
  resetPasswordDialog();
  $("pw-cancel").textContent = "Cancelar";
  $("pw-dialog").showModal();
  $("pw-current").focus();
});
$("pw-cancel").addEventListener("click", closePasswordDialog);
$("pw-dialog").addEventListener("cancel", (e) => {
  e.preventDefault(); // Esc
  closePasswordDialog();
});
$("pw-form").addEventListener("submit", (e) => {
  e.preventDefault();
  submitPasswordChange();
});
document.querySelectorAll("#pw-form .pw-eye").forEach((button) => {
  button.addEventListener("click", () => {
    const input = $(button.dataset.eye);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", String(show));
    button.setAttribute("aria-label", show ? "Ocultar contraseña" : "Mostrar contraseña");
  });
});

renderPlanos();
window.addEventListener("hashchange", gate);
PubStore.onChange(renderPublishBar);
PubStore.init(TYPOLOGIES.map((x) => x.id));
loadSession().then(gate);
