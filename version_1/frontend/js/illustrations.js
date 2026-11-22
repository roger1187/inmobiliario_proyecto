// Ilustraciones de ejemplo (SVG). En el producto real se reemplazan
// por las imágenes realistas generadas con IA a partir del plano.
// sceneSvg(scene, palette, option) devuelve un SVG 800x500 (16:10).

function shade(hex, amt) {
  const n = parseInt(hex.slice(1), 16);
  const ch = (s) => Math.max(0, Math.min(255, ((n >> s) & 255) + amt));
  return "#" + ((1 << 24) | (ch(16) << 16) | (ch(8) << 8) | ch(0)).toString(16).slice(1);
}

function shell(p) {
  return `
    <rect width="800" height="500" fill="${p.wall}"/>
    <polygon points="0,0 800,0 650,80 150,80" fill="${shade(p.wall, 10)}"/>
    <polygon points="0,0 150,80 150,360 0,500" fill="${shade(p.wall, -14)}"/>
    <polygon points="800,0 650,80 650,360 800,500" fill="${shade(p.wall, -22)}"/>
    <polygon points="0,500 150,360 650,360 800,500" fill="${p.floor}"/>
    <polygon points="150,360 650,360 656,366 144,366" fill="${shade(p.floor, -24)}" opacity=".5"/>`;
}

function windowBack(x, y, w, h) {
  return `
    <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#CFE3EA" stroke="#FFFFFF" stroke-width="6"/>
    <line x1="${x + w / 2}" y1="${y}" x2="${x + w / 2}" y2="${y + h}" stroke="#FFFFFF" stroke-width="4"/>
    <polygon points="${x},${y + h} ${x + w * 0.35},${y + h * 0.55} ${x + w * 0.6},${y + h * 0.8} ${x + w * 0.8},${y + h * 0.6} ${x + w},${y + h * 0.75} ${x + w},${y + h}" fill="#A9C4B4" opacity=".7"/>`;
}

const rug = (p, cx, cy, rx, ry) =>
  `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="${p.textile}" opacity=".85"/>
   <ellipse cx="${cx}" cy="${cy}" rx="${rx - 14}" ry="${ry - 6}" fill="none" stroke="${shade(p.textile, -30)}" stroke-width="2" opacity=".6"/>`;

const plant = (p, x, y) =>
  `<rect x="${x - 12}" y="${y - 26}" width="24" height="26" rx="3" fill="${p.wood}"/>
   <path d="M${x},${y - 26} q-26,-30 -14,-62 q16,22 14,62 q-2,-40 16,-56 q8,30 -16,56" fill="#5F8B6C"/>`;

const art = (p, x, y, w, h) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${p.soft}" stroke="${p.accent}" stroke-width="4"/>
   <circle cx="${x + w * 0.4}" cy="${y + h * 0.45}" r="${h * 0.22}" fill="${p.accent}" opacity=".8"/>
   <rect x="${x + w * 0.5}" y="${y + h * 0.5}" width="${w * 0.3}" height="${h * 0.3}" fill="${p.main}"/>`;

const FURNITURE = {
  sala: (p) => `
    ${windowBack(430, 120, 170, 150)}
    ${art(p, 200, 130, 130, 90)}
    ${rug(p, 400, 440, 250, 46)}
    <rect x="190" y="268" width="300" height="70" rx="12" fill="${shade(p.main, -12)}"/>
    <rect x="176" y="310" width="328" height="74" rx="12" fill="${p.main}"/>
    <rect x="170" y="296" width="34" height="90" rx="10" fill="${shade(p.main, -20)}"/>
    <rect x="476" y="296" width="34" height="90" rx="10" fill="${shade(p.main, -20)}"/>
    <rect x="222" y="286" width="60" height="44" rx="8" fill="${p.accent}"/>
    <rect x="398" y="286" width="60" height="44" rx="8" fill="${p.textile}"/>
    <rect x="290" y="408" width="220" height="16" rx="4" fill="${p.wood}"/>
    <rect x="304" y="424" width="10" height="34" fill="${shade(p.wood, -25)}"/>
    <rect x="486" y="424" width="10" height="34" fill="${shade(p.wood, -25)}"/>
    <line x1="590" y1="200" x2="590" y2="386" stroke="${p.accent}" stroke-width="5"/>
    <polygon points="562,200 618,200 606,156 574,156" fill="${p.soft}" stroke="${p.accent}" stroke-width="2"/>
    <ellipse cx="590" cy="388" rx="24" ry="6" fill="${p.accent}"/>
    ${plant(p, 120, 440)}`,

  comedor: (p) => `
    ${windowBack(200, 120, 160, 150)}
    ${art(p, 450, 140, 150, 80)}
    ${rug(p, 400, 436, 270, 50)}
    <line x1="400" y1="80" x2="400" y2="170" stroke="${p.accent}" stroke-width="3"/>
    <path d="M356,214 q44,-70 88,0 z" fill="${p.accent}"/>
    <rect x="362" y="214" width="76" height="6" fill="${p.soft}"/>
    ${[[250, 330], [500, 330]].map(([x, y]) => `
      <rect x="${x}" y="${y - 54}" width="50" height="58" rx="6" fill="${p.main}"/>
      <rect x="${x - 2}" y="${y}" width="54" height="12" rx="4" fill="${shade(p.main, -18)}"/>`).join("")}
    <polygon points="230,372 570,372 620,400 180,400" fill="${p.wood}"/>
    <rect x="180" y="400" width="440" height="14" fill="${shade(p.wood, -22)}"/>
    <rect x="200" y="414" width="14" height="60" fill="${shade(p.wood, -35)}"/>
    <rect x="586" y="414" width="14" height="60" fill="${shade(p.wood, -35)}"/>
    ${[[270, 430], [470, 430]].map(([x, y]) => `
      <rect x="${x}" y="${y}" width="62" height="14" rx="4" fill="${shade(p.main, -18)}"/>
      <rect x="${x + 4}" y="${y + 14}" width="8" height="36" fill="${shade(p.main, -40)}"/>
      <rect x="${x + 50}" y="${y + 14}" width="8" height="36" fill="${shade(p.main, -40)}"/>`).join("")}
    <ellipse cx="400" cy="380" rx="26" ry="7" fill="${p.soft}"/>
    <circle cx="392" cy="372" r="9" fill="${p.accent}"/><circle cx="408" cy="373" r="8" fill="#5F8B6C"/>`,

  cocina: (p) => `
    ${windowBack(330, 130, 140, 100)}
    <rect x="160" y="100" width="150" height="90" fill="${p.main}" stroke="${shade(p.main, -25)}" stroke-width="2"/>
    <line x1="235" y1="100" x2="235" y2="190" stroke="${shade(p.main, -25)}" stroke-width="2"/>
    <rect x="490" y="100" width="150" height="90" fill="${p.main}" stroke="${shade(p.main, -25)}" stroke-width="2"/>
    <line x1="565" y1="100" x2="565" y2="190" stroke="${shade(p.main, -25)}" stroke-width="2"/>
    <rect x="150" y="262" width="500" height="12" fill="${p.soft}"/>
    <rect x="150" y="274" width="500" height="86" fill="${p.main}"/>
    ${[250, 350, 450, 550].map((x) => `<line x1="${x}" y1="274" x2="${x}" y2="360" stroke="${shade(p.main, -25)}" stroke-width="2"/>`).join("")}
    ${[200, 300, 400, 500, 600].map((x) => `<rect x="${x - 12}" y="288" width="24" height="4" rx="2" fill="${p.accent}"/>`).join("")}
    <rect x="520" y="240" width="70" height="22" rx="3" fill="${shade(p.soft, -40)}"/>
    <rect x="190" y="236" width="18" height="26" rx="3" fill="${p.accent}"/>
    <polygon points="230,392 570,392 610,416 190,416" fill="${p.soft}"/>
    <rect x="190" y="416" width="420" height="12" fill="${shade(p.soft, -30)}"/>
    <rect x="204" y="428" width="392" height="72" fill="${p.wood}"/>
    ${[280, 400, 520].map((x) => `
      <ellipse cx="${x}" cy="446" rx="30" ry="8" fill="${p.accent}"/>
      <rect x="${x - 3}" y="446" width="6" height="54" fill="${shade(p.accent, -20)}"/>`).join("")}`,

  queen: (p) => doubleBed(p, 0),
  king: (p) => doubleBed(p, 26),

  ninos: (p) => `
    ${windowBack(330, 120, 140, 130)}
    ${rug(p, 400, 448, 190, 40)}
    ${[[160, 0], [470, 1]].map(([x, i]) => `
      <rect x="${x}" y="230" width="170" height="80" rx="10" fill="${p.wood}"/>
      <polygon points="${x},308 ${x + 170},308 ${x + 190 - i * 10},410 ${x - 20 + i * 10},410" fill="${p.soft}"/>
      <polygon points="${x - 8 + i * 4},350 ${x + 178 - i * 4},350 ${x + 190 - i * 10},410 ${x - 20 + i * 10},410" fill="${i ? p.accent : p.main}"/>
      <rect x="${x - 20 + i * 10}" y="410" width="${210 - i * 20}" height="20" fill="${shade(i ? p.accent : p.main, -24)}"/>
      <rect x="${x + 45}" y="292" width="80" height="34" rx="10" fill="${p.soft}" stroke="${shade(p.soft, -30)}"/>`).join("")}
    <rect x="356" y="290" width="88" height="70" fill="${p.wood}"/>
    <rect x="356" y="322" width="88" height="4" fill="${shade(p.wood, -30)}"/>
    <rect x="366" y="300" width="10" height="22" fill="${p.accent}"/>
    <rect x="380" y="304" width="8" height="18" fill="${p.main}"/>
    <rect x="392" y="298" width="10" height="24" fill="${p.textile}"/>
    <circle cx="400" cy="446" r="18" fill="${p.accent}"/>
    <rect x="330" y="436" width="26" height="26" rx="4" fill="${p.main}"/>
    <polygon points="440,462 458,430 476,462" fill="${p.wood}"/>
    <path d="M190,110 l20,34 l20,-34 l20,34 l20,-34 l20,34" fill="none" stroke="${p.accent}" stroke-width="4"/>`,

  bano: (p) => `
    <rect x="150" y="220" width="500" height="140" fill="${shade(p.wall, -10)}"/>
    ${[250, 350, 450, 550].map((x) => `<line x1="${x}" y1="220" x2="${x}" y2="360" stroke="${shade(p.wall, -26)}" stroke-width="1.5"/>`).join("")}
    <line x1="150" y1="290" x2="650" y2="290" stroke="${shade(p.wall, -26)}" stroke-width="1.5"/>
    <rect x="200" y="110" width="170" height="120" rx="${p.accent === "#2B2B2B" ? 2 : 14}" fill="#D7E6EA" stroke="${p.accent}" stroke-width="5"/>
    <line x1="230" y1="140" x2="270" y2="200" stroke="#FFFFFF" stroke-width="6" opacity=".7"/>
    <rect x="180" y="286" width="210" height="12" fill="${p.soft}"/>
    <rect x="188" y="298" width="194" height="90" fill="${p.wood}"/>
    <line x1="285" y1="298" x2="285" y2="388" stroke="${shade(p.wood, -30)}" stroke-width="2"/>
    <ellipse cx="285" cy="286" rx="46" ry="9" fill="${shade(p.soft, -14)}"/>
    <path d="M285,282 v-22 h18" fill="none" stroke="${p.accent}" stroke-width="5"/>
    <path d="M430,330 h200 q10,0 8,14 l-10,66 q-2,14 -18,14 h-160 q-16,0 -18,-14 l-10,-66 q-2,-14 8,-14z" fill="${p.soft}" stroke="${shade(p.soft, -40)}" stroke-width="2"/>
    <rect x="424" y="324" width="212" height="12" rx="6" fill="${shade(p.soft, -10)}" stroke="${shade(p.soft, -40)}"/>
    <path d="M610,324 v-40 h-22" fill="none" stroke="${p.accent}" stroke-width="5"/>
    <line x1="450" y1="170" x2="560" y2="170" stroke="${p.accent}" stroke-width="5"/>
    <rect x="470" y="170" width="60" height="70" fill="${p.textile}"/>
    <rect x="470" y="226" width="60" height="6" fill="${shade(p.textile, -30)}"/>
    ${rug(p, 300, 446, 110, 24)}
    ${plant(p, 690, 452)}`,

  bebe: (p) => `
    ${windowBack(470, 112, 140, 150)}
    <line x1="300" y1="80" x2="300" y2="150" stroke="${shade(p.wall, -60)}" stroke-width="2"/>
    <path d="M300 150L330 166M300 150L270 164" stroke="${shade(p.wall, -60)}" stroke-width="1.5"/>
    <circle cx="300" cy="158" r="9" fill="${p.accent}"/><circle cx="332" cy="172" r="7" fill="${p.main}"/><circle cx="268" cy="170" r="7" fill="${p.textile}"/>
    ${rug(p, 400, 452, 210, 34)}
    <rect x="200" y="226" width="220" height="150" rx="8" fill="${p.soft}" stroke="${p.wood}" stroke-width="8"/>
    ${[222, 246, 270, 294, 318, 342, 366, 390].map((x) => `<line x1="${x}" y1="238" x2="${x}" y2="326" stroke="${p.wood}" stroke-width="4"/>`).join("")}
    <rect x="208" y="326" width="204" height="40" rx="6" fill="${p.accent}"/>
    <rect x="208" y="326" width="204" height="12" rx="4" fill="${shade(p.accent, 20)}"/>
    <rect x="206" y="376" width="10" height="62" fill="${shade(p.wood, -20)}"/><rect x="404" y="376" width="10" height="62" fill="${shade(p.wood, -20)}"/>
    <rect x="530" y="336" width="150" height="96" fill="${p.wood}"/>
    <rect x="522" y="322" width="166" height="16" rx="3" fill="${p.textile}"/>
    <path d="M530 368H680M530 400H680" stroke="${shade(p.wood, -34)}" stroke-width="2"/>
    ${[352, 384, 416].map((y) => `<rect x="596" y="${y}" width="18" height="4" rx="2" fill="${p.accent}"/>`).join("")}
    <rect x="636" y="292" width="8" height="30" fill="${p.accent}"/>
    <polygon points="620,292 660,292 652,262 628,262" fill="${p.soft}" stroke="${p.accent}" stroke-width="2"/>
    <rect x="100" y="300" width="84" height="76" rx="14" fill="${p.main}"/>
    <rect x="96" y="360" width="92" height="52" rx="12" fill="${shade(p.main, -12)}"/>
    <rect x="108" y="412" width="6" height="26" fill="${p.wood}"/><rect x="170" y="412" width="6" height="26" fill="${p.wood}"/>
    <path d="M86 440q58 24 116 0" fill="none" stroke="${p.wood}" stroke-width="6" stroke-linecap="round"/>
    <rect x="300" y="454" width="26" height="26" rx="4" fill="${p.accent}"/>
    <rect x="330" y="462" width="24" height="24" rx="4" fill="${p.main}"/>
    <rect x="312" y="430" width="24" height="24" rx="4" fill="${p.textile}"/>
    <circle cx="374" cy="474" r="11" fill="${p.accent}"/>`,

  simple: (p) => `
    ${windowBack(470, 120, 140, 150)}
    ${art(p, 230, 120, 120, 70)}
    ${rug(p, 420, 450, 230, 38)}
    <rect x="210" y="210" width="210" height="100" rx="10" fill="${p.wood}"/>
    <polygon points="210,308 420,308 450,424 180,424" fill="${p.soft}"/>
    <polygon points="196,362 434,362 450,424 180,424" fill="${p.main}"/>
    <rect x="180" y="424" width="270" height="24" fill="${shade(p.main, -22)}"/>
    <rect x="262" y="290" width="106" height="38" rx="12" fill="${p.soft}" stroke="${shade(p.soft, -30)}"/>
    <rect x="290" y="316" width="60" height="30" rx="9" fill="${p.accent}"/>
    <rect x="452" y="312" width="60" height="54" fill="${p.wood}"/>
    <rect x="474" y="334" width="16" height="4" fill="${p.accent}"/>
    <rect x="478" y="282" width="8" height="30" fill="${p.accent}"/>
    <polygon points="462,282 502,282 494,254 470,254" fill="${p.soft}" stroke="${p.accent}" stroke-width="2"/>
    <rect x="560" y="300" width="70" height="12" fill="${p.wood}"/>
    <rect x="566" y="312" width="8" height="66" fill="${shade(p.wood, -30)}"/>
    <rect x="616" y="312" width="8" height="66" fill="${shade(p.wood, -30)}"/>
    ${plant(p, 110, 446)}`,

  escritorio: (p) => `
    ${windowBack(190, 110, 170, 130)}
    <rect x="500" y="110" width="130" height="250" fill="${p.wood}"/>
    ${[160, 215, 270, 325].map((y) => `<rect x="508" y="${y}" width="114" height="5" fill="${shade(p.wood, -34)}"/>`).join("")}
    ${[[514, 128, p.accent], [528, 122, p.main], [542, 132, p.textile], [556, 126, p.soft], [580, 130, p.accent],
       [514, 184, p.main], [530, 180, p.soft], [560, 186, p.accent], [576, 180, p.textile],
       [516, 240, p.textile], [532, 236, p.accent], [548, 242, p.main], [590, 238, p.soft]]
      .map(([x, y, c]) => `<rect x="${x}" y="${y}" width="11" height="${[160, 215, 270].find((v) => v > y) - y}" fill="${c}"/>`).join("")}
    <rect x="520" y="296" width="44" height="29" rx="3" fill="${p.textile}"/>
    ${rug(p, 360, 446, 240, 42)}
    <rect x="180" y="300" width="290" height="16" rx="3" fill="${p.wood}"/>
    <rect x="192" y="316" width="10" height="92" fill="${shade(p.wood, -30)}"/>
    <rect x="448" y="316" width="10" height="92" fill="${shade(p.wood, -30)}"/>
    <rect x="380" y="316" width="78" height="56" fill="${shade(p.wood, -14)}"/>
    <rect x="408" y="340" width="22" height="4" fill="${p.accent}"/>
    <rect x="262" y="218" width="120" height="70" rx="4" fill="#23282B"/>
    <rect x="268" y="224" width="108" height="58" fill="${shade(p.main, 30)}"/>
    <rect x="316" y="288" width="12" height="12" fill="#23282B"/>
    <path d="M214,300 v-44 q0,-16 16,-16 h10" fill="none" stroke="${p.accent}" stroke-width="5"/>
    <polygon points="232,232 258,232 252,252 238,252" fill="${p.accent}"/>
    <rect x="286" y="352" width="76" height="60" rx="10" fill="${p.main}"/>
    <rect x="280" y="408" width="88" height="16" rx="6" fill="${shade(p.main, -20)}"/>
    <rect x="320" y="424" width="8" height="28" fill="${shade(p.main, -44)}"/>
    <ellipse cx="324" cy="456" rx="34" ry="7" fill="${shade(p.main, -44)}"/>
    ${plant(p, 108, 446)}`,

  familiar: (p) => `
    ${windowBack(440, 110, 170, 150)}
    ${art(p, 190, 110, 90, 70)}${art(p, 300, 126, 70, 54)}
    ${rug(p, 420, 440, 300, 52)}
    <rect x="170" y="262" width="400" height="74" rx="12" fill="${shade(p.main, -12)}"/>
    <rect x="160" y="306" width="420" height="72" rx="12" fill="${p.main}"/>
    <polygon points="160,330 300,330 286,452 120,452" fill="${p.main}"/>
    <polygon points="120,452 286,452 284,472 118,472" fill="${shade(p.main, -24)}"/>
    <rect x="560" y="290" width="34" height="90" rx="10" fill="${shade(p.main, -20)}"/>
    <rect x="200" y="280" width="62" height="44" rx="8" fill="${p.accent}"/>
    <rect x="330" y="282" width="62" height="42" rx="8" fill="${p.textile}"/>
    <rect x="470" y="280" width="62" height="44" rx="8" fill="${p.soft}" stroke="${shade(p.soft, -30)}"/>
    <rect x="370" y="402" width="150" height="40" rx="12" fill="${p.textile}" stroke="${shade(p.textile, -30)}"/>
    <rect x="388" y="394" width="40" height="10" rx="2" fill="${p.accent}"/>
    <path d="M590,440 h70 l-8,44 h-54 z" fill="${p.wood}"/>
    <circle cx="610" cy="436" r="13" fill="${p.accent}"/><circle cx="634" cy="432" r="11" fill="${p.main}"/><rect x="644" y="424" width="14" height="18" fill="${p.textile}"/>
    <ellipse cx="560" cy="470" rx="34" ry="10" fill="${p.accent}"/>
    ${plant(p, 690, 420)}`,

  terraza: (p) => `
    <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#BFDDEE"/><stop offset="1" stop-color="#F3EBDD"/></linearGradient></defs>
    <rect width="800" height="320" fill="url(#sky)"/>
    ${[[20, 170, 70], [100, 120, 60], [170, 200, 90], [270, 150, 50], [330, 210, 80], [420, 130, 70], [500, 190, 60], [570, 160, 90], [670, 110, 60], [740, 200, 60]]
      .map(([x, y, w]) => `<rect x="${x}" y="${y}" width="${w}" height="${320 - y}" fill="#C9D3D6" opacity=".8"/>`).join("")}
    <rect y="300" width="800" height="200" fill="#B9BDBC"/>
    ${[340, 390, 450].map((y) => `<line x1="0" y1="${y}" x2="800" y2="${y}" stroke="#A3A8A7" stroke-width="1.5"/>`).join("")}
    ${[-200, 0, 200, 400, 600, 800, 1000].map((x) => `<line x1="${400 + (x - 400) * 0.55}" y1="300" x2="${x}" y2="500" stroke="#A3A8A7" stroke-width="1.5"/>`).join("")}
    <rect x="0" y="196" width="800" height="108" fill="#DCEBEE" opacity=".45"/>
    <rect x="0" y="190" width="800" height="8" fill="#5A6163"/>
    ${[0, 200, 400, 600, 792].map((x) => `<rect x="${x}" y="190" width="8" height="114" fill="#5A6163"/>`).join("")}
    <path d="M0,60 q200,60 400,10 q200,-50 400,30" fill="none" stroke="#5A6163" stroke-width="1.5"/>
    ${[60, 150, 240, 330, 430, 520, 610, 700].map((x, i) => `<circle cx="${x}" cy="${[80, 88, 80, 62, 40, 30, 36, 52][i]}" r="6" fill="${p.accent}"/>`).join("")}
    <rect x="70" y="330" width="150" height="70" rx="8" fill="${p.wood}"/>
    <path d="M90,330 q-20,-70 10,-110 q10,60 10,110 q0,-80 40,-120 q0,70 -20,120 q20,-60 60,-80 q-10,50 -50,80" fill="#5F8B6C"/>
    <rect x="250" y="330" width="130" height="64" rx="14" fill="${p.main}"/>
    <rect x="240" y="384" width="150" height="26" rx="8" fill="${shade(p.main, -20)}"/>
    <rect x="274" y="344" width="50" height="36" rx="8" fill="${p.textile}"/>
    <rect x="252" y="410" width="8" height="34" fill="${shade(p.wood, -30)}"/><rect x="370" y="410" width="8" height="34" fill="${shade(p.wood, -30)}"/>
    <rect x="520" y="330" width="130" height="64" rx="14" fill="${p.main}"/>
    <rect x="510" y="384" width="150" height="26" rx="8" fill="${shade(p.main, -20)}"/>
    <rect x="576" y="344" width="50" height="36" rx="8" fill="${p.accent}"/>
    <rect x="522" y="410" width="8" height="34" fill="${shade(p.wood, -30)}"/><rect x="640" y="410" width="8" height="34" fill="${shade(p.wood, -30)}"/>
    <ellipse cx="450" cy="408" rx="46" ry="12" fill="${p.wood}"/>
    <rect x="445" y="408" width="10" height="46" fill="${shade(p.wood, -30)}"/>
    <rect x="436" y="388" width="14" height="18" rx="3" fill="${p.soft}"/><rect x="456" y="392" width="12" height="14" rx="3" fill="${p.accent}"/>
    ${plant(p, 720, 440)}`,
};

function doubleBed(p, e) {
  const pillows = e
    ? [[248, 96], [352, 96], [456, 96]]
    : [[268, 110], [422, 110]];
  const stands = e ? [150, 594] : [168, 578];
  return `
    ${windowBack(500, 120, 120, 150)}
    ${art(p, 330, 110, 140, 60)}
    ${rug(p, 400, 452, 290 + e, 40)}
    <rect x="${240 - e}" y="190" width="${320 + 2 * e}" height="130" rx="10" fill="${p.wood}"/>
    <polygon points="${240 - e},318 ${560 + e},318 ${610 + e},430 ${190 - e},430" fill="${p.soft}"/>
    <polygon points="${222 - e},372 ${578 + e},372 ${610 + e},430 ${190 - e},430" fill="${p.main}"/>
    <rect x="${190 - e}" y="430" width="${420 + 2 * e}" height="26" fill="${shade(p.main, -22)}"/>
    ${pillows.map(([x, w]) => `<rect x="${x}" y="296" width="${w}" height="40" rx="12" fill="${p.soft}" stroke="${shade(p.soft, -30)}"/>`).join("")}
    <rect x="360" y="322" width="80" height="34" rx="10" fill="${p.accent}"/>
    ${stands.map((x) => `
      <rect x="${x}" y="316" width="56" height="50" fill="${p.wood}"/>
      <rect x="${x + 20}" y="336" width="16" height="4" fill="${p.accent}"/>
      <rect x="${x + 24}" y="286" width="8" height="30" fill="${p.accent}"/>
      <polygon points="${x + 8},286 ${x + 48},286 ${x + 40},258 ${x + 16},258" fill="${p.soft}" stroke="${p.accent}" stroke-width="2"/>`).join("")}
    ${plant(p, 90, 450)}`;
}

// Las tres opciones parten de la misma escena:
// 1) base, 2) distribución en espejo con el acento como color principal,
// 3) tapizados claros con el color principal en los textiles.
function optionPalette(p, option) {
  if (option === 1) return { ...p, main: p.accent, accent: p.main };
  if (option === 2) return { ...p, main: p.textile, textile: p.main };
  return p;
}

function sceneSvg(scene, palette, option = 0) {
  const p = optionPalette(palette, option);
  const body = (scene === "terraza" ? "" : shell(p)) + FURNITURE[scene](p);
  const inner = option === 1 ? `<g transform="translate(800,0) scale(-1,1)">${body}</g>` : body;
  return `<svg viewBox="0 0 800 500" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid slice" role="img">${inner}</svg>`;
}
