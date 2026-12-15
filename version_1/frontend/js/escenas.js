// Escena de cada ambiente en la pantalla Visualizar: contorno, cámara y ficha sobre el plano.
//
// La imagen referencial de un ambiente solo se genera cuando su escena está validada. Un
// administrador la prepara en un editor (desde una computadora): marca las esquinas del
// ambiente sobre el plano, ubica la cámara y arrastra hacia dónde mira, y completa la ficha
// (o le pide a Claude que la proponga leyendo el plano marcado: POST .../scene/brief-proposal).
// «Validar y generar imagen» guarda la escena (PUT .../rooms/<ambiente>/scene) y pide la
// imagen; si el ambiente ya tenía una, la regenera.
//
// Si Claude revisó la imagen referencial (CLAUDE_REVIEW_ENABLED), el administrador ve aquí su
// puntaje y las diferencias con el plano que quedaron.
//
// Los demás agentes, y cualquiera en el celular, ven la escena en modo de solo lectura.
//
// Se usa así desde app.js y tipologias.js:
//   ScenePanel.init({ onSaved })        una vez, al arrancar
//   ScenePanel.render(typology, room)   cada vez que se dibuja Visualizar
//   ScenePanel.refresh()                cuando cambia el catálogo (una imagen terminó)

const ScenePanel = (() => {
  // Deben coincidir con app/infrastructure/images/plan_annotator.py (lo que recibe Gemini).
  const CONE_HALF_ANGLE_DEG = 35;
  const CONE_LENGTH_RATIO = 0.6;
  const MIN_OUTLINE_POINTS = 3;
  const MAX_OUTLINE_POINTS = 24;
  const HANDLE_RADIUS_RATIO = 0.018; // radio de las esquinas, respecto del lado mayor del plano
  const FULL_TURN_DEG = 360;
  const PHONE_QUERY = "(max-width: 560px)";
  const MODE = { OUTLINE: "outline", CAMERA: "camera" };
  const STATUS = { DRAFT: "draft", VALIDATED: "validated" };
  const BRIEF_FIELDS = [
    { key: "camera", label: "Cámara", hint: "Desde dónde se toma la foto y hacia qué mira. Ej.: en la esquina de la sala, mirando hacia el comedor y la cocina." },
    { key: "foreground", label: "Primer plano (opcional)", hint: "Lo que queda cerca de la cámara." },
    { key: "left_wall", label: "Pared izquierda", hint: "Lo que hay en la pared izquierda de la foto: muros, puertas, ventanas, muebles." },
    { key: "right_wall", label: "Pared derecha", hint: "Lo que hay en la pared derecha de la foto." },
    { key: "background", label: "Fondo", hint: "Lo que se ve al fondo, frente a la cámara." },
    { key: "forbidden", label: "No existe en este ambiente (opcional)", hint: "Ej.: no hay balcón, mampara ni puerta-ventana." },
  ];
  const TEXT = {
    loading: "Cargando la escena…",
    none: "Ambiente por preparar: márcalo en el plano para generar una imagen fiel a él.",
    noneReadOnly: "Este ambiente aún no está preparado. Un administrador debe marcarlo en el plano.",
    draft: "Escena en borrador: falta validarla para generar la imagen.",
    validated: (date) => `Escena validada${date ? ` el ${date}` : ""}.`,
    prepare: "Preparar ambiente",
    edit: "Editar escena",
    view: "Ver escena",
    phone: "Prepara los ambientes desde una computadora.",
    generate: "Validar y generar imagen",
    regenerate: "Validar y regenerar imagen",
    regenerateWarn: "Se reemplazará la imagen referencial. Las opciones creadas con el asistente se conservan y quedan marcadas como basadas en la versión anterior.",
    outlineHelp: "Haz clic en cada esquina del ambiente, en orden. Arrastra una esquina para moverla.",
    cameraHelp: "Haz clic donde va la cámara y arrastra hacia donde mira.",
    needOutline: `Marca al menos ${MIN_OUTLINE_POINTS} esquinas del ambiente.`,
    needCamera: "Ubica la cámara dentro del ambiente.",
    maxPoints: `El contorno admite hasta ${MAX_OUTLINE_POINTS} esquinas.`,
    saving: "Guardando…",
    session: "Tu sesión venció. Inicia sesión de nuevo.",
    network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
    server: "No se pudo guardar la escena. Inténtalo de nuevo.",
    loadError: "No se pudo cargar la escena de este ambiente.",
    propose: "Proponer ficha con Claude",
    proposing: "Claude está leyendo el plano… (puede tardar un minuto)",
    proposed: "Ficha propuesta por Claude. Revísala contra el plano antes de validar.",
    restore: "Restaurar la ficha anterior",
    restored: "Se restauró la ficha anterior.",
    proposeError: "Claude no pudo proponer la ficha. Inténtalo de nuevo o escríbela a mano.",
    reviewOk: (score) => `Revisada por Claude: ${score}/100, coincide con el plano.`,
    reviewIssues: (score) => `Revisada por Claude: ${score}/100. Diferencias con el plano:`,
    reviewHint: "Corrige la ficha o la cámara y regenera la imagen.",
    reviewAttempts: (count) => `Se generaron ${count} imágenes y se muestra la mejor.`,
  };

  const $s = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const scenesUrl = (typId) => `/api/v1/typologies/${encodeURIComponent(typId)}/scenes`;
  const sceneUrl = (typId, roomId) => `/api/v1/typologies/${encodeURIComponent(typId)}/rooms/${encodeURIComponent(roomId)}/scene`;
  const proposalUrl = (typId, roomId) => `${sceneUrl(typId, roomId)}/brief-proposal`;
  const isPhone = () => window.matchMedia(PHONE_QUERY).matches;
  const canEdit = () => !!getSession()?.isAdmin && !isPhone();
  const formatDate = (iso) => (iso ? new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "short", year: "numeric" }) : "");

  const dialog = $s("scene-dialog");
  const cache = {}; // { tipología: { estado: "loading" | "ready" | "error", scenes: { ambiente: escena } } }
  let hooks = { onSaved: () => {} };
  let shown = null; // { typ, room } que se está mostrando en el panel lateral
  let editor = null; // estado del diálogo mientras está abierto

  // --- Datos ---------------------------------------------------------------------------

  async function loadScenes(typId) {
    cache[typId] = { status: "loading", scenes: {} };
    try {
      const response = await fetch(scenesUrl(typId), { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error(String(response.status));
      cache[typId] = { status: "ready", scenes: (await response.json()).scenes };
    } catch {
      cache[typId] = { status: "error", scenes: {} };
    }
    if (shown && shown.typ.id === typId) render(shown.typ, shown.room);
  }

  /**
   * Envía JSON al servidor y traduce los errores a un mensaje para el usuario.
   * @param {string} method método HTTP.
   * @param {string} url ruta de la API.
   * @param {object} body cuerpo a enviar.
   * @param {string} fallback mensaje si el servidor no explica el error.
   * @returns {Promise<{result: object|null, error: string|null}>}
   */
  async function sendJson(method, url, body, fallback) {
    let response;
    try {
      response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(body),
      });
    } catch {
      return { result: null, error: TEXT.network };
    }
    if (response.status === 401) return { result: null, error: TEXT.session };
    const result = await response.json().catch(() => null);
    if (!response.ok) return { result: null, error: result?.error?.message || fallback };
    return { result, error: null };
  }

  /**
   * Guarda la escena del diálogo.
   * @param {boolean} generate true para validarla y pedir la imagen.
   * @returns {Promise<string|null>} el mensaje de error, o null si se guardó.
   */
  async function saveScene(generate) {
    const { typ, room } = editor;
    const body = { outline: editor.outline, camera: editor.camera, brief: readBrief(), generate };
    const { result, error } = await sendJson("PUT", sceneUrl(typ.id, room.id), body, TEXT.server);
    if (error) return error;
    const entry = cache[typ.id];
    if (entry?.status === "ready") entry.scenes[room.id] = result.scene; // pudo vaciarse con refresh
    return null;
  }

  // --- Panel lateral (debajo del plano) --------------------------------------------------

  function statusText(scene, editable) {
    if (!scene) return editable ? TEXT.none : TEXT.noneReadOnly;
    return scene.status === STATUS.VALIDATED ? TEXT.validated(formatDate(scene.validated_at)) : TEXT.draft;
  }

  function actionHtml(scene) {
    if (canEdit()) return `<button type="button" class="btn btn-ghost" id="scene-open">${scene ? TEXT.edit : TEXT.prepare}</button>`;
    const view = scene ? `<button type="button" class="link-btn" id="scene-open">${TEXT.view}</button>` : "";
    const phone = getSession()?.isAdmin && isPhone() ? `<small>${TEXT.phone}</small>` : "";
    return view + phone;
  }

  // Revisión de Claude de la imagen referencial; solo la ven los administradores.
  function reviewHtml(scene) {
    const review = scene?.review;
    if (!review || !getSession()?.isAdmin) return "";
    const attempts = review.attempts > 1 ? `<small>${esc(TEXT.reviewAttempts(review.attempts))}</small>` : "";
    if (!review.issues.length) {
      return `<div class="scene-review scene-review-ok"><span>${esc(TEXT.reviewOk(review.score))}</span>${attempts}</div>`;
    }
    const issues = review.issues.map((issue) => `<li>${esc(issue)}</li>`).join("");
    return `<div class="scene-review scene-review-warn"><b>${esc(TEXT.reviewIssues(review.score))}</b><ul>${issues}</ul><small>${esc(TEXT.reviewHint)}</small>${attempts}</div>`;
  }

  /**
   * Dibuja el estado de la escena del ambiente y su contorno sobre el plano pequeño.
   * @param {object} typ tipología activa.
   * @param {object|null} room ambiente activo.
   */
  function render(typ, room) {
    shown = room ? { typ, room } : null;
    const box = $s("scene-box");
    if (!room) { box.innerHTML = ""; return; }
    const entry = cache[typ.id];
    if (!entry) { loadScenes(typ.id); box.innerHTML = `<p class="scene-status">${TEXT.loading}</p>`; return; }
    if (entry.status === "loading") { box.innerHTML = `<p class="scene-status">${TEXT.loading}</p>`; return; }
    if (entry.status === "error") { box.innerHTML = `<p class="scene-status scene-status-error">${TEXT.loadError}</p>`; return; }
    const scene = entry.scenes[room.id] || null;
    const ready = scene?.status === STATUS.VALIDATED;
    box.innerHTML = `
      <p class="scene-status${ready ? " scene-status-ok" : ""}">${esc(statusText(scene, canEdit()))}</p>
      ${reviewHtml(scene)}
      <div class="scene-actions">${actionHtml(scene)}</div>`;
    drawMiniOverlay(typ, room, scene);
  }

  // Contorno y cámara sobre el plano pequeño del panel (si la escena existe).
  function drawMiniOverlay(typ, room, scene) {
    const stack = $s("plan-mini").querySelector(".plan-stack");
    stack.querySelector(".scene-layer")?.remove();
    if (!scene) return;
    const plan = typ.plans[planIndexOf(room)];
    const svg = overlaySvg(plan, scene.outline, scene.camera, false);
    stack.insertAdjacentHTML("beforeend", `<div class="scene-layer" aria-hidden="true">${svg}</div>`);
  }

  // --- Dibujo compartido -----------------------------------------------------------------

  const planIndexOf = (room) => (room.level ? room.level - 1 : 0);

  // Puntos del cono de visión en píxeles del recorte (igual que en el servidor).
  function coneEdges(plan, camera) {
    const [, , w, h] = plan.crop;
    const length = Math.max(w, h) * CONE_LENGTH_RATIO;
    const origin = [camera.x * w, camera.y * h];
    return [-CONE_HALF_ANGLE_DEG, CONE_HALF_ANGLE_DEG].map((offset) => {
      const rad = ((camera.angle + offset) * Math.PI) / 180;
      return [origin[0] + length * Math.sin(rad), origin[1] - length * Math.cos(rad)];
    });
  }

  /**
   * SVG con el contorno y la cámara, en píxeles del recorte de la planta.
   * @param {object} plan planta (con su recorte).
   * @param {{x:number,y:number}[]} outline esquinas normalizadas.
   * @param {{x:number,y:number,angle:number}|null} camera cámara normalizada.
   * @param {boolean} handles dibuja las esquinas como puntos que se pueden arrastrar.
   * @returns {string}
   */
  function overlaySvg(plan, outline, camera, handles) {
    const [, , w, h] = plan.crop;
    const unit = Math.max(w, h);
    const pts = outline.map((p) => `${p.x * w},${p.y * h}`).join(" ");
    const shape = outline.length >= MIN_OUTLINE_POINTS
      ? `<polygon class="scene-outline" points="${pts}"/>`
      : `<polyline class="scene-outline" points="${pts}"/>`;
    const corners = handles
      ? outline.map((p, i) => `<circle class="scene-handle" data-handle="${i}" cx="${p.x * w}" cy="${p.y * h}" r="${unit * HANDLE_RADIUS_RATIO}"/>`).join("")
      : "";
    let cam = "";
    if (camera) {
      const [cx, cy] = [camera.x * w, camera.y * h];
      // El SVG anidado recorta el cono al rectángulo del plano.
      const cone = coneEdges(plan, camera).map(([x, y]) => `<line class="scene-cone" x1="${cx}" y1="${cy}" x2="${x}" y2="${y}"/>`).join("");
      cam = `<svg width="${w}" height="${h}" overflow="hidden">${cone}</svg>`
        + `<circle class="scene-camera" cx="${cx}" cy="${cy}" r="${unit * HANDLE_RADIUS_RATIO}"/>`;
    }
    return `<svg viewBox="0 0 ${w} ${h}">${shape}${cam}${corners}</svg>`;
  }

  // --- Editor ----------------------------------------------------------------------------

  function briefFieldsHtml(brief, editable) {
    return BRIEF_FIELDS.map((f) => `
      <label>${f.label}
        <textarea id="sc-${f.key}" rows="3" maxlength="600" placeholder="${esc(f.hint)}"${editable ? "" : " readonly"}>${esc(brief?.[f.key] || "")}</textarea>
      </label>`).join("");
  }

  const readBrief = () => Object.fromEntries(BRIEF_FIELDS.map((f) => [f.key, $s(`sc-${f.key}`).value.trim()]));
  const writeBrief = (brief) => BRIEF_FIELDS.forEach((f) => { $s(`sc-${f.key}`).value = brief[f.key] || ""; });

  function openEditor() {
    const { typ, room } = shown;
    const scene = cache[typ.id].scenes[room.id] || null;
    const editable = canEdit();
    const hasImage = (room.renders || []).length > 0;
    editor = {
      typ, room, editable, hasImage,
      plan: typ.plans[planIndexOf(room)],
      outline: scene ? scene.outline.map((p) => ({ ...p })) : [],
      camera: scene ? { ...scene.camera } : null,
      mode: MODE.OUTLINE,
      drag: null,
      previousBrief: null, // ficha que había antes de la propuesta de Claude
    };
    $s("sc-title").textContent = `${editable ? TEXT.prepare : TEXT.view} · ${room.name}`;
    $s("sc-tools").hidden = !editable;
    $s("sc-actions-edit").hidden = !editable;
    $s("sc-generate").textContent = hasImage ? TEXT.regenerate : TEXT.generate;
    $s("sc-warn").hidden = !(editable && hasImage);
    $s("sc-warn").textContent = TEXT.regenerateWarn;
    $s("sc-brief").innerHTML = briefFieldsHtml(scene?.brief, editable);
    $s("sc-propose-box").hidden = !editable;
    $s("sc-propose").textContent = TEXT.propose;
    actionButtons().forEach((b) => (b.disabled = false));
    showProposeNote("");
    $s("sc-plan").innerHTML = `<img data-plan="${typ.id}:${planIndexOf(room)}" alt="Plano ${esc(typ.name)}"><div class="scene-layer"></div>`;
    $s("sc-plan").classList.toggle("is-editable", editable);
    fillPlans($s("sc-plan"));
    showError("");
    setMode(MODE.OUTLINE);
    dialog.showModal();
  }

  function closeEditor() {
    dialog.close();
    editor = null;
  }

  function setMode(mode) {
    editor.mode = mode;
    document.querySelectorAll("[data-sc-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.scMode === mode)));
    $s("sc-help").textContent = mode === MODE.OUTLINE ? TEXT.outlineHelp : TEXT.cameraHelp;
    drawEditor();
  }

  function drawEditor() {
    $s("sc-plan").querySelector(".scene-layer").innerHTML = overlaySvg(editor.plan, editor.outline, editor.camera, editor.editable && editor.mode === MODE.OUTLINE);
    $s("sc-undo").disabled = !editor.outline.length;
    $s("sc-clear").disabled = !editor.outline.length && !editor.camera;
  }

  function showError(message) {
    $s("sc-error").hidden = !message;
    $s("sc-error").textContent = message;
  }

  // Posición del puntero en coordenadas normalizadas y en píxeles del recorte. Se usa la
  // matriz del SVG porque el plano se dibuja centrado dentro de su caja.
  function pointerAt(event) {
    const svg = $s("sc-plan").querySelector("svg");
    const local = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    const [, , w, h] = editor.plan.crop;
    const x = Math.min(1, Math.max(0, local.x / w));
    const y = Math.min(1, Math.max(0, local.y / h));
    return { x, y, px: x * w, py: y * h };
  }

  // Grados en sentido horario desde "arriba del plano", medidos en píxeles (no normalizados).
  function angleTowards(point) {
    const [, , w, h] = editor.plan.crop;
    const dx = point.px - editor.camera.x * w;
    const dy = point.py - editor.camera.y * h;
    if (!dx && !dy) return editor.camera.angle;
    return ((Math.atan2(dx, -dy) * 180) / Math.PI + FULL_TURN_DEG) % FULL_TURN_DEG;
  }

  function onPointerDown(event) {
    if (!editor?.editable || !event.target.closest("svg")) return;
    event.preventDefault();
    const point = pointerAt(event);
    const handle = event.target.closest("[data-handle]");
    if (editor.mode === MODE.OUTLINE && handle) {
      editor.drag = { handle: +handle.dataset.handle };
    } else if (editor.mode === MODE.OUTLINE) {
      if (editor.outline.length >= MAX_OUTLINE_POINTS) { showError(TEXT.maxPoints); return; }
      editor.outline.push({ x: point.x, y: point.y });
    } else {
      editor.camera = { x: point.x, y: point.y, angle: editor.camera?.angle ?? 0 };
      editor.drag = { camera: true };
    }
    $s("sc-plan").setPointerCapture(event.pointerId);
    drawEditor();
  }

  function onPointerMove(event) {
    if (!editor?.drag) return;
    const point = pointerAt(event);
    if (editor.drag.camera) editor.camera.angle = angleTowards(point);
    else editor.outline[editor.drag.handle] = { x: point.x, y: point.y };
    drawEditor();
  }

  function onPointerUp() {
    if (editor) editor.drag = null;
  }

  // Comprueba que estén el contorno y la cámara; si falta algo, lo indica.
  function geometryReady() {
    if (editor.outline.length < MIN_OUTLINE_POINTS) { showError(TEXT.needOutline); return false; }
    if (!editor.camera) { showError(TEXT.needCamera); setMode(MODE.CAMERA); return false; }
    return true;
  }

  const actionButtons = () => [$s("sc-draft"), $s("sc-generate"), $s("sc-propose")];

  /**
   * Muestra el aviso de la propuesta, con un enlace para restaurar la ficha anterior.
   * @param {string} message texto del aviso ("" lo oculta).
   * @param {boolean} [canRestore] agrega el enlace «Restaurar la ficha anterior».
   */
  function showProposeNote(message, canRestore = false) {
    const note = $s("sc-propose-note");
    note.hidden = !message;
    note.innerHTML = esc(message) + (canRestore ? ` <button type="button" class="link-btn" id="sc-restore">${TEXT.restore}</button>` : "");
  }

  async function onPropose() {
    if (!geometryReady()) return;
    const asked = editor;
    const { typ, room } = asked;
    const previous = readBrief();
    const button = $s("sc-propose");
    actionButtons().forEach((b) => (b.disabled = true));
    button.textContent = TEXT.proposing;
    showError("");
    showProposeNote("");
    const body = { outline: editor.outline, camera: editor.camera };
    const { result, error } = await sendJson("POST", proposalUrl(typ.id, room.id), body, TEXT.proposeError);
    if (editor !== asked) return; // se cerró el editor mientras Claude respondía
    actionButtons().forEach((b) => (b.disabled = false));
    button.textContent = TEXT.propose;
    if (error) { showError(error); return; }
    editor.previousBrief = previous;
    writeBrief(result.brief);
    showProposeNote(TEXT.proposed, Object.values(previous).some(Boolean));
  }

  function onRestore() {
    writeBrief(editor.previousBrief);
    showProposeNote(TEXT.restored);
  }

  async function onSave(generate) {
    if (!geometryReady()) return;
    const buttons = actionButtons();
    buttons.forEach((b) => (b.disabled = true));
    showError("");
    const error = await saveScene(generate);
    buttons.forEach((b) => (b.disabled = false));
    if (error) { showError(error); return; }
    const { typ, room } = editor;
    closeEditor();
    render(typ, room);
    if (generate) hooks.onSaved();
  }

  // --- Eventos ---------------------------------------------------------------------------

  document.addEventListener("click", (e) => {
    if (e.target.closest("#scene-open")) openEditor();
    if (e.target.closest("#sc-restore")) onRestore();
  });
  $s("sc-plan").addEventListener("pointerdown", onPointerDown);
  $s("sc-plan").addEventListener("pointermove", onPointerMove);
  $s("sc-plan").addEventListener("pointerup", onPointerUp);
  $s("sc-plan").addEventListener("pointercancel", onPointerUp);
  document.querySelectorAll("[data-sc-mode]").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.scMode)));
  $s("sc-undo").addEventListener("click", () => { editor.outline.pop(); drawEditor(); });
  $s("sc-clear").addEventListener("click", () => { editor.outline = []; editor.camera = null; setMode(MODE.OUTLINE); });
  $s("sc-cancel").addEventListener("click", closeEditor);
  $s("sc-draft").addEventListener("click", () => onSave(false));
  $s("sc-generate").addEventListener("click", () => onSave(true));
  $s("sc-propose").addEventListener("click", onPropose);
  dialog.addEventListener("cancel", (e) => { e.preventDefault(); closeEditor(); }); // Esc

  /**
   * Registra lo que se hace después de validar una escena (actualizar el catálogo).
   * @param {{onSaved: function(): void}} options
   */
  function init(options) {
    hooks = { ...hooks, ...options };
  }

  /** Olvida las escenas cargadas: se vuelven a pedir al dibujar (traen la revisión nueva). */
  function refresh() {
    Object.keys(cache).forEach((typId) => delete cache[typId]);
  }

  return { init, render, refresh };
})();
