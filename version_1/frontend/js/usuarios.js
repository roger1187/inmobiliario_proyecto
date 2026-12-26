// Gestión de usuarios (Administrador): registrar y editar a los trabajadores de la inmobiliaria.
//
// Ruta (hash): #admin-usuarios. Solo la ve el administrador; el servidor vuelve a comprobar el rol y
// valida cada dato: esta pantalla solo muestra sus mensajes. Al guardar, el servidor le escribe al
// trabajador (usuario y enlace; la contraseña nunca viaja por correo) y responde si el correo salió:
// aquí no se dice «enviado» si el servidor no lo confirmó.
//
// Dar de baja (ícono de papelera) no borra: el trabajador queda inactivo con la fecha de la baja.
//
// API: GET /api/v1/users, POST /api/v1/users, PUT y DELETE /api/v1/users/<id>, GET /api/v1/projects.

const UsersPanel = (() => {
  const API = "/api/v1";
  const PROFILE = { admin: "Administrador", agent: "Asesor" };
  const MESSAGES = {
    session: "Tu sesión venció. Inicia sesión de nuevo.",
    forbidden: "Solo un administrador puede gestionar usuarios.",
    network: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
    server: "No se pudo completar la operación. Inténtalo de nuevo.",
    sent: (email) => `✓ Trabajador guardado y aviso enviado a ${email}.`,
    notConfigured: "Trabajador guardado. El aviso por correo NO se envió: el envío de correos no está configurado en el servidor. Avísale por otro medio.",
    failed: "Trabajador guardado, pero el correo no se pudo enviar. Avísale por otro medio.",
    passwordCreate: "Mínimo 12 caracteres. No se envía por correo: entrégasela por otro medio.",
    passwordEdit: "Déjala vacía para no cambiarla. Mínimo 12 caracteres. No se envía por correo.",
    adminTaken: "Esta inmobiliaria ya tiene un administrador: solo puede haber uno.",
    adminKeep: "Es el único administrador: no se puede cambiar su perfil.",
    profileFree: "El administrador gestiona usuarios, inmobiliaria y proyectos. El asesor trabaja en un proyecto.",
    projectAdmin: "El administrador no se asocia a un solo proyecto.",
    projectNeeded: "El asesor trabaja en el proyecto que elijas.",
    removed: (name) => `${name} fue dado de baja: ya no puede ingresar. Sus datos se conservan con la fecha de la baja.`,
    removeTitle: "Dar de baja al trabajador",
    removeAccept: "Dar de baja",
    confirmRemove: (name) => `¿Dar de baja a ${name}? Ya no podrá ingresar al portal; sus datos se conservan y puedes reactivarlo editándolo.`,
    editLabel: (name) => `Editar a ${name}`,
    removeLabel: (name) => `Dar de baja a ${name}`,
    removeAdmin: "El administrador no se puede dar de baja.",
    newTitle: "Registrar trabajador",
    editTitle: (name) => `Editar a ${name}`,
  };
  const el = (id) => document.getElementById(id);
  const text = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const orNull = (value) => (value ? value : null);
  const MIN_PASSWORD = 12;
  const DNI_RE = /^[0-9]{8}$/;
  const PHONE_RE = /^[0-9]{9,15}$/;
  const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s.]{2,}$/;
  const USERNAME_RE = /^[a-z0-9][a-z0-9._-]{2,39}$/;
  const USERNAME_MAX = 40;
  /** Palabras que se unen al apellido que sigue («del solar» → «delsolar»). */
  const SURNAME_PARTICLES = new Set(["de", "del", "la", "las", "los", "lo", "y", "san", "santa", "da", "das", "do", "dos", "di", "du", "le", "van", "von", "mc", "mac"]);
  const ICON_EDIT = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>';
  const ICON_REMOVE = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/></svg>';

  let users = [];
  let projects = [];
  let editing = null; // trabajador que se edita; null al registrar uno nuevo

  // --- API ---

  async function request(path, options = {}) {
    try {
      const response = await fetch(`${API}${path}`, { headers: { Accept: "application/json" }, ...options });
      const body = response.status === 204 ? null : await response.json().catch(() => null);
      return { ok: response.ok, status: response.status, body };
    } catch {
      return { ok: false, status: 0, body: null };
    }
  }

  const FIELD_LABELS = { first_name: "Nombres", last_name: "Apellidos", dni: "DNI", email: "Correo", phone: "Celular", profile: "Perfil", project_slug: "Proyecto", password: "Contraseña", username: "Usuario" };

  /** Nombra los campos que el servidor no aceptó (por ejemplo, «Falta o no es válido: Nombres, Apellidos»). */
  function invalidFields(detail) {
    const names = [...new Set(detail.map((d) => FIELD_LABELS[d.loc?.[d.loc.length - 1]] || d.loc?.[d.loc.length - 1]).filter(Boolean))];
    return `El servidor no aceptó estos datos: ${names.join(", ") || "revisa el formulario"}. Si todo está completo, reinicia el servidor: puede estar corriendo una versión anterior.`;
  }

  function errorText(result) {
    if (result.status === 0) return MESSAGES.network;
    if (result.status === 401) return MESSAGES.session;
    if (result.status === 403) return MESSAGES.forbidden;
    const detail = result.body?.detail;
    if (result.status === 422 && Array.isArray(detail)) return invalidFields(detail); // validación del formato
    return result.body?.error?.message || MESSAGES.server;
  }

  const json = (method, body) => ({ method, headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(body) });

  async function load() {
    const [list, projectList] = await Promise.all([request("/users"), request("/projects")]);
    const failed = [list, projectList].find((r) => !r.ok);
    if (failed) return errorText(failed);
    users = list.body;
    projects = projectList.body;
    return null;
  }

  // --- Lista ---

  const projectName = (slug) => projects.find((p) => p.slug === slug)?.name || "—";
  const adminOf = () => users.find((u) => u.profile === "admin");

  const formatDate = (iso) => new Date(iso).toLocaleDateString("es-PE", { day: "2-digit", month: "2-digit", year: "numeric" });

  function stateHtml(user) {
    if (user.is_active) return '<span class="state state-ok">Activo</span>';
    const since = user.deactivated_at ? `<br><small class="usr-off">desde ${formatDate(user.deactivated_at)}</small>` : "";
    return `<span class="state state-none">Inactivo</span>${since}`;
  }

  const formatDateTime = (iso) => new Date(iso).toLocaleString("es-PE", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

  /** Último inicio de sesión y última actividad en el portal («Nunca» si todavía no ingresó). */
  function lastAccessHtml(user) {
    if (!user.last_login_at) return "Nunca";
    const activity = user.last_activity_at ? `<br><small>Actividad: ${formatDateTime(user.last_activity_at)}</small>` : "";
    return `${formatDateTime(user.last_login_at)}${activity}`;
  }

  function actionsHtml(user) {
    const removable = user.profile !== "admin" && user.is_active;
    const title = user.profile === "admin" ? MESSAGES.removeAdmin : MESSAGES.removeLabel(user.display_name);
    return `<div class="usr-actions">
      <button class="icon-btn" type="button" data-edit="${user.id}" title="Editar" aria-label="${text(MESSAGES.editLabel(user.display_name))}">${ICON_EDIT}</button>
      <button class="icon-btn icon-btn--danger" type="button" data-remove="${user.id}" title="${text(title)}" aria-label="${text(title)}"${removable ? "" : " disabled"}>${ICON_REMOVE}</button>
    </div>`;
  }

  function rowHtml(user) {
    const project = user.profile === "admin" ? "Todos" : projectName(user.project_slug);
    return `<tr>
      <td><strong>${text(user.display_name)}</strong><small>${text(user.username)}</small></td>
      <td>${text(user.dni || "—")}</td>
      <td>${text(user.email || "—")}</td>
      <td>${text(user.phone || "—")}</td>
      <td>${PROFILE[user.profile]}</td>
      <td>${text(project)}</td>
      <td>${stateHtml(user)}</td>
      <td>${lastAccessHtml(user)}</td>
      <td>${actionsHtml(user)}</td>
    </tr>`;
  }

  function renderList() {
    el("usr-rows").innerHTML = users.map(rowHtml).join("") || '<tr><td colspan="9">Todavía no hay trabajadores registrados.</td></tr>';
  }

  // --- Formulario ---

  function showMessage(id, message) {
    el(id).hidden = !message;
    el(id).textContent = message || "";
  }

  /** Muestra varios errores a la vez, en lista, y marca los campos con problema. */
  function showErrors(problems) {
    const box = el("usr-form-error");
    box.hidden = problems.length === 0;
    box.innerHTML = problems.length ? `<ul>${problems.map((p) => `<li>${text(p.message)}</li>`).join("")}</ul>` : "";
    document.querySelectorAll("#usr-form [aria-invalid]").forEach((field) => field.removeAttribute("aria-invalid"));
    problems.forEach((p) => p.field && el(p.field).setAttribute("aria-invalid", "true"));
    if (problems.length) box.scrollIntoView({ block: "nearest" });
  }

  function setTip(id, message) {
    el(id).dataset.tip = message;
    el(id).setAttribute("aria-label", message || "Información");
  }

  function fillProjects(selected) {
    el("usr-project").innerHTML = '<option value="">Elige un proyecto</option>' +
      projects.map((p) => `<option value="${text(p.slug)}">${text(p.name)}</option>`).join("");
    el("usr-project").value = selected || "";
  }

  /** El perfil de administrador solo se ofrece si nadie más lo tiene; el proyecto, solo a los asesores. */
  function syncProfile() {
    const admin = adminOf();
    const isThisAdmin = editing && admin && admin.id === editing.id;
    el("usr-profile").querySelector('option[value="admin"]').disabled = !!admin && !isThisAdmin;
    el("usr-profile").disabled = !!isThisAdmin; // el único administrador no cambia de perfil
    setTip("usr-profile-tip", isThisAdmin ? MESSAGES.adminKeep : admin ? `${MESSAGES.profileFree} ${MESSAGES.adminTaken}` : MESSAGES.profileFree);
    const isAdminProfile = el("usr-profile").value === "admin";
    el("usr-project").disabled = isAdminProfile;
    if (isAdminProfile) el("usr-project").value = "";
    setTip("usr-project-tip", isAdminProfile ? MESSAGES.projectAdmin : MESSAGES.projectNeeded);
  }

  // --- Usuario generado: inicial del nombre + primer apellido, todo junto y sin tildes ---

  const plain = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z\s]/g, " ");

  /** Primer apellido: si empieza con «de», «del», «la»… se une con la palabra que sigue. */
  function firstSurname(last) {
    const words = plain(last).split(/\s+/).filter(Boolean);
    let surname = "";
    for (const word of words) {
      surname += word;
      if (!SURNAME_PARTICLES.has(word)) break;
    }
    return surname;
  }

  /** Usuario sugerido; si ya existe, se le agrega un número (rcaceres, rcaceres2…). */
  function suggestUsername(first, last) {
    const initial = plain(first).trim().charAt(0);
    const base = initial + firstSurname(last);
    if (!initial || base.length === initial.length) return "";
    const taken = new Set(users.filter((u) => u.id !== editing?.id).map((u) => u.username));
    let candidate = base.slice(0, USERNAME_MAX);
    for (let n = 2; taken.has(candidate); n += 1) candidate = base.slice(0, USERNAME_MAX - String(n).length) + n;
    return candidate;
  }

  function syncUsername() {
    if (editing) return; // el usuario no cambia después de crearlo
    el("usr-username").value = suggestUsername(el("usr-first").value, el("usr-last").value);
  }

  function resetEyes() {
    document.querySelectorAll("#usr-form .pw-eye").forEach((button) => {
      el(button.dataset.eye).type = "password";
      button.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-label", "Mostrar contraseña");
    });
  }

  function toggleEye(button) {
    const input = el(button.dataset.eye);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", String(show));
    button.setAttribute("aria-label", show ? "Ocultar contraseña" : "Mostrar contraseña");
  }

  function openForm(user) {
    editing = user;
    el("usr-form-title").textContent = user ? MESSAGES.editTitle(user.display_name) : MESSAGES.newTitle;
    el("usr-first").value = user?.first_name || "";
    el("usr-last").value = user?.last_name || "";
    el("usr-dni").value = user?.dni || "";
    el("usr-phone").value = user?.phone || "";
    el("usr-email").value = user?.email || "";
    el("usr-username").value = user?.username || "";
    el("usr-password").value = "";
    el("usr-password2").value = "";
    resetEyes();
    setTip("usr-password-tip", user ? MESSAGES.passwordEdit : MESSAGES.passwordCreate);
    el("usr-profile").value = user?.profile || "agent";
    fillProjects(user?.project_slug);
    el("usr-active").checked = user ? user.is_active : true;
    el("usr-active-row").hidden = !user;
    showErrors([]);
    syncProfile();
    el("usr-list-view").hidden = true;
    el("usr-form-view").hidden = false;
    window.scrollTo(0, 0);
    el("usr-first").focus({ preventScroll: true });
  }

  function closeForm() {
    editing = null;
    el("usr-form-view").hidden = true;
    el("usr-list-view").hidden = false;
  }

  /** Todos los problemas del formulario, juntos, para mostrarlos de una vez. */
  function validate() {
    const problems = [];
    const add = (field, message) => problems.push({ field, message });
    const password = el("usr-password").value;
    if (!el("usr-first").value.trim()) add("usr-first", "Escribe los nombres.");
    if (!el("usr-last").value.trim()) add("usr-last", "Escribe los apellidos.");
    if (!DNI_RE.test(el("usr-dni").value.trim())) add("usr-dni", "El DNI debe tener 8 dígitos.");
    if (!PHONE_RE.test(el("usr-phone").value.trim())) add("usr-phone", "El celular es obligatorio: de 9 a 15 dígitos, sin espacios.");
    if (!EMAIL_RE.test(el("usr-email").value.trim())) add("usr-email", "Escribe un correo electrónico válido (por ejemplo, nombre@dominio.com).");
    if (!editing && !USERNAME_RE.test(el("usr-username").value)) add("usr-first", "No se pudo armar el usuario: revisa que los nombres y apellidos tengan letras.");
    if (!editing && !password) add("usr-password", "Escribe una contraseña.");
    else if (password && password.length < MIN_PASSWORD) add("usr-password", `La contraseña debe tener al menos ${MIN_PASSWORD} caracteres.`);
    if (password !== el("usr-password2").value) add("usr-password2", "La confirmación no coincide con la contraseña.");
    if (el("usr-profile").value === "agent" && !el("usr-project").value) add("usr-project", "Elige el proyecto asociado al asesor.");
    return problems;
  }

  function formBody() {
    const isAdminProfile = el("usr-profile").value === "admin";
    return {
      first_name: el("usr-first").value.trim(),
      last_name: el("usr-last").value.trim(),
      dni: el("usr-dni").value.trim(),
      email: el("usr-email").value.trim(),
      phone: el("usr-phone").value.trim(),
      profile: el("usr-profile").value,
      project_slug: isAdminProfile ? null : orNull(el("usr-project").value),
      password: orNull(el("usr-password").value),
      is_active: editing ? el("usr-active").checked : true,
    };
  }

  /** Mensaje según lo que respondió el servidor sobre el correo (nunca «enviado» sin confirmación). */
  function notificationResult(saved) {
    if (saved.notification === "sent") return { ok: MESSAGES.sent(saved.user.email), warn: "" };
    if (saved.notification === "not_configured") return { ok: "", warn: MESSAGES.notConfigured };
    return { ok: "", warn: MESSAGES.failed };
  }

  async function submit() {
    const problems = validate();
    showErrors(problems);
    if (problems.length) return;
    const button = el("usr-submit");
    button.disabled = true;
    const body = formBody();
    const result = editing
      ? await request(`/users/${editing.id}`, json("PUT", body))
      : await request("/users", json("POST", { ...body, username: el("usr-username").value }));
    button.disabled = false;
    if (!result.ok) return showErrors([{ message: errorText(result) }]);
    const { ok, warn } = notificationResult(result.body);
    closeForm();
    await refresh();
    showMessage("usr-saved", ok);
    showMessage("usr-warn", warn);
  }

  /** Pregunta en un cuadro del portal (centrado y con su diseño); responde true si se acepta. */
  function confirmAction(title, message, acceptLabel) {
    const dialog = el("confirm-dialog");
    el("cf-title").textContent = title;
    el("cf-message").textContent = message;
    el("cf-accept").textContent = acceptLabel;
    return new Promise((resolve) => {
      const finish = (answer) => {
        el("cf-accept").onclick = el("cf-cancel").onclick = dialog.oncancel = null;
        if (dialog.open) dialog.close();
        resolve(answer);
      };
      el("cf-accept").onclick = () => finish(true);
      el("cf-cancel").onclick = () => finish(false);
      dialog.oncancel = (e) => {
        e.preventDefault(); // Esc
        finish(false);
      };
      dialog.showModal();
      el("cf-cancel").focus();
    });
  }

  async function remove(user) {
    if (!(await confirmAction(MESSAGES.removeTitle, MESSAGES.confirmRemove(user.display_name), MESSAGES.removeAccept))) return;
    const result = await request(`/users/${user.id}`, { method: "DELETE" });
    showMessage("usr-saved", "");
    showMessage("usr-warn", "");
    if (!result.ok) return showMessage("usr-error", errorText(result));
    await refresh();
    showMessage("usr-saved", MESSAGES.removed(user.display_name));
  }

  async function refresh() {
    const failure = await load();
    showMessage("usr-error", failure);
    if (!failure) renderList();
  }

  // --- Pantalla ---

  /** Muestra la lista de trabajadores (la entrada de menú vuelve siempre a la lista). */
  async function render() {
    showMessage("usr-saved", "");
    showMessage("usr-warn", "");
    closeForm();
    await refresh();
  }

  el("usr-new").addEventListener("click", () => openForm(null));
  el("usr-rows").addEventListener("click", (e) => {
    const edit = e.target.closest("[data-edit]");
    if (edit) return openForm(users.find((u) => u.id === Number(edit.dataset.edit)));
    const removal = e.target.closest("[data-remove]");
    if (removal && !removal.disabled) remove(users.find((u) => u.id === Number(removal.dataset.remove)));
  });
  el("usr-profile").addEventListener("change", syncProfile);
  el("usr-first").addEventListener("input", syncUsername);
  el("usr-last").addEventListener("input", syncUsername);
  document.querySelectorAll("#usr-form .pw-eye").forEach((button) => button.addEventListener("click", () => toggleEye(button)));
  el("usr-cancel").addEventListener("click", closeForm);
  el("usr-form").addEventListener("submit", (e) => {
    e.preventDefault();
    submit();
  });

  return { render };
})();
