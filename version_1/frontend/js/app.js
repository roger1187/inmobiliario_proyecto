// Portal del vendedor: pantalla de planos y pantalla de visualización.
// Estado: tipología y ambiente activos, y por cada ambiente su uso,
// paleta y opción elegidos.

const STORAGE_KEY = "portal-" + PROJECT.id + "-v2";
const $ = (id) => document.getElementById(id);
const fmt = (n) => String(n).replace(".", ",");
const dim = (n) => (Math.round(n * 100) % 10 ? n.toFixed(2) : n.toFixed(1)).replace(".", ",");

const AGENT_KEY = STORAGE_KEY + "-agente";
const PUB_KEY = STORAGE_KEY + "-publicacion";

const state = {
  typ: TYPOLOGIES[1].id,
  room: null,
  pending: false, // el asistente está preparando una opción
  choices: load(), // { [typId]: { [roomId]: { use, palette, option, custom } } }
  agent: loadAgent(), // { [typId]: { options: [...], chat: [...] } }
  pub: loadPub(), // { [typId]: { [roomId]: { [claveOpción]: false } } } solo guarda lo que NO se publica
  pubNote: "", // aviso breve tras marcar una opción
};

function load() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch {
    return {};
  }
}
function save() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.choices));
  } catch {}
}

const typology = () => TYPOLOGIES.find((t) => t.id === state.typ);
const viewRooms = (t) => t.rooms.filter((r) => r.kind);
const defaultChoice = (room) => ({ use: room.defaultUse || USES[room.kind][0].id, palette: PALETTES[0].id, option: 0 });

function choiceOf(t, room) {
  return { ...defaultChoice(room), ...(state.choices[t.id]?.[room.id] || {}) };
}
function applyChoice(t, room, patch) {
  state.choices[t.id] ??= {};
  state.choices[t.id][room.id] = { ...choiceOf(t, room), ...patch };
  save();
}
function setChoice(room, patch) {
  applyChoice(typology(), room, patch);
}

function loadAgent() {
  try {
    return JSON.parse(localStorage.getItem(AGENT_KEY)) || {};
  } catch {
    return {};
  }
}
function saveAgent() {
  try {
    localStorage.setItem(AGENT_KEY, JSON.stringify(state.agent));
  } catch {}
}
const agentOf = (t) => (state.agent[t.id] ??= { options: [], chat: [] });

// --- Publicación: qué opciones verá el cliente en cada ambiente ---
// Cada ambiente tiene una opción por paleta (clave "p:<paleta>") más las ideas
// que crea el agente con el chat (clave = id de la idea). Solo se puede publicar
// UNA opción por paleta en cada ambiente, para no mostrar cosas repetidas.
// Por defecto se publica todo; solo se guardan las que el agente desmarca.

function loadPub() {
  try {
    return JSON.parse(localStorage.getItem(PUB_KEY)) || {};
  } catch {
    return {};
  }
}
function savePub() {
  try {
    localStorage.setItem(PUB_KEY, JSON.stringify(state.pub));
  } catch {}
}
const optKeys = (t, room) => [
  ...PALETTES.map((p) => "p:" + p.id),
  ...agentOf(t).options.filter((o) => o.rooms[room.id]).map((o) => o.id),
];
const optPalette = (t, room, key) =>
  key.startsWith("p:") ? key.slice(2) : agentOf(t).options.find((o) => o.id === key)?.rooms[room.id]?.palette;
const rawPub = (t, room, key) => state.pub[t.id]?.[room.id]?.[key] !== false;

// Opciones que de verdad se publican: una por paleta. Si hay varias marcadas con
// la misma paleta, gana la idea más reciente del agente y, si no hay, la base.
function pubKeys(t, room) {
  const keys = optKeys(t, room);
  const order = [...keys.filter((k) => !k.startsWith("p:")).reverse(), ...keys.filter((k) => k.startsWith("p:"))];
  const seen = new Set();
  return order.filter((k) => {
    if (!rawPub(t, room, k)) return false;
    const p = optPalette(t, room, k);
    if (seen.has(p)) return false;
    seen.add(p);
    return true;
  });
}
const isPub = (t, room, key) => pubKeys(t, room).includes(key);

// Marca o desmarca una opción. Al marcarla, una idea de la misma paleta que
// estuviera publicada deja de estarlo; devuelve los nombres de esas ideas.
function setPub(t, room, key, on) {
  const m = ((state.pub[t.id] ??= {})[room.id] ??= {});
  const replaced = [];
  if (on) {
    delete m[key];
    const pal = optPalette(t, room, key);
    for (const o of agentOf(t).options) {
      if (o.id === key || o.rooms[room.id]?.palette !== pal) continue;
      if (isPub(t, room, o.id)) {
        m[o.id] = false;
        replaced.push(o.name);
      }
    }
  } else {
    m[key] = false;
  }
  savePub();
  return replaced;
}
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function isCustom(t, room) {
  const c = choiceOf(t, room), d = defaultChoice(room);
  return c.use !== d.use || c.palette !== d.palette || c.option !== d.option;
}
const useOf = (room, c) => USES[room.kind].find((u) => u.id === c.use) || USES[room.kind][0];
const paletteOf = (c) => PALETTES.find((p) => p.id === c.palette) || PALETTES[0];
const useById = (room, id) => USES[room.kind].find((u) => u.id === id) || USES[room.kind][0];
const imageOf = (room, c) => sceneSvg(useOf(room, c).scene, paletteOf(c).p, c.option);
const sizeText = (r) => `${dim(r.w)} × ${dim(r.l)} m · ${fmt(r.area)} m² aprox.`;

// --- Planos: recorta la planta y vuelve transparente el fondo negro ---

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
      const d = g.getImageData(0, 0, w, h);
      for (let i = 0; i < d.data.length; i += 4) {
        if (d.data[i] + d.data[i + 1] + d.data[i + 2] < 110) d.data[i + 3] = 0;
      }
      g.putImageData(d, 0, 0);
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

function addUploads(files) {
  for (const f of files) {
    const row = document.createElement("div");
    row.className = "upload-row";
    const name = document.createElement("strong");
    name.textContent = f.name;
    const status = document.createElement("span");
    status.textContent = "✓ Recibido · el análisis de planos nuevos aún no está conectado, por eso no se crea una tipología";
    if (f.type.startsWith("image/")) {
      const thumb = document.createElement("img");
      thumb.alt = "Vista previa de " + f.name;
      thumb.src = URL.createObjectURL(f);
      row.append(thumb);
    }
    row.append(name, status);
    $("new-uploads").append(row);
  }
}
$("file-input").addEventListener("change", (e) => { addUploads(e.target.files); e.target.value = ""; });
const dz = $("dropzone");
["dragover", "dragenter"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("over"); }));
dz.addEventListener("drop", (e) => addUploads(e.dataTransfer.files));

// --- Pantalla 2: visualizar ---

function renderVisualizar() {
  const t = typology();
  const rooms = viewRooms(t);
  const room = rooms.find((r) => r.id === state.room) || rooms[0];
  state.room = room.id;
  const c = choiceOf(t, room);
  const use = useOf(room, c);
  const palette = paletteOf(c);

  $("typ-tabs").innerHTML = TYPOLOGIES.map((x) => `
    <button class="tab" role="tab" data-typ="${x.id}" aria-selected="${x.id === t.id}">${x.name} · ${fmt(x.area)} m²</button>`).join("");

  $("room-tabs").innerHTML = rooms.map((r) => {
    const n = pubKeys(t, r).length;
    return `
    <button class="tab" role="tab" data-room="${r.id}" aria-selected="${r.id === room.id}">
      <span class="dot ${isCustom(t, r) ? "on" : ""}"></span>${r.name}
      <span class="tab-count ${n === 0 ? "warn" : ""}" title="Paletas publicadas en este ambiente">${n}/${PALETTES.length}</span>
    </button>`;
  }).join("");

  const image = $("room-image");
  image.innerHTML = imageOf(room, c);
  image.style.animation = "none";
  void image.offsetWidth; // reinicia la animación de entrada
  image.style.animation = "";
  $("image-badge").textContent = `${room.name} · ${use.name} · ${palette.name}`;
  $("image-size").textContent = sizeText(room);

  const agentOptions = agentOf(t).options.filter((o) => o.rooms[room.id]);
  const pubBox = (key, label) => `
      <label class="pub">
        <input type="checkbox" data-pub="${key}" aria-label="Publicar la ${label}" ${isPub(t, room, key) ? "checked" : ""}>
        <span>Publicar</span>
      </label>`;
  $("option-list").innerHTML = PALETTES.map((p) => {
    const key = "p:" + p.id;
    return `
    <div class="option-wrap ${isPub(t, room, key) ? "" : "unpub"}">
      <button class="option" data-palette-option="${p.id}" aria-pressed="${c.palette === p.id && !c.custom}">
        <span class="thumb">${sceneSvg(use.scene, p.p, 0)}</span>
        <span>${esc(p.name)}</span>
      </button>${pubBox(key, "paleta " + p.name)}
    </div>`;
  }).join("") + agentOptions.map((o) => {
      const rc = o.rooms[room.id];
      return `
    <div class="option-wrap ${isPub(t, room, o.id) ? "" : "unpub"}">
      <button class="option option-agent" data-agent-option="${o.id}" aria-pressed="${c.custom === o.id}">
        <span class="thumb">${sceneSvg(useById(room, rc.use).scene, paletteOf(rc).p, 0)}</span>
        <span><b>Opción ${o.n} · ${esc(paletteOf(rc).name)}</b>${esc(o.name)}</span>
      </button>
      <button class="option-x" data-remove-option="${o.id}" aria-label="Quitar la opción ${o.n}" title="Quitar esta opción">×</button>${pubBox(o.id, "opción " + o.n)}
    </div>`;
    }).join("");
  const nShown = pubKeys(t, room).length;
  $("pub-count").textContent = nShown === 0
    ? "Ninguna publicada: el cliente no verá este ambiente"
    : `Publicadas ${nShown} de ${PALETTES.length} paletas`;
  $("pub-count").classList.toggle("warn", nShown === 0);
  $("pub-note").hidden = !state.pubNote;
  $("pub-note").textContent = state.pubNote || "";
  state.pubNote = "";

  const uses = USES[room.kind];
  $("use-block").hidden = uses.length < 2;
  $("use-list").innerHTML = uses.map((u) => `
    <button class="pick" data-use="${u.id}" aria-pressed="${u.id === use.id}">
      <span><strong>${u.name}</strong><small>${u.desc}</small></span>
      <span class="check-mark">✓</span>
    </button>`).join("");

  $("palette-list").innerHTML = PALETTES.map((p) => `
    <button class="pick" data-palette="${p.id}" aria-pressed="${p.id === palette.id}">
      <span class="swatches">${[p.p.wall, p.p.main, p.p.wood, p.p.accent].map((col) => `<i style="background:${col}"></i>`).join("")}</span>
      <span><strong>${p.name}</strong><small>${p.desc}</small></span>
      <span class="check-mark">✓</span>
    </button>`).join("");

  const planIndex = room.level ? room.level - 1 : 0;
  $("plan-mini-label").textContent = `Plano · ${t.plans[planIndex].label}`;
  $("plan-mini").innerHTML = `<img data-plan="${t.id}:${planIndex}" alt="Plano ${t.name}">`;
  fillPlans($("plan-mini"));
  renderChat(t, room, rooms);
  renderPublishBar();
}

const currentRoom = () => typology().rooms.find((r) => r.id === state.room);

$("typ-tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-typ]");
  if (b) location.hash = "#visualizar-" + b.dataset.typ;
});
$("room-tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-room]");
  if (b) { state.room = b.dataset.room; renderVisualizar(); }
});
$("option-list").addEventListener("click", (e) => {
  const x = e.target.closest("[data-remove-option]");
  if (x) { removeAgentOption(x.dataset.removeOption); return; }
  const a = e.target.closest("[data-agent-option]");
  if (a) { selectAgentOption(a.dataset.agentOption); return; }
  const b = e.target.closest("[data-palette-option]");
  if (b) { setChoice(currentRoom(), { palette: b.dataset.paletteOption, option: 0, custom: null }); renderVisualizar(); }
});
$("use-list").addEventListener("click", (e) => {
  const b = e.target.closest("[data-use]");
  if (b) { setChoice(currentRoom(), { use: b.dataset.use, option: 0, custom: null }); renderVisualizar(); }
});
$("palette-list").addEventListener("click", (e) => {
  const b = e.target.closest("[data-palette]");
  if (b) { setChoice(currentRoom(), { palette: b.dataset.palette, custom: null }); renderVisualizar(); }
});

$("option-list").addEventListener("change", (e) => {
  const cb = e.target.closest("[data-pub]");
  if (!cb) return;
  const replaced = setPub(typology(), currentRoom(), cb.dataset.pub, cb.checked);
  state.pubNote = replaced.length
    ? `Se dejó de publicar «${replaced.join("», «")}» porque solo puede haber una opción por paleta.`
    : "";
  renderVisualizar();
  document.querySelector(`#option-list [data-pub="${cb.dataset.pub}"]`)?.focus();
});

// Atajos de publicación del ambiente actual.
//  all  = todas las paletas (una opción por paleta)
//  one  = solo la opción que se está viendo
//  none = ninguna
function setRoomPub(mode) {
  const t = typology(), room = currentRoom();
  state.pub[t.id] ??= {};
  if (mode === "all") {
    delete state.pub[t.id][room.id];
  } else {
    const m = (state.pub[t.id][room.id] = {});
    optKeys(t, room).forEach((k) => (m[k] = false));
    if (mode === "one") {
      const c = choiceOf(t, room);
      delete m[c.custom && optKeys(t, room).includes(c.custom) ? c.custom : "p:" + c.palette];
    }
  }
  savePub();
  renderVisualizar();
}
$("pub-all").addEventListener("click", () => setRoomPub("all"));
$("pub-one").addEventListener("click", () => setRoomPub("one"));
$("pub-none").addEventListener("click", () => setRoomPub("none"));
$("pub-all-rooms").addEventListener("click", () => {
  delete state.pub[state.typ];
  savePub();
  renderVisualizar();
});

// Una opción del agente fija uso y paleta de cada ambiente donde aplica.
function selectAgentOption(id) {
  const o = agentOf(typology()).options.find((x) => x.id === id);
  const rc = o?.rooms[state.room];
  if (!rc) return;
  setChoice(currentRoom(), { use: rc.use, palette: rc.palette, option: 0, custom: id });
  renderVisualizar();
}

function removeAgentOption(id) {
  const t = typology();
  const agent = agentOf(t);
  agent.options = agent.options.filter((o) => o.id !== id);
  for (const c of Object.values(state.choices[t.id] || {})) if (c.custom === id) c.custom = null;
  for (const m of Object.values(state.pub[t.id] || {})) delete m[id];
  save();
  saveAgent();
  savePub();
  renderVisualizar();
}
$("btn-apply-all").addEventListener("click", () => {
  const t = typology();
  const palette = choiceOf(t, currentRoom()).palette;
  const active = state.room;
  viewRooms(t).forEach((r) => { state.room = r.id; setChoice(r, { palette }); });
  state.room = active;
  renderVisualizar();
});
$("btn-reset").addEventListener("click", () => {
  delete state.choices[state.typ];
  save();
  renderVisualizar();
});

// --- Chat del agente (simulado: ver js/assistant.js) ---

const WELCOME = "Describe la opción que necesitas, por ejemplo «una opción más enfocada a una familia con un bebé», y elige a qué ambientes se aplica. Puedes crear todas las opciones que quieras.";

function renderChat(t, room, rooms) {
  const { chat } = agentOf(t);
  const msg = (role, who, text, meta) => `
    <div class="msg msg-${role}">
      <span class="who">${who}${meta ? ` · <em>${esc(meta)}</em>` : ""}</span>
      <p>${esc(text)}</p>
    </div>`;
  const log = $("chat-log");
  log.innerHTML =
    msg("bot", "Asistente", WELCOME) +
    chat.map((m) => (m.role === "agent" ? msg("agent", "Tú", m.text, m.scope) : msg("bot", "Asistente", m.text))).join("") +
    (state.pending ? `<div class="msg msg-bot"><span class="who">Asistente</span><p class="typing">Preparando la opción…</p></div>` : "");
  log.scrollTop = log.scrollHeight;

  const sel = $("chat-scope");
  const prev = sel.value || "current";
  sel.innerHTML =
    `<option value="current">Solo este ambiente (${esc(room.name)})</option>` +
    `<option value="all">Todo el departamento</option>` +
    rooms.map((r) => `<option value="${r.id}">Solo: ${esc(r.name)}</option>`).join("");
  sel.value = [...sel.options].some((o) => o.value === prev) ? prev : "current";
  sel.disabled = state.pending;
  $("chat-send").disabled = state.pending;
}

$("chat-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.pending) return;
  const prompt = $("chat-input").value.trim();
  if (!prompt) { $("chat-input").focus(); return; }

  const t = typology();
  const rooms = viewRooms(t);
  const scope = $("chat-scope").value;
  const targets = scope === "all"
    ? rooms
    : [rooms.find((r) => r.id === (scope === "current" ? state.room : scope)) || rooms[0]];
  const agent = agentOf(t);
  const numero = agent.options.reduce((m, o) => Math.max(m, o.n), 0) + 1;

  agent.chat.push({ role: "agent", text: prompt, scope: scope === "all" ? "Todo el departamento" : targets[0].name });
  $("chat-input").value = "";
  state.pending = true;
  renderChat(t, rooms.find((r) => r.id === state.room) || rooms[0], rooms);

  let res;
  try {
    res = await generarOpcion({
      prompt,
      numero,
      rooms: targets,
      current: Object.fromEntries(rooms.map((r) => [r.id, choiceOf(t, r)])),
    });
  } catch (err) {
    res = { ok: false, reply: "No pude generar la opción. Inténtalo de nuevo en unos segundos." };
  }
  state.pending = false;

  if (res.ok && res.paletteOnly) {
    // Pedir solo una paleta no crea una opción nueva: esa paleta ya existe en cada ambiente.
    for (const [roomId, v] of Object.entries(res.rooms)) {
      applyChoice(t, rooms.find((r) => r.id === roomId), { palette: v.palette, option: 0, custom: null });
    }
  } else if (res.ok) {
    const option = { id: "o" + Date.now().toString(36), n: numero, name: res.name, prompt, scope, rooms: res.rooms, createdAt: new Date().toISOString() };
    agent.options.push(option);
    for (const [roomId, v] of Object.entries(res.rooms)) {
      applyChoice(t, rooms.find((r) => r.id === roomId), { use: v.use, palette: v.palette, option: 0, custom: option.id });
    }
    res.reply += " Al publicar, reemplaza a la opción base de su paleta en cada ambiente (solo puede haber una opción por paleta).";
  }
  agent.chat.push({ role: "bot", text: res.reply });
  agent.chat = agent.chat.slice(-40);
  saveAgent();
  if (state.typ === t.id && !$("view-visualizar").hidden) renderVisualizar();
});

$("chat-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("chat-form").requestSubmit();
  }
});
document.querySelector(".chat-chips").addEventListener("click", (e) => {
  const b = e.target.closest("[data-prompt]");
  if (!b) return;
  $("chat-input").value = b.dataset.prompt;
  $("chat-input").focus();
});

// --- Navegación entre pantallas ---

function route() {
  // Rutas: #planos, #visualizar o #visualizar-<tipología>
  const hash = location.hash.slice(1);
  const view = hash.startsWith("visualizar") ? "visualizar" : hash.startsWith("clientes") ? "clientes" : "planos";
  const typId = hash.slice("visualizar-".length);
  if (view === "visualizar" && TYPOLOGIES.some((t) => t.id === typId) && typId !== state.typ) {
    state.typ = typId;
    state.room = null;
  }
  $("view-planos").hidden = view !== "planos";
  $("view-visualizar").hidden = view !== "visualizar";
  $("view-clientes").hidden = view !== "clientes";
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("active", a.dataset.nav === view));
  if (view === "visualizar") renderVisualizar();
  if (view === "clientes") ClientsPanel.render();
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

// Registro autosuficiente: cada opción lleva su escena y colores, sin depender del borrador.
function buildSnapshot(t) {
  const rooms = viewRooms(t).map((r) => {
    const c = choiceOf(t, r);
    const use = useOf(r, c), pal = paletteOf(c);
    // Una opción por paleta, en el orden de las paletas.
    const keyOf = Object.fromEntries(pubKeys(t, r).map((k) => [optPalette(t, r, k), k]));
    const options = PALETTES.filter((p) => keyOf[p.id]).map((p) => {
      const key = keyOf[p.id];
      if (key.startsWith("p:")) {
        return { key, label: p.name, name: "", use: use.name, paletteName: p.name, scene: use.scene, palette: p.p, variant: 0 };
      }
      const o = agentOf(t).options.find((x) => x.id === key), u = useById(r, o.rooms[r.id].use);
      return { key, label: p.name, name: o.name, use: u.name, paletteName: p.name, scene: u.scene, palette: p.p, variant: 0 };
    });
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
    : total === 0 ? "Marca «Publicar» en al menos una opción."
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

let currentSession = null; // { user: nombre de usuario, name: nombre para mostrar }

const getSession = () => currentSession;
const sessionFrom = (u) => ({ user: u.username, name: u.display_name });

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

$("project-chip").textContent = `${PROJECT.name} · San Miguel`;
renderPlanos();
window.addEventListener("hashchange", gate);
PubStore.onChange(renderPublishBar);
PubStore.init(TYPOLOGIES.map((x) => x.id));
loadSession().then(gate);
