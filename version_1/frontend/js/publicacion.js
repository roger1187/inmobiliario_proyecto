// Almacén de lo publicado: la versión que verá el cliente.
//
// Hay una versión publicada por tipología. Si la página corre en claude.ai con
// la capacidad `db`, se guarda en la base compartida del artefacto (la leen
// todas las personas con acceso y sigue ahí entre sesiones). Si no hay `db`,
// por ejemplo al abrir la página en local, se guarda solo en este navegador.
//
// Lo guardado es un registro autosuficiente (escena, colores y textos de cada
// opción publicada), así la pantalla del cliente no necesita nada del borrador.
// Cambiar de almacén más adelante solo toca este archivo.

const PubStore = (() => {
  const LOCAL_KEY = "portal-" + PROJECT.id + "-v2-publicado";
  const cache = {}; // { [typId]: registro publicado }
  const listeners = [];
  const info = { mode: "local", canWrite: true, loading: true, error: false };
  let db = null;

  const emit = () => listeners.forEach((f) => f());
  const clear = () => Object.keys(cache).forEach((k) => delete cache[k]);
  const withTimeout = (p, ms) =>
    Promise.race([p, new Promise((_, reject) => setTimeout(() => reject(new Error("timeout")), ms))]);

  function readLocal() {
    try {
      return JSON.parse(localStorage.getItem(LOCAL_KEY)) || {};
    } catch {
      return {};
    }
  }
  function writeLocal() {
    try {
      localStorage.setItem(LOCAL_KEY, JSON.stringify(cache));
    } catch {}
  }

  async function init(typIds) {
    info.loading = true;
    info.mode = "local";
    info.error = false;
    db = null;
    clear();
    Object.assign(cache, readLocal());
    emit();

    try {
      if (window.claude?.use) {
        db = await withTimeout(window.claude.use("db"), 10000);
        if (db) {
          const user = await withTimeout(window.claude.use("user"), 10000).catch(() => null);
          const canEdit = user ? await user.canEdit().catch(() => null) : null;
          info.mode = "db";
          info.canWrite = canEdit !== false; // si no lo sabe, deja intentar: lo decide la escritura
          clear();
          typIds.forEach((id) =>
            db.doc("published/" + id).onSnapshot(
              (snap) => {
                if (snap.exists) cache[id] = snap.data();
                else delete cache[id];
                info.error = false;
                emit();
              },
              () => {
                info.error = true;
                emit();
              }
            )
          );
        }
      }
    } catch {
      db = null;
      info.mode = "local";
      clear();
      Object.assign(cache, readLocal());
    }
    info.loading = false;
    emit();
  }

  async function write(typId, record) {
    if (info.mode === "db") {
      try {
        await db.doc("published/" + typId).set(record);
      } catch (e) {
        throw new Error(
          e?.code === "invalid_argument"
            ? "Tu cuenta no tiene permiso para publicar. Pide al dueño del artefacto acceso de Editor."
            : "No se pudo publicar. Inténtalo de nuevo en unos segundos."
        );
      }
      cache[typId] = record;
    } else {
      cache[typId] = record;
      writeLocal();
    }
    emit();
  }

  return {
    info,
    init,
    write,
    get: (typId) => cache[typId] || null,
    onChange: (fn) => listeners.push(fn),
  };
})();
