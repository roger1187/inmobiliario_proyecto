// Qué opciones de diseño puede ver el cliente.
//
// Cada opción listada en "Visualizar" tiene una casilla "Visible para el cliente", y el botón
// "Elegir qué ve el cliente" abre un panel con todas las opciones de la tipología. La elección
// se guarda en el servidor (PUT /api/v1/typologies/<código>/visibility) y, al publicar, solo
// viajan al cliente las opciones marcadas (ver buildSnapshot en app.js).
//
// Por defecto toda opción nueva es visible. Un ambiente sin opciones visibles no se le muestra
// al cliente.

const VISIBILITY_MESSAGES = {
  session: "Tu sesión venció. Inicia sesión de nuevo.",
  network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
  server: "No se pudo guardar la elección. Inténtalo de nuevo.",
};

const visibilityDialog = $("vis-dialog");
let pendingVisibility = new Map(); // { id de la opción: visible } mientras el panel está abierto

const isVisible = (render) => render.visible !== false;
const readyOptions = (room) => roomRenders(room).filter((r) => r.status === "ready" && r.img);

/**
 * Guarda la visibilidad de varias opciones de la tipología activa.
 * @param {{id: number, visible: boolean}[]} changes
 * @returns {Promise<string|null>} el mensaje de error, o null si se guardó.
 */
async function saveVisibility(changes) {
  let response;
  try {
    response = await fetch(`/api/v1/typologies/${encodeURIComponent(typology().id)}/visibility`, {
      method: "PUT",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ renders: changes }),
    });
  } catch {
    return VISIBILITY_MESSAGES.network;
  }
  if (response.status === 401) return VISIBILITY_MESSAGES.session;
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    return body?.error?.message || VISIBILITY_MESSAGES.server;
  }
  const byId = new Map(changes.map((c) => [c.id, c.visible]));
  typology().rooms.forEach((room) =>
    roomRenders(room).forEach((r) => {
      if (byId.has(r.id)) r.visible = byId.get(r.id);
    }),
  );
  return null;
}

// --- Casilla en la lista de opciones ---

function showListError(message) {
  $("vis-error").hidden = !message;
  $("vis-error").textContent = message || "";
}

$("design-list").addEventListener("change", async (e) => {
  const box = e.target.closest("[data-vis]");
  if (!box) return;
  box.disabled = true;
  showListError("");
  const error = await saveVisibility([{ id: +box.dataset.vis, visible: box.checked }]);
  if (error) showListError(error);
  renderVisualizar(); // repinta con el valor real y actualiza la barra de publicación
});

// --- Panel con todas las opciones ---

const effective = (render) => (pendingVisibility.has(render.id) ? pendingVisibility.get(render.id) : isVisible(render));

function roomSectionHtml(room) {
  const options = readyOptions(room);
  const cards = options.map((r) => `
    <label class="vis-card">
      <span class="vis-thumb"><img src="${esc(r.img)}" alt=""></span>
      <span class="vis-name">${esc(r.name)}</span>
      <input type="checkbox" data-vd="${r.id}"${effective(r) ? " checked" : ""} aria-label="Visible para el cliente: ${esc(room.name)}, ${esc(r.name)}">
    </label>`).join("");
  return `
    <section class="vis-room" data-vd-room="${esc(room.id)}">
      <header>
        <h4>${esc(room.name)}</h4>
        <span class="vis-room-actions">
          <button type="button" class="link-btn" data-vd-all="${esc(room.id)}">Marcar todas</button>
          <button type="button" class="link-btn" data-vd-none="${esc(room.id)}">Quitar todas</button>
        </span>
      </header>
      ${cards ? `<div class="vis-cards">${cards}</div>` : `<p class="pd-note">Este ambiente aún no tiene imágenes listas.</p>`}
    </section>`;
}

function updateVisibilityCount() {
  const all = typology().rooms.flatMap(readyOptions);
  const shown = all.filter(effective).length;
  $("vd-count").textContent = `${shown} de ${all.length} ${all.length === 1 ? "opción visible" : "opciones visibles"}`;
  const changed = all.filter((r) => effective(r) !== isVisible(r)).length;
  $("vd-save").disabled = changed === 0;
  const empty = viewRooms(typology()).filter((room) => readyOptions(room).length && !readyOptions(room).some(effective)).map((r) => r.name);
  $("vd-warn").hidden = !empty.length;
  $("vd-warn").textContent = empty.length ? `El cliente no verá estos ambientes: ${empty.join(", ")}.` : "";
}

function openVisibilityDialog() {
  const t = typology();
  pendingVisibility = new Map();
  $("vd-typ").textContent = t.name;
  $("vd-body").innerHTML = viewRooms(t).map(roomSectionHtml).join("");
  $("vd-error").hidden = true;
  updateVisibilityCount();
  visibilityDialog.showModal();
}

function closeVisibilityDialog() {
  visibilityDialog.close();
  pendingVisibility = new Map();
}

function setRoom(roomId, visible) {
  const room = typology().rooms.find((r) => r.id === roomId);
  readyOptions(room).forEach((r) => pendingVisibility.set(r.id, visible));
  $("vd-body").querySelectorAll(`[data-vd-room="${CSS.escape(roomId)}"] input[data-vd]`).forEach((box) => (box.checked = visible));
  updateVisibilityCount();
}

$("btn-vis").addEventListener("click", openVisibilityDialog);
$("vd-cancel").addEventListener("click", closeVisibilityDialog);
$("vd-body").addEventListener("change", (e) => {
  const box = e.target.closest("[data-vd]");
  if (!box) return;
  pendingVisibility.set(+box.dataset.vd, box.checked);
  updateVisibilityCount();
});
$("vd-body").addEventListener("click", (e) => {
  const all = e.target.closest("[data-vd-all]");
  const none = e.target.closest("[data-vd-none]");
  if (all) setRoom(all.dataset.vdAll, true);
  if (none) setRoom(none.dataset.vdNone, false);
});
$("vd-save").addEventListener("click", async () => {
  const changes = typology().rooms.flatMap(readyOptions)
    .filter((r) => effective(r) !== isVisible(r))
    .map((r) => ({ id: r.id, visible: effective(r) }));
  $("vd-save").disabled = true;
  $("vd-error").hidden = true;
  const error = await saveVisibility(changes);
  if (error) {
    $("vd-error").textContent = error;
    $("vd-error").hidden = false;
    $("vd-save").disabled = false;
    return;
  }
  closeVisibilityDialog();
  renderVisualizar();
});
