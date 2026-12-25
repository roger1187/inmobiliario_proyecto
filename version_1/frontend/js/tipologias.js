// Formulario "Agregar tipología": envía título, plano (PDF o imagen) y DXF de ambientes a la API
// (POST /api/v1/typologies) y, al guardar, vuelve a pedir el catálogo para que la nueva
// tipología aparezca sin recargar la página (tarjetas de planos y pestañas de visualizar).

const TYPOLOGIES_API = "/api/v1/typologies";
const CATALOG_API = "/api/v1/catalog";
const RENDER_POLL_MS = 3000;
const AUTO_PREP_WATCH_MS = 15 * 60 * 1000; // la preparación automática tarda: se sigue el avance hasta 15 min
const MAX_PLAN_MB = 10;
const MAX_DXF_MB = 10;
const PLAN_EXTENSIONS = [".pdf", ".jpg", ".jpeg", ".png"];
const TYP_FORM_MESSAGES = {
  needTitle: "Escribe el título de la tipología.",
  needPlan: "Adjunta el plano en PDF o en imagen JPG o PNG.",
  needDxf: "Adjunta el DXF con los ambientes.",
  bigPlan: `El plano no debe pasar de ${MAX_PLAN_MB} MB.`,
  bigDxf: `El DXF no debe pasar de ${MAX_DXF_MB} MB.`,
  session: "Tu sesión venció. Cierra el formulario e inicia sesión de nuevo.",
  server: "No se pudo guardar la tipología. Inténtalo de nuevo.",
  network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
  refresh: "La tipología se guardó, pero no se pudo actualizar la lista. Recarga la página.",
};

const typForm = {
  dialog: $("typ-dialog"),
  form: $("typ-form"),
  name: $("td-name"),
  pending: $("td-pending"),
  pendingBox: $("td-pending-box"),
  plan: $("td-plan"),
  dxf: $("td-dxf"),
  error: $("td-error"),
  submit: $("td-submit"),
  saved: $("typ-saved"),
};

function showFormError(message) {
  typForm.error.hidden = !message;
  typForm.error.textContent = message || "";
}

/**
 * Revisa los campos antes de enviar.
 * @returns {string|null} el primer problema encontrado, o null si todo está bien.
 */
function validateTypologyForm() {
  const plan = typForm.plan.files[0];
  const dxf = typForm.dxf.files[0];
  if (!typForm.name.value.trim()) return TYP_FORM_MESSAGES.needTitle;
  if (!plan || !PLAN_EXTENSIONS.some((ext) => plan.name.toLowerCase().endsWith(ext))) return TYP_FORM_MESSAGES.needPlan;
  if (plan.size > MAX_PLAN_MB * 1024 * 1024) return TYP_FORM_MESSAGES.bigPlan;
  if (!dxf || !dxf.name.toLowerCase().endsWith(".dxf")) return TYP_FORM_MESSAGES.needDxf;
  if (dxf.size > MAX_DXF_MB * 1024 * 1024) return TYP_FORM_MESSAGES.bigDxf;
  return null;
}

/**
 * Envía la tipología nueva.
 * @returns {Promise<{typology: object|null, error: string|null}>}
 */
async function postTypology() {
  const body = new FormData();
  body.append("title", typForm.name.value.trim());
  body.append("plan_file", typForm.plan.files[0]);
  body.append("plan_dxf", typForm.dxf.files[0]);
  try {
    const response = await fetch(TYPOLOGIES_API, { method: "POST", body });
    if (response.status === 401) return { typology: null, error: TYP_FORM_MESSAGES.session };
    const payload = await response.json().catch(() => null);
    if (response.ok) return { typology: payload, error: null };
    return { typology: null, error: payload?.error?.message || TYP_FORM_MESSAGES.server };
  } catch {
    return { typology: null, error: TYP_FORM_MESSAGES.network };
  }
}

let renderPoll = null;

let watchUntil = 0; // hasta cuándo se sigue el avance de una tipología recién cargada

const hasPendingRenders = () =>
  TYPOLOGIES.some((t) => t.rooms.some((r) => (r.renders || []).some((x) => x.status === "pending")));

const isWatching = () => hasPendingRenders() || Date.now() < watchUntil;

/**
 * Vuelve a pedir el catálogo y redibuja lo que depende de las tipologías (solo si cambió).
 * @returns {Promise<boolean>} true si se pudo actualizar.
 */
async function refreshTypologies() {
  const before = JSON.stringify(TYPOLOGIES);
  try {
    const response = await fetch(CATALOG_API, { headers: { Accept: "application/json" } });
    if (!response.ok) return false;
    window.TYPOLOGIES = (await response.json()).typologies;
  } catch {
    return false;
  }
  if (JSON.stringify(TYPOLOGIES) !== before) {
    PubStore.init(TYPOLOGIES.map((t) => t.id));
    ScenePanel.refresh(); // la revisión de una imagen recién terminada viene con las escenas
    renderPlanos();
    if (!$("view-visualizar").hidden) renderVisualizar();
  }
  watchRenders();
  return true;
}

// Mientras haya imágenes realistas por generar, consulta el avance cada pocos segundos.
function watchRenders() {
  if (renderPoll || !isWatching()) return;
  renderPoll = setInterval(async () => {
    const updated = await refreshTypologies();
    if (!updated || !isWatching()) {
      clearInterval(renderPoll);
      renderPoll = null;
    }
  }, RENDER_POLL_MS);
}

/**
 * Ofrece las tipologías que llegaron con el CSV de departamentos y aún no tienen plano.
 * Si no hay ninguna (o no se pueden pedir), el selector queda oculto y se escribe el título.
 */
async function loadPendingTypologies() {
  typForm.pendingBox.hidden = true;
  try {
    const response = await fetch(`/api/v1/projects/${encodeURIComponent(PROJECT.id)}/units`, { headers: { Accept: "application/json" } });
    if (!response.ok) return;
    const pending = (await response.json()).typologies.filter((t) => !t.has_plan);
    if (!pending.length) return;
    typForm.pending.replaceChildren(new Option("Otra tipología (escribir el título)", ""), ...pending.map((t) => new Option(t.name, t.name)));
    typForm.pendingBox.hidden = false;
  } catch {
    // sin conexión: se puede escribir el título a mano
  }
}

function openTypologyDialog() {
  typForm.form.reset();
  showFormError("");
  typForm.dialog.showModal();
  typForm.name.focus();
  loadPendingTypologies();
}

function closeTypologyDialog() {
  typForm.dialog.close();
}

function announceSaved(typology, refreshed) {
  typForm.saved.hidden = false;
  typForm.saved.textContent = refreshed
    ? `✓ Tipología «${typology.name}» guardada con ${typology.rooms.length} ambientes leídos del DXF. Claude está ubicando sus ambientes en el plano y se generarán sus imágenes realistas; verás el avance en Visualizar. Sin la clave de Claude no se hace solo: prepara las escenas a mano.`
    : TYP_FORM_MESSAGES.refresh;
  if (refreshed) $("typology-cards").lastElementChild?.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function onSubmitTypology(event) {
  event.preventDefault();
  const problem = validateTypologyForm();
  showFormError(problem);
  if (problem) return;
  typForm.submit.disabled = true;
  typForm.submit.textContent = "Guardando…";
  const { typology, error } = await postTypology();
  typForm.submit.disabled = false;
  typForm.submit.textContent = "Guardar tipología";
  if (error) return showFormError(error);
  watchUntil = Date.now() + AUTO_PREP_WATCH_MS;
  const refreshed = await refreshTypologies();
  closeTypologyDialog();
  announceSaved(typology, refreshed);
}

watchRenders(); // por si se recargó la página con imágenes aún en camino
$("btn-add-typ").addEventListener("click", openTypologyDialog);
typForm.pending.addEventListener("change", () => {
  if (typForm.pending.value) typForm.name.value = typForm.pending.value;
});
$("td-cancel").addEventListener("click", closeTypologyDialog);
typForm.form.addEventListener("submit", onSubmitTypology);
