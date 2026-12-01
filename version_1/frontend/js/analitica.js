// Cálculo de las métricas de clientes (sin pantalla): ingresos, línea de tiempo, embudo, perfil.
//
// Trabaja sobre los registros de `Clients` (clientes.js). Un «ingreso» es un evento
// `visita` de la actividad del cliente: la vez que abrió su enlace o entró a la plataforma.
// Los datos de perfil sin completar cuentan como «Sin dato», para que se vea qué tan completo
// está el registro.

const Analytics = (() => {
  const DAY_MS = 86400000;
  const HOUR_MS = 3600000;
  const WEEKDAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
  const HOUR_BLOCK = 3;
  const HOUR_BLOCKS = Array.from({ length: 24 / HOUR_BLOCK }, (_, i) => `${i * HOUR_BLOCK}-${(i + 1) * HOUR_BLOCK} h`);
  const VISIT_BUCKETS = [["0", 0, 0], ["1", 1, 1], ["2", 2, 2], ["3", 3, 3], ["4 o más", 4, Infinity]];
  const NONE = "__none"; // valor de un filtro para «Sin dato»

  // --- Fechas ---

  const dayKey = (d) => {
    const x = new Date(d);
    return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
  };
  const dayLabel = (key) => new Date(key + "T12:00:00").toLocaleDateString("es-PE", { day: "numeric", month: "short" });
  /** Las últimas `count` fechas (la última es hoy), como «AAAA-MM-DD». */
  const lastDays = (count) => Array.from({ length: count }, (_, i) => dayKey(Date.now() - (count - 1 - i) * DAY_MS));

  // --- Datos de un cliente ---

  const visitTimes = (rec) => (rec.actividad || []).filter((e) => e.tipo === "visita").map((e) => e.t).sort();
  const visitCount = (rec) => visitTimes(rec).length;
  const firstVisit = (rec) => visitTimes(rec)[0] || null;
  const lastVisit = (rec) => visitTimes(rec).at(-1) || null;
  const savedFavorites = (rec) => Object.values(rec.favoritas || {}).reduce((n, rooms) => n + Object.keys(rooms).length, 0);
  const viewedTypology = (rec) => (rec.actividad || []).some((e) => e.tipo === "tipologia-vista");
  const typologiesOfInterest = (rec) => TYPOLOGIES.map((t) => t.id).filter((id) => rec.tipologias?.[id] || Object.keys(rec.favoritas?.[id] || {}).length);
  const hasProfile = (rec) => PROFILE_FIELDS.every((k) => rec[k]);

  // --- Línea de tiempo ---

  /**
   * Por día: clientes nuevos, ingresos y clientes distintos que entraron.
   * @returns {{keys: string[], labels: string[], registros: number[], ingresos: number[], activos: number[]}}
   */
  function timeline(clients, days) {
    const keys = lastDays(days);
    const index = new Map(keys.map((k, i) => [k, i]));
    const registros = keys.map(() => 0);
    const ingresos = keys.map(() => 0);
    const activeSets = keys.map(() => new Set());
    clients.forEach((c) => {
      const born = index.get(dayKey(c.creado));
      if (born !== undefined) registros[born] += 1;
      visitTimes(c).forEach((t) => {
        const i = index.get(dayKey(t));
        if (i === undefined) return;
        ingresos[i] += 1;
        activeSets[i].add(c.id);
      });
    });
    return { keys, labels: keys.map(dayLabel), registros, ingresos, activos: activeSets.map((s) => s.size) };
  }

  // --- Indicadores ---

  /** Indicadores del periodo (últimos `days` días). */
  function summary(clients, days) {
    const since = Date.now() - days * DAY_MS;
    const inPeriod = (iso) => new Date(iso).getTime() >= since;
    const visitsInPeriod = clients.map((c) => visitTimes(c).filter(inPeriod).length);
    const opened = clients.filter((c) => visitCount(c) > 0).length;
    return {
      total: clients.length,
      nuevos: clients.filter((c) => inPeriod(c.creado)).length,
      activos: visitsInPeriod.filter((n) => n > 0).length,
      ingresos: visitsInPeriod.reduce((a, b) => a + b, 0),
      activacion: clients.length ? Math.round((opened / clients.length) * 100) : 0,
      conFavoritas: clients.filter((c) => savedFavorites(c) > 0).length,
      perfilCompleto: clients.length ? Math.round((clients.filter(hasProfile).length / clients.length) * 100) : 0,
    };
  }

  /** Embudo: cuántos clientes llegan a cada paso. */
  function funnel(clients) {
    const steps = [
      ["Se registraron", () => true],
      ["Abrieron su enlace", (c) => visitCount(c) > 0],
      ["Recorrieron una tipología", viewedTypology],
      ["Marcaron interés en una tipología", (c) => typologiesOfInterest(c).length > 0],
      ["Eligieron favoritas", (c) => savedFavorites(c) > 0],
    ];
    return steps.map(([label, test]) => ({ label, count: clients.filter(test).length }));
  }

  /** Mediana de horas entre el registro y el primer ingreso (null si nadie ingresó). */
  function hoursToFirstVisit(clients) {
    const hours = clients
      .map((c) => (firstVisit(c) ? (new Date(firstVisit(c)) - new Date(c.creado)) / HOUR_MS : null))
      .filter((h) => h !== null)
      .map((h) => Math.max(h, 0))
      .sort((a, b) => a - b);
    if (!hours.length) return null;
    const mid = Math.floor(hours.length / 2);
    return hours.length % 2 ? hours[mid] : (hours[mid - 1] + hours[mid]) / 2;
  }

  // --- Perfil ---

  /**
   * Reparto de los clientes según un dato del perfil, con «Sin dato» al final.
   * @returns {{value: string, label: string, count: number, muted?: boolean}[]}
   */
  function distribution(clients, field) {
    const count = new Map();
    clients.forEach((c) => count.set(c[field] || "", (count.get(c[field] || "") || 0) + 1));
    const known = field === "distrito"
      ? [...count.keys()].filter(Boolean).sort((a, b) => count.get(b) - count.get(a) || a.localeCompare(b, "es"))
      : CLIENT_OPTIONS[field].map((o) => o[0]);
    const rows = known.map((value) => ({ value, label: optionLabel(field, value), count: count.get(value) || 0 }));
    return [...rows, { value: "", label: NO_DATA, count: count.get("") || 0, muted: true }];
  }

  // --- Cuándo entran ---

  /** Ingresos por día de la semana (filas, lunes primero) y bloque de 3 horas (columnas). */
  function heatmap(clients) {
    const matrix = WEEKDAYS.map(() => HOUR_BLOCKS.map(() => 0));
    clients.forEach((c) => visitTimes(c).forEach((t) => {
      const d = new Date(t);
      matrix[(d.getDay() + 6) % 7][Math.floor(d.getHours() / HOUR_BLOCK)] += 1;
    }));
    return { rows: WEEKDAYS, cols: HOUR_BLOCKS.map((b) => b.replace(" h", "")), matrix };
  }

  /** Cuántos clientes entraron 0, 1, 2, 3 o 4 o más veces. */
  function visitHistogram(clients) {
    return VISIT_BUCKETS.map(([label, min, max]) => ({ label, count: clients.filter((c) => visitCount(c) >= min && visitCount(c) <= max).length }));
  }

  // --- Últimos movimientos ---

  /** Los eventos más recientes de todos los clientes: [{t, client, event}]. */
  function recentEvents(clients, limit) {
    return clients
      .flatMap((c) => (c.actividad || []).filter((e) => e.tipo !== "reingreso-intento").map((e) => ({ t: e.t, client: c, event: e })))
      .sort((a, b) => b.t.localeCompare(a.t))
      .slice(0, limit);
  }

  // --- Filtros del detalle ---

  const matchesField = (rec, field, wanted) => !wanted || (wanted === NONE ? !rec[field] : rec[field] === wanted);

  /**
   * Clientes que cumplen los filtros del detalle.
   * @param {object[]} clients
   * @param {{q: string, genero: string, edad: string, distrito: string, familia: string, ingresos: string, tipologia: string, desde: string, hasta: string}} f
   */
  function filter(clients, f) {
    const q = f.q.trim().toLowerCase();
    return clients.filter((c) => {
      if (q && ![c.dni, c.nombre, c.apellido, c.email, c.celular].join(" ").toLowerCase().includes(q)) return false;
      if (!["genero", "edad", "distrito", "familia"].every((k) => matchesField(c, k, f[k]))) return false;
      if (f.ingresos) {
        const [, min, max] = VISIT_BUCKETS.find(([label]) => label === f.ingresos);
        if (visitCount(c) < min || visitCount(c) > max) return false;
      }
      if (f.tipologia && !typologiesOfInterest(c).includes(f.tipologia)) return false;
      if (f.desde && dayKey(c.creado) < f.desde) return false;
      if (f.hasta && dayKey(c.creado) > f.hasta) return false;
      return true;
    });
  }

  return {
    NONE, VISIT_BUCKETS,
    dayKey, dayLabel, visitTimes, visitCount, firstVisit, lastVisit, savedFavorites, typologiesOfInterest,
    timeline, summary, funnel, hoursToFirstVisit, distribution, heatmap, visitHistogram, recentEvents, filter,
  };
})();
