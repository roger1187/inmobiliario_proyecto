// Asistente de opciones del agente (SIMULADO).
//
// generarOpcion(pedido) es el único punto que habrá que reemplazar cuando se
// conecte un LLM y una API de imágenes reales. La pantalla solo conoce este
// contrato, no cómo se resuelve por dentro.
//
//   pedido:   { prompt, numero, rooms: [{ id, name, kind }],
//               current: { [roomId]: { use, palette } } }
//   respuesta: { ok, name, rooms: { [roomId]: { use, palette } }, reply }
//
// Hoy "interpreta" el texto con palabras clave y reutiliza las ilustraciones
// de ejemplo. Con la API real, `rooms` pasaría a traer una imagen generada por
// ambiente en lugar de un uso y una paleta.

const PALETTE_WORDS = [
  [/dkasa|marca/i, "dkasa"],
  [/magna/i, "magna"],
  [/c[aá]lid|acogedor|terracota/i, "calida"],
  [/fresc|luminos|azul|salvia/i, "fresca"],
  [/oscur|sobri|contraste/i, "contraste"],
  [/pastel|suave|delicad|tierno/i, "suave"],
  [/neutr|est[aá]ndar|minimal|blanco/i, "estandar"],
];

function leerPedido(text) {
  const f = {
    bebe: /beb[eé]|reci[eé]n nacido|cuna/i.test(text),
    hijos: /hij[oa]s?|ni[ñn][oa]s?|herman|literas/i.test(text),
    familia: /familia|familiar/i.test(text),
    oficina: /escritorio|oficina|home ?office|teletrabaj|trabajar|estudiar/i.test(text),
    visitas: /visita|amigos|reunir|recibir|cena|anfitri/i.test(text),
    king: /\bking\b/i.test(text),
    queen: /\bqueen\b/i.test(text),
  };
  const palette = PALETTE_WORDS.find(([re]) => re.test(text))?.[1] ?? (f.bebe ? "suave" : null);
  return { f, palette };
}

// Uso que corresponde a un ambiente según lo pedido, o null si no aplica.
function usoPara(room, f, ctx) {
  const ok = (id) => (USES[room.kind]?.some((u) => u.id === id) ? id : null);
  const familia = f.familia || f.bebe || f.hijos;
  switch (room.kind) {
    case "secundario":
      if (f.bebe && !ctx.bebe) { ctx.bebe = true; return ok("bebe"); }
      if (f.oficina && !ctx.oficina) { ctx.oficina = true; return ok("escritorio"); }
      if (f.hijos) return ok("ninos");
      return null;
    case "principal":
      if (f.king) return ok("king");
      if (f.queen || familia) return ok("queen");
      return null;
    case "social":
      if (familia) return ok("familiar");
      if (f.visitas) return ok("comedor");
      return null;
    case "estar":
      if (familia) return ok("familiar");
      if (f.oficina && !ctx.oficina) { ctx.oficina = true; return ok("escritorio"); }
      if (f.visitas) return ok("sala");
      return null;
    default:
      return null;
  }
}

function nombreDeOpcion(f, palette) {
  const names = [];
  if (f.bebe) names.push("Familia con bebé");
  else if (f.hijos) names.push("Familia con hijos");
  else if (f.familia) names.push("Familia");
  if (f.oficina) names.push("Home office");
  if (f.visitas) names.push("Para recibir");
  if (!names.length && palette) names.push("Paleta " + PALETTES.find((p) => p.id === palette).name);
  return names.slice(0, 2).map((n, i) => (i ? n.toLowerCase() : n)).join(" y ");
}

function generarOpcion({ prompt, numero, rooms, current }) {
  const { f, palette } = leerPedido(prompt);
  const ctx = { bebe: false, oficina: false };
  const out = {};
  const cambios = [];

  for (const r of rooms) {
    const use = usoPara(r, f, ctx);
    const pal = palette ?? current[r.id]?.palette;
    if (use) {
      out[r.id] = { use, palette: pal };
      const nombre = USES[r.kind].find((u) => u.id === use).name;
      if (use !== current[r.id]?.use) cambios.push(`${r.name} → ${nombre}`);
    } else if (palette) {
      out[r.id] = { use: current[r.id]?.use, palette };
    }
  }

  const total = Object.keys(out).length;
  let result;
  if (!total) {
    result = {
      ok: false,
      reply: "No pude identificar qué cambiar. Menciona quién usará el ambiente (un bebé, hijos), un uso (escritorio, recibir visitas) o un estilo (cálido, fresco, pastel).",
    };
  } else {
    const name = nombreDeOpcion(f, palette);
    const notas = [];
    if (f.bebe && !ctx.bebe) {
      notas.push(rooms.some((r) => r.kind === "principal") && rooms.length === 1
        ? "El dormitorio principal queda con cama queen; para la cuna aplícalo a un dormitorio secundario."
        : "No hay un dormitorio secundario en lo que elegiste, así que no puse la cuna.");
    }
    const pName = palette ? PALETTES.find((p) => p.id === palette).name : null;
    const ambientes = `${total} ${total === 1 ? "ambiente" : "ambientes"}`;
    if (!cambios.length && !palette) {
      // El pedido coincide con lo que ya hay: no hay nada que cambiar ni crear.
      result = { ok: false, reply: "Eso ya está así en lo que elegiste, no hay nada que cambiar. Prueba con otro uso o con una paleta distinta." };
    } else if (!cambios.length) {
      // Solo pidió una paleta: ya existe como opción en cada ambiente, no se crea otra igual.
      result = {
        ok: true,
        paletteOnly: true,
        rooms: out,
        reply: `Esa paleta ya está entre las opciones de cada ambiente, así que no creé una nueva. La apliqué a ${ambientes}. Paleta ${pName}.`,
      };
    } else {
      result = {
        ok: true,
        name,
        rooms: out,
        reply:
          `Listo. Creé la Opción ${numero} «${name}» y la apliqué a ${ambientes}.` +
          ` Cambios de uso: ${cambios.join("; ")}.` +
          (pName ? ` Paleta ${pName}.` : "") +
          (notas.length ? " " + notas.join(" ") : ""),
      };
    }
  }

  // Latencia simulada de un LLM.
  return new Promise((resolve) => setTimeout(() => resolve(result), 900 + Math.random() * 600));
}
