// Datos de ejemplo del proyecto Magna (tríptico julio 2025).
// Las áreas totales vienen del tríptico; las medidas por ambiente son
// estimaciones tomadas sobre la imagen del plano (±10 a 15 cm).

const PROJECT = {
  id: "magna",
  name: "Magna",
  address: "Av. Tacna 650, San Miguel",
  agent: "[NOMBRE DEL ASESOR]",
  agency: "Dkasa",
  // Dirección pública del portal: se usa para armar el enlace personal del cliente.
  publicUrl: "https://claude.ai/artifact/HYajau7P8WwBYkfXZfRwHJ",
  // Si es true, el cliente debe dejar sus datos al entrar. Con false puede "solo mirar".
  registro: { obligatorio: true },
  // Datos públicos del proyecto, tomados de la ficha de Magna en dkasa.com.pe.
  // Precios y disponibilidad cambian: confirmar con la sala de ventas.
  info: {
    status: "En construcción",
    floors: 11,
    bedrooms: "1 a 3",
    fromArea: 35.1,
    fromPrice: 251500,
    hours: "Lunes a domingo, de 10 a. m. a 6 p. m.",
    financing: "Interbank",
    amenities: ["Lobby", "Bici parking", "SUM", "Zona de parrilla"],
  },
};

// crop: recorte [x, y, ancho, alto] de la planta dentro de la imagen original.
// kind: tipo de ambiente visualizable (define los usos disponibles).
// Los ambientes sin kind solo se listan en la pantalla de planos.
const TYPOLOGIES = [
  {
    id: "flat-1d",
    name: "Flat 1 dormitorio",
    area: 35.1,
    bedrooms: 1,
    bathrooms: 1,
    plans: [{ label: "Planta única", img: "assets/planos/flat-1d.jpg", crop: [280, 318, 207, 287] }],
    rooms: [
      { id: "social", name: "Sala-comedor", kind: "social", w: 2.6, l: 4.6, area: 12 },
      { id: "cocina", name: "Cocina y lavandería", kind: "cocina", w: 4.5, l: 1.5, area: 6.6 },
      { id: "dorm1", name: "Dormitorio", kind: "principal", w: 2.1, l: 3.4, area: 7.2 },
      { id: "bano1", name: "Baño", kind: "bano", w: 2.2, l: 1.2, area: 2.6 },
      { id: "closet", name: "Closet", w: 2.2, l: 0.65, area: 1.4 },
    ],
  },
  {
    id: "flat-3d",
    name: "Flat 3 dormitorios",
    area: 67.47,
    bedrooms: 3,
    bathrooms: 2,
    plans: [{ label: "Planta única", img: "assets/planos/flat-3d.jpg", crop: [157, 231, 276, 244] }],
    rooms: [
      { id: "social", name: "Sala-comedor", kind: "social", w: 3.4, l: 5.7, area: 19 },
      { id: "cocina", name: "Cocina y lavandería", kind: "cocina", w: 4.4, l: 1.9, area: 8 },
      { id: "dorm1", name: "Dormitorio principal", kind: "principal", w: 2.7, l: 3.0, area: 8 },
      { id: "dorm2", name: "Dormitorio 2", kind: "secundario", w: 1.95, l: 3.2, area: 6.3 },
      { id: "dorm3", name: "Dormitorio 3", kind: "secundario", w: 2.2, l: 3.2, area: 7 },
      { id: "bano1", name: "Baño principal", kind: "bano", w: 2.25, l: 1.2, area: 2.7 },
      { id: "bano2", name: "Baño 2", kind: "bano", w: 2.2, l: 1.2, area: 2.6 },
      { id: "balcon", name: "Balcón", kind: "terraza", w: 1.2, l: 1.6, area: 1.9 },
      { id: "escritorio", name: "Rincón de escritorio", w: 1.2, l: 1.6, area: 1.9 },
      { id: "walkin", name: "Walk-in closet", w: 0.9, l: 1.4, area: 1.3 },
      { id: "pasillo", name: "Pasillo", w: 2.3, l: 0.9, area: 2.1 },
    ],
  },
  {
    id: "duplex",
    name: "Dúplex",
    area: 129.28,
    areaNote: "97.14 m² techados + 32.14 m² libres (deducido del plano)",
    bedrooms: 3,
    bathrooms: 4,
    plans: [
      { label: "Primer nivel", img: "assets/planos/duplex-n1.jpg", crop: [180, 295, 319, 281] },
      { label: "Segundo nivel", img: "assets/planos/duplex-n2.jpg", crop: [170, 268, 324, 284] },
    ],
    rooms: [
      { id: "social", name: "Sala-comedor", kind: "social", level: 1, w: 2.9, l: 5.1, area: 14.7 },
      { id: "cocina", name: "Cocina", kind: "cocina", level: 1, w: 4.9, l: 1.6, area: 7.8 },
      { id: "dorm1", name: "Dormitorio principal", kind: "principal", level: 1, w: 2.3, l: 2.85, area: 6.6 },
      { id: "dorm2", name: "Dormitorio 2", kind: "secundario", level: 1, w: 2.1, l: 2.7, area: 5.8 },
      { id: "estudio", name: "Estudio o dormitorio 3", kind: "secundario", defaultUse: "escritorio", level: 1, w: 1.9, l: 2.5, area: 4.8 },
      { id: "bano1", name: "Baño principal", kind: "bano", level: 1, w: 2.2, l: 1.3, area: 2.9 },
      { id: "bano2", name: "Baño 2", kind: "bano", level: 1, w: 1.4, l: 2.6, area: 3.6 },
      { id: "estar", name: "Sala de estar", kind: "estar", level: 2, w: 2.7, l: 2.6, area: 7.1 },
      { id: "dorm4", name: "Dormitorio segundo nivel", kind: "secundario", level: 2, w: 2.4, l: 3.0, area: 7.1 },
      { id: "terraza", name: "Terraza", kind: "terraza", level: 2, w: 8.7, l: 1.5, area: 13 },
      { id: "bano3", name: "Baño segundo nivel", kind: "bano", level: 2, w: 2.2, l: 1.25, area: 2.8 },
      { id: "balcon", name: "Balcón", level: 1, w: 1.1, l: 1.0, area: 1.1 },
      { id: "escalera", name: "Escalera", level: 1, w: 1.5, l: 1.75, area: 2.6 },
      { id: "medio-bano", name: "Medio baño", level: 2, w: 1.35, l: 1.35, area: 1.8 },
      { id: "jardinera", name: "Jardinera", level: 2, w: 8.2, l: 1.15, area: 9.5 },
      { id: "patio", name: "Patio-lavandería", level: 2, w: 4.4, l: 1.55, area: 6.8 },
    ],
  },
];

// Usos posibles según el tipo de ambiente. El primero es el estándar.
// scene: ilustración que se dibuja (ver illustrations.js).
const USES = {
  social: [
    { id: "sala", name: "Sala", desc: "Sofá, mesa de centro y lámpara", scene: "sala" },
    { id: "familiar", name: "Sala familiar", desc: "Seccional amplio y zona de juegos", scene: "familiar" },
    { id: "comedor", name: "Comedor", desc: "Mesa para seis", scene: "comedor" },
  ],
  estar: [
    { id: "familiar", name: "Sala familiar", desc: "Seccional amplio y zona de juegos", scene: "familiar" },
    { id: "sala", name: "Sala de lectura", desc: "Sofá, mesa de centro y lámpara", scene: "sala" },
    { id: "escritorio", name: "Escritorio", desc: "Para trabajar desde casa", scene: "escritorio" },
  ],
  principal: [
    { id: "queen", name: "Cama queen", desc: "1.60 m de ancho", scene: "queen" },
    { id: "king", name: "Cama king", desc: "2.00 m de ancho", scene: "king" },
    { id: "dos-camas", name: "Dos camas", desc: "Dos camas de plaza y media", scene: "ninos" },
  ],
  secundario: [
    { id: "simple", name: "Dormitorio", desc: "Una cama y velador", scene: "simple" },
    { id: "ninos", name: "Cuarto de los hijos", desc: "Dos camas y zona de juego", scene: "ninos" },
    { id: "bebe", name: "Cuarto del bebé", desc: "Cuna, cambiador y mecedora", scene: "bebe" },
    { id: "escritorio", name: "Escritorio", desc: "Para trabajar desde casa", scene: "escritorio" },
  ],
  cocina: [{ id: "cocina", name: "Cocina", desc: "Con barra", scene: "cocina" }],
  bano: [{ id: "bano", name: "Baño", desc: "", scene: "bano" }],
  terraza: [{ id: "terraza", name: "Terraza", desc: "", scene: "terraza" }],
};

// Paletas de color. La primera es la estándar con la que se muestra todo al inicio.
const PALETTES = [
  {
    id: "estandar",
    name: "Estándar",
    desc: "Blanco, gris y madera clara",
    p: { wall: "#F3F1EC", floor: "#D6C3A1", main: "#C9CCCB", accent: "#7E8683", wood: "#C4A77D", textile: "#E3DED3", soft: "#FFFFFF" },
  },
  {
    id: "magna",
    name: "Magna",
    desc: "Los colores del proyecto",
    p: { wall: "#EEF5F1", floor: "#C4925F", main: "#00888B", accent: "#F09E1F", wood: "#97683E", textile: "#CBE4D4", soft: "#FFFFFF" },
  },
  {
    id: "dkasa",
    name: "Dkasa",
    desc: "Carmín, gris carbón y blanco",
    p: { wall: "#F4F8FB", floor: "#CDB89A", main: "#C10230", accent: "#424041", wood: "#8A6A48", textile: "#F1D3D9", soft: "#FFFFFF" },
  },
  {
    id: "calida",
    name: "Cálida",
    desc: "Beige, terracota y madera",
    p: { wall: "#F3E7D6", floor: "#B98A5E", main: "#C7745A", accent: "#D9A441", wood: "#8A5A36", textile: "#E9CDA9", soft: "#FFF8EC" },
  },
  {
    id: "fresca",
    name: "Fresca",
    desc: "Azules suaves y verde salvia",
    p: { wall: "#EDF2F4", floor: "#DCCBAE", main: "#7C9CB4", accent: "#86A58C", wood: "#CDB48C", textile: "#D5E2E6", soft: "#FFFFFF" },
  },
  {
    id: "suave",
    name: "Suave",
    desc: "Pasteles: menta, rosa y crema",
    p: { wall: "#FBF4F1", floor: "#E6D5BF", main: "#BFDCD3", accent: "#F2B5B0", wood: "#DDBF9A", textile: "#F7E8D9", soft: "#FFFFFF" },
  },
  {
    id: "contraste",
    name: "Contraste",
    desc: "Oscura y sobria con acento dorado",
    p: { wall: "#41474C", floor: "#5E5852", main: "#1F2326", accent: "#E0A526", wood: "#2E2A27", textile: "#8A8F94", soft: "#D9DCDE" },
  },
];

