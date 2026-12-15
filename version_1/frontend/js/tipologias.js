// Formulario "Agregar tipología": envía título, PDF del plano y CSV de ambientes a la API
// (POST /api/v1/typologies) y, al guardar, vuelve a pedir el catálogo para que la nueva
// tipología aparezca sin recargar la página (tarjetas de planos y pestañas de visualizar).

const TYPOLOGIES_API = "/api/v1/typologies";
const CATALOG_API = "/api/v1/catalog";
const RENDER_POLL_MS = 3000;
const MAX_PDF_MB = 10;
const MAX_CSV_KB = 256;
const TYP_FORM_MESSAGES = {
  needTitle: "Escribe el título de la tipología.",
  needPdf: "Adjunta el plano en formato PDF.",
  needCsv: "Adjunta el CSV de ambientes.",
  bigPdf: `El PDF no debe pasar de ${MAX_PDF_MB} MB.`,
  bigCsv: `El CSV no debe pasar de ${MAX_CSV_KB} KB.`,
  session: "Tu sesión venció. Cierra el formulario e inicia sesión de nuevo.",
  server: "No se pudo guardar la tipología. Inténtalo de nuevo.",
  network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
  refresh: "La tipología se guardó, pero no se pudo actualizar la lista. Recarga la página.",
};

const typForm = {
  dialog: $("typ-dialog"),
  form: $("typ-form"),
  name: $("td-name"),
  pdf: $("td-pdf"),
  csv: $("td-csv"),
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
  const pdf = typForm.pdf.files[0];
  const csv = typForm.csv.files[0];
  if (!typForm.name.value.trim()) return TYP_FORM_MESSAGES.needTitle;
  if (!pdf || !pdf.name.toLowerCase().endsWith(".pdf")) return TYP_FORM_MESSAGES.needPdf;
  if (pdf.size > MAX_PDF_MB * 1024 * 1024) return TYP_FORM_MESSAGES.bigPdf;
  if (!csv || !csv.name.toLowerCase().endsWith(".csv")) return TYP_FORM_MESSAGES.needCsv;
  if (csv.size > MAX_CSV_KB * 1024) return TYP_FORM_MESSAGES.bigCsv;
  return null;
}

/**
 * Envía la tipología nueva.
 * @returns {Promise<{typology: object|null, error: string|null}>}
 */
async function postTypology() {
  const body = new FormData();
  body.append("title", typForm.name.value.trim());
  body.append("plan_pdf", typForm.pdf.files[0]);
  body.append("rooms_csv", typForm.csv.files[0]);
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

const hasPendingRenders = () =>
  TYPOLOGIES.some((t) => t.rooms.some((r) => (r.renders || []).some((x) => x.status === "pending")));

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
  if (renderPoll || !hasPendingRenders()) return;
  renderPoll = setInterval(async () => {
    const updated = await refreshTypologies();
    if (!updated || !hasPendingRenders()) {
      clearInterval(renderPoll);
      renderPoll = null;
    }
  }, RENDER_POLL_MS);
}

function openTypologyDialog() {
  typForm.form.reset();
  showFormError("");
  typForm.dialog.showModal();
  typForm.name.focus();
}

function closeTypologyDialog() {
  typForm.dialog.close();
}

function announceSaved(typology, refreshed) {
  typForm.saved.hidden = false;
  typForm.saved.textContent = refreshed
    ? `✓ Tipología «${typology.name}» guardada. Se están generando sus imágenes realistas.`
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
  const refreshed = await refreshTypologies();
  closeTypologyDialog();
  announceSaved(typology, refreshed);
}

watchRenders(); // por si se recargó la página con imágenes aún en camino
$("btn-add-typ").addEventListener("click", openTypologyDialog);
$("td-cancel").addEventListener("click", closeTypologyDialog);
typForm.form.addEventListener("submit", onSubmitTypology);
