// Chat del asistente de la pantalla Visualizar.
//
// El agente escribe qué quiere ver en un ambiente. La API (POST .../rooms/<ambiente>/chat)
// interpreta el pedido, genera una imagen nueva a partir de la imagen original del ambiente y
// la deja como borrador del chat. Si al agente le gusta, «Agregar como alternativa»
// (POST /api/v1/renders/<id>/alternative) la suma a las opciones de diseño del ambiente.
//
// Se usa así desde app.js:
//   AssistantPanel.init({ onAdded })              una vez, al arrancar
//   AssistantPanel.render(typId, room, original)  cada vez que se dibuja Visualizar

const AssistantPanel = (() => {
  const POLL_MS = 3000;
  const TEXT = {
    welcome: (room) => `Describe cómo quieres ver «${room}». Parto de esta imagen original y creo una versión nueva con tus cambios.`,
    noOriginal: "Este ambiente todavía no tiene su imagen original. Se genera al preparar el ambiente (botón junto al plano); cuando esté lista, vuelve aquí.",
    sending: "Enviando…",
    send: "Crear imagen",
    preparing: "Preparando la imagen…",
    waiting: "Generando la imagen…",
    failed: "No se pudo generar",
    added: "✓ Agregada como alternativa",
    add: "Agregar como alternativa",
    original: "Imagen original",
    session: "Tu sesión venció. Inicia sesión de nuevo.",
    server: "No se pudo enviar el pedido. Inténtalo de nuevo.",
    network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
  };

  const $a = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const chatUrl = (typId, roomId) => `/api/v1/typologies/${encodeURIComponent(typId)}/rooms/${encodeURIComponent(roomId)}/chat`;

  let hooks = { onAdded: () => {} };
  let current = null; // { key, typId, roomId, roomName, original }
  let messages = [];
  let timer = null;
  let sending = false;

  const hasPending = () => messages.some((m) => m.render?.status === "pending");

  // --- Pintado -------------------------------------------------------------------------

  function imageHtml(render) {
    if (render.status === "pending") return `<div class="chat-img chat-img-wait">${TEXT.waiting}</div>`;
    if (render.status === "failed") return `<p class="chat-img-error">${TEXT.failed}: ${esc(render.error || "error desconocido")}</p>`;
    const zoom = `<button type="button" class="chat-img" data-zoom="${esc(render.img)}" data-caption="${esc(render.name)}" aria-label="Ampliar la imagen ${esc(render.name)}">
      <img src="${esc(render.img)}" alt="${esc(render.name)}"><span class="zoom-hint">Ampliar</span></button>`;
    const action = render.added
      ? `<span class="chat-added">${TEXT.added}</span>`
      : `<button type="button" class="btn btn-ghost chat-add" data-add="${render.id}">${TEXT.add}</button>`;
    return zoom + action;
  }

  function messageHtml(m) {
    if (m.role === "agent") return `<div class="msg msg-agent"><span class="who">Tú</span><p>${esc(m.text)}</p></div>`;
    const text = m.text || (m.render?.status === "pending" ? TEXT.preparing : "");
    return `<div class="msg msg-bot"><span class="who">Asistente${m.render?.status === "ready" ? ` · <em>${esc(m.render.name)}</em>` : ""}</span>
      ${text ? `<p class="${m.text ? "" : "typing"}">${esc(text)}</p>` : ""}${m.render ? imageHtml(m.render) : ""}</div>`;
  }

  function welcomeHtml() {
    const original = current.original;
    if (!original) return `<div class="msg msg-bot"><span class="who">Asistente</span><p>${TEXT.noOriginal}</p></div>`;
    return `<div class="msg msg-bot"><span class="who">Asistente</span><p>${esc(TEXT.welcome(current.roomName))}</p>
      <button type="button" class="chat-img" data-zoom="${esc(original.img)}" data-caption="${TEXT.original}: ${esc(current.roomName)}" aria-label="Ampliar la imagen original">
        <img src="${esc(original.img)}" alt="${TEXT.original}"><span class="zoom-hint">Ampliar</span></button></div>`;
  }

  function paint() {
    const log = $a("chat-log");
    log.innerHTML = welcomeHtml() + messages.map(messageHtml).join("");
    log.scrollTop = log.scrollHeight;
    const blocked = !current.original || sending || hasPending();
    $a("chat-send").disabled = blocked;
    $a("chat-input").disabled = !current.original;
    $a("chat-send").textContent = sending ? TEXT.sending : TEXT.send;
  }

  function showError(message) {
    $a("chat-error").hidden = !message;
    $a("chat-error").textContent = message || "";
  }

  // --- API -------------------------------------------------------------------------------

  // Devuelve { ok, status, body }; nunca lanza.
  async function call(url, options) {
    try {
      const response = await fetch(url, options);
      return { ok: response.ok, status: response.status, body: await response.json().catch(() => null) };
    } catch {
      return { ok: false, status: 0, body: null };
    }
  }

  const errorText = ({ status, body }) =>
    status === 401 ? TEXT.session : status === 0 ? TEXT.network : body?.error?.message || TEXT.server;

  async function loadHistory(key) {
    const result = await call(chatUrl(current.typId, current.roomId));
    if (!current || current.key !== key) return; // el agente ya cambió de ambiente
    if (result.ok) messages = result.body.messages;
    paint();
    watch();
  }

  // Mientras haya una imagen generándose, consulta el avance cada pocos segundos.
  function watch() {
    if (timer || !hasPending()) return;
    const key = current.key;
    timer = setInterval(async () => {
      await loadHistory(key);
      if (!current || current.key !== key || !hasPending()) stop();
    }, POLL_MS);
  }

  function stop() {
    clearInterval(timer);
    timer = null;
  }

  async function send(text) {
    sending = true;
    showError("");
    paint();
    const key = current.key;
    const result = await call(chatUrl(current.typId, current.roomId), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    sending = false;
    if (!current || current.key !== key) return;
    if (result.ok) {
      messages = result.body.messages;
      $a("chat-input").value = "";
      paint();
      watch();
    } else {
      showError(errorText(result));
      paint();
    }
  }

  async function add(renderId) {
    const result = await call(`/api/v1/renders/${renderId}/alternative`, { method: "POST" });
    if (!result.ok) return showError(errorText(result));
    showError("");
    await loadHistory(current.key);
    hooks.onAdded(result.body);
  }

  // --- Visor de imágenes -----------------------------------------------------------------

  function zoom(src, caption) {
    $a("lightbox-img").src = src;
    $a("lightbox-img").alt = caption;
    $a("lightbox-caption").textContent = caption;
    $a("lightbox").showModal();
  }

  // --- API pública -----------------------------------------------------------------------

  function init(options) {
    hooks = { ...hooks, ...options };
    $a("chat-log").addEventListener("click", (e) => {
      const z = e.target.closest("[data-zoom]");
      if (z) return zoom(z.dataset.zoom, z.dataset.caption);
      const a = e.target.closest("[data-add]");
      if (a) { a.disabled = true; add(+a.dataset.add); }
    });
    $a("chat-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const text = $a("chat-input").value.trim();
      if (!text) return $a("chat-input").focus();
      if (!$a("chat-send").disabled) send(text);
    });
    $a("chat-input").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        $a("chat-form").requestSubmit();
      }
    });
    $a("lightbox-close").addEventListener("click", () => $a("lightbox").close());
    $a("lightbox").addEventListener("click", (e) => { if (e.target === $a("lightbox")) $a("lightbox").close(); });
  }

  /**
   * Dibuja el chat del ambiente que se está viendo.
   * @param {string} typId código de la tipología
   * @param {object|null} room ambiente (null si la tipología no tiene ambientes visualizables)
   * @param {{img: string}|null} original imagen original del ambiente (la primera lista)
   */
  function render(typId, room, original) {
    $a("chat").hidden = !room;
    if (!room) { stop(); current = null; return; }
    const key = `${typId}:${room.id}`;
    const sameRoom = current && current.typId === typId && current.roomId === room.id;
    current = { key, typId, roomId: room.id, roomName: room.name, original };
    $a("chat-room").textContent = room.name;
    if (sameRoom) return paint();
    stop();
    messages = [];
    showError("");
    $a("chat-input").value = "";
    paint();
    loadHistory(key);
  }

  return { init, render };
})();
