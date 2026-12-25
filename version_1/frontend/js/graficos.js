// Gráficos del análisis de clientes, dibujados con SVG y HTML propios (sin librerías).
//
// Todos devuelven un texto HTML listo para asignar a `innerHTML`. Los colores salen de las
// variables de la marca (--brand, --brand-dark), así que cambian con la empresa. Cada gráfico
// lleva un resumen para lectores de pantalla y, al pasar el cursor, muestra el valor exacto.

const Charts = (() => {
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const W = 640;
  const H = 230;
  const PAD = { l: 38, r: 14, t: 14, b: 30 };
  const MAX_LABELS = 7;
  const FUNNEL_MAIN_STEPS = 3; // los primeros pasos van en carmín; los siguientes, en rosa
  const n0 = (n) => Number(n).toLocaleString("es-PE");

  /** Máximo "redondo" para el eje vertical (1, 2, 5, 10, 20, 50…). */
  function niceMax(max) {
    if (max <= 4) return Math.max(max, 1);
    const pow = 10 ** Math.floor(Math.log10(max));
    const step = [1, 2, 5, 10].find((m) => m * pow >= max);
    return step * pow;
  }

  /** Índices de las etiquetas del eje horizontal que se muestran (para que no se amontonen). */
  function labelIndexes(count) {
    if (count <= MAX_LABELS) return new Set(Array.from({ length: count }, (_, i) => i));
    const step = (count - 1) / (MAX_LABELS - 1);
    return new Set(Array.from({ length: MAX_LABELS }, (_, i) => Math.round(i * step)));
  }

  function yAxis(top, plotH) {
    return [0, 0.5, 1].map((f) => {
      const y = PAD.t + plotH - f * plotH;
      return `<line class="ch-grid" x1="${PAD.l}" x2="${W - PAD.r}" y1="${y}" y2="${y}"/><text class="ch-tick" x="${PAD.l - 6}" y="${y + 4}" text-anchor="end">${n0(Math.round(top * f * 10) / 10)}</text>`;
    }).join("");
  }

  const wrap = (label, body) => `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}" preserveAspectRatio="xMidYMid meet">${body}</svg>`;

  /** Curva suave entre puntos: tangentes horizontales, así nunca se pasa de los valores ni baja de cero. */
  function smoothPath(points) {
    return points.map(([px, py], i) => {
      if (!i) return `M${px},${py}`;
      const [qx, qy] = points[i - 1];
      const mid = (qx + px) / 2;
      return `C${mid},${qy} ${mid},${py} ${px},${py}`;
    }).join(" ");
  }

  /**
   * Líneas en el tiempo.
   * @param {{labels: string[], titles: string[], series: {name: string, values: number[]}[], summary: string}} o
   */
  function line({ labels, titles, series, summary }) {
    const top = niceMax(Math.max(1, ...series.flatMap((s) => s.values)));
    const plotW = W - PAD.l - PAD.r;
    const plotH = H - PAD.t - PAD.b;
    const x = (i) => PAD.l + (labels.length < 2 ? plotW / 2 : (i / (labels.length - 1)) * plotW);
    const y = (v) => PAD.t + plotH - (v / top) * plotH;
    const shown = labelIndexes(labels.length);
    const ticks = labels.map((l, i) => (shown.has(i) ? `<text class="ch-tick" x="${x(i)}" y="${H - 8}" text-anchor="middle">${esc(l)}</text>` : "")).join("");
    const lines = series.map((s, k) => {
      const curve = smoothPath(s.values.map((v, i) => [x(i), y(v)]));
      const dots = s.values.map((v, i) => (v ? `<circle class="ch-dot ch-s${k}" cx="${x(i)}" cy="${y(v)}" r="3.5"><title>${esc(titles[i])}: ${n0(v)} ${esc(s.name.toLowerCase())}</title></circle>` : "")).join("");
      const base = PAD.t + plotH;
      const area = k === series.length - 1 && s.values.length > 1 ? `<path class="ch-area ch-s${k}" d="M${x(0)},${base} L${curve.slice(1)} L${x(s.values.length - 1)},${base} Z"/>` : "";
      return `${area}<path class="ch-line ch-s${k}" d="${curve}"/>${dots}`;
    }).join("");
    const legend = series.map((s, k) => `<li><i class="ch-key ch-s${k}"></i>${esc(s.name)}</li>`).join("");
    return `<ul class="ch-legend">${legend}</ul>${wrap(summary, yAxis(top, plotH) + ticks + lines)}`;
  }

  /**
   * Columnas (una barra por categoría).
   * @param {{labels: string[], values: number[], titles?: string[], unit: string, summary: string}} o
   */
  function columns({ labels, values, titles, unit, summary }) {
    const top = niceMax(Math.max(1, ...values));
    const plotW = W - PAD.l - PAD.r;
    const plotH = H - PAD.t - PAD.b;
    const slot = plotW / Math.max(labels.length, 1);
    const bar = Math.min(54, slot * 0.7);
    const shown = labelIndexes(labels.length);
    const bars = values.map((v, i) => {
      const h = (v / top) * plotH;
      const cx = PAD.l + slot * i + slot / 2;
      const value = labels.length <= 12 && v ? `<text class="ch-val" x="${cx}" y="${PAD.t + plotH - h - 5}" text-anchor="middle">${n0(v)}</text>` : "";
      return `<rect class="ch-bar" x="${cx - bar / 2}" y="${PAD.t + plotH - h}" width="${bar}" height="${Math.max(h, v ? 1 : 0)}" rx="3"><title>${esc((titles || labels)[i])}: ${n0(v)} ${esc(unit)}</title></rect>${value}`;
    }).join("");
    const ticks = labels.map((l, i) => (shown.has(i) ? `<text class="ch-tick" x="${PAD.l + slot * i + slot / 2}" y="${H - 8}" text-anchor="middle">${esc(l)}</text>` : "")).join("");
    return wrap(summary, yAxis(top, plotH) + bars + ticks);
  }

  /**
   * Mapa de calor: filas × columnas, más oscuro cuanto mayor el valor.
   * @param {{rows: string[], cols: string[], matrix: number[][], unit: string, summary: string}} o
   */
  function heatmap({ rows, cols, matrix, unit, summary }) {
    const max = Math.max(1, ...matrix.flat());
    const left = 44;
    const top = 8;
    const cw = (W - left - PAD.r) / cols.length;
    const ch = (H - top - 30) / rows.length;
    const cells = matrix.map((row, r) => row.map((v, c) => `<rect class="ch-cell" x="${left + c * cw + 1}" y="${top + r * ch + 1}" width="${cw - 2}" height="${ch - 2}" rx="4" style="fill-opacity:${v ? (0.15 + 0.85 * (v / max)).toFixed(2) : 0.06}"><title>${esc(rows[r])}, ${esc(cols[c])}: ${n0(v)} ${esc(unit)}</title></rect>`).join("")).join("");
    const rowTicks = rows.map((l, r) => `<text class="ch-tick" x="${left - 6}" y="${top + r * ch + ch / 2 + 4}" text-anchor="end">${esc(l)}</text>`).join("");
    const colTicks = cols.map((l, c) => `<text class="ch-tick" x="${left + c * cw + cw / 2}" y="${H - 10}" text-anchor="middle">${esc(l)}</text>`).join("");
    return wrap(summary, cells + rowTicks + colTicks);
  }

  /** Barras horizontales (HTML) para categorías: [{label, value}]. */
  function hbars(items, empty = "Todavía no hay datos.") {
    if (!items.some((i) => i.value)) return `<p class="cli-hint">${esc(empty)}</p>`;
    const max = Math.max(...items.map((i) => i.value), 1);
    return `<ul class="bars">${items.map((i) => `<li class="${i.muted ? "muted" : ""}"><span>${esc(i.label)}</span><div class="bar"><i style="width:${Math.round((i.value / max) * 100)}%"></i></div><b>${n0(i.value)}</b></li>`).join("")}</ul>`;
  }

  /**
   * Embudo: cada paso es un trapecio que baja hasta el ancho del siguiente (silueta continua, de un
   * color que se aclara hacia abajo). A la derecha, el nombre del paso, qué parte del anterior se
   * queda y cuántos se pierden. El ancho usa raíz cuadrada para que un paso chico no desaparezca.
   * [{label, count}]
   */
  function funnel(steps) {
    const first = Math.max(steps[0]?.count || 0, 1);
    return `<div class="funnel-bars">${steps.map((s, i) => {
      const prev = i ? steps[i - 1].count : 0;
      const drop = i && prev ? `<small><b>${Math.round((s.count / prev) * 100)} %</b> pasa del paso anterior${prev > s.count ? ` · <b>se pierden ${n0(prev - s.count)}</b>` : ""}</small>` : "<small>Punto de partida</small>";
      return `<div class="fb-step"><div class="fb-row"><span>${esc(s.label)}</span><div class="fb-track"><div class="fb-fill${i > FUNNEL_MAIN_STEPS - 1 ? " alt" : ""}" style="width:${Math.max((s.count / first) * 100, s.count ? 2 : 0)}%"></div></div><b>${n0(s.count)}</b></div>${drop}</div>`;
    }).join("")}</div>`;
  }

  return { line, columns, heatmap, hbars, funnel };
})();
