// Versión para el cliente: presentación comercial del proyecto, registro del cliente,
// explorador de opciones y favoritas.
//
// Muestra lo que el agente publicó (PubStore). Si todavía no hay nada publicado,
// o el visitante no puede leer la base compartida, muestra el catálogo estándar:
// una opción por paleta en cada ambiente.
//
// Los clientes y su actividad viven en `Clients` (js/clientes.js), simulado en el
// navegador. Se carga antes que app.js; usa funciones de app.js (planImage,
// getSession, gate) solo cuando ya están definidas, al ejecutarse.

const Client = (() => {
  const $c = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const area2 = (n) => Number(n).toFixed(2).replace(".", ",");
  const dim1 = (n) => (Math.round(n * 100) % 10 ? Number(n).toFixed(2) : Number(n).toFixed(1)).replace(".", ",");
  const money = (n) => "S/ " + Number(n).toLocaleString("en-US");
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const svg = (inner) => `<svg viewBox="0 0 24 24" aria-hidden="true">${inner}</svg>`;
  const IC = {
    heart: svg('<path d="M12 20.5s-7.5-4.7-9.6-9.4C1 8 2.8 4.5 6.3 4.5c2.1 0 3.6 1.1 4.4 2.3.4.6 1.2.6 1.6 0 .8-1.2 2.3-2.3 4.4-2.3 3.5 0 5.3 3.5 3.9 6.6-2.1 4.7-9.6 9.4-9.6 9.4z"/>'),
    pin: svg('<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>'),
    clock: svg('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
    bank: svg('<path d="M3 10l9-5 9 5M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18"/>'),
  };

  // --- Cliente activo ---
  // `lead` es el registro del cliente que está usando la página (de Clients).
  // `favs` y `tips` son su copia de trabajo; persist() la guarda en su registro.
  let lead = null;
  const favs = {}; // { [tipología]: { [ambiente]: clave de la opción } }
  const tips = {}; // { [tipología]: true }
  let skipped = false; // "Solo quiero mirar" (solo si el registro no es obligatorio)

  const favOf = (typId, roomId) => favs[typId]?.[roomId] || null;
  const favCount = () => Object.values(favs).reduce((n, m) => n + Object.keys(m).length, 0);
  const isAgent = () => !!getSession();
  const canBrowse = () => !!lead || isAgent() || skipped;
  const who = () => (lead?.nombre ? `${lead.nombre}${lead.apellido ? " " + lead.apellido : ""}` : "");

  // Enlace del propietario: #cliente-c-<código de 14 caracteres>[-<tipología>]. El código se queda
  // en la dirección mientras se mira la página como ese cliente, así que se puede copiar, recargar
  // y abrir en otra pestaña, y lo que se guarde va siempre a su ficha.
  const TOKEN_HASH = /^cliente-c-([0-9a-z]{14})(?:-(.+))?$/;
  let ownerToken = null; // código del cliente con el que se abrió la página (null si no es por enlace)
  function parseHash() {
    const h = location.hash.slice(1);
    const t = h.match(TOKEN_HASH);
    if (t) return { token: t[1], typ: t[2] || null };
    const m = h.match(/^cliente-(.+)$/);
    return { token: null, typ: m ? m[1] : null };
  }
  const clientHash = (typId) => "cliente" + (ownerToken ? "-c-" + ownerToken : "") + (typId ? "-" + typId : "");

  function activate(rec) {
    lead = rec || null;
    Clients.setActive(rec ? rec.id : null);
    Object.keys(favs).forEach((k) => delete favs[k]);
    Object.keys(tips).forEach((k) => delete tips[k]);
    if (rec) {
      Object.entries(rec.favoritas || {}).forEach(([t, m]) => { favs[t] = { ...m }; });
      Object.assign(tips, rec.tipologias || {});
    }
  }
  function persist() {
    if (!lead) return;
    lead.favoritas = JSON.parse(JSON.stringify(favs));
    lead.tipologias = { ...tips };
    Clients.save(lead);
  }
  // Registra lo que hace el cliente para que el agente vea sus gustos
  function track(tipo, data) {
    if (!lead || isAgent()) return;
    Clients.event(lead, tipo, data);
  }
  activate(Clients.byId(Clients.activeId()));

  let toastTimer;
  function toast(msg) {
    const t = $c("cl-toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 4200);
  }
  async function copyText(text, okMsg) {
    try {
      await navigator.clipboard.writeText(text);
      toast(okMsg);
    } catch {
      toast("No se pudo copiar. Selecciona el texto y cópialo.");
    }
  }

  // --- Qué se muestra: lo publicado o el catálogo estándar ---
  // Sin publicación, el cliente ve las imágenes realistas listas de cada ambiente; si el
  // ambiente aún no tiene, la ilustración de siempre, una opción por paleta.
  function standardSnapshot(t) {
    const rooms = t.rooms.filter((r) => r.kind).map((r) => {
      const use = USES[r.kind].find((u) => u.id === (r.defaultUse || USES[r.kind][0].id)) || USES[r.kind][0];
      const photos = (r.renders || []).filter((x) => x.status === "ready" && x.img)
        .map((x) => ({ key: "r:" + x.id, label: x.name, name: "", img: x.img, use: "", paletteName: "" }));
      return {
        id: r.id, name: r.name, level: r.level ?? null, w: r.w, l: r.l, area: r.area,
        options: photos.length ? photos : PALETTES.map((p) => ({ key: "p:" + p.id, label: p.name, name: "", use: use.name, paletteName: p.name, scene: use.scene, palette: p.p, variant: 0 })),
      };
    });
    return { typology: t.id, name: t.name, area: t.area, bedrooms: t.bedrooms, bathrooms: t.bathrooms, rooms };
  }
  const snapshotOf = (t) => PubStore.get(t.id) || standardSnapshot(t);
  const visibleRooms = (snap) => (snap.rooms || []).filter((r) => r.options && r.options.length);
  const stdRooms = (t) => t.rooms.filter((r) => r.kind);

  function sceneOf(o) {
    if (o.img) return `<img src="${esc(o.img)}" alt="" loading="lazy">`;
    try {
      return sceneSvg(o.scene, o.palette, o.variant || 0);
    } catch {
      return "";
    }
  }

  // Texto para enviar al asesor por WhatsApp
  function selectionLines(t) {
    return stdRooms(t).map((r) => {
      const k = favOf(t.id, r.id);
      if (!k) return null;
      const o = snapshotOf(t).rooms.find((x) => x.id === r.id)?.options.find((x) => x.key === k);
      return o ? `• ${r.name}: ${o.label}${o.name ? " (" + o.name + ")" : ""}` : null;
    }).filter(Boolean);
  }
  const greeting = () => (who() ? `Hola, soy ${who()}${lead?.celular ? " (cel. " + lead.celular + ")" : ""}. ` : "Hola. ");
  const myLink = () => (lead ? Clients.linkFor(lead) : "");
  function shareAllText() {
    const blocks = TYPOLOGIES.map((t) => {
      const lines = selectionLines(t);
      if (!lines.length && !tips[t.id]) return null;
      return `${t.name} (${area2(t.area)} m²)${tips[t.id] ? " ♥" : ""}\n${lines.join("\n")}`.trim();
    }).filter(Boolean);
    return `${greeting()}Me interesa ${PROJECT.name}. Estas son mis favoritas:\n\n${blocks.join("\n\n")}${myLink() ? "\n\nMi enlace: " + myLink() : ""}`;
  }

  // --- Página ---
  function renderStatic() {
    const i = PROJECT.info;
    $c("cl-hero-sub").textContent = `Departamentos de ${i.bedrooms} dormitorios en ${PROJECT.address.split(",")[0]}`;
    $c("cl-hero-price").textContent = money(i.fromPrice);
    $c("cl-facts-grid").innerHTML = [
      [String(i.floors), "pisos de altura"],
      [i.bedrooms, "dormitorios"],
      [area2(i.fromArea) + " m²", "áreas desde"],
      [money(i.fromPrice), "precios desde"],
      [i.status, "estado"],
    ].map(([n, l]) => `<div class="cl-fact"><strong>${esc(n)}</strong><span>${esc(l)}</span></div>`).join("");
    const q = encodeURIComponent(PROJECT.address + " Lima");
    $c("cl-maps").href = "https://www.google.com/maps/search/?api=1&query=" + q;
    $c("cl-waze").href = "https://waze.com/ul?q=" + encodeURIComponent(PROJECT.address);
    $c("cl-hero-maps").href = $c("cl-maps").href;
    $c("cl-info").innerHTML = `
      <div class="cl-info-row">${IC.pin}<div><small>Sala de ventas</small><strong>${esc(PROJECT.address)}</strong></div></div>
      <div class="cl-info-row">${IC.clock}<div><small>Horario de atención</small><strong>${esc(i.hours)}</strong></div></div>
      <div class="cl-info-row">${IC.bank}<div><small>Financiamiento</small><strong>${esc(i.financing)}</strong></div></div>`;
  }

  function renderHeader() {
    $c("cl-hello").hidden = !lead?.nombre;
    if (lead?.nombre) $c("cl-hello").textContent = "Hola, " + lead.nombre;
    $c("cl-favs").hidden = !(lead || favCount());
    $c("cl-favs-n").textContent = String(favCount());
    $c("cl-preview").hidden = !isAgent();
    $c("cl-active").textContent = lead ? "Cliente activo: " + (who() || "por enlace") : "Sin cliente activo";
    $c("cl-reset").hidden = !lead;
  }

  let cardsSig = "";
  function renderCards(force) {
    // Solo se redibujan si cambió lo que muestran; así el foco no se pierde al cerrar las ventanas.
    const sig = TYPOLOGIES.map((t) => t.id + ":" + visibleRooms(snapshotOf(t)).map((r) => r.id + r.options.length).join(",")).join("|");
    if (!force && sig === cardsSig && $c("cl-cards").children.length) return;
    cardsSig = sig;
    $c("cl-cards").innerHTML = TYPOLOGIES.map((t) => {
      const rooms = visibleRooms(snapshotOf(t));
      const nOpts = rooms.reduce((n, r) => n + r.options.length, 0);
      return `
      <article class="cl-card">
        <div class="cl-card-plan">
          <img data-cl-plan="${t.id}" alt="Plano de ${esc(t.name)}">
          <button class="cl-card-heart" type="button" data-cl-tip="${t.id}" aria-pressed="${!!tips[t.id]}" aria-label="Me interesa: ${esc(t.name)}" title="Me interesa esta tipología">${IC.heart}</button>
        </div>
        <div class="cl-card-body">
          <h3>${esc(t.name)}</h3>
          <p class="cl-card-area"><strong>${area2(t.area)}</strong> m²</p>
          <ul class="cl-chips">
            <li>${plural(t.bedrooms, "dormitorio", "dormitorios")}</li>
            <li>${plural(t.bathrooms, "baño", "baños")}</li>
            <li>${plural(rooms.length, "ambiente", "ambientes")}</li>
          </ul>
          <p class="cl-card-note">${rooms.length ? `${nOpts} opciones para visualizar` : "Pronto podrás ver las opciones"}</p>
          <button class="cl-btn" type="button" data-cl-open="${t.id}" ${rooms.length ? "" : "disabled"}>Ver ambientes y opciones</button>
        </div>
      </article>`;
    }).join("");
    $c("cl-cards").querySelectorAll("img[data-cl-plan]").forEach((img) => {
      const t = TYPOLOGIES.find((x) => x.id === img.dataset.clPlan);
      planImage(t.plans[0]).then((src) => { img.src = src; });
    });
  }

  // --- Registro (lo abre el cliente o el agente) ---
  // mode "cliente": el cliente se registra solo. mode "agente": el agente registra o
  // busca a un cliente por DNI; si ya existe, se completan sus datos.
  const reg = { mode: "cliente", pendingOpen: null, onDone: null, existing: null };
  const FIELDS = ["dni", "nombre", "apellido", "email", "celular", "ok"];
  // Datos opcionales (PROFILE_FIELDS): solo los llena el asesor; el formulario público se queda corto.

  // Llena los selectores de los datos opcionales (la primera opción, vacía, es «sin completar»).
  function fillProfileSelects() {
    const options = (field) => CLIENT_OPTIONS[field].map((o) => (Array.isArray(o) ? o : [o, o]));
    PROFILE_FIELDS.forEach((field) => {
      $c("reg-" + field).innerHTML = `<option value="">Sin completar</option>` + options(field).map(([value, label]) => `<option value="${esc(value)}">${esc(label)}</option>`).join("");
    });
  }

  function openReg(mode, onDone) {
    ensureReady();
    reg.mode = mode || "cliente";
    reg.onDone = onDone || null;
    reg.existing = null;
    const agent = reg.mode === "agente";
    $c("reg-form").reset();
    fillProfileSelects();
    $c("reg-more").hidden = !agent;
    $c("reg-more").open = false;
    FIELDS.forEach((k) => setErr(k, ""));
    $c("reg-hint").textContent = "";
    $c("reg-title").textContent = agent ? "Registrar un cliente" : "Guarda tus favoritas y sigue desde casa";
    $c("reg-lead").textContent = agent
      ? "Escribe el DNI: si el cliente ya está registrado, se completan sus datos. Al guardar se crea su enlace único."
      : "Déjanos tus datos y te damos un enlace único y personal para que elijas con calma tu departamento ideal, tipología por tipología y ambiente por ambiente.";
    $c("reg-ok-text").textContent = agent
      ? `El cliente autoriza el tratamiento de sus datos personales para recibir información sobre ${PROJECT.name}.`
      : `Acepto el tratamiento de mis datos personales para recibir información sobre ${PROJECT.name}.`;
    $c("reg-submit").textContent = agent ? "Guardar cliente" : "Entrar y ver departamentos";
    $c("reg-note").hidden = agent;
    $c("reg-form").hidden = false;
    $c("reg-done").hidden = true;
    $c("reg-skip").hidden = !agent && PROJECT.registro?.obligatorio !== false;
    $c("reg-skip").textContent = agent ? "Cancelar" : "Solo quiero mirar";
    if (agent) $c("reg-skip").hidden = false;
    document.body.classList.add("cl-lock");
    if (!$c("reg").open) $c("reg").showModal();
    $c("reg-dni").focus();
  }
  function closeReg() {
    if ($c("reg").open) $c("reg").close();
    document.body.classList.remove("cl-lock");
  }
  function setErr(field, msg) {
    $c("reg-err-" + field).textContent = msg;
    const input = $c("reg-" + field);
    if (input) input.setAttribute("aria-invalid", msg ? "true" : "false");
  }
  function validate(d) {
    const e = {};
    if (!/^\d{8}$/.test(d.dni)) e.dni = "Escribe tu DNI de 8 dígitos.";
    if (d.nombre.length < 2) e.nombre = "Escribe el nombre.";
    if (d.apellido && d.apellido.length < 2) e.apellido = "Si lo escribes, usa al menos 2 letras.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(d.email)) e.email = "Escribe un correo válido, por ejemplo nombre@correo.com.";
    const digits = d.celular.replace(/\D/g, "");
    if (digits.length < 9 || digits.length > 15) e.celular = "Escribe el celular con al menos 9 dígitos.";
    if (!d.consentimiento) e.ok = "Necesitamos la autorización para guardar los datos.";
    return e;
  }
  // Al completar el DNI, el agente recupera los datos de un cliente ya registrado.
  // El formulario público no hace esto: un DNI no es secreto y no debe revelar datos de otra persona.
  function onDniInput() {
    const el = $c("reg-dni");
    el.value = el.value.replace(/\D/g, "").slice(0, 8);
    // Si se cambió un DNI que había completado los datos, esos datos ya no corresponden
    if (reg.existing) {
      ["nombre", "apellido", "email", "celular", ...PROFILE_FIELDS].forEach((k) => { $c("reg-" + k).value = ""; });
      $c("reg-ok").checked = false;
    }
    reg.existing = null;
    $c("reg-hint").textContent = "";
    if (el.value.length !== 8 || reg.mode !== "agente") return;
    const rec = Clients.byDni(el.value);
    if (rec) {
      reg.existing = rec;
      $c("reg-nombre").value = rec.nombre;
      $c("reg-apellido").value = rec.apellido || "";
      PROFILE_FIELDS.forEach((k) => { $c("reg-" + k).value = rec[k] || ""; });
      if (PROFILE_FIELDS.some((k) => rec[k])) $c("reg-more").open = true;
      $c("reg-email").value = rec.email;
      $c("reg-celular").value = rec.celular;
      $c("reg-ok").checked = !!rec.consentimiento;
      FIELDS.forEach((k) => setErr(k, ""));
      $c("reg-hint").textContent = "Cliente ya registrado. Datos completados; puedes corregirlos.";
    } else {
      $c("reg-hint").textContent = "DNI nuevo: completa los datos.";
    }
  }
  function submitReg(e) {
    e.preventDefault();
    const v = (id) => $c(id).value.trim();
    const agent = reg.mode === "agente";
    const data = { dni: v("reg-dni"), nombre: v("reg-nombre"), apellido: v("reg-apellido"), email: v("reg-email"), celular: v("reg-celular"), consentimiento: $c("reg-ok").checked };
    if (agent) PROFILE_FIELDS.forEach((k) => { data[k] = $c("reg-" + k).value; });
    const errs = validate(data);
    FIELDS.forEach((k) => setErr(k, errs[k] || ""));
    const first = FIELDS.find((k) => errs[k]);
    if (first) { $c("reg-" + first).focus(); return; }

    let rec = Clients.byDni(data.dni);
    let created = false;
    if (rec && !agent) {
      // Un DNI ya registrado no da acceso a nada: el enlace único solo lo tiene su dueño o su asesor.
      Clients.event(rec, "reingreso-intento");
      setErr("dni", "Este DNI ya está registrado. Abre tu enlace único o pídeselo a tu asesor.");
      $c("reg-dni").focus();
      return;
    }
    if (rec) {
      // El agente puede corregir los datos de un cliente ya registrado.
      Object.assign(rec, { nombre: data.nombre, apellido: data.apellido, email: data.email, celular: data.celular, consentimiento: rec.consentimiento || data.consentimiento });
      PROFILE_FIELDS.forEach((k) => { rec[k] = data[k] || ""; });
      Clients.save(rec);
      Clients.event(rec, "reingreso");
    } else {
      rec = Clients.create({ ...data, origen: agent ? "agente" : "web" });
      Clients.event(rec, "registro");
      created = true;
    }
    activate(rec);
    // Al registrar un cliente nuevo, su vista se abre en una pestaña nueva con su enlace único
    const opened = agent && created ? openAs(rec) : null;
    showDone(rec, agent, opened);
    renderHeader();
  }
  function showDone(rec, agent, opened) {
    const link = Clients.linkFor(rec);
    $c("reg-hello").textContent = rec.nombre;
    $c("reg-open").hidden = !agent;
    $c("reg-open-note").hidden = opened !== false;
    $c("reg-done-text").textContent = agent
      ? "Cliente registrado" + (opened ? ". Abrimos su vista en una pestaña nueva: lo que se guarde ahí queda en su ficha." : ".") + " Este enlace es solo suyo: muestra únicamente su información y puedes enviárselo las veces que quieras."
      : "Guarda este enlace: es solo tuyo y te lleva de vuelta a tus favoritas cuando quieras. También lo encuentras en «Mis favoritas».";
    $c("reg-link").value = link;
    $c("reg-mail").href = `mailto:${encodeURIComponent(rec.email)}?subject=${encodeURIComponent("Tu enlace personal en " + PROJECT.name)}&body=${encodeURIComponent("Este es tu enlace personal para ver y elegir tus opciones en " + PROJECT.name + ":\n\n" + link)}`;
    const wa = $c("reg-wa");
    wa.hidden = !agent;
    if (agent) wa.href = `https://wa.me/${Clients.waNumber(rec)}?text=${encodeURIComponent(`Hola ${rec.nombre}, te comparto tu enlace personal para ver y elegir tus opciones en ${PROJECT.name}: ${link}`)}`;
    $c("reg-sim").hidden = Clients.mode !== "local";
    $c("reg-go").textContent = agent && reg.onDone ? "Listo" : "Ver departamentos";
    $c("reg-form").hidden = true;
    $c("reg-done").hidden = false;
    $c("reg-go").focus();
  }
  function finishReg() {
    closeReg();
    const cb = reg.onDone;
    reg.onDone = null;
    if (cb) { cb(lead); return; }
    const next = reg.pendingOpen;
    reg.pendingOpen = null;
    if (next) open(next);
    else $c("cl-departamentos").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // Cuando falta el registro (o un cliente activo) para guardar algo
  function needClient() {
    if (lead) return false;
    if (isAgent()) {
      toast("Registra o elige un cliente para guardar sus favoritas.");
      openReg("agente");
    } else {
      openReg("cliente");
    }
    return true;
  }

  // --- Mis favoritas ---
  function openFavs() {
    renderFavs();
    document.body.classList.add("cl-lock");
    if (!$c("fv").open) $c("fv").showModal();
  }
  function closeFavs() {
    if ($c("fv").open) $c("fv").close();
    document.body.classList.remove("cl-lock");
  }
  function renderFavs() {
    const link = myLink();
    const hasAny = favCount() || Object.keys(tips).length;
    const mail = lead?.email
      ? `mailto:${encodeURIComponent(lead.email)}?subject=${encodeURIComponent("Mi enlace personal en " + PROJECT.name)}&body=${encodeURIComponent("Este es mi enlace personal para seguir eligiendo en " + PROJECT.name + ":\n\n" + link)}`
      : "";
    $c("fv-body").innerHTML = `
      <p class="fv-lead">${who() ? `Hola, ${esc(lead.nombre)}. ` : ""}Aquí está tu selección por tipología y por ambiente. Sigue explorando cuando quieras: todo se guarda.</p>
      ${TYPOLOGIES.map((t) => {
        const rooms = visibleRooms(snapshotOf(t));
        return `
        <section class="fv-typ">
          <header>
            <h3>${esc(t.name)} <span>${area2(t.area)} m²</span></h3>
            <button class="fv-tip" type="button" data-fv-tip="${t.id}" aria-pressed="${!!tips[t.id]}">${IC.heart}<span>${tips[t.id] ? "Me interesa" : "Marcar tipología"}</span></button>
          </header>
          <ul>
            ${rooms.map((r) => {
              const o = r.options.find((x) => x.key === favOf(t.id, r.id));
              return `<li>
                <span class="t">${o ? sceneOf(o) : ""}</span>
                <div><strong>${esc(r.name)}</strong><small>${o ? esc(o.label) + (o.name ? " · " + esc(o.name) : "") : "Sin elegir"}</small></div>
                <button type="button" data-fv-go="${t.id}:${r.id}">${o ? "Cambiar" : "Elegir"}</button>
              </li>`;
            }).join("")}
          </ul>
        </section>`;
      }).join("")}
      ${link ? `
      <section class="fv-link">
        <h3>Tu enlace único</h3>
        <p>Es solo tuyo: muestra únicamente tu información y puedes volver a abrirlo cuando quieras. Guárdalo o envíatelo por correo.</p>
        <input id="fv-link" class="fv-input" readonly value="${esc(link)}" aria-label="Tu enlace único">
        <div class="fv-actions">
          <button class="cl-btn" type="button" id="fv-copy">Copiar enlace</button>
          ${mail ? `<a class="cl-btn cl-btn--ghost" href="${mail}" id="fv-mail">Enviármelo por correo</a>` : ""}
        </div>
        ${Clients.mode === "local" ? `<p class="fv-hint">Modo de prueba: el enlace solo abre en este dispositivo.</p>` : ""}
      </section>` : ""}
      <section class="fv-advisor">
        <h3>¿Quieres comentarlo con un asesor?</h3>
        <p>Envíale tu selección y tus datos de contacto por WhatsApp y te ayudamos a coordinar la visita.</p>
        <a class="cl-btn" target="_blank" rel="noopener" aria-disabled="${!hasAny}" href="${hasAny ? "https://wa.me/?text=" + encodeURIComponent(shareAllText()) : "#"}">Enviar mi selección por WhatsApp</a>
      </section>`;
  }
  function goTo(typId, roomId) {
    closeFavs();
    open(typId);
    const i = ex.rooms.findIndex((r) => r.id === roomId);
    if (i >= 0) setRoom(i);
  }

  // --- Explorador ---
  const ex = { typId: null, snap: null, rooms: [], r: 0, o: 0, opener: null };
  const dlg = () => $c("ex");
  const curRoom = () => ex.rooms[ex.r];
  const curOpt = () => curRoom().options[ex.o];
  const firstFavIndex = (room) => Math.max(0, room.options.findIndex((o) => o.key === favOf(ex.typId, room.id)));

  function open(typId, opener) {
    const t = TYPOLOGIES.find((x) => x.id === typId);
    if (!t) return;
    if (dlg().open && ex.typId === typId) return;
    // Hasta que el cliente se registre no se abre el explorador: primero el formulario.
    if (!canBrowse() && !$c("reg").open) {
      reg.pendingOpen = typId;
      openReg("cliente");
      return;
    }
    const snap = snapshotOf(t);
    const rooms = visibleRooms(snap);
    if (!rooms.length) return;
    Object.assign(ex, { typId, snap, rooms, r: 0, opener: opener || document.activeElement });
    ex.o = firstFavIndex(rooms[0]);
    dlg().classList.remove("ex--cinema");
    $c("ex-cinema").setAttribute("aria-pressed", "false");
    document.body.classList.add("cl-lock");
    if (!dlg().open) dlg().showModal();
    renderAll(true);
    track("tipologia-vista", { typId });
    if (location.hash.slice(1) !== clientHash(typId)) location.hash = clientHash(typId);
  }

  // Limpieza al cerrar: se puede llamar varias veces sin efecto extra.
  function afterClose() {
    document.body.classList.remove("cl-lock");
    if (parseHash().typ) location.hash = clientHash(null);
    const opener = ex.opener;
    ex.opener = null;
    opener?.focus?.();
    if (ready) renderHeader();
  }
  function closeEx() {
    if (dlg().open) dlg().close();
    afterClose();
  }

  function renderAll(animate) {
    const t = TYPOLOGIES.find((x) => x.id === ex.typId);
    const room = curRoom(), opt = curOpt();
    $c("ex-eyebrow").textContent = `${PROJECT.name} · ${ex.snap.name} · ${area2(ex.snap.area)} m²`;
    $c("ex-title").textContent = room.name;

    $c("ex-rooms").innerHTML = ex.rooms.map((r, i) => {
      const fav = r.options.find((o) => o.key === favOf(ex.typId, r.id));
      const shown = fav || r.options[0];
      return `<button class="ex-room" type="button" data-room="${i}" aria-current="${i === ex.r}">
        <span class="t">${sceneOf(shown)}</span>
        <span><strong>${esc(r.name)}</strong><small>${fav ? IC.heart + esc(fav.label) : plural(r.options.length, "opción", "opciones")}</small></span>
      </button>`;
    }).join("");

    const img = $c("ex-img");
    img.innerHTML = sceneOf(opt);
    img.setAttribute("role", "img");
    img.setAttribute("aria-label", opt.img ? `${room.name}, ${opt.label}` : `${room.name}, ${opt.use}, paleta ${opt.paletteName}`);
    if (animate) {
      img.classList.remove("is-new");
      void img.offsetWidth;
      img.classList.add("is-new");
    }
    $c("ex-opt").textContent = opt.label + (opt.name ? ` · ${opt.name}` : "");
    $c("ex-optsub").textContent = opt.img ? "Imagen realista" : opt.use;
    $c("ex-count").textContent = `${ex.o + 1} / ${room.options.length}`;
    const single = room.options.length < 2;
    $c("ex-prev").hidden = single;
    $c("ex-next").hidden = single;

    $c("ex-strip").innerHTML = room.options.map((o, i) => `
      <button class="ex-opt" type="button" data-opt="${i}" aria-pressed="${i === ex.o}">
        <span class="t">${sceneOf(o)}</span>
        <strong>${o.key === favOf(ex.typId, room.id) ? IC.heart : ""}${esc(o.label)}</strong>
        ${o.name ? `<small>${esc(o.name)}</small>` : ""}
      </button>`).join("");

    $c("ex-dl").innerHTML = `
      <dt>Medidas</dt><dd>${dim1(room.w)} × ${dim1(room.l)} m</dd>
      <dt>Superficie</dt><dd>${area2(room.area)} m²</dd>
      ${opt.img ? `<dt>Opción</dt><dd>${esc(opt.label)}</dd>` : `<dt>Uso</dt><dd>${esc(opt.use)}</dd><dt>Paleta</dt><dd>${esc(opt.paletteName)}</dd>`}`;
    $c("ex-note").textContent = "Medidas aproximadas, tomadas del plano.";

    const isFav = favOf(ex.typId, room.id) === opt.key;
    $c("ex-fav").setAttribute("aria-pressed", String(isFav));
    $c("ex-heart").setAttribute("aria-pressed", String(isFav));
    $c("ex-heart").setAttribute("aria-label", isFav ? "Quitar de favoritas" : "Marcar como favorita");
    $c("ex-fav-text").textContent = isFav ? "Es tu favorita" : "Me gusta esta opción";

    $c("ex-sel").innerHTML = ex.rooms.map((r, i) => {
      const f = r.options.find((o) => o.key === favOf(ex.typId, r.id));
      return `<li class="${f ? "is-set" : ""}"><button type="button" data-room="${i}">${esc(r.name)}<span>${f ? esc(f.label) : "Sin elegir"}</span></button></li>`;
    }).join("");

    const text = shareText();
    const has = !!text;
    $c("ex-copy").setAttribute("aria-disabled", String(!has));
    $c("ex-wa").setAttribute("aria-disabled", String(!has));
    $c("ex-wa").href = has ? "https://wa.me/?text=" + encodeURIComponent(text) : "#";

    const idx = room.level ? room.level - 1 : 0;
    $c("ex-plan").innerHTML = `<img alt="Plano de ${esc(t.name)}, ${esc(t.plans[idx].label)}"><p>Plano · ${esc(t.plans[idx].label)}</p>`;
    planImage(t.plans[idx]).then((src) => { const im = $c("ex-plan").querySelector("img"); if (im) im.src = src; });
  }

  function shareText() {
    const t = TYPOLOGIES.find((x) => x.id === ex.typId);
    const lines = selectionLines(t);
    if (!lines.length) return "";
    return `${greeting()}Me interesa ${PROJECT.name} (${t.name}, ${area2(t.area)} m²). Esta es mi selección:\n${lines.join("\n")}${myLink() ? "\n\nMi enlace: " + myLink() : ""}`;
  }

  function step(d) {
    const n = curRoom().options.length;
    if (n < 2) return;
    ex.o = (ex.o + d + n) % n;
    renderAll(true);
    $c("ex-strip").querySelector(`[data-opt="${ex.o}"]`)?.scrollIntoView({ block: "nearest", inline: "center" });
  }
  function setRoom(i) {
    ex.r = i;
    ex.o = firstFavIndex(curRoom());
    renderAll(true);
    $c("ex-rooms").querySelector(`[data-room="${i}"]`)?.scrollIntoView({ block: "nearest", inline: "center" });
  }
  function toggleFav(e) {
    // Las favoritas se guardan en el registro del cliente: sin cliente, primero el registro.
    if (!lead) { closeEx(); needClient(); return; }
    const room = curRoom(), opt = curOpt();
    favs[ex.typId] ??= {};
    const removing = favs[ex.typId][room.id] === opt.key;
    if (removing) delete favs[ex.typId][room.id];
    else favs[ex.typId][room.id] = opt.key;
    persist();
    if (removing) track("favorita-quitada", { typId: ex.typId, roomId: room.id });
    else track("favorita", { typId: ex.typId, roomId: room.id, paleta: Clients.paletteOfFav(ex.typId, room.id, opt.key) });
    renderAll(false);
    renderHeader();
    e?.currentTarget?.focus?.();
  }
  function toggleTip(id, btn) {
    if (needClient()) return;
    if (tips[id]) delete tips[id]; else tips[id] = true;
    persist();
    track(tips[id] ? "tipologia-interes" : "tipologia-quitada", { typId: id });
    btn?.setAttribute("aria-pressed", String(!!tips[id]));
    renderHeader();
  }

  let boundOnce = false;
  function bind() {
    $c("cl-cards").addEventListener("click", (e) => {
      const tip = e.target.closest("[data-cl-tip]");
      if (tip) { toggleTip(tip.dataset.clTip, tip); return; }
      const b = e.target.closest("[data-cl-open]");
      if (b) open(b.dataset.clOpen, b);
    });
    document.querySelectorAll("[data-cl-scroll]").forEach((b) =>
      b.addEventListener("click", (e) => {
        const target = $c(b.dataset.clScroll);
        if (!target) return;
        e.preventDefault();
        const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        target.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
      })
    );

    // Registro
    $c("reg-form").addEventListener("submit", submitReg);
    $c("reg-dni").addEventListener("input", onDniInput);
    $c("reg-go").addEventListener("click", finishReg);
    $c("reg-copy").addEventListener("click", () => { $c("reg-link").select(); copyText($c("reg-link").value, "Enlace copiado"); });
    $c("reg-skip").addEventListener("click", () => {
      if (reg.mode === "cliente") skipped = true;
      reg.pendingOpen = null;
      reg.onDone = null;
      closeReg();
    });
    $c("reg").addEventListener("cancel", (e) => {
      // Con registro obligatorio, el cliente no puede cerrarlo con Esc
      if (reg.mode === "cliente" && PROJECT.registro?.obligatorio !== false) e.preventDefault();
      else setTimeout(closeReg, 0);
    });
    $c("cl-test-reg").addEventListener("click", () => openReg("agente"));
    $c("reg-open").addEventListener("click", () => { if (lead) openAs(lead); });
    $c("cl-reset").addEventListener("click", () => {
      activate(null);
      ownerToken = null;
      if (parseHash().token) history.replaceState(null, "", "#cliente");
      skipped = false;
      renderHeader();
      renderCards(true);
      toast("Dejaste de ver la página como ese cliente. Sigue guardado en Clientes.");
    });

    // Mis favoritas
    $c("cl-favs").addEventListener("click", openFavs);
    $c("fv-close").addEventListener("click", closeFavs);
    $c("fv").addEventListener("cancel", () => setTimeout(closeFavs, 0));
    $c("fv").addEventListener("click", (e) => { if (e.target === $c("fv")) closeFavs(); });
    $c("fv-body").addEventListener("click", (e) => {
      const go = e.target.closest("[data-fv-go]");
      if (go) { const [t, r] = go.dataset.fvGo.split(":"); goTo(t, r); return; }
      const tip = e.target.closest("[data-fv-tip]");
      if (tip) {
        toggleTip(tip.dataset.fvTip, null);
        renderFavs();
        renderCards(true);
        return;
      }
      if (e.target.closest("#fv-copy")) { $c("fv-link").select(); copyText($c("fv-link").value, "Enlace copiado"); }
    });

    // Explorador
    const d = dlg();
    $c("ex-close").addEventListener("click", closeEx);
    $c("ex-cinema").addEventListener("click", () => {
      const on = d.classList.toggle("ex--cinema");
      $c("ex-cinema").setAttribute("aria-pressed", String(on));
    });
    $c("ex-prev").addEventListener("click", () => step(-1));
    $c("ex-next").addEventListener("click", () => step(1));
    $c("ex-fav").addEventListener("click", toggleFav);
    $c("ex-heart").addEventListener("click", toggleFav);
    $c("ex-copy").addEventListener("click", () => {
      const text = shareText();
      if (text) copyText(text, "Copiado. Ya puedes pegarlo en un mensaje a tu asesor.");
    });
    $c("ex-rooms").addEventListener("click", (e) => {
      const b = e.target.closest("[data-room]");
      if (b) setRoom(+b.dataset.room);
    });
    $c("ex-sel").addEventListener("click", (e) => {
      const b = e.target.closest("[data-room]");
      if (b) setRoom(+b.dataset.room);
    });
    $c("ex-strip").addEventListener("click", (e) => {
      const b = e.target.closest("[data-opt]");
      if (!b) return;
      ex.o = +b.dataset.opt;
      renderAll(true);
      $c("ex-strip").querySelector(`[data-opt="${ex.o}"]`)?.focus();
    });
    d.addEventListener("keydown", (e) => {
      if (e.target.closest("input, textarea, select")) return;
      if (e.key === "ArrowRight") { e.preventDefault(); step(1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); }
    });
    // Deslizar la imagen en el celular
    let x0 = null;
    const fig = $c("ex-figure");
    fig.addEventListener("pointerdown", (e) => { x0 = e.clientX; });
    fig.addEventListener("pointerup", (e) => {
      if (x0 !== null && Math.abs(e.clientX - x0) > 50) step(e.clientX < x0 ? 1 : -1);
      x0 = null;
    });
    fig.addEventListener("pointercancel", () => { x0 = null; });
    // La limpieza no depende solo del evento "close": cada forma de cerrar la ejecuta.
    d.addEventListener("close", afterClose);
    d.addEventListener("cancel", () => setTimeout(afterClose, 0)); // tecla Esc
    d.addEventListener("click", (e) => { if (e.target === d) closeEx(); });
    boundOnce = true;
  }

  // Prepara la página (textos y eventos) aunque todavía no se muestre:
  // el panel del agente abre el registro sin pasar por la versión del cliente.
  let ready = false;
  function ensureReady() {
    if (ready) return;
    ready = true;
    renderStatic();
    bind();
  }

  let firstShow = true;
  let visitTracked = false;
  function show() {
    ensureReady();
    $c("client").hidden = false;
    document.body.classList.add("is-client");
    // Enlace único (#cliente-c-<código>): entra como ese cliente y carga sus favoritas
    const route = parseHash();
    if (route.token && ownerToken !== route.token) {
      const rec = Clients.byToken(route.token);
      if (!rec) {
        toast("No encontramos este enlace en este dispositivo. En esta versión de prueba solo funciona donde se creó.");
        location.hash = "cliente"; // vuelve a ejecutar show() sin el código
        return;
      }
      activate(rec);
      ownerToken = route.token;
      if (!isAgent()) { Clients.event(rec, "visita"); visitTracked = true; }
      cardsSig = "";
      toast(`Hola, ${rec.nombre}. Cargamos tus favoritas.`);
    }

    const first = firstShow;
    firstShow = false;
    renderCards(first);
    renderHeader();
    if (first) window.scrollTo(0, 0);
    if (first && lead && !isAgent() && !visitTracked) { Clients.event(lead, "visita"); visitTracked = true; }

    if (first && !canBrowse()) {
      // Primera visita: primero el registro y después lo que quería abrir
      reg.pendingOpen = route.typ;
      openReg("cliente");
      return;
    }
    if (route.typ) open(route.typ);
  }
  function hide() {
    if (!ready) return;
    if (dlg().open) dlg().close();
    if ($c("reg").open) $c("reg").close();
    if ($c("fv").open) $c("fv").close();
    afterClose();
    $c("client").hidden = true;
    document.body.classList.remove("is-client", "cl-lock");
  }

  // Desde el panel del agente
  // Si recibe un DNI, abre el formulario con los datos de ese cliente para completarlos o corregirlos.
  function registerClient(onDone, dni) {
    openReg("agente", onDone);
    if (dni) {
      $c("reg-dni").value = dni;
      onDniInput();
    }
  }
  // Abre la vista del cliente en una pestaña nueva, con el enlace del propietario. Si el
  // navegador bloquea la pestaña, la abre en esta misma. Devuelve true si se abrió la nueva.
  function openAs(rec) {
    if (window.open(Clients.linkFor(rec), "_blank")) return true;
    const hash = "cliente-c-" + rec.token;
    if (location.hash.slice(1) === hash) gate();
    else location.hash = hash;
    return false;
  }

  // Si cambia lo publicado mientras se mira la página, se actualizan las tarjetas
  // (la ventana abierta conserva lo que mostraba al abrirse).
  PubStore.onChange(() => { if (ready && !$c("client").hidden) renderCards(); });

  return { show, hide, registerClient, openAs };
})();
